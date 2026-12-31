#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
"""Verify continuous-motion cadence (adjacent-frame luma MAD) and PTS regularity on a recorded clip.

Measures frame-to-frame luma MAD on a 384x256 downsampled grayscale stream to detect frame holds
that pass standard ffmpeg decode, frame hash, PTS, and RTMD e518 checks.
"""
import argparse
import json
import subprocess
from pathlib import Path


def probe_video(path: Path) -> dict:
    cmd = [
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate,nb_frames,bit_rate,codec_name,pix_fmt",
        "-of", "json", str(path),
    ]
    return json.loads(subprocess.check_output(cmd, text=True))["streams"][0]


def check_pts(path: Path):
    cmd = [
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "packet=pts", "-of", "csv=p=0", str(path),
    ]
    pts = [int(x) for x in subprocess.check_output(cmd, text=True).splitlines() if x.strip()]
    diffs = [b - a for a, b in zip(pts, pts[1:])]
    return len(pts), sorted(set(diffs))


def measure_mad(path: Path, threshold: float):
    w, h = 384, 256
    frame_bytes = w * h
    cmd = [
        "ffmpeg", "-v", "error", "-i", str(path),
        "-vf", f"scale={w}:{h}:flags=area,format=gray",
        "-f", "rawvideo", "-",
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    prev = None
    mads = []
    try:
        while len(buf := proc.stdout.read(frame_bytes)) == frame_bytes:
            if prev is not None:
                mads.append(sum(abs(a - b) for a, b in zip(buf, prev)) / frame_bytes)
            prev = buf
    finally:
        proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg exited with {proc.returncode}")
    low = [i + 1 for i, m in enumerate(mads) if m < threshold]
    return mads, low


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("clip", type=Path, help="recorded .MP4 clip (continuous pan/motion)")
    ap.add_argument("--mad-threshold", type=float, default=0.2,
                    help="adjacent-frame luma MAD below which a pair is counted as a hold (default: 0.2)")
    args = ap.parse_args()

    info = probe_video(args.clip)
    n_pts, pts_diffs = check_pts(args.clip)
    mads, low = measure_mad(args.clip, args.mad_threshold)

    pct = (100.0 * len(low) / len(mads)) if mads else 0.0
    print(f"Clip: {args.clip.name}")
    print(f"  Stream: {info['width']}x{info['height']} @ {info['r_frame_rate']} "
          f"({info['codec_name']} {info['pix_fmt']})")
    print(f"  PTS: {n_pts} packets, unique intervals={pts_diffs}")
    print(f"  Motion MAD (< {args.mad_threshold}): {len(low)} / {len(mads)} pairs ({pct:.1f}%)")
    if low:
        print(f"  First 10 low-MAD frames: {low[:10]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
