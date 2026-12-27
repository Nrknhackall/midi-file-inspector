import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from midi_inspector import inspect, main


def midi(fmt=0, division=480, tracks=(b"\x00\xff\x2f\x00",)):
    data = b"MThd" + struct.pack(">IHHH", 6, fmt, len(tracks), division)
    return data + b"".join(b"MTrk" + struct.pack(">I", len(track)) + track for track in tracks)


class MidiInspectorTests(unittest.TestCase):
    def test_valid_ppqn_format_zero(self):
        report, errors = inspect(midi())
        self.assertEqual(errors, [])
        self.assertEqual(report["timing"], {"mode": "PPQN", "ticksPerQuarterNote": 480})

    def test_valid_smpte_and_format_one(self):
        division = (0xE8 << 8) | 40  # -24 fps, 40 ticks/frame
        report, errors = inspect(midi(1, division, (b"a", b"b")))
        self.assertEqual(errors, [])
        self.assertEqual(report["timing"]["framesPerSecond"], -24)

    def test_bad_signature_and_truncated_header(self):
        self.assertTrue(any("MThd" in e for e in inspect(b"bad data" + bytes(8))[1]))
        self.assertTrue(any("truncated" in e for e in inspect(b"MThd" + struct.pack(">I", 8) + bytes(6))[1]))

    def test_track_count_mismatch_and_chunk_overrun(self):
        data = midi()[:-1]
        self.assertTrue(any("exceeds file length" in e for e in inspect(data)[1]))
        mismatch = bytearray(midi(1, 480, (b"a",)))
        mismatch[10:12] = struct.pack(">H", 2)
        self.assertTrue(any("declares" in e for e in inspect(bytes(mismatch))[1]))

    def test_unknown_chunks_are_skipped_without_counting_as_tracks(self):
        unknown = b"Xtra" + struct.pack(">I", 3) + b"xyz"
        data = midi(1, 480, (b"a", b"b"))
        data = data[:14] + unknown + data[14:]
        report, errors = inspect(data)
        self.assertEqual(errors, [])
        self.assertEqual(report["foundTracks"], 2)

    def test_unknown_chunk_overrun_is_still_reported(self):
        unknown = b"Xtra" + struct.pack(">I", 4) + b"xyz"
        report, errors = inspect(midi() + unknown)
        self.assertEqual(report["foundTracks"], 1)
        self.assertTrue(any("exceeds file length" in e for e in errors))

    def test_invalid_division(self):
        self.assertTrue(any("ticks per quarter" in e for e in inspect(midi(0, 0))[1]))
        bad_smpte = (0x00 << 8) | 12
        self.assertTrue(any("frame rate" in e for e in inspect(midi(0, 0x8000 | bad_smpte))[1]))

    def test_cli_json_and_missing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "demo.mid"
            path.write_bytes(midi())
            with patch("sys.stdout") as output:
                self.assertEqual(main([str(path), "--json"]), 0)
                self.assertTrue(json.loads("".join(call.args[0] for call in output.write.call_args_list))["valid"])
            self.assertEqual(main([str(Path(tmp) / "missing.mid")]), 2)


if __name__ == "__main__":
    unittest.main()
