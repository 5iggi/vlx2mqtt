#!/bin/bash
# Ensure the fixed daemon log file exists and remove legacy Log Manager
# session registrations for it.
#
# Background: registering vlx2mqtt.log as a Logging-SDK session ("Daemon")
# made LoxBerry's daily log maintenance (log_maint.pl: logdb_cleanup)
# treat the LIVE daemon log as a deletable session file - it unlinks
# session files older than 60 days (by LOGEND) or beyond 24 sessions per
# package/name. That repeatedly deleted the active log. The daemon log is
# therefore deliberately NOT registered as a session anymore; it is still
# listed by the Log Manager's legacy file list and by this plugin's
# Plugin-Logs page. Cleanup of legacy DB rows is best-effort.

PLUGIN="vlx2mqtt"
LBHOMEDIR="${LBHOMEDIR:-REPLACELBHOMEDIR}"
LBPLOG="${LBPLOG:-REPLACELBHOMEDIR/log/plugins}"
LOGDIR_PLUGIN="$LBPLOG/$PLUGIN"
FILENAME="$LOGDIR_PLUGIN/vlx2mqtt.log"

if [ -L "$LOGDIR_PLUGIN" ] || [ -L "$FILENAME" ]; then
  echo "Refusing to follow symlinked log path: $LOGDIR_PLUGIN" >&2
  exit 1
fi

mkdir -p "$LOGDIR_PLUGIN"
touch "$FILENAME"
chmod 640 "$FILENAME" 2>/dev/null || true
chown loxberry:loxberry "$FILENAME" 2>/dev/null || true

# Remove legacy "Daemon" session rows (pre-1.0.10 registrations) from the
# LoxBerry log database so log maintenance can no longer target the file.
LOGDB="$LBHOMEDIR/log/system_tmpfs/logs_sqlite.dat"
DBFAIL=0
if [ -f "$LOGDB" ]; then
  perl -MDBI -e '
    my $dbh = DBI->connect("dbi:SQLite:dbname=$ARGV[0]", "", "", { RaiseError => 1, PrintError => 0 }) or die "connect failed";
    $dbh->do("DELETE FROM logs_attr WHERE keyref IN (SELECT LOGKEY FROM logs WHERE PACKAGE = ? AND NAME = ?)", undef, "vlx2mqtt", "Daemon");
    $dbh->do("DELETE FROM logs WHERE PACKAGE = ? AND NAME = ?", undef, "vlx2mqtt", "Daemon");
    $dbh->disconnect();
  ' "$LOGDB" || { echo "WARNING: Could not remove legacy Daemon session DB entries from $LOGDB" >&2; DBFAIL=1; }
fi

exit $DBFAIL
