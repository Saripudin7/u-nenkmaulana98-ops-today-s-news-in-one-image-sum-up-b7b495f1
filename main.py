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
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "entry.png"

MAX_WIDTH = 1024
MAX_HEIGHT = 1024
MAX_BYTES = 1_048_576
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def parse_png_header(data: bytes) -> dict:
    """Parse and validate the PNG header, returning its IHDR fields.

    Checks, stdlib-only: the 8-byte signature, a complete IHDR chunk
    (length 13, type "IHDR"), sane dimensions (both > 0), and a
    supported colour model — bit depth 8 and colour type 2 (truecolour)
    or 6 (truecolour + alpha), which is what the shipped front page
    uses. Anything else fails loudly here instead of shipping a page
    the gate would reject unjudged.
    """
    if len(data) < 8 or data[:8] != PNG_SIGNATURE:
        raise SystemExit("entry.png is not a PNG file (bad signature)")
    if len(data) < 33:
        raise SystemExit("entry.png is truncated (no IHDR chunk)")
    length, chunk_type = struct.unpack(">I4s", data[8:16])
    if chunk_type != b"IHDR" or length != 13:
        raise SystemExit("entry.png has no valid IHDR chunk")
    width, height, bit_depth, colour_type = struct.unpack(">IIBB", data[16:26])
    if width == 0 or height == 0:
        raise SystemExit("entry.png has a zero dimension in IHDR")
    if bit_depth != 8 or colour_type not in (2, 6):
        raise SystemExit(
            f"entry.png uses bit depth {bit_depth} / colour type "
            f"{colour_type}; expected 8-bit truecolour (2) or RGBA (6)"
        )
    if data[-12:-8] != b"IEND" and b"IEND" not in data[-16:]:
        raise SystemExit("entry.png is truncated (no IEND trailer)")
    return {
        "width": width,
        "height": height,
        "bit_depth": bit_depth,
        "colour_type": colour_type,
    }


def png_dimensions(data: bytes) -> tuple[int, int]:
    """Return (width, height) from the PNG IHDR chunk, stdlib-only."""
    header = parse_png_header(data)
    return header["width"], header["height"]


def validate_png_gate(data: bytes) -> dict:
    """Enforce the competition gate: dims at most 1024x1024, size at
    most 1 MiB. A page that fails the gate is never judged, so fail
    loudly here rather than shipping it. Returns the parsed header
    so the caller can log the exact image that passed."""
    if len(data) > MAX_BYTES:
        raise SystemExit(
            f"entry.png is {len(data)} bytes, over the 1,048,576-byte cap"
        )
    header = parse_png_header(data)
    width, height = header["width"], header["height"]
    if width > MAX_WIDTH or height > MAX_HEIGHT:
        raise SystemExit(
            f"entry.png is {width}x{height}, over the 1024x1024 cap"
        )
    print(
        f"gate OK: {width}x{height}, {len(data)} bytes, "
        f"bit depth {header['bit_depth']}, colour type "
        f"{header['colour_type']}",
        file=sys.stderr,
    )
    return header


def validate(data: bytes) -> None:
    """Backwards-compatible wrapper around validate_png_gate."""
    validate_png_gate(data)


def write_output_atomic(data: bytes, dest: Path) -> bytes:
    """Write the PNG atomically and verify it after the write.

    The bytes go to a temporary sibling file first, are flushed and
    fsynced to disk, then moved into place with os.replace, so a
    crashed or interrupted run can never leave a half-written
    entry.png behind. The file is then re-read and proven
    byte-identical (SHA-256) to the shipped image, so the run stays
    auditable and deterministic. Returns the verified bytes.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".tmp")
    with open(tmp, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, dest)
    written = dest.read_bytes()
    if written != data:
        raise SystemExit(
            "output bytes differ from entry.png - non-deterministic write"
        )
    return written


def log_run_summary(dest: Path, written: bytes, digest: str, header: dict) -> None:
    """Re-validate the written file and log a one-line run summary.

    Extra post-write check: the output on disk must parse as the same
    PNG (same dimensions, same colour model) as the shipped source —
    a mismatch means the copy was corrupted even if the byte count
    matched. The summary line then records destination, size, SHA-256
    and dimensions, so a single log line proves exactly what shipped.
    """
    out_header = parse_png_header(written)
    if (out_header["width"], out_header["height"]) != (
        header["width"],
        header["height"],
    ):
        raise SystemExit("output dimensions differ from entry.png")
    if out_header["colour_type"] != header["colour_type"]:
        raise SystemExit("output colour type differs from entry.png")
    print(
        f"wrote {dest} ({len(written)} bytes, sha256 {digest}, "
        f"{out_header['width']}x{out_header['height']}, "
        f"colour type {out_header['colour_type']})",
        file=sys.stderr,
    )


def main() -> int:
    if not SRC.is_file():
        print(f"missing pre-rendered image: {SRC}", file=sys.stderr)
        return 1
    data = SRC.read_bytes()
    header = validate_png_gate(data)
    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT", "/output"))
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / "entry.png"
    written = write_output_atomic(data, dest)
    digest = hashlib.sha256(written).hexdigest()
    log_run_summary(dest, written, digest, header)
    return 0


if __name__ == "__main__":
    sys.exit(main())
