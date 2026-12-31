#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
"""Measure dark-frame noise, FPN, and scene SNR across PAL 1080p 100p presets.

Each clip is auto-labeled from pix_fmt and RTMD e518 (stock, 10bit, hq8, hq10).
Values are in 10-bit limited-range codes (8-bit codes multiplied by 4).

    python analyze_2x2.py clip1.MP4 clip2.MP4 ...
"""
import collections
import glob
import json
import subprocess as sp
import sys
from pathlib import Path

import numpy as np

W, H = 1920, 1080
PRESETS = ('stock', '10bit', 'hq8', 'hq10')
PRESET = {
    (6503, 'yuv420p'): 'stock',
    (6503, 'yuv422p10le'): '10bit',
    (8925, 'yuv420p'): 'hq8',
    (8925, 'yuv422p10le'): 'hq10',
}
EXPOSURE_TAGS = ('8108', '8109', '810a', '810b', '810c')
SNR_LEVELS = (96, 160, 256, 400, 600, 800)
SHAKE_LIMIT = 1.0


def probe(clip, *args):
    return json.loads(sp.check_output(['ffprobe', '-v', 'error', *args, '-of', 'json', clip]))


def rtmd(clip):
    """Most common readout time (RTMD e518, microseconds) and exposure tag values."""
    meta = next((s for s in probe(clip, '-show_streams')['streams'] if s.get('codec_tag_string') == 'rtmd'), None)
    if meta is None:
        return None, {}
    sizes = [int(p['size']) for p in probe(clip, '-select_streams', str(meta['index']), '-show_entries', 'packet=size')['packets']]
    readout, exposure = collections.Counter(), {t: set() for t in EXPOSURE_TAGS}
    cmd = ['ffmpeg', '-nostdin', '-v', 'error', '-i', clip, '-map', '0:%d' % meta['index'], '-c', 'copy', '-f', 'data', '-']
    with sp.Popen(cmd, stdout=sp.PIPE) as p:
        for n in sizes:
            d = p.stdout.read(n)
            k = d.find(bytes.fromhex('e5180004'))
            if k >= 0:
                readout[int.from_bytes(d[k + 4:k + 8], 'big')] += 1
            for tag in EXPOSURE_TAGS:
                k = d.find(bytes.fromhex(tag))
                while k >= 0:
                    size = int.from_bytes(d[k + 2:k + 4], 'big')
                    if 0 < size <= 8 and k + 4 + size <= len(d):
                        exposure[tag].add(d[k + 4:k + 4 + size].hex())
                        break
                    k = d.find(bytes.fromhex(tag), k + 1)
        p.stdout.read()
    return (readout.most_common(1)[0][0] if readout else None), {t: sorted(v) for t, v in exposure.items() if v}


