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

## Inhalt

- [Funktionen](#funktionen)
- [Design-Entscheidungen](#design-entscheidungen)
- [Voraussetzungen](#voraussetzungen)
- [Installation und Betrieb](#installation-und-betrieb)
- [Konfiguration](#konfiguration)
- [Parameter und Bedeutung](#parameter-und-bedeutung)
- [Weboberfläche](#weboberfläche)
- [index.cgi AJAX-/JSON-Endpunkte](#indexcgi-ajax-json-endpunkte)
- [MQTT Topics](#mqtt-topics)
- [Loxone Config Export](#loxone-config-export)
- [Regenstatus](#regenstatus)
- [Logging](#logging)
- [Weitere Dokumentation](#weitere-dokumentation)

## Funktionen

- MQTT-Bridge für **VELUX KLF200 / Homecontrol IO**
- Steuerung per MQTT: `UP`, `DOWN`, `OPEN`, `CLOSE`, `STOP`, `0..100`
- Status per MQTT: `position`, `moving`, optional `rain`, optional `rain_raw_limit`
- Diagnose- und Health-Topics
- numerische `*_code` Status-Topics für Loxone und Visualisierungen
- Topic-Identifier-Modi: `name` oder `node_id`
- optionaler externer Recovery-/Power-Cycle-Trigger
- optionaler präventiver Recovery-Trigger
- automatischer KLF-Reconnect (nach Recovery, bei wiederholten Laufzeitfehlern oder langer Funkstille)
- optionales MQTT-TLS für nicht-lokale Broker
- Loxone Config Export für Virtual UDP Inputs und Virtual Outputs
- systemd-Dienst unter LoxBerry (gehärtete Unit, Updates erhalten die vorhandene Konfiguration)

## Design-Entscheidungen

### Eventbasierte Positionen

VLX2MQTT hält Positions- und Bewegungsupdates bewusst eventbasiert über den KLF-/pyvlx-Callback-Pfad. Es gibt im normalen Laufzeitpfad kein permanentes Positions-Polling. Als Sicherheitsnetz werden Node-Zustände zusätzlich alle `status_refresh_interval` Sekunden neu gelesen (fahrende Geräte werden übersprungen), sodass verpasste Meldungen ohne Dauer-Polling nachträglich abgeglichen werden.

### Keine Interpolation

VLX2MQTT interpoliert Bewegungen bewusst nicht, weil die vom KLF gelieferten Restlaufzeiten nicht in allen Situationen zuverlässig genug sind.

## Voraussetzungen

- LoxBerry
- VELUX KLF200 / Homecontrol IO
- MQTT-Broker
- Netzwerkzugriff zwischen LoxBerry und KLF200
- Python 3 mit `python3-venv` (wird vom Installer geprüft)
- Internetzugriff auf PyPI beim Installieren/Aktualisieren (der Installer installiert `pyvlx==0.2.36` und `paho-mqtt>=1.6.1,<3.0` in eine plugin-eigene venv)

## Installation und Betrieb

Dienststatus prüfen:

```bash
sudo systemctl status vlx2mqtt.service
```

Dienst neu starten:

```bash
sudo systemctl restart vlx2mqtt.service
```

Bei Updates bleibt die vorhandene Konfiguration erhalten: Vor einem Update wird der Config-Ordner neben der Logdatei (plus `/tmp`-Fallback) gesichert, danach wiederhergestellt und die Sicherungen werden wieder entfernt — es bleiben keine Credential-Kopien dauerhaft im Logordner.

## Konfiguration

Typische Konfigurationsdatei:

```text
/opt/loxberry/config/plugins/vlx2mqtt/vlx2mqtt.cfg
```

Beispiel:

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


## Parameter und Bedeutung

| Parameter | Bedeutung |
|---|---|
| `klf_host` | Hostname oder IP-Adresse der KLF200 |
| `klf_pw` | WiFi-Passwort der KLF200 |
| `mqtt_host` | Hostname oder IP-Adresse des MQTT-Brokers |
| `mqtt_port` | MQTT-Port, normalerweise `1883` |
| `mqtt_user` | MQTT-Benutzername |
| `mqtt_pw` | MQTT-Passwort |
| `mqtt_tls` | `true` = MQTT-Verbindung per TLS verschlüsseln (für nicht-lokale Broker, Port dann meist `8883`) |
| `mqtt_tls_cafile`/`mqtt_tls_certfile`/`mqtt_tls_keyfile` | TLS-Zertifikatspfade (CA bzw. Client-Zertifikat/-Schlüssel), leer = System-CAs/kein Client-Zertifikat |
| `mqtt_tls_insecure` | `true` = TLS-Zertifikat des Brokers nicht prüfen (nicht empfohlen) |
| `root_topic` | Oberstes MQTT-Topic, Standard `vlx2mqtt` |
| `initial_delay` | Wartezeit nach Start bis zum initialen Snapshot |
| `connect_timeout` | Timeout für den KLF-Verbindungsaufbau |
| `moving_timeout` | Watchdog-Zeit für laufende Bewegungen |
| `backoff_max` | Maximale Wartezeit zwischen Wiederverbindungsversuchen |
| `verbose` | `false` = kompakter Log, `true` = Debug-Logging (`0`/`1` werden ebenfalls erkannt) |
| `logfile` | Pfad zur Logdatei |
| `log_max_bytes` | Log-Rotationsgröße in Bytes (Standard `5242880` = 5 MB) |
| `log_backup_count` | Anzahl behaltenen rotierter Log-Backups (`vlx2mqtt.log.1`, …; Standard `5`) |
| `topic_identifier` | MQTT-Identifier pro Node: `name` oder `node_id` |
| `rain_poll_interval` | Polling-Intervall für indirekten Regenstatus in Sekunden |
| `rain_read_timeout` | Timeout je Regen-/Limitation-Abfrage; verhindert lange KLF-/SSL-Hänger im normalen Log |
| `rain_skip_during_recovery` | Überspringt Rain-Polling während `recovery/state=requested` oder `waiting` |
| `publish_rain_raw_limit` | Veröffentlicht zusätzlich `rain_raw_limit` |
| `event_monitor_interval` | Diagnoseintervall zur Prüfung von KLF-Node-Events |
| `event_stale_warn_seconds` | Warnschwelle, wenn keine KLF-Node-Events eintreffen |
| `external_recovery_enabled` | Aktiviert externen Recovery-/Power-Cycle-Trigger |
| `external_recovery_threshold` | Anzahl relevanter Fehler bis Recovery angefordert wird |
| `external_recovery_cooldown` | Mindestabstand zwischen Recovery-Anforderungen |
| `external_recovery_grace` | Wartezeit nach externer Recovery |
| `external_recovery_topic` | MQTT-Topic für externen Power-Cycle-Trigger |
| `preventive_recovery_hours` | Optionaler präventiver Recovery-Trigger nach X Stunden, `0` = deaktiviert (nur aktiv, wenn auch `external_recovery_enabled` gesetzt ist) |
| `runtime_recovery_command_weight` | Gewichtung fehlgeschlagener Fahrbefehle für die Recovery-Zählung (Standard 2) |
| `runtime_recovery_rain_weight` | Gewichtung fehlgeschlagener Regen-Abfragen für die Recovery-Zählung (Standard 1) |
| `klf_reconnect_stale_seconds` | KLF-Session nach so vielen Sekunden ohne Node-Update neu aufbauen (`0` = deaktiviert, Standard 3600); Reconnects erfolgen außerdem nach externer Recovery und bei wiederholten Laufzeitfehlern |
| `status_refresh_interval` | Node-Zustände periodisch aus der KLF neu lesen in Sekunden (Standard `300`, `0` = deaktiviert, Minimum `30`); fahrende Geräte werden übersprungen |

## Weboberfläche

Die LoxBerry-Weboberfläche bietet:

- KLF-Konfiguration
- MQTT-Konfiguration (Auge-Symbol an den Passwortfeldern zum Ein-/Ausblenden)
- Topic-Identifier-Auswahl
- Regen-Polling-Einstellungen inkl. `rain_read_timeout` und Recovery-Skip
- Recovery-Einstellungen
- Event-Monitor-Diagnose inkl. Status-Refresh-Intervall
- Servicefunktionen: Restart, Stop, Log anzeigen, Plugin-Logs
- Loxone Config Export


Das Speichern in der Weboberfläche startet den Dienst danach automatisch neu, weil der Daemon seine Konfiguration nur beim Start liest. Schlägt dieser Neustart fehl, zeigt die Oberfläche einen Fehler und der Dienst kann manuell neu gestartet werden (Button oder `systemctl restart vlx2mqtt.service`).

### Logansichten

Die Weboberfläche unterscheidet zwei Logzugänge:

- **Log anzeigen** öffnet das direkte Daemon-/KLF-Log `vlx2mqtt.log` im LoxBerry Log Viewer.
- **Plugin-Logs** öffnet die Plugin-Logübersicht über `showlog=sessions`: die Daemon-Logdateien (inkl. rotierte Backups), jeweils in den Log Viewer verlinkt.

Die Daemon-Logdateien werden direkt aus dem Plugin-Logordner aufgelistet (in einer LoxBerry-artigen aufklappbaren Tabelle) und in den LoxBerry Log Viewer verlinkt.

## index.cgi AJAX-/JSON-Endpunkte

Zusätzlich zur normalen Weboberfläche stellt `index.cgi` einfache AJAX-/JSON-Endpunkte bereit. Sie werden von der Weboberfläche selbst per `fetch()`-POST-Requests mit form-kodiertem Body verwendet.

**Voraussetzungen für jede `ajax`-Aktion:**

- LoxBerry-Admin-Anmeldung (die Endpunkte liegen unter `htmlauth` und benötigen ein gültiges Session-Cookie)
- Methode **POST** nur — GET-Aufrufe werden abgewiesen
- Same-Origin-Prüfung: Die Anfrage muss einen `Origin`- (oder `Referer`-)Header mitliefern, der zum `Host`-Header passt. Anfragen ohne diese Header — z. B. eine bloße Browser-URL oder ein nackter `curl`-Aufruf — werden mit `{"error":1,"message":"CSRF check failed"}` abgewiesen.
- Fehler stehen im JSON-Body (`error: 1` plus `message`); der HTTP-Status bleibt `200`.

Aus dem Browser derselben Origin (wie es die Weboberfläche tut):

```javascript
fetch('index.cgi', {
  method: 'POST',
  headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
  body: 'ajax=statusvlx'
}).then(r => r.json());
```

Aus einem Skript mit gültigem LoxBerry-Session-Cookie:

```bash
# mit gültigem LoxBerry-Session-Cookie ergänzen, z. B. -b "<Cookie-Name>=<Wert>"
curl -s -X POST \
  -H "Origin: http://loxberry.local" \
  --data "ajax=statusvlx" \
  "http://loxberry.local/admin/plugins/vlx2mqtt/index.cgi"
```

Hinweis: Plugin-CGIs aus `htmlauth` liegen unter `/admin/plugins/<Ordner>/index.cgi` (auch erreichbar über `/auth/...`); das reine `/plugins/<Ordner>/...` ist nur der öffentliche `html`-Ordner (statische Assets). Für die Loxone-Integration ist diese URL irrelevant: Loxone kommuniziert über die MQTT-Topics und die UDP-Virtual-Inputs/-Outputs, nicht per HTTP-Aufruf an dieses CGI.

### Service-Status abfragen

POST-Body: `ajax=statusvlx`

Liefert unter anderem:

```json
{
  "error": 0,
  "pid": "1234",
  "state": "active",
  "message": "OK",
  "klf_status": "klf_connected"
}
```

`state` ist das Ergebnis von `systemctl is-active`, `message` ist `OK`, solange der Dienst aktiv ist. `klf_status` stammt aus dem retained Topic `<root_topic>/status_live` und wird gegen `status_detail`/`health` gegengeprüft, wenn dieser Wert `klf_connecting`/`starting` ist oder das Lesen fehlschlägt.

### Dienst neu starten

POST-Body: `ajax=restartvlx` — startet `vlx2mqtt.service` neu und liefert `{error, action, state, pid, message}` (`error: 0` bei Erfolg).

### Dienst stoppen

POST-Body: `ajax=stopvlx` — stoppt `vlx2mqtt.service` und liefert dieselbe JSON-Struktur wie der Neustart.

### MQTT-Topic einmalig lesen

POST-Body: `ajax=gettopic&topic=<topic>` (URL-kodiert), z. B. `ajax=gettopic&topic=vlx2mqtt%2Fstatus_live`.

Liest ein MQTT-Topic einmalig (mit den konfigurierten Broker-Zugangsdaten, `-C 1 -W 2`) und liefert `{error, topic, payload, message}` zurück. Das Topic muss `<root_topic>` selbst sein oder darunter liegen; Wildcards (`+`, `#`) und `$SYS/...`-Topics werden abgewiesen.

### Optional: Secure PIN

Wenn verwendet, kann ein Secure-PIN-Parameter zum POST-Body ergänzt werden:

```text
ajax=statusvlx&secpin=1234
```

Wichtig: Die PIN ist nur eine zusätzliche Prüfung — eine ungültige (mitgelieferte) PIN wird abgewiesen (`{"error":1,"message":"Invalid PIN"}`, gemeldet vor der CSRF-Prüfung), eine fehlende PIN wird nicht als Fehler gewertet. Der eigentliche Schutz ist die LoxBerry-Admin-Anmeldung plus die Same-Origin-Prüfung oben.

### Unterstützte `ajax`-Werte

```text
statusvlx
restartvlx
stopvlx
gettopic
```

## MQTT Topics

Die vollständige Topic-Referenz steht in [MQTT_TOPICS.md](MQTT_TOPICS.md).

## Loxone Config Export

Die vollständige Loxone-Dokumentation steht in [LOXONE.md](LOXONE.md).

Kurzfassung:

```text
VIU_VLX2MQTT.xml   virtuelle UDP-Eingänge
VO_VLX2MQTT.xml    virtuelle Ausgänge
README             Hinweise und erkannte Nodes
ZIP                alles zusammen
```

## Regenstatus

Für unterstützte Fenster kann VLX2MQTT einen indirekten Regenstatus veröffentlichen. Die Abfrage nutzt `rain_read_timeout`, damit eine hängende KLF-/SSL-Verbindung nicht lange blockiert. Während einer externen Recovery (`requested` oder `waiting`) kann Rain-Polling mit `rain_skip_during_recovery = true` pausiert werden.

```text
<root_topic>/<node>/rain
<root_topic>/<node>/rain_raw_limit
```

## Logging

Bei `verbose = false` werden bekannte KLF-/pyvlx-Netzwerkfehler kompakt geloggt. Vollständige Stacktraces bleiben bei `verbose = true` verfügbar.


```text
/opt/loxberry/log/plugins/vlx2mqtt/vlx2mqtt.log
```

### Daemon-Log und LoxBerry-Logliste

Das laufende Python-Programm schreibt weiterhin in die feste Logdatei:

```text
/opt/loxberry/log/plugins/vlx2mqtt/vlx2mqtt.log
```

Das Daemon-Log wird bewusst **nicht** als Logging-SDK-Session registriert: Die tägliche LoxBerry-Log-Pflege (`log_maint.pl`) löscht Session-Dateien, die älter als 60 Tage sind oder über 24 Sessions pro Paket/Name hinausgehen — mit registriertem Live-Log würde sie die aktive Datei löschen. Das folgende Skript stellt daher nur die Datei sicher und entfernt alte Session-Einträge; das Log bleibt in der Legacy-Dateiliste des Log Managers und auf der Plugin-Logs-Seite dieses Plugins sichtbar. Das Skript:

```text
/opt/loxberry/bin/plugins/vlx2mqtt/register_daemon_log.sh
```

Dieses Skript ist kein dauerhaft laufender Dienst. Es stellt die Logdatei sicher und entfernt alte Session-Einträge; es läuft bei Installation/Upgrade und kann bei Bedarf manuell erneut ausgeführt werden.

Log-Rotation: Der Daemon öffnet die Logdatei automatisch neu, wenn sie extern umbenannt oder gelöscht wird (z. B. durch die LoxBerry-Logbereinigung), und rotiert sie größenbasiert bei `log_max_bytes` (Standard 5 MB) mit `log_backup_count` nummerierten Backups (`vlx2mqtt.log.1`, `.2`, ...) im selben Ordner. Ältere Einträge bleiben dadurch auf der Platte erhalten, auch wenn sie die im Log-Viewer angezeigte Hauptdatei verlassen. Fenster-/Rollladenbewegungen werden auf INFO-Level protokolliert: Befehl empfangen, Start/Stopp der Bewegung, Endpositionen immer, Zwischenpositionen gedrosselt (alle 5 % Verfahrweg oder 30 s). Regenänderungen und KLF-Statuswechsel werden ebenfalls geloggt.

Der systemd-Dienst startet VLX2MQTT über einen kleinen Wrapper:

```text
/opt/loxberry/bin/plugins/vlx2mqtt/vlx2mqtt_daemon.pl
```

Der Wrapper hält den Dienststart einheitlich und startet anschließend den Python-Daemon. Die Logregistrierung ist bewusst nicht an jeden Daemon-Start gekoppelt.

Der direkte Daemon-Logviewer wird ohne `only=once` geöffnet, damit die Auto-Scroll-Funktion des LoxBerry Log Viewers erhalten bleibt.

## KLF200 Verbindungsmanagement

VLX2MQTT nutzt eine robuste Verbindungsverwaltung in `bin/klf_connection.py`, um die Verbindung zum KLF200-Gateway zuverlässig zu handhaben.

### Architektur

**SessionConnection** umhüllt den pyvlx TCP-Transport. Jeder Verbindungsversuch erhält ein einzigartiges Session-Token. Wird die Verbindung verloren, kann nur der Callback der *aktuellen* Session einen Disconnect auslösen — veraltete Callbacks aus abgebrochenen Versuchen werden stillschweigend ignoriert. Dies verhindert, dass ein verspätetes `connection_lost` eines alten Sockets eine frisch aufgebaute Verbindung abreisst.

**ManagedPyVLX** erweitert pyvlx.PyVLX um mehrere Schutzmechanismen:

| Mechanismus | Zweck |
|---|---|
| `_setup_lock` (`asyncio.Lock`) | Serialisiert parallele Verbindungsversuche — nur ein `ensure_connected()` läuft gleichzeitig. |
| `_setup_owner` | Verfolgt, welcher Task das aktuelle Setup besitzt; andere Aufrufer warten oder erhalten `KLF connection changed`. |
| `_connection_generation` | Wird beim Beginn eines neuen Verbindungsaufbaus vor dem eigentlichen `connect()` erhöht; veraltete Aufrufe werden abgewiesen. |
| `_recovery_generation` | Wird durch `invalidate_queued_commands()` inkrementiert (bei externer Recovery und graceful Shutdown); alle ausstehenden Sendeerlaubnisse werden auf einmal ungültig. |
| `_send_permissions` (`WeakKeyDictionary`) | Erteilt Sende-Rechte an den aktuellen Task/Generation; vor einem Reconnect in die Warteschlange gestellte Befehle werden mit `KLF connection changed while command was queued` abgewiesen. |
| `_checked_pulse()` | Heartbeat-Wrapper, der Fehlschläge nur auf dem *aktuellen* Socket/Generation zählt. Nach 2 aufeinanderfolgenden Fehlern wird der Transport geschlossen und ein Reconnect ausgelöst. |
| `begin_shutdown()` | Setzt `_closing = True`, inkrementiert `_recovery_generation` (macht alle queued Commands ungültig), bricht alle API-Tasks ab. |
| `aclose(clean=True)` | Graceful Shutdown mit 15 s Zeitbudget: wartet auf offene API-Tasks (3 s), deaktiviert den KLF House-Status-Monitor (`clean`), stoppt Heartbeat, schliesst pyvlx-Transport. |

### Verbindungsablauf

1. **`connect_pyvlx()`** in `vlx2mqtt.py` ruft `ManagedPyVLX.ensure_connected()` mit exponentiellem Backoff auf (1 s → 2 s → 4 s … bis `backoff_max`).
2. Falls `external_recovery_grace_active()` true ist, wartet der Connect-Loop bis zum Ablauf der Grace-Periode.
3. Bei Verbindungsfehler wird der Fehler klassifiziert (`klf_connection_refused`, `klf_unreachable`, `klf_disconnected`, `klf_auth_failed`). Nur die ersten drei zählen auf `KLF_REFUSED_COUNT`.
4. Wenn `KLF_REFUSED_COUNT >= external_recovery_threshold` und `external_recovery_enabled = true`, wird ein externer Power-Cycle angefordert (nach `external_recovery_cooldown`).
5. Bei Erfolg wird `KLF_REFUSED_COUNT` zurückgesetzt, `clear_external_recovery()` aufgerufen, und der Session-Supervisor (`_run_klf_session`) startet die Hintergrund-Tasks.

### Reconnect-Auslöser

| Auslöser | Aktion |
|---|---|
| Transport geschlossen / Heartbeat zweimal fehlgeschlagen | `request_klf_reconnect()` → Session-Supervisor baut neu auf |
| `event_stale_monitor_task`: kein Node-Update für `klf_reconnect_stale_seconds` (Standard 3600 s) bei verbundener und idle-Verbindung | `request_klf_reconnect()` |
| `recovery_clear_monitor_task`: externe Recovery-Grace abgelaufen | `request_klf_reconnect()` |
| Laufzeitfehler (Befehle/Rain) erreichen Schwellenwert | Externe Recovery (falls aktiviert) oder interner Reconnect |
| Systemd `SIGTERM` | `request_shutdown()` → `begin_shutdown()` → `aclose()` |

### Graceful Shutdown

- Systemd sendet `SIGTERM` → `request_shutdown(stop_event)` setzt `SHUTDOWN_REQUESTED`, ruft `pyvlx.begin_shutdown()` auf, setzt das Stop-Event.
- `begin_shutdown()` inkrementiert `_recovery_generation` (macht alle ausstehenden Commands ungültig), bricht alle API-Tasks ab.
- `aclose(clean=True)` wartet bis zu 15 s, deaktiviert den House-Status-Monitor (falls `clean`), stoppt Heartbeat, trennt pyvlx.
- `cleanup_pyvlx_instance()` stellt sicher, dass die Instanz vor der nächsten Session oder dem Prozessende vollständig abgebaut wird.

Dieses Design verhindert:
- Parallele Verbindungsversuche (serialisiert durch `_setup_lock`)
- Veraltete Callbacks, die frische Verbindungen abreißen (Session-Token)
- Befehle auf einem zurückgezogenen Socket (Generation + Sendeerlaubnisse)
- Heartbeat auf einem alten Socket beeinflusst die neue Verbindung (Generation-Check in `_checked_pulse`)
- Ressourcen-Lecks beim Shutdown (15 s Budget, Task-Abbruch, expliziter Transport-Close)

## Weitere Dokumentation

- [MQTT Topics](MQTT_TOPICS.md)
- [Loxone Config Export](LOXONE.md)
- [Recovery / Power-Cycle](RECOVERY.md)
- [Troubleshooting](TROUBLESHOOTING.md)

---

<p align="center">
  <a href="README.md">Zurück zum Inhalt</a><br><br>
  <img src="../../icons/icon.svg" alt="VLX2MQTT logo small" width="42"><br>
  <strong>VLX2MQTT</strong><br>
  LoxBerry · MQTT · VELUX KLF200
</p>
