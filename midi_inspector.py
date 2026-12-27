"""Inspect Standard MIDI File chunk headers and timing division without playback."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def inspect(data: bytes) -> tuple[dict[str, object] | None, list[str]]:
    errors: list[str] = []
    if len(data) < 14:
        return None, ["file is shorter than the 14-byte minimum MIDI header"]
    if data[:4] != b"MThd":
        return None, ["missing MThd header signature"]
    header_length = int.from_bytes(data[4:8], "big")
    if header_length < 6:
        return None, ["MThd header length must be at least 6"]
    header_end = 8 + header_length
    if header_end > len(data):
        return None, ["MThd header is truncated"]
    fmt = int.from_bytes(data[8:10], "big")
    expected_tracks = int.from_bytes(data[10:12], "big")
    division = int.from_bytes(data[12:14], "big")
    if fmt not in (0, 1, 2):
        errors.append(f"unsupported MIDI format value: {fmt}")
    if expected_tracks == 0:
        errors.append("track count must be greater than zero")
    if fmt == 0 and expected_tracks != 1:
        errors.append("format 0 files must declare exactly one track")
    timing: dict[str, int | str]
    if not division & 0x8000:
        ticks = division & 0x7FFF
        timing = {"mode": "PPQN", "ticksPerQuarterNote": ticks}
        if ticks == 0:
            errors.append("PPQN ticks per quarter note must be greater than zero")
    else:
        signed_fps = (division >> 8) - 256
        ticks_per_frame = division & 0xFF
        timing = {"mode": "SMPTE", "framesPerSecond": signed_fps, "ticksPerFrame": ticks_per_frame}
        if signed_fps not in (-24, -25, -29, -30):
            errors.append(f"invalid SMPTE frame rate: {signed_fps}")
        if ticks_per_frame == 0:
            errors.append("SMPTE ticks per frame must be greater than zero")
    cursor = header_end
    tracks = 0
    while cursor < len(data):
        if len(data) - cursor < 8:
            errors.append(f"truncated chunk header at byte {cursor}")
            break
        signature = data[cursor:cursor + 4]
        chunk_length = int.from_bytes(data[cursor + 4:cursor + 8], "big")
        chunk_end = cursor + 8 + chunk_length
        if chunk_end > len(data):
            errors.append(f"chunk at byte {cursor} exceeds file length")
            break
        # Standard MIDI Files may contain chunks unknown to this reader.
        # Their declared length lets us skip them without interpreting them.
        if signature == b"MTrk":
            tracks += 1
        cursor = chunk_end
    if tracks != expected_tracks:
        errors.append(f"header declares {expected_tracks} tracks but found {tracks} MTrk chunks")
    return {"format": fmt, "declaredTracks": expected_tracks, "foundTracks": tracks, "timing": timing, "headerLength": header_length, "fileBytes": len(data)}, errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Inspect MIDI header/chunk boundaries; does not play or modify audio.")
    parser.add_argument("file", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        data = args.file.read_bytes()
    except OSError as exc:
        print(f"ERROR: cannot read MIDI file: {exc}", file=sys.stderr)
        return 2
    report, errors = inspect(data)
    if args.json:
        print(json.dumps({"report": report, "errors": errors, "valid": not errors}, ensure_ascii=False, indent=2))
    elif errors:
        for error in errors:
            print(f"ERROR: {error}")
    else:
        print(f"OK: MIDI format {report['format']}, {report['foundTracks']} tracks, {report['timing']}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
