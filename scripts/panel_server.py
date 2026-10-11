#!/usr/bin/env python3
"""Entry point for the local panel.  The implementation lives in scripts/panel_app/.

    python scripts/panel_server.py [--data-root DIR] [--port N] [--open] [--agent ID]
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from panel_app.server import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
