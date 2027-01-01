#!/usr/bin/env python3
"""Create an empty post slot for the experiment page. Does not publish."""

import json
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path("/workspace/video-studio/experiment")
ACCOUNT = ROOT / "account.json"
TZ = timezone(timedelta(hours=8))


def main() -> None:
    kind = sys.argv[1] if len(sys.argv) > 1 else "morning"
    if kind not in ("morning", "evening"):
        raise SystemExit("use morning or evening")
    account = json.loads(ACCOUNT.read_text())
    now = datetime.now(TZ)
    folder = ROOT / "queue" / f"{now:%Y-%m-%d}-{kind}"
    folder.mkdir(parents=True, exist_ok=True)
    spec = {
        "account": account["username"],
        "kind": kind,
        "format": "reel" if kind == "morning" else "carousel",
        "publish": account["publish"],
        "status": "draft",
        "frames": 1 if kind == "morning" else 5,
        "caption": "",
        "created": now.isoformat(timespec="minutes"),
    }
    (folder / "post.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"folder": str(folder), "publish": account["publish"], "status": "draft"}))


if __name__ == "__main__":
    main()
