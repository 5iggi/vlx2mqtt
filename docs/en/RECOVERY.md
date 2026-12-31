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

# Recovery / Power-Cycle

VLX2MQTT can request external recovery or a power-cycle when repeated KLF connection problems are detected.

## Distinction: Connection Handling vs. External Recovery

VLX2MQTT implements two independent recovery mechanisms:

| Mechanism | Trigger | Action | Configurable |
|---|---|---|---|
| **Automatic KLF Reconnect** (Connection Handling) | Heartbeat failure (2×), event monitor timeout (`klf_reconnect_stale_seconds`), external recovery grace elapsed, runtime failures (when external recovery disabled) | Tears down the current KLF session via `ManagedPyVLX`, reloads node list, re-establishes connection | `klf_reconnect_stale_seconds`, `connect_timeout`, `backoff_max` |
| **External Power-Cycle Recovery** | `external_recovery_enabled = true` AND weighted failure count (`KLF_REFUSED_COUNT`) reaches `external_recovery_threshold` | Publishes `recovery/powercycle_required=true` for external automation (e.g., Loxone smart plug); after grace period, tears down session and reconnects | `external_recovery_enabled`, `external_recovery_threshold`, `external_recovery_cooldown`, `external_recovery_grace`, `runtime_recovery_command_weight`, `runtime_recovery_rain_weight` |

**Important:** The automatic KLF reconnect (connection handling) is **always active** and cannot be disabled. It is an internal mechanism to restore a healthy session. The external power-cycle recovery is **optional** (disabled by default) and requires external hardware automation to act on the published MQTT topic.

Both mechanisms can result in a KLF session teardown and reconnect, but they are triggered independently and have separate configuration parameters.

## Recovery topics

```text
<root_topic>/recovery/powercycle_required
<root_topic>/recovery/powercycle_required_code
<root_topic>/recovery/reason
<root_topic>/recovery/reason_code
<root_topic>/recovery/failure_count
<root_topic>/recovery/state
<root_topic>/recovery/state_code
```

Note: the `powercycle_required` pair follows the configured `external_recovery_topic` (default `<root_topic>/recovery/powercycle_required`); its `_code` topic is the same topic with a `_code` suffix. The other recovery topics always live under `<root_topic>/recovery/`.

## Power-cycle request

```text
<root_topic>/recovery/powercycle_required = true / false
<root_topic>/recovery/powercycle_required_code = 1 / 0
```

```text
0 = no power-cycle required
1 = power-cycle required
```

For Loxone logic, `powercycle_required_code` is recommended.

## Recovery states

```text
state=idle       state_code=0
state=requested  state_code=1
state=waiting    state_code=2
```

## Waiting while cooldown is active

If the threshold is reached while `external_recovery_cooldown` is still active, no immediate power-cycle is requested. VLX2MQTT publishes:

```text
<root_topic>/recovery/powercycle_required = false
<root_topic>/recovery/powercycle_required_code = 0
<root_topic>/recovery/state = waiting
<root_topic>/recovery/state_code = 2
```

After the cooldown expires, `powercycle_required=true` and `powercycle_required_code=1` are published automatically if the KLF is still not connected.

## After a requested power-cycle

Once the grace time (`external_recovery_grace`) has elapsed, VLX2MQTT does not assume the old connection survived the power-cycle: it tears down the KLF session and reconnects automatically (reloading the node list). The same internal reconnect happens when the failure threshold is reached while external recovery is disabled — only the power-cycle request itself is skipped then.

## Runtime recovery

VLX2MQTT detects recovery problems in two ways:

- during startup or reconnect to the KLF200
- during runtime when movement commands or rain / limitation reads fail

Runtime weighting:

```ini
runtime_recovery_command_weight = 2
runtime_recovery_rain_weight = 1
external_recovery_threshold = 4
```

A failed movement / position command counts as `+2` by default. A failed rain / limitation read after retry counts as `+1`. Authentication failures (`klf_auth_failed`, e.g. a wrong KLF password) deliberately do not count: a power-cycle cannot fix credentials — correct the configuration instead.

## Preventive recovery

With `preventive_recovery_hours > 0` (and `external_recovery_enabled = true`), VLX2MQTT requests a preventive external power-cycle at that interval — but only while the KLF is connected and no device is moving. The published reason is `preventive_interval` (code `10`); `preventive_recovery` is kept as a compatible alias with the same code. After the grace time, the daemon reconnects as described above, even if the external automation did not actually power-cycle the gateway.

## Rain polling during recovery

If `rain_skip_during_recovery = true` is set, rain polling is paused while recovery is `requested` or `waiting`. This reduces unnecessary KLF access during a known fault.

## Connection setup and shutdown

Connection setup and API operations belong to a specific session. Late transport and heartbeat results cannot affect its replacement. Regular shutdown cancels queued API/MQTT operations and disables the house status monitor with bounded waits. Cleanup never requests a gateway reboot.

---

<p align="center">
  <a href="README.md">Back to contents</a><br><br>
  <img src="../../icons/icon.svg" alt="VLX2MQTT logo small" width="42"><br>
  <strong>VLX2MQTT</strong><br>
  LoxBerry · MQTT · VELUX KLF200
</p>
