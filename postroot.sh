#!/bin/bash
# Runs as root AFTER complete installation is done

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

PBIN=${LBPBIN:-REPLACELBHOMEDIR/bin/plugins}/$PDIR
PCONFIG=${LBPCONFIG:-REPLACELBHOMEDIR/config/plugins}/$PDIR
PDATA=${LBPDATA:-REPLACELBHOMEDIR/data/plugins}/$PDIR
PLOGS=${LBPLOG:-REPLACELBHOMEDIR/log/plugins}/$PDIR

VENV="$PDATA/venv"
SERVICE_FILE="/etc/systemd/system/vlx2mqtt.service"

echo "<INFO> vlx2mqtt POSTROOT starting"

mkdir -p "$PDATA" || {
  echo "<ERROR> Could not create plugin data directory."
  exit 2
}

# Virtuelle Python-Umgebung anlegen
if [ ! -x "$VENV/bin/python3" ]; then
  echo "<INFO> Creating virtual environment at $VENV"
  /usr/bin/python3 -m venv "$VENV" || {
    echo "<ERROR> Failed to create Python virtual environment."
    echo "<ERROR> Please ensure python3-venv is installed."
    exit 2
  }
fi

echo "<INFO> Installing Python dependencies into virtual environment"
# Bounded versions (no unbounded --upgrade of pip/pyvlx/paho-mqtt as root):
# upstream breaking releases must not silently break working installs.
"$VENV/bin/python3" -m pip install --disable-pip-version-check --upgrade "pyvlx==0.2.36" "paho-mqtt>=1.6.1,<3.0" || {
  echo "<ERROR> Failed to install Python dependencies."
  exit 2
}

chown -R loxberry:loxberry "$PDATA" || {
  echo "<WARNING> Could not chown plugin data directory"
}

echo " Ensuring plugin log file exists"
if [ -L "$PLOGS" ] || [ -L "$PLOGS/vlx2mqtt.log" ]; then
  echo "<WARNING> Refusing to follow symlinked plugin log path: $PLOGS"
else
  mkdir -p "$PLOGS" || true
  touch "$PLOGS/vlx2mqtt.log" 2>/dev/null || echo " Could not create $PLOGS/vlx2mqtt.log"
  chown -R loxberry:loxberry "$PLOGS" 2>/dev/null || true
  chmod 640 "$PLOGS/vlx2mqtt.log" 2>/dev/null || true
fi



# Register the fixed daemon log once during install/upgrade.
# The frontend lists the daemon log files (incl. rotated backups) from this folder.
if [ -f "$PBIN/register_daemon_log.sh" ]; then
  chmod 755 "$PBIN/register_daemon_log.sh" 2>/dev/null || true
  "$PBIN/register_daemon_log.sh" >/dev/null 2>&1 || echo "<WARNING> Ensuring daemon log file / legacy session cleanup failed (see register_daemon_log.sh output)"
fi
if [ -f "$PBIN/vlx2mqtt_daemon.pl" ]; then
  chmod 755 "$PBIN/vlx2mqtt_daemon.pl" 2>/dev/null || true
fi

echo "<INFO> Creating systemd service file"
cat <<EOT > "$SERVICE_FILE"
[Unit]
Description=VLX to MQTT bridge
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=loxberry
Group=loxberry
WorkingDirectory=$PBIN
Environment=PYTHONUNBUFFERED=1
ExecStart="$PBIN/vlx2mqtt_daemon.pl" "$VENV/bin/python3" "$PBIN/vlx2mqtt.py" "$PCONFIG/vlx2mqtt.cfg"
Restart=always
RestartSec=10
TimeoutStopSec=30
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full
ProtectHome=true
UMask=0027

[Install]
WantedBy=multi-user.target
EOT
if [ $? -ne 0 ]; then
  echo "<ERROR> Could not write $SERVICE_FILE"
  exit 2
fi

chmod 644 "$SERVICE_FILE" || {
  echo "<WARNING> Could not chmod service file"
}

echo "<INFO> Reloading systemd"
systemctl daemon-reload || {
  echo "<ERROR> systemctl daemon-reload failed."
  exit 2
}

echo "<INFO> Enabling vlx2mqtt.service"
systemctl enable vlx2mqtt.service || {
  echo "<ERROR> Could not enable vlx2mqtt.service"
  exit 2
}

echo "<INFO> Restarting vlx2mqtt.service"
systemctl restart vlx2mqtt.service || {
  echo "<ERROR> Could not restart vlx2mqtt.service"
  exit 2
}

echo "<OK> vlx2mqtt POSTROOT finished"
exit 0
