"""AK-Threads-Booster local panel server (stdlib only).

Modules: server (HTTP, routing, security), data (tracker + workspace), agents (registry, argv,
prompts, subprocess), tasks (queue), sync (Threads API sync, rebuild).
"""

import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SCRIPTS_DIR.parent
PANEL_DIR = REPO_ROOT / "panel"
VERSION = "3.0.0"

# The engine and helper scripts are plain top-level modules inside scripts/.
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
