<p align="center">
  <img src="../icons/icon.svg" alt="VLX2MQTT logo" width="120">
</p>

<h1 align="center">VLX2MQTT Documentation</h1>

<p align="center">
  <strong>LoxBerry · MQTT · VELUX KLF200 · Loxone Config Export</strong>
</p>

<p align="center">
  <img alt="LoxBerry" src="https://img.shields.io/badge/LoxBerry-Plugin-66AA00?style=flat-square">
  <img alt="MQTT" src="https://img.shields.io/badge/MQTT-Bridge-blue?style=flat-square">
  <img alt="Loxone" src="https://img.shields.io/badge/Loxone-Export-orange?style=flat-square">
  <img alt="Status Codes" src="https://img.shields.io/badge/Status-*_code-success?style=flat-square">
</p>

## Welcome

This is the documentation start page for **VLX2MQTT**. It is intended as the single entry point for the LoxBerry plugin web frontend and for GitHub visitors.

VLX2MQTT is a LoxBerry plugin that connects to a **VELUX KLF200 / Homecontrol IO** gateway, publishes device states via MQTT and accepts MQTT control commands. It also provides a **Loxone Config export** for virtual UDP inputs and virtual outputs.

## Language

<p align="center">
  <a href="de/README.md">
    <img alt="Deutsch" src="https://img.shields.io/badge/🇩🇪-Deutsch-1f6feb?style=for-the-badge">
  </a>
  &nbsp;
  <a href="en/README.md">
    <img alt="English" src="https://img.shields.io/badge/🇬🇧-English-2ea043?style=for-the-badge">
  </a>
</p>

## Quick start

### 1. Install and configure

Configure KLF200 and MQTT connection in the LoxBerry web frontend or in:

```text
/opt/loxberry/config/plugins/vlx2mqtt/vlx2mqtt.cfg
```

### 2. Check MQTT output

```bash
mosquitto_sub -v -t 'vlx2mqtt/#'
```

### 3. Control a device

```text
vlx2mqtt/Fenster_links/set = DOWN
vlx2mqtt/Fenster_links/set = STOP
vlx2mqtt/Fenster_links/set = 65
```

### 4. Use Loxone export

Open the plugin web frontend and use **Loxone Config Export**:

```text
VirtualInUdp XML
VirtualOut XML
README
ZIP
```

## Documentation map

### Deutsch

- [Hauptdokumentation](de/README.md)
- [MQTT Topics](de/MQTT_TOPICS.md)
- [Loxone Config Export](de/LOXONE.md)
- [Recovery / Power-Cycle](de/RECOVERY.md)
- [Troubleshooting](de/TROUBLESHOOTING.md)

### English

- [Main documentation](en/README.md)
- [MQTT topics](en/MQTT_TOPICS.md)
- [Loxone Config export](en/LOXONE.md)
- [Recovery / power cycle](en/RECOVERY.md)
- [Troubleshooting](en/TROUBLESHOOTING.md)

## Important topics

| Topic | Documentation |
|---|---|
| MQTT states and commands | [DE](de/MQTT_TOPICS.md) / [EN](en/MQTT_TOPICS.md) |
| Numeric `*_code` topics | [DE](de/MQTT_TOPICS.md) / [EN](en/MQTT_TOPICS.md) |
| Loxone XML export | [DE](de/LOXONE.md) / [EN](en/LOXONE.md) |
| Recovery / power cycle | [DE](de/RECOVERY.md) / [EN](en/RECOVERY.md) |
| Log rotation, stale status & settings after updates | [DE](de/TROUBLESHOOTING.md) / [EN](en/TROUBLESHOOTING.md) |
| Log views and LoxBerry log list | [DE](de/README.md#logging) / [EN](en/README.md#logging) |
| Service and diagnostics | [DE](de/TROUBLESHOOTING.md) / [EN](en/TROUBLESHOOTING.md) |

## KLF200 connection management

The connection lifecycle is implemented in `bin/klf_connection.py` and integrated into `bin/vlx2mqtt.py`:

- `SessionConnection` associates transport callbacks with their originating session so callbacks from retired connections cannot close a newer session.
- `ManagedPyVLX` coordinates connection setup, tracks connection generations and prevents queued operations from using a replaced connection. Its shutdown handling stops pending operations and closes the active connection.
- The service supervises reconnect attempts after transport failures. This is distinct from the optional external power-cycle recovery, which remains a separate fallback when normal reconnection is unsuccessful.

See [German connection documentation](de/README.md#klf200-verbindungsmanagement) and [English connection documentation](en/README.md#klf200-connection-management) for operational details and the corresponding troubleshooting guides.

## Repository structure

```text
README.md
LICENSE
plugin.cfg
release.cfg / prerelease.cfg
postinstall.sh / postroot.sh / preupgrade.sh / postupgrade.sh
docs/
  README.md
  de/
  en/
LoxoneStatusTemplates/
bin/
config/
icons/
templates/
webfrontend/
uninstall/
```

---

<p align="center">
  <img src="../icons/icon.svg" alt="VLX2MQTT logo small" width="42"><br>
  <strong>VLX2MQTT Documentation</strong><br>
  MQTT · LoxBerry · VELUX KLF200 · Loxone
</p>
