<p align="center">
  <img src="../../icons/icon.svg" alt="VLX2MQTT logo" width="100">
</p>

<h1 align="center">VLX2MQTT</h1>

<p align="center">
  <strong>LoxBerry · MQTT · VELUX KLF200 · Loxone Config Export</strong>
</p>

<p align="center">
  <img alt="Deutsch" src="https://img.shields.io/badge/Sprache-Deutsch-66AA00?style=flat-square">
  <img alt="LoxBerry" src="https://img.shields.io/badge/LoxBerry-Plugin-66AA00?style=flat-square">
  <img alt="MQTT" src="https://img.shields.io/badge/MQTT-Bridge-blue?style=flat-square">
  <img alt="Loxone" src="https://img.shields.io/badge/Loxone-Export-orange?style=flat-square">
</p>

# Recovery / Power-Cycle

VLX2MQTT kann bei wiederholten KLF-Verbindungsproblemen eine externe Recovery bzw. einen Power-Cycle anfordern.

## Abgrenzung: Verbindungsmanagement vs. Externe Recovery

VLX2MQTT implementiert zwei unabhängige Recovery-Mechanismen:

| Mechanismus | Auslöser | Aktion | Konfigurierbar |
|---|---|---|---|
| **Automatischer KLF-Reconnect** (Verbindungsmanagement) | Heartbeat-Fehler (2×), Event-Monitor-Timeout (`klf_reconnect_stale_seconds`), externe Recovery Grace abgelaufen, Laufzeitfehler (wenn externe Recovery deaktiviert) | Baut die aktuelle KLF-Session via `ManagedPyVLX` ab, lädt Node-Liste neu, stellt Verbindung wieder her | `klf_reconnect_stale_seconds`, `connect_timeout`, `backoff_max` |
| **Externe Power-Cycle-Recovery** | `external_recovery_enabled = true` UND gewichteter Fehlerzähler (`KLF_REFUSED_COUNT`) erreicht `external_recovery_threshold` | Publiziert `recovery/powercycle_required=true` für externe Automation (z. B. Loxone-Smartplug); nach Grace-Periode wird Session abgebaut und neu verbunden | `external_recovery_enabled`, `external_recovery_threshold`, `external_recovery_cooldown`, `external_recovery_grace`, `runtime_recovery_command_weight`, `runtime_recovery_rain_weight` |

**Wichtig:** Der automatische KLF-Reconnect (Verbindungsmanagement) ist **immer aktiv** und kann nicht deaktiviert werden. Er ist ein interner Mechanismus zur Wiederherstellung einer gesunden Session. Die externe Power-Cycle-Recovery ist **optional** (standardmässig deaktiviert) und erfordert externe Hardware-Automation, die auf das veröffentlichte MQTT-Topic reagiert.

Beide Mechanismen können zu einem Abbau und Neuaufbau der KLF-Session führen, werden aber unabhängig voneinander ausgelöst und haben separate Konfigurationsparameter.

## Recovery-Topics

```text
<root_topic>/recovery/powercycle_required
<root_topic>/recovery/powercycle_required_code
<root_topic>/recovery/reason
<root_topic>/recovery/reason_code
<root_topic>/recovery/failure_count
<root_topic>/recovery/state
<root_topic>/recovery/state_code
```

Hinweis: Das `powercycle_required`-Paar folgt dem konfigurierten `external_recovery_topic` (Standard `<root_topic>/recovery/powercycle_required`); sein `_code`-Topic ist dasselbe Topic mit `_code`-Suffix. Die übrigen Recovery-Topics liegen immer unter `<root_topic>/recovery/`.

## Power-Cycle Anforderung

```text
<root_topic>/recovery/powercycle_required = true / false
<root_topic>/recovery/powercycle_required_code = 1 / 0
```

```text
0 = kein Power-Cycle erforderlich
1 = Power-Cycle erforderlich
```

Für Loxone-Logik wird `powercycle_required_code` empfohlen.

