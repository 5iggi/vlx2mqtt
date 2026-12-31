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

# Troubleshooting

## KLF200 Verbindungsprobleme

### KLF200 nicht erreichbar

- Netzwerkverbindung prüfen: `ping <klf_host>`
- Sicherstellen, dass die KLF200 mit Strom versorgt ist und die WiFi-LED leuchtet
- Prüfen, ob der KLF-Host in der Config mit dem tatsächlichen Gerät übereinstimmt (`/opt/loxberry/config/plugins/vlx2mqtt/vlx2mqtt.cfg`)
- Das Log zeigt `klf_unreachable` oder `klf_connection_refused` bei netzwerkseitigen Fehlern

### Verbindungsabbrüche / Reconnect-Schleifen

VLX2MQTT baut die Verbindung in mehreren Szenarien automatisch neu auf:

1. **Heartbeat-Fehler** (2 aufeinanderfolgende fehlgeschlagene Pulse) — der Transport wird geschlossen und eine frische Verbindung aufgebaut.
2. **Event-Monitor-Timeout** — wenn für `klf_reconnect_stale_seconds` (Standard 3600 s) kein Node-Update eintrifft, während die Bridge `klf_connected` meldet und kein Gerät fährt, wird ein Reconnect ausgelöst. Log-Meldung: `event monitor: no node update received from KLF for …`
3. **Externe Recovery Grace abgelaufen** — nach einem angeforderten Power-Cycle wird die alte Session abgebaut und eine neue gestartet.
4. **Laufzeitfehler-Schwellenwert** — wiederholte Befehls-/Regen-Fehler erreichen `external_recovery_threshold` (gewichtet nach `runtime_recovery_command_weight` / `runtime_recovery_rain_weight`).

Im Log nach folgenden Einträgen suchen:
- `KLF heartbeat failed twice; closing unresponsive transport`
- `KLF reconnect requested: <reason>`
- `External recovery requested: …`
- `KLF runtime failure counted: …`

Bei sehr häufigen Reconnects prüfen:
- KLF200-Auslastung (zu viele parallele Verbindungen?)
- Netzwerkstabilität (Switch, Kabel, WiFi)
- `connect_timeout` / `backoff_max` Einstellungen (zu aggressiv?)

### Authentifizierungsfehler

Log zeigt `klf_auth_failed`. Dies löst **niemals** eine externe Recovery aus — ein Power-Cycle kann falsche Zugangsdaten nicht beheben. `klf_pw` in der Konfiguration korrigieren und Dienst neu starten.

### Status zeigt `klf_connecting` obwohl KLF verbunden ist

Die Web-Oberfläche liest retained MQTT-Topics (`status_live`, gegencheckt gegen `status_detail` und `health`). Wenn es hängen bleibt:

1. Retained Topics vergleichen: `mosquitto_sub -v -t 'vlx2mqtt/status_live' -C 1`, ebenso `status_detail` und `health` (in `health` das `ts`-Feld auf Aktualität prüfen).
2. Sicherstellen, dass nur ein Daemon läuft: `ps aux | grep vlx2mqtt` und `systemctl status vlx2mqtt.service` (PID und Startanzahl).
3. Prüfen, ob `root_topic` in der Config keinen Tippfehler hat: `grep root_topic /opt/loxberry/config/plugins/vlx2mqtt/vlx2mqtt.cfg`.
4. Bei Versionen vor 1.0.9 konnte ein paho-Callback-Signatur-Mismatch den MQTT-Loop-Thread töten (`on_publish` TypeError im Journal), sodass keine Publishes mehr den Broker erreichten: `journalctl -u vlx2mqtt.service | grep -i on_publish`. Auf mindestens 1.0.9 aktualisieren.

Der Daemon veröffentlicht alle Bridge-Status-Topics jede Minute und bei jedem MQTT-Reconnect neu, sodass veraltete retained Werte sich innerhalb von etwa einer Minute selbst heilen (Recovery-Topics aktualisieren sich bei Änderung und bei Reconnect).

### Grace-Periode / Wartestatus

Wenn der Recovery-Schwellenwert erreicht ist, aber `external_recovery_cooldown` noch aktiv ist, ist der Recovery-Status `waiting` und `powercycle_required=false`:
- Log: `External recovery threshold reached but cooldown is active: waiting …s before request`
- MQTT: `recovery/state=waiting`, `recovery/state_code=2`, `recovery/powercycle_required=false`
- Nach Ablauf des Cooldowns wird `powercycle_required=true` automatisch publiziert, falls die KLF noch nicht verbunden ist.
- Verbindet sich die KLF während der Wartezeit, wird der Wartestatus sofort gelöscht (`External recovery waiting cleared: KLF connected before cooldown elapsed`).

### Präventive Recovery

