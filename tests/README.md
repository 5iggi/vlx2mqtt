# Bridge tests

Run from the repository root with Python 3.13. The commands below use a POSIX shell.
On Windows activate the environment with .venv\Scripts\Activate.ps1 in PowerShell.

    python -m venv .venv
    . .venv/bin/activate
    python -m pip install pyvlx==0.2.36 "paho-mqtt>=1.6.1,<3"
    python -m unittest discover -s tests -v

Gateway and MQTT operations are simulated. No live KLF200, broker or LoxBerry is required.
The connection tests cover session ownership, stale replies, pending commands and shutdown.
