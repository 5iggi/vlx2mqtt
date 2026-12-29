# Example configuration upgrade test

From the repository root, run with Python 3.13 and Bash on Linux or Git Bash on Windows.

    python -m unittest discover -s tests -p test_upgrade_example.py -v

The test runs the upgrade script against temporary primary, fallback and legacy backups.
It verifies that the packaged example survives while administrator files are restored.
No LoxBerry installation, network access or Python packages are needed.
