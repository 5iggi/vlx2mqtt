"""Run the actual restore script with every backup location sandboxed."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class UpgradeExampleTests(unittest.TestCase):
    def test_package_example_survives_all_backup_layouts(self):
        for layout in ("primary", "fallback", "legacy"):
            with self.subTest(layout=layout), tempfile.TemporaryDirectory() as directory:
                base = Path(directory)
                config = base / "config/vlx2mqtt"
                config.mkdir(parents=True)
                (config / "vlx2mqtt_example.cfg").write_text("new package example\n")
                backups = {name: base / name for name in ("primary", "fallback", "legacy")}
                saved = backups[layout] / "config/vlx2mqtt"
                saved.mkdir(parents=True)
                (saved / "vlx2mqtt_example.cfg").write_text("old example\n")
                (saved / "vlx2mqtt.cfg").write_text("[vlx2mqtt]\nklf_host = saved-host\n")
                (saved / ".custom").write_text("administrator data\n")
                (saved / "subdir").mkdir()
                (saved / "subdir/custom.cfg").write_text("nested data\n")
                source = (ROOT / "postupgrade.sh").read_text(encoding="utf-8")
                source = source.replace(
                    'LOGBACKUPROOT="${LBPLOG_SAFE}/${PDIR}/.upgrade-backup"',
                    'LOGBACKUPROOT="${TEST_PRIMARY}"',
                )
                source = source.replace(
                    'TMPBACKUPROOT="/tmp/vlx2mqtt-upgrade"', 'TMPBACKUPROOT="${TEST_FALLBACK}"'
                )
                source = source.replace(
                    'LEGACY_BACKUPROOT="/tmp/${PTEMPDIR}_upgrade"',
                    'LEGACY_BACKUPROOT="${TEST_LEGACY}"',
                )
                script = base / "postupgrade.sh"
                # Never inherit the host LoxBerry environment or backup locations.
                source = source.replace("/etc/environment", "/dev/null")
                self.assertNotIn('TMPBACKUPROOT="/tmp/', source)
                self.assertNotIn('LEGACY_BACKUPROOT="/tmp/', source)
                self.assertNotIn('LOGBACKUPROOT="${LBPLOG_SAFE}', source)
                self.assertIn('TMPBACKUPROOT="${TEST_', source)
                self.assertIn('LOGBACKUPROOT="${TEST_', source)
                script.write_text(source, encoding="utf-8", newline="\n")
                env = dict(
                    os.environ,
                    LBPCONFIG=str(base / "config"),
                    LBPLOG=str(base / "logs"),
                    LBPDATA=str(base / "data"),
                    TEST_PRIMARY=str(backups["primary"]),
                    TEST_FALLBACK=str(backups["fallback"]),
                    TEST_LEGACY=str(backups["legacy"]),
                )
                bash = (
                    r"C:\Program Files\Git\usr\bin\bash.exe"
                    if os.name == "nt"
                    else shutil.which("bash")
                )
                result = subprocess.run(
                    [bash, str(script), "test-id", "vlx2mqtt", "vlx2mqtt", "test"],
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(
                    (config / "vlx2mqtt_example.cfg").read_text(), "new package example\n"
                )
                self.assertIn("saved-host", (config / "vlx2mqtt.cfg").read_text())
                self.assertEqual((config / ".custom").read_text(), "administrator data\n")
                self.assertEqual((config / "subdir/custom.cfg").read_text(), "nested data\n")
                self.assertFalse(backups[layout].exists())
