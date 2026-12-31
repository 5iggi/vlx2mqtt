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

# Troubleshooting

## KLF200 connection issues

### KLF200 unreachable

- Check network connectivity: `ping <klf_host>`
- Verify KLF200 is powered and the WiFi LED is on
- Check that the KLF host in the config matches the actual device (`/opt/loxberry/config/plugins/vlx2mqtt/vlx2mqtt.cfg`)
- The log shows `klf_unreachable` or `klf_connection_refused` for network-level failures

### Connection drops / reconnect loops

VLX2MQTT automatically reconnects in several scenarios:

1. **Heartbeat failure** (2 consecutive missed pulses) — the transport is closed and a fresh connection is built.
2. **Event monitor timeout** — if no node update arrives for `klf_reconnect_stale_seconds` (default 3600 s) while the bridge reports `klf_connected` and no device is moving, a reconnect is triggered. Log message: `event monitor: no node update received from KLF for …`
3. **External recovery grace elapsed** — after a requested power-cycle, the old session is torn down and a new one is started.
4. **Runtime failure threshold** — repeated command/rain failures reach `external_recovery_threshold` (weighted by `runtime_recovery_command_weight` / `runtime_recovery_rain_weight`).

Check the log for:
- `KLF heartbeat failed twice; closing unresponsive transport`
- `KLF reconnect requested: <reason>`
- `External recovery requested: …`
- `KLF runtime failure counted: …`

If reconnects happen very frequently, check:
- KLF200 load (too many parallel connections?)
- Network stability (switch, cables, WiFi)
- `connect_timeout` / `backoff_max` settings (too aggressive?)

### Authentication failures

Log shows `klf_auth_failed`. This **never** triggers an external recovery — a power-cycle cannot fix wrong credentials. Correct `klf_pw` in the configuration and restart the service.

### Status shows `klf_connecting` although KLF is connected

The web UI reads retained MQTT topics (`status_live`, cross-checked against `status_detail` and `health`). If it sticks:

1. Compare retained topics: `mosquitto_sub -v -t 'vlx2mqtt/status_live' -C 1`, likewise `status_detail` and `health` (check the `ts` freshness in health).
2. Make sure only one daemon runs: `ps aux | grep vlx2mqtt` and `systemctl status vlx2mqtt.service` (PID and start count).
3. Check that `root_topic` in the config has no typo: `grep root_topic /opt/loxberry/config/plugins/vlx2mqtt/vlx2mqtt.cfg`.
4. On versions before 1.0.9, a paho callback signature mismatch could kill the MQTT loop thread (`on_publish` TypeError in the journal) so no publish reached the broker anymore: `journalctl -u vlx2mqtt.service | grep -i on_publish`. Update to at least 1.0.9 in that case.

The daemon republishes all bridge status topics every minute and on every MQTT reconnect, so stale retained values heal themselves within about a minute (recovery topics refresh on change and on reconnect).

### Grace period / waiting state

When the recovery threshold is reached but `external_recovery_cooldown` is still active, the recovery state is `waiting` and `powercycle_required=false`:
- Log: `External recovery threshold reached but cooldown is active: waiting …s before request`
- MQTT: `recovery/state=waiting`, `recovery/state_code=2`, `recovery/powercycle_required=false`
- After the cooldown expires, `powercycle_required=true` is published automatically if the KLF is still not connected.
- If the KLF connects during the waiting period, the waiting state is cleared immediately (`External recovery waiting cleared: KLF connected before cooldown elapsed`).

### Preventive recovery

If `preventive_recovery_hours > 0` and `external_recovery_enabled = true`, a preventive power-cycle is requested at that interval — but only while the KLF is connected and no device is moving. The reason published is `preventive_interval` (code 10). After the grace time, the daemon reconnects even if the external automation did not actually power-cycle the gateway.

---

## Check service status

```bash
sudo systemctl status vlx2mqtt.service
```

## Restart service

```bash
sudo systemctl restart vlx2mqtt.service
```

## Show log

```bash
tail -f /opt/loxberry/log/plugins/vlx2mqtt/vlx2mqtt.log
```

The daemon reopens the log file automatically if it is renamed/deleted externally (e.g. by LoxBerry log cleanup) and rotates it by size, keeping numbered backups (`vlx2mqtt.log.1`, … — count configurable via `log_backup_count`, default 5) next to it. If the file is deleted externally, the handler first rescues the previous content (still reachable via the open file descriptor) as the newest backup file before reopening the log. Note: LoxBerry's daily maintenance may also gzip+truncate the log at ≥3 MB or ≥30 days old (archive as `vlx2mqtt.log.gz` next to the file, truncated in place — the `.gz` is not listed in the Plugin-Logs overview). If the log seems to "lose" older entries, check those backup files too.

## Log view and LoxBerry log list

The web interface provides two different log entry points:

```text
Show log       -> direct daemon / KLF log vlx2mqtt.log
Plugin logs    -> plugin log overview (daemon files incl. backups)
```

`Show log` opens the LoxBerry Log Viewer without `only=once` so auto-scroll can remain active. `Plugin logs` shows this plugin's log overview: the daemon log files (incl. rotated backups `vlx2mqtt.log.1`, …, linked into the Log Viewer). It deliberately does not show other packages' logs or Log Manager session entries, whose links all pointed to the same rotating daemon log file (their time ranges are no longer in the file after rotation).

