<p align="center">
  <img src="../../icons/icon.svg" alt="VLX2MQTT logo" width="100">
</p>

<h1 align="center">VLX2MQTT</h1>

<p align="center">
  <strong>LoxBerry · MQTT · VELUX KLF200 · Loxone Config Export</strong>
</p>

<p align="center">
  <img alt="English" src="https://img.shields.io/badge/Language-English-66AA00?style=flat-square">
  <img alt="LoxBerry" src="https://img.shields.io/badge/LoxBerry-Plugin-66AA00?style=flat-square">
  <img alt="MQTT" src="https://img.shields.io/badge/MQTT-Bridge-blue?style=flat-square">
  <img alt="Loxone" src="https://img.shields.io/badge/Loxone-Export-orange?style=flat-square">
</p>

## Contents

- [Features](#features)
- [Design decisions](#design-decisions)
- [Requirements](#requirements)
- [Installation and operation](#installation-and-operation)
- [Configuration](#configuration)
- [Parameters and meaning](#parameters-and-meaning)
- [Web interface](#web-interface)
- [index.cgi AJAX / JSON endpoints](#indexcgi-ajax--json-endpoints)
- [MQTT topics](#mqtt-topics)
- [Loxone Config export](#loxone-config-export)
- [Rain state](#rain-state)
- [Logging](#logging)
- [Further documentation](#further-documentation)

## Features

- MQTT bridge for **VELUX KLF200 / Homecontrol IO**
- Control via MQTT: `UP`, `DOWN`, `OPEN`, `CLOSE`, `STOP`, `0..100`
- State topics via MQTT: `position`, `moving`, optional `rain`, optional `rain_raw_limit`
- Diagnostic and health topics
- numeric `*_code` status topics for Loxone and visualizations
- topic identifier modes: `name` or `node_id`
- optional external recovery / power-cycle trigger
- optional preventive recovery trigger
- automatic KLF reconnect (after recovery, repeated runtime failures, or long silence)
- optional MQTT TLS for non-local brokers
- Loxone Config export for Virtual UDP Inputs and Virtual Outputs
- systemd service under LoxBerry (hardened unit, updates preserve the existing configuration)

## Design decisions

### Event-driven positions

VLX2MQTT intentionally keeps position and movement updates event-driven via the KLF / pyvlx callback path. There is no permanent position polling in the normal runtime path. As a safety net, node states are additionally re-read every `status_refresh_interval` seconds (moving devices are skipped), so missed notifications are eventually reconciled without continuous polling.

### No interpolation

VLX2MQTT intentionally does not interpolate movements because remaining runtimes reported by the KLF are not reliable enough in all situations.

## Requirements

- LoxBerry
- VELUX KLF200 / Homecontrol IO
- MQTT broker
- Network access between LoxBerry and KLF200
- Python 3 with `python3-venv` (checked by the installer)
- Internet access to PyPI during installation/update (the installer installs `pyvlx==0.2.36` and `paho-mqtt>=1.6.1,<3.0` into a plugin-owned venv)

## Installation and operation

Check service status:

```bash
sudo systemctl status vlx2mqtt.service
```

Restart service:

```bash
sudo systemctl restart vlx2mqtt.service
```

Updates preserve the existing configuration: before an update, the config folder is backed up next to the log file (and to a `/tmp` fallback), restored afterwards, and the backups are removed again — no credential copies are kept in the log folder permanently.

## Configuration

Typical configuration file:

```text
/opt/loxberry/config/plugins/vlx2mqtt/vlx2mqtt.cfg
```

Example:

```ini
[vlx2mqtt]

# KLF200
klf_host = VELUX-KLF.fritz.box
klf_pw = KLF_WiFi_PASSWORT

# MQTT
mqtt_host = 127.0.0.1
mqtt_port = 1883
mqtt_user = loxberry
mqtt_pw = MQTT_PASSWORT
# TLS (enable for non-local brokers; port then usually 8883)
mqtt_tls = false
mqtt_tls_cafile =
mqtt_tls_certfile =
mqtt_tls_keyfile =
mqtt_tls_insecure = false
root_topic = vlx2mqtt

# Runtime
initial_delay = 2.5
connect_timeout = 30.0
moving_timeout = 60.0
backoff_max = 30.0
verbose = false
logfile = /opt/loxberry/log/plugins/vlx2mqtt/vlx2mqtt.log
# Log rotation: main file rotates at log_max_bytes, keeping log_backup_count
# numbered backups (vlx2mqtt.log.1, .2, ...) in the same folder.
log_max_bytes = 5242880
log_backup_count = 5
topic_identifier = name

# Rain / Event Monitor
rain_poll_interval = 300
rain_read_timeout = 15.0
rain_skip_during_recovery = true
publish_rain_raw_limit = false
event_monitor_interval = 60
event_stale_warn_seconds = 900
# Reconnect KLF session after this many seconds without any node update (0 = disabled)
klf_reconnect_stale_seconds = 3600
# Periodically re-read node states from the KLF (seconds, 0 = disabled)
status_refresh_interval = 300

# Recovery / Power-Cycle
external_recovery_enabled = false
external_recovery_threshold = 4
runtime_recovery_command_weight = 2
runtime_recovery_rain_weight = 1
external_recovery_cooldown = 1800
external_recovery_grace = 120
external_recovery_topic = vlx2mqtt/recovery/powercycle_required
preventive_recovery_hours = 0
```


## Parameters and meaning

| Parameter | Meaning |
|---|---|
| `klf_host` | Hostname or IP address of the KLF200 |
| `klf_pw` | WiFi password of the KLF200 |
| `mqtt_host` | Hostname or IP address of the MQTT broker |
| `mqtt_port` | MQTT port, usually `1883` |
| `mqtt_user` | MQTT username |
| `mqtt_pw` | MQTT password |
| `mqtt_tls` | `true` = encrypt the MQTT connection with TLS (for non-local brokers, port usually `8883`) |
| `mqtt_tls_cafile`/`mqtt_tls_certfile`/`mqtt_tls_keyfile` | TLS certificate paths (CA or client cert/key), empty = system CAs/no client certificate |
| `mqtt_tls_insecure` | `true` = skip broker certificate verification (not recommended) |
| `root_topic` | Top-level MQTT topic, default `vlx2mqtt` |
| `initial_delay` | Delay after startup before publishing the initial snapshot |
| `connect_timeout` | Timeout for establishing the KLF connection |
| `moving_timeout` | Watchdog time for ongoing movements |
| `backoff_max` | Maximum wait time between reconnect attempts |
| `verbose` | `false` = compact log, `true` = debug logging (`0`/`1` also accepted) |
| `logfile` | Path to the log file |
| `log_max_bytes` | Log rotation size in bytes (default `5242880` = 5 MB) |
| `log_backup_count` | Number of rotated log backups to keep (`vlx2mqtt.log.1`, …; default `5`) |
| `topic_identifier` | MQTT identifier per node: `name` or `node_id` |
| `rain_poll_interval` | Polling interval for indirect rain state in seconds |
| `rain_read_timeout` | Timeout per rain/limitation read; prevents long KLF/SSL hangs in normal logs |
| `rain_skip_during_recovery` | Skips rain polling while `recovery/state=requested` or `waiting` |
| `publish_rain_raw_limit` | Additionally publishes `rain_raw_limit` |
| `event_monitor_interval` | Diagnostic interval for checking KLF node events |
| `event_stale_warn_seconds` | Warning threshold if no KLF node events arrive |
| `external_recovery_enabled` | Enables external recovery / power-cycle trigger |
| `external_recovery_threshold` | Number of relevant errors before recovery is requested |
| `external_recovery_cooldown` | Minimum interval between recovery requests |
| `external_recovery_grace` | Wait time after external recovery |
| `external_recovery_topic` | MQTT topic for external power-cycle trigger |
| `preventive_recovery_hours` | Optional preventive recovery trigger after X hours, `0` = disabled (only active when `external_recovery_enabled` is also set) |
| `runtime_recovery_command_weight` | Weight of failed movement commands in recovery counting (default 2) |
| `runtime_recovery_rain_weight` | Weight of failed rain reads in recovery counting (default 1) |
| `klf_reconnect_stale_seconds` | Rebuild the KLF session after this many seconds without a node update (`0` = disabled, default 3600); reconnects also happen after external recovery and after repeated runtime failures |
| `status_refresh_interval` | Periodically re-read node states from the KLF in seconds (default `300`, `0` = disabled, minimum `30`); moving devices are skipped |

## Web interface

The LoxBerry web interface provides:

- KLF configuration
- MQTT configuration (eye-symbol toggle to show/hide each password field)
- topic identifier selection
- rain polling settings including `rain_read_timeout` and recovery skip
- recovery settings
- event monitor diagnostics incl. status refresh interval
- service actions: Restart, Stop, Show log, Plugin logs
- Loxone Config export


Saving in the web interface automatically restarts the service afterwards, because the daemon reads its configuration only at startup. If that restart fails, the UI shows an error and the service can be restarted manually (button or `systemctl restart vlx2mqtt.service`).

### Log views

The web interface provides two separate log entry points:

- **Show log** opens the direct daemon / KLF log `vlx2mqtt.log` in the LoxBerry Log Viewer.
- **Plugin logs** opens the plugin log overview via `showlog=sessions`: the daemon log files (incl. rotated backups), each linked into the Log Viewer.

The daemon log files are listed directly from the plugin log folder (in a LoxBerry-style collapsible table) and linked into the LoxBerry Log Viewer.

## index.cgi AJAX / JSON endpoints

In addition to the normal web interface, `index.cgi` provides simple AJAX / JSON endpoints. They are used by the web interface itself via `fetch()` POST requests with a form-encoded body.

**Requirements for every `ajax` action:**

- LoxBerry admin login (the endpoints live under `htmlauth` and need a valid session cookie)
- Method **POST** only — GET calls are rejected
- Same-origin check: the request must carry an `Origin` (or `Referer`) header matching the `Host` header. Requests without these headers — e.g. a plain browser URL or a bare `curl` call — are rejected with `{"error":1,"message":"CSRF check failed"}`.
- Errors are reported in the JSON body (`error: 1` plus `message`); the HTTP status remains `200`.

From the browser on the same origin (as the web interface does):

```javascript
fetch('index.cgi', {
  method: 'POST',
  headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
  body: 'ajax=statusvlx'
}).then(r => r.json());
```

From a script holding a valid LoxBerry session cookie:

```bash
# add -b "<cookie-name>=<value>" with a valid LoxBerry session cookie
curl -s -X POST \
  -H "Origin: http://loxberry.local" \
  --data "ajax=statusvlx" \
  "http://loxberry.local/admin/plugins/vlx2mqtt/index.cgi"
```

Note: plugin CGIs from `htmlauth` are served under `/admin/plugins/<folder>/index.cgi` (also reachable via `/auth/...`); plain `/plugins/<folder>/...` is only the public `html` folder (static assets). For the Loxone integration this URL is irrelevant: Loxone communicates via the MQTT topics and the UDP virtual inputs/outputs, not via HTTP calls to this CGI.

### Query service status

POST body: `ajax=statusvlx`

Returns, among other fields:

```json
{
  "error": 0,
  "pid": "1234",
  "state": "active",
  "message": "OK",
  "klf_status": "klf_connected"
}
```

`state` is the `systemctl is-active` result and `message` is `OK` while the service is active. `klf_status` comes from the retained `<root_topic>/status_live` topic and is cross-checked against `status_detail`/`health` when that value is `klf_connecting`/`starting` or reading it fails.

### Restart service

POST body: `ajax=restartvlx` — restarts `vlx2mqtt.service` and returns `{error, action, state, pid, message}` (`error: 0` on success).

### Stop service

POST body: `ajax=stopvlx` — stops `vlx2mqtt.service` and returns the same JSON shape as restart.

### Read MQTT topic once

POST body: `ajax=gettopic&topic=<topic>` (URL-encoded), e.g. `ajax=gettopic&topic=vlx2mqtt%2Fstatus_live`.

Reads one MQTT topic once (with the configured broker credentials, `-C 1 -W 2`) and returns `{error, topic, payload, message}`. The topic must be `<root_topic>` itself or below it; wildcards (`+`, `#`) and `$SYS/...` topics are rejected.

### Optional: Secure PIN

If used, a secure PIN parameter can be added to the POST body:

```text
ajax=statusvlx&secpin=1234
```

Note: The PIN is only an additional check — a supplied invalid PIN is rejected (`{"error":1,"message":"Invalid PIN"}`, reported before the CSRF check), a missing PIN is not treated as an error. The primary protection is the LoxBerry admin login plus the same-origin check described above.

### Supported `ajax` values

```text
statusvlx
restartvlx
stopvlx
gettopic
```

## MQTT topics

The complete topic reference is available in [MQTT_TOPICS.md](MQTT_TOPICS.md).

## Loxone Config export

The complete Loxone documentation is available in [LOXONE.md](LOXONE.md).

Short version:

```text
VIU_VLX2MQTT.xml   virtual UDP inputs
VO_VLX2MQTT.xml    virtual outputs
README             notes and detected nodes
ZIP                all files together
```

## Rain state

For supported windows, VLX2MQTT can publish an indirect rain state. The read uses `rain_read_timeout` so a hanging KLF/SSL connection does not block for a long time. During external recovery (`requested` or `waiting`), rain polling can be paused with `rain_skip_during_recovery = true`.

```text
<root_topic>/<node>/rain
<root_topic>/<node>/rain_raw_limit
```

## Logging

With `verbose = false`, known KLF/pyvlx network failures are logged in compact form. Full stack traces remain available with `verbose = true`.


```text
/opt/loxberry/log/plugins/vlx2mqtt/vlx2mqtt.log
```

### Daemon log and LoxBerry log list

The running Python service continues to write to the fixed log file:

```text
/opt/loxberry/log/plugins/vlx2mqtt/vlx2mqtt.log
```

The daemon log is deliberately **not** registered as a Logging SDK session: LoxBerry's daily log maintenance (`log_maint.pl`) deletes session files older than 60 days or beyond 24 sessions per package/name — with the live daemon log registered, it would unlink the active file. The helper below therefore only ensures the file exists and removes legacy session entries; the log remains listed by the Log Manager's legacy file list and by this plugin's Plugin-Logs page. The helper is:

```text
/opt/loxberry/bin/plugins/vlx2mqtt/register_daemon_log.sh
```

This script is not a permanently running component. It ensures the log file exists and removes legacy session entries; it runs during installation/upgrade and can be executed manually if needed.

Log rotation: the daemon reopens the log file automatically if it is renamed or deleted externally (e.g. by LoxBerry log cleanup), and rotates it by size at `log_max_bytes` (default 5 MB), keeping `log_backup_count` numbered backups (`vlx2mqtt.log.1`, `.2`, ...) in the same folder. Older entries therefore remain on disk even when they leave the current main file shown in the log viewer. Window/shutter movements are logged at INFO level: command received, moving start/stop, terminal positions always, and intermediate positions throttled (every 5% travelled or 30 s). Rain changes and KLF status transitions are also logged.

The systemd service starts VLX2MQTT through a small wrapper:

```text
/opt/loxberry/bin/plugins/vlx2mqtt/vlx2mqtt_daemon.pl
```

The wrapper keeps service startup consistent and then starts the Python daemon. Log registration is intentionally not tied to every daemon start.

The direct daemon Log Viewer URL is opened without `only=once` so the LoxBerry Log Viewer auto-scroll behavior remains available.

## KLF200 Connection Management

VLX2MQTT uses a robust connection management layer in `bin/klf_connection.py` to handle the KLF200 gateway connection reliably.

### Architecture

**SessionConnection** wraps the pyvlx TCP transport. It assigns a unique session token to each connection attempt. When a connection is lost, only the callback belonging to the *current* session can trigger a disconnect — stale callbacks from retired attempts are ignored silently. This prevents a late `connection_lost` from an old socket from tearing down a newly established connection.

**ManagedPyVLX** extends pyvlx.PyVLX with several safeguards:

| Mechanism | Purpose |
|---|---|
| `_setup_lock` (`asyncio.Lock`) | Serializes concurrent connection attempts — only one `ensure_connected()` runs at a time. |
| `_setup_owner` | Tracks which task owns the current setup; other callers wait or raise `KLF connection changed`. |
| `_connection_generation` | Incremented when a new connection setup begins, before the underlying `connect()` completes; stale callers are rejected. |
| `_recovery_generation` | Incremented by `invalidate_queued_commands()` (called on external recovery and graceful shutdown); all pending send permissions are invalidated at once. |
| `_send_permissions` (`WeakKeyDictionary`) | Grants send rights to the current task/generation pair; commands queued before a reconnect are rejected with `KLF connection changed while command was queued`. |
| `_checked_pulse()` | Heartbeat wrapper that counts failures on the *current* socket/generation only. After 2 consecutive failures the transport is closed and a reconnect is triggered. |
| `begin_shutdown()` | Sets `_closing = True`, increments `_recovery_generation` (invalidates all queued commands), cancels all API tasks. |
| `aclose(clean=True)` | Graceful shutdown with 15 s budget: waits for pending API tasks (3 s), disables the KLF house status monitor (`clean`), stops heartbeat, closes the pyvlx transport. |

### Connection Flow

1. **`connect_pyvlx()`** in `vlx2mqtt.py` calls `ManagedPyVLX.ensure_connected()` with exponential backoff (1 s → 2 s → 4 s … up to `backoff_max`).
2. If `external_recovery_grace_active()` is true, the connect loop waits until the grace period expires.
3. On connect failure, the error is classified (`klf_connection_refused`, `klf_unreachable`, `klf_disconnected`, `klf_auth_failed`). Only the first three count toward `KLF_REFUSED_COUNT`.
4. When `KLF_REFUSED_COUNT >= external_recovery_threshold` and `external_recovery_enabled = true`, an external power-cycle is requested (after `external_recovery_cooldown`).
5. On success, `KLF_REFUSED_COUNT` is reset, `clear_external_recovery()` is called, and the session supervisor (`_run_klf_session`) starts background tasks.

### Reconnect Triggers

| Trigger | Action |
|---|---|
| Transport closed / heartbeat failed twice | `request_klf_reconnect()` → session supervisor rebuilds |
| `event_stale_monitor_task`: no node update for `klf_reconnect_stale_seconds` (default 3600 s) while connected and idle | `request_klf_reconnect()` |
| `recovery_clear_monitor_task`: external recovery grace elapsed | `request_klf_reconnect()` |
| Runtime failures (commands/rain) reaching threshold | External recovery requested (if enabled) or internal reconnect |
| Systemd `SIGTERM` | `request_shutdown()` → `begin_shutdown()` → `aclose()` |

### Graceful Shutdown

- Systemd sends `SIGTERM` → `request_shutdown(stop_event)` sets `SHUTDOWN_REQUESTED`, calls `pyvlx.begin_shutdown()`, sets the stop event.
- `begin_shutdown()` increments `_recovery_generation` (invalidates all pending commands), cancels all API tasks.
- `aclose(clean=True)` waits up to 15 s, disables the house status monitor (if `clean`), stops heartbeat, disconnects pyvlx.
- `cleanup_pyvlx_instance()` ensures the instance is fully torn down before the next session or process exit.

This design prevents:
- Parallel connection attempts (serialized by `_setup_lock`)
- Stale callbacks tearing down fresh connections (session token)
- Commands executing on a retired socket (generation + send permissions)
- Heartbeat on an old socket affecting the new connection (generation check in `_checked_pulse`)
- Resource leaks on shutdown (15 s budget, task cancellation, explicit transport close)

## Further documentation

- [MQTT topics](MQTT_TOPICS.md)
- [Loxone Config export](LOXONE.md)
- [Recovery / power cycle](RECOVERY.md)
- [Troubleshooting](TROUBLESHOOTING.md)

---

<p align="center">
  <a href="README.md">Back to contents</a><br><br>
  <img src="../../icons/icon.svg" alt="VLX2MQTT logo small" width="42"><br>
  <strong>VLX2MQTT</strong><br>
  LoxBerry · MQTT · VELUX KLF200
</p>