def frames(clip, fmt, start=0, count=None):
    """Yield (Y, Cb, Cr) per frame as 10-bit codes."""
    eight = fmt == 'yuv420p'
    size = W * H * 3 // 2 if eight else W * H * 4
    chroma = (H // 2, W // 2) if eight else (H, W // 2)
    c = chroma[0] * chroma[1]
    select = ['-vf', 'select=gte(n\\,%d)' % start] if start else []
    limit = ['-frames:v', str(count)] if count else []
    cmd = ['ffmpeg', '-nostdin', '-v', 'error', '-i', clip, '-map', '0:v:0', *select, '-fps_mode', 'passthrough', *limit,
           '-pix_fmt', fmt, '-f', 'rawvideo', '-']
    with sp.Popen(cmd, stdout=sp.PIPE) as p:
        while len(raw := p.stdout.read(size)) == size:
            a = np.frombuffer(raw, 'u1').astype(np.uint16) * 4 if eight else np.frombuffer(raw, '<u2')
            yield a[:W * H].reshape(H, W), a[W * H:W * H + c].reshape(chroma), a[W * H + c:].reshape(chroma)


def accumulate(clip, fmt, first, last):
    """Per-pixel mean and frame-difference variance over frames [first, last), plus Y histogram and shake."""
    total, diff2 = np.zeros((H, W)), np.zeros((H, W))
    hist = np.zeros(1024, np.int64)
    cb_cr, shake = [], []
    prev = prev_blocks = None
    n = 0
    for y, cb, cr in frames(clip, fmt, first, last - first):
        f = y.astype(np.float64)
        blocks = f.reshape(H // 8, 8, W // 8, 8).mean(axis=(1, 3))
        if prev is not None:
            diff2 += np.square(f - prev)
            shake.append(np.abs(blocks - prev_blocks).mean())
        total += f
        hist += np.bincount(y.ravel(), minlength=1024)[:1024]
        cb_cr.append((cb.mean(), cr.mean()))
        prev, prev_blocks, n = f, blocks, n + 1
    return total / n, diff2 / (2 * (n - 1)), hist, np.mean(cb_cr, axis=0), float(np.mean(shake))


def segment(means):
    """Return (dark, scene) frame ranges from per-frame mean luma."""
    m = np.asarray(means)
    lo, hi = np.percentile(m, 2), np.percentile(m, 98)
    if hi - lo < 20:
        return ((10, len(m) - 10), None) if lo < 90 else (None, (50, len(m) - 50))
    bright = np.flatnonzero(m > (lo + hi) / 2)
    cut, last = int(bright[0]), int(bright[-1])
    dark = (10, cut - 30) if cut >= 70 else None
    scene = (cut + 150, last - 50) if last - cut >= 300 else None
    return dark, scene


def analyze(clip):
    v = next(s for s in probe(clip, '-show_streams')['streams'] if s['codec_type'] == 'video')
    fmt = v['pix_fmt']
    if (v['width'], v['height'], v['avg_frame_rate']) != (W, H, '100/1') or fmt not in ('yuv420p', 'yuv422p10le'):
        raise SystemExit('%s: expected 1920x1080 100p yuv420p or yuv422p10le' % clip)
    readout, exposure = rtmd(clip)
    out = dict(file=Path(clip).name, pix_fmt=fmt, readout_us=readout, preset=PRESET.get((readout, fmt), '?'), exposure=exposure)
    dark_frames, scene_frames = segment([y[::4, ::4].mean() for y, _, _ in frames(clip, fmt)])
    black = 64.0
    if dark_frames:
        m, var, _, cb_cr, _ = accumulate(clip, fmt, *dark_frames)
        black = float(m.mean())
        out['dark'] = dict(frames=dark_frames, black_mean=round(black, 3), temporal_rms=round(float(np.sqrt(var.mean())), 3),
                           fpn_pixel=round(float(m.std()), 3), fpn_row=round(float(m.mean(axis=1).std()), 3),
                           fpn_col=round(float(m.mean(axis=0).std()), 3), cb_cr_mean=[round(float(x), 2) for x in cb_cr])
    if scene_frames:
        m, var, hist, _, shake = accumulate(clip, fmt, *scene_frames)
        edges = np.arange(64, 944, 16)
        idx = np.digitize(m.ravel(), edges)
        count = np.bincount(idx, minlength=len(edges) + 1)
        noise = np.sqrt(np.bincount(idx, var.ravel(), minlength=len(edges) + 1) / np.maximum(count, 1))
        curve = [(int(edges[i - 1]) + 8, float(noise[i])) for i in range(1, len(edges)) if count[i] >= 2000]
        snr = {}
        for level in SNR_LEVELS:
            near = [(y, s) for y, s in curve if abs(y - level) <= 24]
            if near:
                s = np.interp(level, *zip(*near))
                snr[level] = dict(noise=round(float(s), 3), snr=round((level - black) / s, 2))
        out['scene'] = dict(frames=scene_frames, shake=round(shake, 3), clipped_pct=round(100 * float(hist[940:].sum() / hist.sum()), 3),
                            unused_codes_64_191=int((hist[64:192] == 0).sum()), at_level=snr,
                            noise_curve=[[y, round(s, 3)] for y, s in curve])
    return out


def scene_snr(row, level):
    scene = row.get('scene')
    if not scene or scene['shake'] > SHAKE_LIMIT:
        return None
    return scene['at_level'].get(level, {}).get('snr')


def dark(key):
    return lambda row: row.get('dark', {}).get(key)


def table(rows):
    by = collections.defaultdict(list)
    for r in rows:
        by[r['preset']].append(r)
    metrics = [('dark temporal RMS', dark('temporal_rms')), ('dark pixel FPN', dark('fpn_pixel')),
               ('dark column FPN', dark('fpn_col')), ('black mean', dark('black_mean'))]
    metrics += [('SNR at Y%d' % level, lambda row, level=level: scene_snr(row, level)) for level in SNR_LEVELS]
    print('\n%-20s' % 'metric' + ''.join('%14s' % ('%s (n=%d)' % (p, len(by[p]))) for p in PRESETS)
          + '%11s%11s%11s' % ('readout', 'encode', 'interact'))
    for name, get in metrics:
        cell = {}
        for p in PRESETS:
            values = [x for x in map(get, by[p]) if x is not None]
            cell[p] = (np.mean(values), (max(values) - min(values)) / 2 if len(values) > 1 else None) if values else None
        line = '%-20s' % name + ''.join('%14s' % ('-' if c is None else '%.3f' % c[0] + ('' if c[1] is None else '+-%.3f' % c[1]))
                                        for c in cell.values())
        if all(cell.values()):
            a, b, c, d = (cell[p][0] for p in PRESETS)
            line += '%+11.3f%+11.3f%+11.3f' % ((c + d - a - b) / 2, (b + d - a - c) / 2, (a + d - b - c) / 2)
        print(line)
    if len({json.dumps(r['exposure'], sort_keys=True) for r in rows}) > 1:
        print('\nExposure tags differ between clips:')
        for r in rows:
            print('  ', r['file'], r['exposure'])
    moved = [r['file'] for r in rows if r.get('scene', {}).get('shake', 0) > SHAKE_LIMIT]
    if moved:
        print('Skipped scene SNR (camera movement):', ' '.join(moved))


if __name__ == '__main__':
    clips = sorted(f for arg in sys.argv[1:] for f in (glob.glob(arg) or [arg]))
    if not clips:
        raise SystemExit(__doc__)
    rows = []
    for clip in clips:
        rows.append(analyze(clip))
        print(json.dumps(rows[-1]), flush=True)
    table(rows)
