"""Prepare the selected mono 48 kHz recordings. Requires NumPy, SciPy,
soundfile and FFmpeg with libvorbis. There is no Python dependency at runtime.
"""

import argparse
import json
from pathlib import Path
import subprocess

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

RATE = 48000
MS = RATE // 1000
SLOT = RATE // 2
COUNT = 8


def level(x):
    return np.sqrt(np.mean(x * x))


def prepare(x, band):
    # Remove DC, handling rumble and excess top end before level matching.
    return sosfiltfilt(butter(3, band, 'bandpass', fs=RATE, output='sos'), x)


def match(x, target):
    # Only the highest peaks reach the soft knee. Leave headroom for the
    # transform codec and keep the body of the recording linear.
    y = x * (target / max(1.e-9, level(x)))
    a = np.abs(y)
    return np.where(a < .39, y, np.sign(y) * (.39 + .41 * np.tanh((a - .39) / .41)))


def contact(x, peak_ms):
    # Find the beginning of the marked contact, retaining the light initial
    # scuff even when the sole's main impact lands several frames later.
    segment = x[(peak_ms - 125) * MS:(peak_ms + 30) * MS]
    power = np.mean(segment.reshape(-1, MS) ** 2, axis=1)
    onset, = np.where(np.convolve(power, np.full(7, 1 / 7), 'same') > power.max() * .012)
    if len(onset) == 0:
        raise ValueError(f'No contact at {peak_ms} ms')
    start = peak_ms - 125 + int(onset[0]) - 16
    y = x[start * MS:start * MS + SLOT].copy()
    if len(y) != SLOT:
        raise ValueError(f'Short contact at {peak_ms} ms')
    y[:12 * MS] *= np.sin(np.linspace(0, np.pi / 2, 12 * MS)) ** 2
    # Leave space for short indoor reflections in the real-time mixer.
    y[235 * MS:430 * MS] *= np.cos(np.linspace(0, np.pi / 2, 195 * MS)) ** 2
    y[430 * MS:] = 0
    return match(y, .029)


def loop(x, bounds):
    start, end = bounds
    y = x[start * MS:end * MS].copy()
    # Join the ends with equal power. The last sample leads into the
    # sample after the original head, with no repeated frame.
    n = 1840 * MS
    phase = np.linspace(0, np.pi / 2, n)
    y[-n:] = y[-n:] * np.cos(phase) + y[:n] * np.sin(phase)
    return match(y[n:], .034)


def build(folder, output):
    sources = json.loads(Path(__file__).with_name('takes.json').read_text())['sources']
    output.mkdir(parents=True, exist_ok=True)
    for name, take in sources.items():
        wave, rate = sf.read(folder / (name + '.wav'))
        if rate != RATE or wave.ndim != 1 or not np.isfinite(wave).all():
            raise ValueError(f'Expected a finite mono {RATE} Hz recording for {name}')
        wave = prepare(wave, take['band_hz'])
        if 'contacts_ms' in take:
            if len(take['contacts_ms']) != COUNT:
                raise ValueError(f'Expected {COUNT} contacts for {name}')
            data = np.concatenate([contact(wave, t) for t in take['contacts_ms']])
        else:
            data = loop(wave, take['range_ms'])
        if level(data) < .018:
            raise ValueError(f'Quiet recording for {name}')
        dest = output / (name + '.ogg')
        subprocess.run(['ffmpeg', '-nostdin', '-loglevel', 'error', '-y',
                        '-f', 'f32le', '-ar', str(RATE), '-ac', '1', '-i', '-',
                        '-map_metadata', '-1', '-c:a', 'libvorbis', '-q:a', '8',
                        '-fflags', '+bitexact', '-flags:a', '+bitexact', str(dest)],
                       input=data.astype('<f4').tobytes(), check=True)
        decoded, rate = sf.read(dest)
        if len(decoded) != len(data) or rate != RATE or np.max(np.abs(decoded)) >= .999:
            raise ValueError(f'Check length or clipping in {dest}')
        print(f'{name:10} {len(decoded) / RATE:6.2f} s, peak {np.max(np.abs(decoded)):.3f}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    build(args.input, args.output)
