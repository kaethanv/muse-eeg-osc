# muse-max-bridge

Streams raw EEG from a Muse 2 headband into Max/MSP over OSC, and can save every sample to a CSV file at the same time.

```
Muse 2  ->  muselsl (LSL)  ->  muse_raw_bridge.py  ->  OSC  ->  Max/MSP
                                      |
                                      +-> CSV (full 256 Hz)
```

No filtering or spectral analysis is done. The script passes the raw voltage values straight through, so you can record a session in Max and keep a full-rate copy for analysis in Python.

## Channels

All five Muse 2 channels are sent: TP9, AF7, AF8, TP10, and AUX (the fifth channel is only present on some firmware; the script warns you if it's missing).

## Setup

Python 3.8+.

```
pip install -r requirements.txt
```

## Usage

Terminal 1, start the Muse stream:

```
muselsl stream
```

(On Windows, BlueMuse can be used instead of `muselsl stream`.)

Terminal 2, start the bridge:

```
python3 muse_raw_bridge.py --csv session01.csv
```

Then open `max/muse_mtr_recorder.maxpat` in Max. Values should appear in the number boxes. Click `record`, then `stop`, then `play` to replay the take. `write muse_take.txt` saves the take to a text file.

## Options

| Flag | Default | What it does |
|---|---|---|
| `--csv FILE` | off | Write every sample to a CSV (timestamp + one column per channel) |
| `--osc-rate N` | 0 (no cap) | Limit OSC messages to N per second. The CSV still gets every sample. Try 25 to keep Max recordings small. |
| `--museport` | off | Also send 4 channels to port 7000 for Muse Port 1.3.x in Ableton |
| `--port N` | 7001 | Port the Max patch listens on |
| `--host` | 127.0.0.1 | Where to send OSC |
| `--scale X` | 1.0 | Divide values by X before sending |
| `--seconds S` | 0 (run until Ctrl-C) | Stop after S seconds |

## OSC messages

| Port | Address | Arguments |
|---|---|---|
| 7001 | `/muse/eeg` | 5 floats: TP9, AF7, AF8, TP10, AUX |
| 7000 (with `--museport`) | `/muse/eeg` | 4 floats: TP9, AF7, AF8, TP10 |

## Notes

- LSL delivers 256 samples per second. Max's `mtr` object stores every event, so long sessions get large unless you use `--osc-rate`.
- The playback sliders in the patch use Max's default 0–127 range, while raw EEG values are in microvolts, so the sliders are only a rough visual check. Use the CSV for real analysis.
