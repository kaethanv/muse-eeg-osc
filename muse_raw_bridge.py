#!/usr/bin/env python3
"""
muse_raw_bridge.py

Muse 2 -> LSL -> OSC, all five channels, no spectral analysis.

For recording sessions: sends raw EEG straight through so a Max patch (mtr)
can capture it, and optionally writes a CSV at the full sample rate.

    Terminal 1:  muselsl stream
    Terminal 2:  python3 muse_raw_bridge.py --csv session01.csv

Sends to two destinations:

    port 7001   /muse/eeg   5 floats: TP9, AF7, AF8, TP10, AUX
                -> muse_mtr_recorder.maxpat

    port 7000   /muse/eeg   4 floats: TP9, AF7, AF8, TP10   (--museport)
                -> Muse Port 1.3.x, which only unpacks four.

Rate note: LSL delivers 256 samples per second. That is a lot of events for
mtr, which stores every one. --osc-rate thins the OSC stream without touching
the CSV, so the recording in Max stays manageable while the CSV keeps
everything.

Requires: pylsl, python-osc
    pip install pylsl python-osc
"""

import argparse
import csv
import sys
import time

CHANNEL_NAMES = ["TP9", "AF7", "AF8", "TP10", "AUX"]
N_CHANNELS = 5

OSC_HOST = "127.0.0.1"
MTR_PORT = 7001          # the recorder patch
MUSEPORT_PORT = 7000     # Muse Port 1.3.x in Ableton

EEG_ADDRESS = "/muse/eeg"


def open_stream():
    from pylsl import StreamInlet, resolve_byprop

    print("Looking for Muse LSL stream (retrying every 2 s)...")
    inlet = None
    while inlet is None:
        streams = resolve_byprop("type", "EEG", timeout=2)
        if streams:
            inlet = StreamInlet(streams[0], max_chunklen=12)
            print("Stream found.")
        else:
            print("Still looking -- check that Terminal 1 says 'Streaming EEG...'")
            time.sleep(2)

    info = inlet.info()
    fs = info.nominal_srate() or 256.0
    n_ch = info.channel_count()
    print(f"Sample rate: {fs:g} Hz   Channels in stream: {n_ch}")

    if n_ch < N_CHANNELS:
        print(f"Warning: expected {N_CHANNELS} channels, got {n_ch}.")
        print("The fifth is Right AUX and is only present on some firmware.")
    return inlet, fs, n_ch


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--host", default=OSC_HOST)
    ap.add_argument("--port", type=int, default=MTR_PORT,
                    help=f"recorder patch port (default {MTR_PORT})")
    ap.add_argument("--museport", action="store_true",
                    help=f"also send 4 channels to Muse Port on {MUSEPORT_PORT}")
    ap.add_argument("--museport-port", type=int, default=MUSEPORT_PORT)
    ap.add_argument("--csv", metavar="FILE",
                    help="also write every sample to a CSV at full rate")
    ap.add_argument("--osc-rate", type=float, default=0.0,
                    help="cap OSC sends per second (0 = send everything). "
                         "Try 25 to keep mtr recordings small.")
    ap.add_argument("--scale", type=float, default=1.0,
                    help="divide values before sending (old script used 1000)")
    ap.add_argument("--seconds", type=float, default=0.0,
                    help="stop after this long (0 = run until Ctrl-C)")
    args = ap.parse_args()

    from pythonosc import udp_client

    mtr_client = udp_client.SimpleUDPClient(args.host, args.port)
    print(f"Sending {EEG_ADDRESS} with {N_CHANNELS} floats to {args.host}:{args.port}")

    muse_client = None
    if args.museport:
        muse_client = udp_client.SimpleUDPClient(args.host, args.museport_port)
        print(f"Also sending {EEG_ADDRESS} with 4 floats to "
              f"{args.host}:{args.museport_port} (Muse Port)")

    inlet, fs, n_ch = open_stream()
    use_ch = min(N_CHANNELS, n_ch)

    csv_file = csv_writer = None
    if args.csv:
        csv_file = open(args.csv, "w", newline="")
        csv_writer = csv.writer(csv_file)
        csv_writer.writerow(["lsl_timestamp"] + CHANNEL_NAMES[:use_ch])
        print(f"Writing CSV to {args.csv}")

    min_interval = 1.0 / args.osc_rate if args.osc_rate > 0 else 0.0
    last_send = 0.0
    started = time.time()
    n_samples = n_sent = 0

    print("Recording. Ctrl-C to stop.\n")
    try:
        while True:
            chunk, timestamps = inlet.pull_chunk(timeout=0.2, max_samples=64)
            for sample, ts in zip(chunk, timestamps):
                values = [float(sample[i]) / args.scale for i in range(use_ch)]
                n_samples += 1

                if csv_writer is not None:
                    csv_writer.writerow([f"{ts:.6f}"] + [f"{v:.4f}" for v in values])

                now = time.time()
                if now - last_send >= min_interval:
                    last_send = now
                    mtr_client.send_message(EEG_ADDRESS, values)
                    if muse_client is not None:
                        muse_client.send_message(EEG_ADDRESS, values[:4])
                    n_sent += 1

            elapsed = time.time() - started
            print(f"\r{elapsed:7.1f} s   samples {n_samples:>8}   "
                  f"OSC sent {n_sent:>8}", end="", flush=True)

            if args.seconds and elapsed >= args.seconds:
                break

    except KeyboardInterrupt:
        pass
    finally:
        if csv_file is not None:
            csv_file.close()
        elapsed = time.time() - started
        print(f"\n\nStopped after {elapsed:.1f} s")
        print(f"  samples received: {n_samples}"
              + (f"  ({n_samples/elapsed:.1f}/s)" if elapsed > 0 else ""))
        print(f"  OSC messages sent: {n_sent}")
        if args.csv:
            print(f"  CSV: {args.csv}")


if __name__ == "__main__":
    main()