## Recovery-Zustände

```text
state=idle       state_code=0
state=requested  state_code=1
state=waiting    state_code=2
```

## Waiting bei aktivem Cooldown

Wenn der Schwellwert erreicht ist, aber `external_recovery_cooldown` noch aktiv ist, wird kein sofortiger Power-Cycle ausgelöst. VLX2MQTT veröffentlicht dann:

```text
<root_topic>/recovery/powercycle_required = false
<root_topic>/recovery/powercycle_required_code = 0
<root_topic>/recovery/state = waiting
<root_topic>/recovery/state_code = 2
```

Nach Ablauf des Cooldowns wird automatisch `powercycle_required=true` und `powercycle_required_code=1` gesetzt, wenn die KLF weiterhin nicht verbunden ist.

## Nach einer angeforderten Power-Cycle

Nach Ablauf der Grace-Zeit (`external_recovery_grace`) geht VLX2MQTT nicht davon aus, dass die alte Verbindung den Power-Cycle überlebt hat: Die KLF-Session wird abgebaut und automatisch neu verbunden (inkl. neuem Laden der Node-Liste). Derselbe interne Reconnect erfolgt, wenn der Fehlerschwellwert bei deaktivierter externer Recovery erreicht wird — nur die Power-Cycle-Anforderung selbst entfällt dann.

## Runtime-Recovery

VLX2MQTT erkennt Recovery-Probleme auf zwei Wegen:

- beim Start oder Reconnect zur KLF200
- im laufenden Betrieb, wenn Fahrbefehle oder Regen-/Limitation-Abfragen fehlschlagen

Gewichtung im laufenden Betrieb:

```ini
runtime_recovery_command_weight = 2
runtime_recovery_rain_weight = 1
external_recovery_threshold = 4
```

Ein fehlgeschlagener Fahr-/Positionsbefehl zählt standardmäßig `+2`, eine fehlgeschlagene Regen-/Limitation-Abfrage nach Retry `+1`. Authentifizierungsfehler (`klf_auth_failed`, z. B. ein falsches KLF-Passwort) zählen bewusst nicht mit: Ein Power-Cycle kann Zugangsdaten nicht reparieren — stattdessen die Konfiguration korrigieren.

## Präventive Recovery

Mit `preventive_recovery_hours > 0` (und `external_recovery_enabled = true`) fordert VLX2MQTT in diesem Intervall einen präventiven externen Power-Cycle an — aber nur, solange die KLF verbunden ist und kein Gerät fährt. Der veröffentlichte Grund ist `preventive_interval` (Code `10`); `preventive_recovery` bleibt als kompatibler Alias mit demselben Code erhalten. Nach Ablauf der Grace-Zeit verbindet der Daemon wie oben beschrieben neu, auch wenn die externe Automatisierung das Gateway gar nicht wirklich neu gestartet hat.

## Rain-Poll während Recovery

Wenn `rain_skip_during_recovery = true` gesetzt ist, wird Rain-Polling während `requested` oder `waiting` pausiert. Dadurch werden unnötige KLF-Zugriffe während einer bekannten Störung reduziert.

## Verbindungsaufbau und Beenden

Verbindungsaufbau und API-Aufrufe werden einer konkreten Sitzung zugeordnet. Verspätete Transport- und Heartbeat-Ergebnisse können eine neue Verbindung nicht beeinflussen. Beim regulären Beenden werden wartende API-/MQTT-Aufgaben beendet und der Statusmonitor mit begrenzter Wartezeit abgeschaltet. Der Verbindungsabbau fordert keinen KLF-Neustart an.

---

<p align="center">
  <a href="README.md">Zurück zum Inhalt</a><br><br>
  <img src="../../icons/icon.svg" alt="VLX2MQTT logo small" width="42"><br>
  <strong>VLX2MQTT</strong><br>
  LoxBerry · MQTT · VELUX KLF200
</p>