Wenn `preventive_recovery_hours > 0` und `external_recovery_enabled = true`, wird in diesem Intervall ein präventiver Power-Cycle angefordert — aber nur solange die KLF verbunden ist und nichts fährt. Der publizierte Grund ist `preventive_interval` (Code 10). Nach Ablauf der Grace-Zeit baut der Daemon neu auf, auch wenn die externe Automation den Gateway nicht tatsächlich power-gecycelt hat.

---

## Dienststatus prüfen

```bash
sudo systemctl status vlx2mqtt.service
```

## Dienst neu starten

```bash
sudo systemctl restart vlx2mqtt.service
```

## Log anzeigen

```bash
tail -f /opt/loxberry/log/plugins/vlx2mqtt/vlx2mqtt.log
```

Der Daemon öffnet die Logdatei automatisch neu, wenn sie extern umbenannt/gelöscht wird (z. B. durch die LoxBerry-Logbereinigung), und rotiert sie größenbasiert mit nummerierten Backups (`vlx2mqtt.log.1`, … — Anzahl per `log_backup_count` konfigurierbar, Standard 5) daneben. Wird die Datei extern gelöscht, sichert der Handler den bisherigen Inhalt (noch über den offenen Dateideskriptor erreichbar) als neueste Backup-Datei, bevor die Logdatei neu angelegt wird. Hinweis: Die tägliche LoxBerry-Log-Pflege kann das Log ab ≥3 MB bzw. ≥30 Tagen Alter zusätzlich als `.gz` archivieren und in-place trunkieren (Archiv `vlx2mqtt.log.gz` neben der Datei, wird in der Plugin-Logs-Übersicht nicht gelistet). Wirken ältere Einträge „verschwunden“, auch diese Backup-Dateien prüfen.

## Logansicht und LoxBerry-Logliste

Die Weboberfläche bietet zwei unterschiedliche Logzugänge:

```text
Log anzeigen   -> direktes Daemon-/KLF-Log vlx2mqtt.log
Plugin-Logs    -> Plugin-Logübersicht (Daemon-Dateien inkl. Backups)
```

`Log anzeigen` öffnet den LoxBerry Log Viewer ohne `only=once`, damit Auto-Scroll aktiv bleiben kann. `Plugin-Logs` zeigt die Logübersicht dieses Plugins: die Daemon-Logdateien (inkl. rotierte Backups `vlx2mqtt.log.1`, …, verlinkt in den Log Viewer). Logs anderer Pakete und Log-Manager-Sessions-Einträge werden bewusst nicht gezeigt, deren Links zeigten alle auf dieselbe rotierende Daemon-Logdatei (ihre Zeiträume sind nach der Rotation nicht mehr in der Datei enthalten).

Das Daemon-Log ist bewusst nicht als Log-Manager-Session registriert (die tägliche LoxBerry-Log-Pflege würde die Live-Datei als „alte Session“ nach 60 Tagen bzw. ab 24 Sessions löschen). Es erscheint in der Legacy-Dateiliste des Log Managers und auf der Plugin-Logs-Seite dieses Plugins. Zum Sicherstellen der Logdatei und Entfernen alter Session-Einträge manuell ausführen:

```bash
/opt/loxberry/bin/plugins/vlx2mqtt/register_daemon_log.sh
```

Diesen Befehl als Benutzer `loxberry` ausführen (nicht per sudo/root) — als root ausgeführt können Log-Session-Dateien entstehen, die root gehören und in die der als `loxberry` laufende Dienst nicht schreiben kann.

Danach die LoxBerry-Logseite neu laden. Falls der Dienst nicht startet, zusätzlich den systemd-Eintrag prüfen:

```bash
systemctl cat vlx2mqtt.service
```

Der Dienst sollte über den Wrapper gestartet werden:

```text
/opt/loxberry/bin/plugins/vlx2mqtt/vlx2mqtt_daemon.pl
```

Der Wrapper startet den Python-Daemon. Das Sicherstellen der Logdatei und das Entfernen alter Session-Einträge erfolgt über `register_daemon_log.sh` bei Installation/Upgrade oder manuell bei einer Reparatur, nicht bei jedem Daemon-Start.

## MQTT prüfen

```bash
mosquitto_sub -v -t 'vlx2mqtt/#'
```

Mit Zugangsdaten:

```bash
mosquitto_sub -v -t 'vlx2mqtt/#' -u loxberry -P 'MQTT_PASSWORT'
```

Hinweis: Ein mit `-P` übergebenes Passwort ist für andere lokale Benutzer in der Prozessliste (`ps`) sichtbar. Nur auf vertrauten Systemen / für kurze Tests verwenden und nach Möglichkeit Broker-Konten mit eingeschränkten ACLs bevorzugen.

## Erwartete Grundtopics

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

