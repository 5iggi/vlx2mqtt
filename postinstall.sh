#!/bin/bash
# Runs AFTER plugin files were unpacked.
# Runs as user "loxberry".
# Exit codes: 0=ok, 1=warning, 2=fatal

COMMAND=$0
PTEMPDIR=${1:-}
PSHNAME=${2:-}
PDIR=${3:-vlx2mqtt}
PVERSION=${4:-}
PTEMPPATH=${6:-}

case "$PDIR" in
  ""|*/*|*..*)
    echo "<ERROR> Invalid plugin folder (PDIR): '$PDIR'"
    exit 2
    ;;
esac
case "$PTEMPDIR" in
  ""|*/*|*..*) PTEMPDIR="" ;;
esac

PBIN=${LBPBIN:-/opt/loxberry/bin/plugins}/$PDIR
PCONFIG=${LBPCONFIG:-/opt/loxberry/config/plugins}/$PDIR
PDATA=${LBPDATA:-/opt/loxberry/data/plugins}/$PDIR
PLOGS=${LBPLOG:-/opt/loxberry/log/plugins}/$PDIR

echo "<INFO> vlx2mqtt POSTINSTALL - PDIR=$PDIR PVERSION=$PVERSION"

mkdir -p "$PBIN" "$PCONFIG" "$PDATA" "$PLOGS" || {
  echo "<ERROR> Could not create plugin directories."
  exit 2
}

LOGFILE="$PLOGS/vlx2mqtt.log"
if [ ! -f "$LOGFILE" ]; then
  touch "$LOGFILE" 2>/dev/null || echo "<WARNING> Could not create logfile $LOGFILE"
fi
chmod 640 "$LOGFILE" 2>/dev/null || true


CFGFILE="$PCONFIG/vlx2mqtt.cfg"
# After unpacking, the plugin's config/ folder lives in $PCONFIG (not next to bin/).
BUNDLED_EXAMPLE_CFG="$PCONFIG/vlx2mqtt_example.cfg"

# If the live config is missing or still an untouched placeholder (plugin
# dir was replaced during an update), restore the most recent backup BEFORE
# seeding any defaults. Candidates: preupgrade backups (log dir / /tmp
# fallback / legacy) and the legacy known-good copy (pre-1.0.10) next to the log file.
RESTORE_NEEDED=""
if [ ! -f "$CFGFILE" ]; then
  RESTORE_NEEDED=1
elif grep -q "KLF_WiFi_PASSWORT" "$CFGFILE" 2>/dev/null; then
  RESTORE_NEEDED=1
fi
if [ -n "$RESTORE_NEEDED" ]; then
  for cand in \
    "$PLOGS/.upgrade-backup/config/$PDIR/vlx2mqtt.cfg" \
    "/tmp/vlx2mqtt-upgrade/config/$PDIR/vlx2mqtt.cfg" \
    "/tmp/${PTEMPDIR}_upgrade/config/$PDIR/vlx2mqtt.cfg" \
    "$PLOGS/.config-backup/vlx2mqtt.cfg"; do
    if [ -f "$cand" ]; then
      if cp "$cand" "$CFGFILE.tmp.$$" && mv -f "$CFGFILE.tmp.$$" "$CFGFILE"; then
        chmod 600 "$CFGFILE" 2>/dev/null || true
        echo "<OK> Restored config from backup: $cand"
        break
      else
        rm -f "$CFGFILE.tmp.$$"
      fi
    fi
  done
fi

# The standing known-good copy in the log folder was discontinued (credentials
# do not belong into the log area permanently): after a possible one-time
# restore above, remove the legacy directory for good.
if [ -d "$PLOGS/.config-backup" ] && [ ! -L "$PLOGS/.config-backup" ]; then
  rm -rf "$PLOGS/.config-backup"
  echo "<INFO> Removed legacy config-backup from the log folder"
fi

# Default-Konfiguration nur beim ersten Installieren anlegen.
# Reihenfolge:
# 1. config/vlx2mqtt.cfg, falls im Paket vorhanden
# 2. config/vlx2mqtt_example.cfg als Vorlage kopieren
# 3. Minimal-Default inline erzeugen, damit der systemd-Dienst auch vor dem ersten
#    Öffnen der Weboberfläche eine gültige Config-Datei hat.
if [ ! -f "$CFGFILE" ]; then
  if [ -f "$BUNDLED_EXAMPLE_CFG" ]; then
    cp "$BUNDLED_EXAMPLE_CFG" "$CFGFILE" || {
      echo "<ERROR> Could not copy bundled example config."
      exit 2
    }
    echo "<OK> Created default config from bundled vlx2mqtt_example.cfg"
  else
    cat > "$CFGFILE.tmp.$$" <<'EOF'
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
klf_reconnect_stale_seconds = 3600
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
EOF
    if [ $? -ne 0 ]; then
      echo "<ERROR> Could not create default config $CFGFILE"
      rm -f "$CFGFILE.tmp.$$"
      exit 2
    fi
    mv -f "$CFGFILE.tmp.$$" "$CFGFILE" || {
      echo "<ERROR> Could not install default config $CFGFILE"
      rm -f "$CFGFILE.tmp.$$"
      exit 2
    }
    echo "<OK> Created inline default config"
  fi
  chmod 600 "$CFGFILE" 2>/dev/null || true
else
  echo "<INFO> Existing config preserved: $CFGFILE"
  # Re-harden credentials file even when preserving an existing config.
  chmod 600 "$CFGFILE" 2>/dev/null || echo "<WARNING> Could not chmod 600 $CFGFILE"
fi


# Helper scripts for LoxBerry loglist/daemon wrapper.
for helper in "$PBIN/register_daemon_log.sh" "$PBIN/vlx2mqtt_daemon.pl"; do
  if [ -f "$helper" ]; then
    chmod 755 "$helper" 2>/dev/null || true
  fi
done
if [ -f "$PBIN/register_daemon_log.sh" ]; then
  "$PBIN/register_daemon_log.sh" >/dev/null 2>&1 || echo "<WARNING> Ensuring daemon log file / legacy session cleanup failed (see register_daemon_log.sh output)"
fi

# Python-Skript ausführbar setzen
if [ -f "$PBIN/vlx2mqtt.py" ]; then
  chmod 755 "$PBIN/vlx2mqtt.py" || {
    echo "<WARNING> Could not chmod vlx2mqtt.py"
  }
fi

echo "<OK> vlx2mqtt POSTINSTALL finished."
exit 0
