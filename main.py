#!/usr/bin/env python3
"""Entry point for the make.fun bounty
"Today's News in One Image: sum up Sunday 6 December 2026 in a single page".

The front page (entry.png) is rendered at build time by the Pillow script
render-news-20261206.py and shipped in this repository. This program is
stdlib-only: it copies the pre-rendered PNG to the output directory, so it
runs in the sandbox with no network and no third-party packages.

Output: $MAKEFUN_OUTPUT/entry.png (default /output/entry.png).
"""

import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "entry.png"


def main() -> int:
    if not SRC.is_file():
        print(f"missing pre-rendered image: {SRC}", file=sys.stderr)
        return 1
    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT", "/output"))
    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SRC, out_dir / "entry.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