## Loxone ZIP lässt sich nicht öffnen

- Aktuelle `index.cgi` installiert?
- Browser-Cache geleert?
- Einzel-Downloads getestet?

Workaround:

```text
VIU XML einzeln herunterladen
VO XML einzeln herunterladen
README einzeln herunterladen
```

## Keine Positionsupdates

VLX2MQTT arbeitet bewusst eventbasiert. Wenn keine Positionsupdates kommen:

1. KLF-Verbindung prüfen.
2. MQTT prüfen.
3. Log auf KLF-/pyvlx-Fehler prüfen.
4. Event-Monitor-Warnungen prüfen.
5. Gerät real bewegen und MQTT-Ausgabe beobachten.
6. Prüfen, ob das Log periodisch `status refresh failed`-Warnungen zeigt — dann ist die KLF für Befehle erreichbar, beantwortet Status-Abfragen aber nicht zuverlässig; KLF-Last/Parallelverbindungen prüfen.

## Alte MQTT-Topics sichtbar

Beim Wechsel von `topic_identifier = name` auf `node_id` oder umgekehrt können alte retained Topics im Broker verbleiben.


## Lange SSL-/KLF-Tracebacks im Log

Aktuelle Versionen begrenzen die Regen-/Limitation-Abfrage mit:

```ini
rain_read_timeout = 15.0
```

Bei `verbose = false` werden bekannte KLF-/pyvlx-Netzwerkfehler kompakt geloggt. Für vollständige Stacktraces `verbose = true` aktivieren.

Wenn im Log steht:

```text
rain poll skipped: external recovery waiting
```

ist das korrekt: Während `recovery/state=waiting` oder `requested` wird Rain-Polling bei `rain_skip_during_recovery = true` pausiert.

## Weboberfläche zeigt „klf_connecting“, obwohl die KLF verbunden ist

Die Statuszeile liest retained MQTT-Topics (`status_live`), gegengeprüft über `status_detail` und `health`. Wenn sie hängt:

1. Retained Topics vergleichen: `mosquitto_sub -v -t 'vlx2mqtt/status_live' -C 1`, ebenso `status_detail` und `health` (dort auf die `ts`-Frische achten).
2. Sicherstellen, dass nur ein Daemon läuft: `ps aux | grep vlx2mqtt` und `systemctl status vlx2mqtt.service` (PID und Startanzahl).
3. `root_topic` in der Config auf Tippfehler prüfen: `grep root_topic /opt/loxberry/config/plugins/vlx2mqtt/vlx2mqtt.cfg`.
4. In Versionen vor 1.0.9 konnte eine falsche paho-Callback-Signatur den MQTT-Loop-Thread töten (`on_publish`-TypeError im Journal), sodass kein Publish mehr den Broker erreichte: `journalctl -u vlx2mqtt.service | grep -i on_publish`. In diesem Fall auf mindestens 1.0.9 aktualisieren.

Der Daemon veröffentlicht alle Bridge-Status-Topics jede Minute und bei jeder MQTT-Neuverbindung erneut — veraltete retained Werte heilen daher innerhalb etwa einer Minute von selbst (Recovery-Topics werden bei Änderung und bei Reconnect aktualisiert).

## Einstellungen nach einem Update verloren

Updates sichern den Config-Ordner vor dem Ersetzen der Plugin-Dateien (primär im Plugin-Logordner, Fallback in `/tmp/vlx2mqtt-upgrade`), stellen ihn in `postinstall`/`postupgrade` wieder her und entfernen die Sicherungen danach wieder. Credential-Sicherungen werden bewusst nicht dauerhaft im Logordner abgelegt. Enthält die Live-Config nach einem Update noch Platzhalter (`KLF_WiFi_PASSWORT` / `MQTT_PASSWORT`), die Einstellungen in der Weboberfläche erneut eintragen (eine evtl. erhaltene `vlx2mqtt.cfg.upgrade-backup` im Config-Ordner kann als Vorlage dienen).

## Recovery löst nicht aus

Prüfen:

```ini
external_recovery_enabled = true
external_recovery_threshold = 4
external_recovery_topic = vlx2mqtt/recovery/powercycle_required
```

Relevante Fehler:

```text
klf_connection_refused
klf_disconnected
klf_unreachable
```

Authentifizierungsfehler (`klf_auth_failed`, z. B. ein falsches KLF-Passwort) lösen bewusst keinen Power-Cycle aus — stattdessen die Zugangsdaten in der Konfiguration korrigieren.

---

<p align="center">
  <a href="README.md">Zurück zum Inhalt</a><br><br>
  <img src="../../icons/icon.svg" alt="VLX2MQTT logo small" width="42"><br>
  <strong>VLX2MQTT</strong><br>
  LoxBerry · MQTT · VELUX KLF200
</p>
