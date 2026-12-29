"""Own and safely retire serialized KLF200 connections."""

import asyncio
import logging
from weakref import WeakKeyDictionary

from pyvlx import PyVLX
from pyvlx.connection import Connection
from pyvlx.exception import PyVLXException


class SessionConnection(Connection):
    """Ignore protocol close events belonging to a retired connection attempt."""

    def __init__(self, config):
        super().__init__(config)
        self._active_session = None

    async def connect(self):
        session = object()
        self._active_session = session
        # PyVLX captures this callable when it constructs each TCPTransport.
        self.on_connection_lost = lambda: self._session_lost(session)
        try:
            await super().connect()
        except BaseException:
            self.disconnect(notify_callbacks=False)
            raise

    def disconnect(self, notify_callbacks=True):
        # Retire before closing: close() can schedule a later protocol callback.
        self._active_session = None
        super().disconnect(notify_callbacks=notify_callbacks)

    def _session_lost(self, session):
        if session is self._active_session:
            self.disconnect()


class ManagedPyVLX(PyVLX):
    """Keep API calls outside connection setup from opening competing sockets."""

    def __init__(
        self,
        *,
        on_connection=None,
        stop_event=None,
        setup_timeout=30.0,
        connection_allowed=None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        # PyVLX 0.2.36 registers the node updater on its initial Connection.
        # Preserve those callbacks while replacing the unopened transport owner.
        previous_connection = self.connection
        self.connection = SessionConnection(self.config)
        self.connection.frame_received_cbs = previous_connection.frame_received_cbs
        self.connection.connection_opened_cbs = previous_connection.connection_opened_cbs
        self.connection.connection_closed_cbs = previous_connection.connection_closed_cbs
        self._setup_lock = asyncio.Lock()
        self._setup_owner = None
        self._connection_generation = 0
        self._send_permissions = WeakKeyDictionary()
        self._closing = False
        self._authenticated = False
        self._api_tasks = set()
        self._close_report = None
        self._close_task = None
        self._ever_connected = False
        self._recovery_generation = 0
        self._heartbeat_failures = 0
        self._connection_allowed = connection_allowed or (lambda: True)
        self._on_connection = on_connection or (lambda connected, error: None)
        self._stop_event = stop_event or asyncio.Event()
        self._setup_timeout = setup_timeout
        self._original_pulse = self.heartbeat.pulse
        self.heartbeat.pulse = self._checked_pulse
        self.connection.register_connection_closed_cb(self._connection_lost)

    async def _connection_lost(self):
        if not self._closing and not self.connection.connected and self._setup_owner is None:
            self._on_connection(False, "KLF transport closed")

    async def ensure_connected(self):
        # Authentication calls re-enter ensure_connected from inside setup.
        if asyncio.current_task() is self._setup_owner:
            if not self.connection.connected:
                raise PyVLXException("KLF connection lost during setup")
            return
        if self._closing or self._stop_event.is_set():
            raise PyVLXException("KLF connection is stopping; command not sent")
        task = asyncio.current_task()
        if task not in self._api_tasks:
            self._api_tasks.add(task)
            task.add_done_callback(self._api_tasks.discard)
        if not self._connection_allowed():
            raise PyVLXException("External power-cycle grace period; command not sent")
        generation = self._recovery_generation
        async with self._setup_lock:
            if self._closing or self._stop_event.is_set():
                raise PyVLXException("KLF connection is stopping")
            if not self._connection_allowed():
                raise PyVLXException("External power-cycle grace period; command not sent")
            if generation != self._recovery_generation:
                raise PyVLXException("KLF recovered while request was waiting; command not sent")
            if self.connection.connected:
                self._remember_send_permission()
                return
            self._setup_owner = asyncio.current_task()
            self._connection_generation += 1
            try:
                self._on_connection(False, "KLF reconnecting")
                async with asyncio.timeout(self._setup_timeout):
                    self._authenticated = False
                    await super().connect()
                    self._authenticated = True
                self._ever_connected = True
                self._heartbeat_failures = 0
                self._on_connection(True, None)
                self._remember_send_permission()
            except asyncio.CancelledError:
                await self._close_transport()
                raise
            except Exception as exc:
                await self._close_transport()
                self._on_connection(False, str(exc))
                raise
            finally:
                self._setup_owner = None

    async def connect(self):
        await self.ensure_connected()

    def invalidate_queued_commands(self):
        self._recovery_generation += 1

    def _remember_send_permission(self):
        self._send_permissions[asyncio.current_task()] = (
            self._connection_generation,
            self._recovery_generation,
        )

    async def send_frame(self, frame):
        # ApiEvent has already ensured connectivity before acquiring its semaphore.
        # Reconnecting here could deadlock on authentication using that same semaphore.
        if not self.connection.connected:
            raise PyVLXException("KLF connection lost before sending; command not sent")
        if asyncio.current_task() is not self._setup_owner:
            if (
                self._closing
                or self._stop_event.is_set()
                or self._setup_owner is not None
                or not self._connection_allowed()
            ):
                raise PyVLXException("KLF recovery or setup in progress; command not sent")
            expected = (self._connection_generation, self._recovery_generation)
            if self._send_permissions.get(asyncio.current_task()) != expected:
                raise PyVLXException(
                    "KLF connection changed while command was queued; command not sent"
                )
        self.connection.write(frame)

    async def _stop_heartbeat(self):
        # Reconnects can be triggered by the heartbeat itself; don't cancel that task.
        task = getattr(self.heartbeat, "heartbeat_task", None)
        if task is not asyncio.current_task():
            await self.heartbeat.stop()

    async def _close_transport(self):
        await self._stop_heartbeat()
        self.connection.disconnect(notify_callbacks=False)

    async def _checked_pulse(self):
        generation = (self._connection_generation, self._recovery_generation)
        transport = self.connection.transport

        def current_connection():
            return (
                self.connection.connected
                and self.connection.transport is transport
                and generation == (self._connection_generation, self._recovery_generation)
                and not self._closing
                and not self._stop_event.is_set()
                and self._setup_owner is None
                and self._connection_allowed()
            )

        try:
            await self._original_pulse()
            # A pulse on the old socket may finish after disconnect/reconnect.
            # Its result cannot establish health of the current connection.
            if current_connection():
                self._heartbeat_failures = 0
                self._on_connection(True, None)
        except (OSError, PyVLXException) as exc:
            if current_connection():
                self._heartbeat_failures += 1
                if self._heartbeat_failures >= 2:
                    logging.warning("KLF heartbeat failed twice; closing unresponsive transport")
                    self.connection.disconnect(notify_callbacks=False)
                    self._on_connection(False, str(exc))
            raise

    def begin_shutdown(self):
        """Close admission before cancelling any API or command task."""
        self._closing = True
        self._recovery_generation += 1
        current = asyncio.current_task()
        for task in tuple(self._api_tasks):
            if task is not current and not task.done():
                task.cancel()

    async def aclose(self, clean=False):
        if self._close_report is not None:
            return
        self._api_tasks.discard(asyncio.current_task())
        self.begin_shutdown()
        if self._close_task is None:
            self._close_task = asyncio.create_task(self._aclose_impl(clean))
        try:
            await self._close_task
        finally:
            self.connection.disconnect(notify_callbacks=False)
            self._authenticated = False
            self._close_report = {"closed": True}

    async def _aclose_impl(self, clean):
        try:
            async with asyncio.timeout(15):
                pending = {t for t in self._api_tasks if not t.done()}
                if pending:
                    await asyncio.wait(pending, timeout=3)
                await self._stop_heartbeat()
                async with self._setup_lock:
                    self._setup_owner = asyncio.current_task()
                    if clean and self.connection.connected and self._authenticated:
                        for attempt in range(2):
                            try:
                                async with asyncio.timeout(3):
                                    await self.klf200.house_status_monitor_disable(
                                        pyvlx=self, timeout=2
                                    )
                                break
                            except Exception:
                                logging.warning("KLF monitor disable failed during shutdown")
        except TimeoutError:
            logging.warning("KLF cleanup exceeded 15-second budget")
        finally:
            self.connection.disconnect(notify_callbacks=False)
            self._setup_owner = None
