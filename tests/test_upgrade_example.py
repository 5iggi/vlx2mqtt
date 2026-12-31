"""Run the actual restore script with every backup location sandboxed."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class UpgradeExampleTests(unittest.TestCase):
    @staticmethod
    def _find_bash_and_git_dir():
        """Ermittelt bash-Pfad und ggf. Git-Verzeichnis (plattformunabhängig).

        Unter Windows:
        - Sucht bash.exe (im PATH oder bei Standard-Git-Installationen)
        - Ermittelt das Git-Stammverzeichnis aus dem bash.exe-Pfad
        Unter Linux:
        - Nutzt die systemeigene Bash via shutil.which
        - Gibt None als git_dir zurück (keine Git-for-Windows-spezifischen Pfade)

        Returns:
            (bash_path_or_None, git_dir_or_None)
        """
        bash_path = None
        git_dir = None

        if os.name == "nt":
            bash_path = shutil.which("bash")
            if not bash_path:
                candidates = [
                    r"C:\Program Files\Git\usr\bin\bash.exe",
                    r"C:\Program Files (x86)\Git\usr\bin\bash.exe",
                    r"C:\Users\%USERNAME%\AppData\Local\Programs\Git\usr\bin\bash.exe",
                    os.path.expandvars(r"%LOCALAPPDATA%\Programs\Git\usr\bin\bash.exe"),
                ]
                for candidate in candidates:
                    expanded = os.path.expandvars(candidate)
                    if os.path.isfile(expanded):
                        bash_path = expanded
                        break
        else:
            bash_path = shutil.which("bash")

        if bash_path:
            # Git-Verzeichnis robust ermitteln: Gehe vom bash.exe-Pfad aus
            # maximal 4 Ebenen nach oben und suche nach einem Verzeichnis namens "Git".
            path = Path(bash_path)
            for i, parent in enumerate(path.parents):
                if i >= 4:
                    break
                if parent.name == "Git":
                    git_dir = str(parent)
                    break

        return bash_path, git_dir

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
                # Bash-Pfad und Git-Verzeichnis ermitteln (plattformunabhängig)
                bash_path, git_dir = self._find_bash_and_git_dir()
                self.assertIsNotNone(bash_path, "Kein bash gefunden – Git Bash installieren")

                test_env = env.copy()
                if os.name == "nt" and git_dir:
                    # PATH nur für diesen Testprozess erweitern (keine hardcodierten Pfade)
                    usr_bin = os.path.join(git_dir, "usr", "bin")
                    mingw64_bin = os.path.join(git_dir, "mingw64", "bin")
                    new_path_parts = [p for p in (usr_bin, mingw64_bin) if os.path.isdir(p)]
                    if new_path_parts:
                        test_env['PATH'] = ";".join(new_path_parts + [env.get("PATH", "")])

                # Verfügbarkeit von Unix-Utilities prüfen
                for cmd in ["mkdir", "cp", "rm"]:
                    result = subprocess.run(
                        [bash_path, "-c", f"command -v {cmd}"],
                        capture_output=True, text=True, env=test_env
                    )
                    if result.returncode != 0:
                        self.fail(f"Unix-Utility '{cmd}' nicht in Bash verfügbar")
                result = subprocess.run(
                    [bash_path, str(script), "test-id", "vlx2mqtt", "vlx2mqtt", "test"],
                    env=test_env,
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
