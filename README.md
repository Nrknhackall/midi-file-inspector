# midi-file-inspector

Read-only Standard MIDI File header and chunk boundary inspector. It reports format, track counts and PPQN/SMPTE timing division without decoding or playing musical events.

## Requirements

Python 3.11 or newer. Standard library only.

## Usage

```powershell
python midi_inspector.py song.mid
python midi_inspector.py song.mid --json
```

Checks MThd size and values, MTrk chunk boundaries, declared track count, format 0 track constraint, and timing division ranges. Unknown chunks are skipped by their declared lengths, as required by the Standard MIDI Files format. It does not interpret event payloads. Exit codes: 0 valid, 1 findings, 2 unreadable file.

## Tests

```powershell
python -m unittest -v
```

## License

MIT. See [LICENSE](LICENSE).
