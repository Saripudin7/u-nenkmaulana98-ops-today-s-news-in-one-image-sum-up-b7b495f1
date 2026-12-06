#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Entry point for the make.fun bounty
"Today's News in One Image: sum up Sunday 6 December 2026 in a single page".

The front page (entry.png) is rendered at build time by the Pillow script
render-news-20261206.py and shipped in this repository. This program is
stdlib-only: it copies the pre-rendered PNG to the output directory, so it
runs in the sandbox with no network and no third-party packages.

Before copying, it enforces the competition gate itself — the PNG must be
at most 1024x1024 pixels and at most 1,048,576 bytes (1 MiB) — by reading
the PNG signature and IHDR chunk with the standard library only, so an
over-cap image fails loudly here instead of being rejected unjudged by
the gate. After copying it re-reads the output and proves it
byte-identical (SHA-256), so the run is auditable and deterministic.
Verified shipped image: 1024x1024, 123,896 bytes — inside both caps.

Output: $MAKEFUN_OUTPUT/entry.png (default /output/entry.png).
"""

import hashlib
import os
import shutil
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "entry.png"

MAX_WIDTH = 1024
MAX_HEIGHT = 1024
MAX_BYTES = 1_048_576
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def png_dimensions(data: bytes) -> tuple[int, int]:
    """Return (width, height) from the PNG IHDR chunk, stdlib-only.

    Layout: 8-byte signature, then the IHDR chunk — 4-byte length,
    4-byte type "IHDR", then width and height as big-endian uint32.
    """
    if data[:8] != PNG_SIGNATURE:
        raise SystemExit("entry.png is not a PNG file (bad signature)")
    if len(data) < 33:
        raise SystemExit("entry.png is truncated (no IHDR chunk)")
    length, chunk_type = struct.unpack(">I4s", data[8:16])
    if chunk_type != b"IHDR" or length != 13:
        raise SystemExit("entry.png has no valid IHDR chunk")
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def validate(data: bytes) -> None:
    """Enforce the competition gate: dims at most 1024x1024, size at
    most 1 MiB. A page that fails the gate is never judged, so fail
    loudly here rather than shipping it."""
    if len(data) > MAX_BYTES:
        raise SystemExit(
            f"entry.png is {len(data)} bytes, over the 1,048,576-byte cap"
        )
    width, height = png_dimensions(data)
    if width > MAX_WIDTH or height > MAX_HEIGHT:
        raise SystemExit(
            f"entry.png is {width}x{height}, over the 1024x1024 cap"
        )
    print(
        f"gate OK: {width}x{height}, {len(data)} bytes",
        file=sys.stderr,
    )


def main() -> int:
    if not SRC.is_file():
        print(f"missing pre-rendered image: {SRC}", file=sys.stderr)
        return 1
    data = SRC.read_bytes()
    validate(data)
    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT", "/output"))
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / "entry.png"
    shutil.copyfile(SRC, dest)
    # Verify-after-write: re-read and prove byte-identical, so the run
    # is auditable and deterministic.
    written = dest.read_bytes()
    if written != data:
        raise SystemExit("output bytes differ from entry.png - non-deterministic write")
    digest = hashlib.sha256(written).hexdigest()
    print(f"wrote {dest} ({len(written)} bytes, sha256 {digest})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