The daemon log is deliberately not registered as a Log Manager session (LoxBerry's daily log maintenance would delete the live file as an "old session" after 60 days / beyond 24 sessions). It is listed by the Log Manager's legacy file list and on this plugin's Plugin-Logs page. To ensure the log file exists and remove legacy session entries, run manually:

```bash
/opt/loxberry/bin/plugins/vlx2mqtt/register_daemon_log.sh
```

Run this as the `loxberry` user (not via sudo/root) — running it as root can create log-session files owned by root that the daemon (running as `loxberry`) cannot append to.

Afterwards reload the LoxBerry log page. If the service does not start, also check the systemd unit:

```bash
systemctl cat vlx2mqtt.service
```

The service should be started through the wrapper:

```text
/opt/loxberry/bin/plugins/vlx2mqtt/vlx2mqtt_daemon.pl
```

The wrapper starts the Python daemon. Ensuring the log file and removing legacy session entries is handled by `register_daemon_log.sh` during installation/upgrade or manually during repair, not on every daemon start.

## Check MQTT

```bash
mosquitto_sub -v -t 'vlx2mqtt/#'
```

With credentials:

```bash
mosquitto_sub -v -t 'vlx2mqtt/#' -u loxberry -P 'MQTT_PASSWORD'
```

Note: a password passed with `-P` is visible to other local users in the process list (`ps`). Only do this on trusted systems / for short tests, and prefer broker accounts with restricted ACLs where possible.

## Expected basic topics

```text
vlx2mqtt/status
vlx2mqtt/status_code
vlx2mqtt/status_detail
vlx2mqtt/status_detail_code
vlx2mqtt/status_live
vlx2mqtt/status_live_code
vlx2mqtt/service_status
vlx2mqtt/service_status_code
vlx2mqtt/health
```

## Loxone ZIP cannot be opened

- Is the current `index.cgi` installed?
- Was the browser cache cleared?
- Have the single downloads been tested?

Workaround:

```text
Download VIU XML separately
Download VO XML separately
Download README separately
```

## No position updates

VLX2MQTT intentionally works event-driven. If no position updates arrive:

1. Check KLF connection.
2. Check MQTT.
3. Check log for KLF / pyvlx errors.
4. Check event monitor warnings.
5. Move a device physically and observe MQTT output.
6. Check whether the log shows periodic `status refresh failed` warnings — then the KLF is reachable for commands but not answering status requests reliably; check KLF load/connections in parallel.

## Old MQTT topics remain visible

When switching from `topic_identifier = name` to `node_id` or vice versa, old retained topics may remain in the broker.


## Long SSL/KLF tracebacks in the log

Current versions limit the rain/limitation read with:

```ini
rain_read_timeout = 15.0
```

With `verbose = false`, known KLF/pyvlx network failures are logged in compact form. Enable `verbose = true` for full stack traces.

If the log contains:

```text
rain poll skipped: external recovery waiting
```

this is expected: while `recovery/state=waiting` or `requested`, rain polling is paused if `rain_skip_during_recovery = true`.

## Web UI shows "klf_connecting" although the KLF is connected

The status line reads retained MQTT topics (`status_live`), cross-checked against `status_detail` and `health`. If it sticks:

1. Compare the retained topics: `mosquitto_sub -v -t 'vlx2mqtt/status_live' -C 1`, likewise `status_detail` and `health` (check the `ts` freshness in health).
2. Make sure only one daemon runs: `ps aux | grep vlx2mqtt` and `systemctl status vlx2mqtt.service` (PID and start count).
3. Check that `root_topic` in the config has no typo: `grep root_topic /opt/loxberry/config/plugins/vlx2mqtt/vlx2mqtt.cfg`.
4. On versions before 1.0.9, a paho callback signature mismatch could kill the MQTT loop thread (`on_publish` TypeError in the journal) so no publish reached the broker anymore: `journalctl -u vlx2mqtt.service | grep -i on_publish`. Update to at least 1.0.9 in that case.

The daemon republishes all bridge status topics every minute and on every MQTT reconnect, so stale retained values heal themselves within about a minute (recovery topics refresh on change and on reconnect).

## Settings lost after an update

Updates back up the config folder before replacing plugin files (primary copy in the plugin log folder, fallback in `/tmp/vlx2mqtt-upgrade`), restore it in `postinstall`/`postupgrade`, and remove the backups again afterwards. Credential backups are deliberately not kept permanently in the log folder. If the live config still contains placeholders (`KLF_WiFi_PASSWORT` / `MQTT_PASSWORT`) after an update, re-enter the settings in the web interface (a preserved `vlx2mqtt.cfg.upgrade-backup` in the config folder, created when a restore failed, can serve as a template).

## Recovery does not trigger

Check:

```ini
external_recovery_enabled = true
external_recovery_threshold = 4
external_recovery_topic = vlx2mqtt/recovery/powercycle_required
```

Relevant errors:

```text
klf_connection_refused
klf_disconnected
klf_unreachable
```

Authentication failures (`klf_auth_failed`, e.g. a wrong KLF password) intentionally do not trigger a power-cycle — fix the credentials in the configuration instead.

---

<p align="center">
  <a href="README.md">Back to contents</a><br><br>
  <img src="../../icons/icon.svg" alt="VLX2MQTT logo small" width="42"><br>
  <strong>VLX2MQTT</strong><br>
  LoxBerry · MQTT · VELUX KLF200
</p>
