#!/usr/bin/env python3
"""
Entropy Beatbox
---------------
A drum machine that doesn't repeat itself. Ever.
The swing breathes. The groove is emergent. Chaos finds the pocket.

Usage:
    python entropy_beatbox.py [options]

Examples:
    python entropy_beatbox.py
    python entropy_beatbox.py --bpm 90 --volume 0.2
    python entropy_beatbox.py --bpm 140 --swing 0.3 --kick-freq 60 --snare-freq 200 --hat-freq 2000
"""

import argparse
import numpy as np
import sounddevice as sd
import os
import time


# ---------------------------------------------------------------------------
# CLI Arguments
# ---------------------------------------------------------------------------

def parse_args():
    parser = argparse.ArgumentParser(
        description="Entropy Beatbox — a living, breathing drum machine powered by randomness."
    )
    parser.add_argument(
        "--bpm", type=float, default=110.0,
        help="Tempo in beats per minute (default: 110)"
    )
    parser.add_argument(
        "--volume", type=float, default=0.12,
        help="Master volume, 0.0 to 1.0 (default: 0.12)"
    )
    parser.add_argument(
        "--swing", type=float, default=0.15,
        help="Max swing delay as a fraction of a tick, 0.0 to 0.5 (default: 0.15)"
    )
    parser.add_argument(
        "--swing-rate", type=float, default=0.2,
        help="How fast the swing breathes, in Hz (default: 0.2 — full cycle every ~10s)"
    )
    parser.add_argument(
        "--kick-freq", type=float, default=55.0,
        help="Kick drum base frequency in Hz (default: 55)"
    )
    parser.add_argument(
        "--snare-freq", type=float, default=220.0,
        help="Snare base frequency in Hz (default: 220)"
    )
    parser.add_argument(
        "--hat-freq", type=float, default=1500.0,
        help="Hi-hat base frequency in Hz (default: 1500)"
    )
    parser.add_argument(
        "--sample-rate", type=int, default=44100,
        help="Audio sample rate in Hz (default: 44100)"
    )
    return parser.parse_args()


# ---------------------------------------------------------------------------
# Core Engine
# ---------------------------------------------------------------------------

def get_noise_table(size: int) -> np.ndarray:
    """Generate a noise wavetable from OS entropy."""
    return (np.frombuffer(os.urandom(size), dtype=np.uint8).astype(np.float32) / 127.5) - 1.0


def build_engine(args):
    """Return a configured audio callback and shared state dict."""

    SAMPLE_RATE = args.sample_rate
    MAX_VOLUME  = np.clip(args.volume, 0.0, 1.0)
    BPM         = args.bpm
    TICK_RATE   = (BPM / 60) * 4          # 16th notes per second
    MAX_SWING   = np.clip(args.swing, 0.0, 0.5)
    SWING_RATE  = args.swing_rate
    FREQS       = {
        'kick':  args.kick_freq,
        'snare': args.snare_freq,
        'hat':   args.hat_freq,
    }

    tables = {
        'kick':  get_noise_table(1024),
        'snare': get_noise_table(512),
        'hat':   get_noise_table(128),
    }

    state = {
        'index':      0.0,
        'last_tick':  -1,
        'active_inst': 'hat',
        'env':         0.0,
    }

    def callback(outdata, frames, time_info, status):
        now = time.time()

        # Swing intensity breathes on a slow sine wave
        swing_intensity = (np.sin(now * SWING_RATE * 2 * np.pi) + 1) / 2  # 0.0 → 1.0
        swing_delay     = MAX_SWING * swing_intensity

        raw_time     = now * TICK_RATE
        current_tick = int(raw_time)
        is_offbeat   = current_tick % 2 == 1

        adjusted_time = raw_time - (swing_delay if is_offbeat else 0)
        adjusted_tick = int(adjusted_time)

        if adjusted_tick != state['last_tick']:
            state['last_tick'] = adjusted_tick

            # Entropy picks the instrument
            choice = ord(os.urandom(1)) % 10
            if choice < 4:
                state['active_inst'] = 'kick'
            elif choice < 7:
                state['active_inst'] = 'hat'
            else:
                state['active_inst'] = 'snare'

            state['index'] = 0.0

        elapsed     = adjusted_time % 1.0
        state['env'] = max(0.0, 1.0 - (elapsed * 5))

        inst  = state['active_inst']
        freq  = FREQS[inst]
        table = tables[inst]
        step  = freq * len(table) / SAMPLE_RATE

        for i in range(frames):
            outdata[i] = table[int(state['index']) % len(table)] * MAX_VOLUME * state['env']
            state['index'] += step

    return callback


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------

def main():
    args = parse_args()

    print("\n🎲  E N T R O P Y   B E A T B O X")
    print("─" * 40)
    print(f"  BPM          : {args.bpm}")
    print(f"  Volume       : {args.volume}")
    print(f"  Max Swing    : {args.swing * 100:.0f}%  (breathing at {args.swing_rate} Hz)")
    print(f"  Kick / Snare / Hat : {args.kick_freq} Hz / {args.snare_freq} Hz / {args.hat_freq} Hz")
    print("─" * 40)
    print("  This is what entropy sounds like when it finds the pocket.")
    print("  Ctrl+C to stop.\n")

    callback = build_engine(args)

    with sd.OutputStream(channels=1, callback=callback, samplerate=args.sample_rate):
        while True:
            sd.sleep(1000)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n🎲  The pocket closes. The entropy remains.\n")
