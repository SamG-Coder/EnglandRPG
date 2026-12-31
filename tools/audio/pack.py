"""Prepare the selected mono 48 kHz recordings: footsteps in equal slots, blows
in slots of their own length and steady sounds as loops. Requires NumPy, SciPy
and FFmpeg with libvorbis. There is no Python dependency at runtime.
"""

import argparse
import json
from pathlib import Path
import subprocess

import numpy as np
from scipy.signal import butter, sosfiltfilt

RATE = 48000
MS = RATE // 1000
SLOT = RATE // 2
COUNT = 8


def decode(path, channels):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-ac', str(channels), '-ar', str(RATE),
                          '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, '<f4').reshape(-1, channels).astype(float)
    if not len(x) or not np.isfinite(x).all():
        raise ValueError(f'Expected a finite recording in {path}')
    return x.T


def read(path):
    """One channel. Where the two of a take differ much, their sum would be hollow."""
    left, right = decode(path, 2)
    alike = np.corrcoef(left, right)[0, 1] if left.std() and right.std() else 1.
    return (left + right) / 2 if alike > .6 else left


def level(x):
    return np.sqrt(np.mean(x * x))


def loudest(x, ms=125):
    """The level of the loudest eighth of a second, as an ear takes a blow."""
    n = min(ms * MS, len(x))
    return np.sqrt(np.convolve(x * x, np.full(n, 1 / n), 'valid').max())


def prepare(x, band):
    # Remove DC, handling rumble and excess top end before level matching.
    return sosfiltfilt(butter(3, band, 'bandpass', fs=RATE, output='sos'), x)


def knee(y, start, top):
    # Only the highest peaks reach the soft knee. Leave headroom for the
    # transform codec and keep the body of the recording linear.
    a = np.abs(y)
    return np.where(a < start, y, np.sign(y) * (start + (top - start) * np.tanh((a - start) / (top - start))))


def match(x, target):
    return knee(x * (target / max(1.e-9, level(x))), .39, .80)


def contact(x, peak_ms):
    # Find the beginning of the marked contact, retaining the light initial
    # scuff even when the sole's main impact lands several frames later.
    first = max(0, peak_ms - 125)
    segment = x[first * MS:(peak_ms + 30) * MS]
    power = np.mean(segment.reshape(-1, MS) ** 2, axis=1)
    onset, = np.where(np.convolve(power, np.full(7, 1 / 7), 'same') > power.max() * .012)
    if len(onset) == 0:
        raise ValueError(f'No contact at {peak_ms} ms')
    start = max(0, first + int(onset[0]) - 16)
    y = x[start * MS:start * MS + SLOT].copy()
    if len(y) != SLOT:
        raise ValueError(f'Short contact at {peak_ms} ms')
    y[:12 * MS] *= np.sin(np.linspace(0, np.pi / 2, 12 * MS)) ** 2
    # Leave space for short indoor reflections in the real-time mixer.
    y[235 * MS:430 * MS] *= np.cos(np.linspace(0, np.pi / 2, 195 * MS)) ** 2
    y[430 * MS:] = 0
    return match(y, .029)


def blows(x, take):
    """Slots that begin right before each blow. They keep how they differ."""
    slot, lead = take['slot_ms'] * MS, 3 * MS
    out = []
    for begins in take['begins_ms']:
        start = max(0, begins * MS - lead)
        y = np.zeros(slot)
        heard = x[start:start + slot]
        y[:len(heard)] = heard
        y[:lead] *= np.linspace(0, 1, lead)
        tail = int(slot * .35)
        y[-tail:] *= np.cos(np.linspace(0, np.pi / 2, tail)) ** 2
        out.append(y)
    middle = np.median([loudest(y) for y in out])
    # No take is more than 3 dB away from the middle one.
    out = [y * np.clip(loudest(y) / middle, .71, 1.41) / loudest(y) for y in out]
    return knee(np.concatenate(out) * take['loudness'], .62, .92)


def calls(x, take):
    """Single sounds where they lie in the take, each as loud as the others, with
    silence between them."""
    out = np.zeros(take['takes_ms'][-1][1] * MS + 4800)
    for a, b in take['takes_ms']:
        y = x[max(0, a) * MS:b * MS].copy()
        head, tail = 12 * MS, min(len(y) // 4, 400 * MS)
        y[:head] *= np.linspace(0, 1, head)
        y[-tail:] *= np.cos(np.linspace(0, np.pi / 2, tail)) ** 2
        y *= take['loudness'] / max(loudest(y), 1e-6)
        out[max(0, a) * MS:max(0, a) * MS + len(y)] = y
    return knee(out, .62, .92)


def even(y, seconds):
    """Take out how it slowly swells and fades, and keep how it flutters. The
    end leads into the beginning."""
    hz = np.fft.rfftfreq(len(y), 1 / RATE)
    slow = np.exp(-2 * (np.pi * hz * seconds) ** 2)
    power = np.fft.irfft(np.fft.rfft(y * y) * slow, len(y))
    return y * np.sqrt(np.mean(y * y) / np.maximum(power, 1.e-3 * power.max()))


def loop(x, take):
    start, end = take['range_ms']
    y = x[start * MS:end * MS].copy()
    # Join the ends with equal power. The last sample leads into the
    # sample after the original head, with no repeated frame.
    n = 1840 * MS
    phase = np.linspace(0, np.pi / 2, n)
    y[-n:] = y[-n:] * np.cos(phase) + y[:n] * np.sin(phase)
    y = y[n:]
    # Single drops are far louder than all of it together.
    return match(even(y, take['even_s']) if 'even_s' in take else y, take.get('level', .034))


def music(folder, name, take):
    """Both channels, as loud as every other piece. A piece that goes round leads
    into its beginning."""
    x = np.stack([prepare(c, [30, 18000]) for c in decode(folder / (name + '.wav'), 2)])
    if 'join_ms' in take:
        n = take['join_ms'] * MS
        phase = np.linspace(0, np.pi / 2, n)
        x[:, -n:] = x[:, -n:] * np.cos(phase) + x[:, :n] * np.sin(phase)
        x = x[:, n:]
    return knee(x * (.056 / level(x)), .55, .90)


def cut(x, take):
    x = prepare(x, take['band_hz'])
    if 'contacts_ms' in take:
        if len(take['contacts_ms']) != COUNT:
            raise ValueError(f'Expected {COUNT} contacts')
        return np.concatenate([contact(x, t) for t in take['contacts_ms']])
    if 'takes_ms' in take:
        return calls(x, take)
    return blows(x, take) if 'begins_ms' in take else loop(x, take)


def write(data, dest, quality=8):
    # It takes the place of the old one when it has been looked at.
    fresh = dest.with_suffix('.part.ogg')
    channels = len(data) if data.ndim > 1 else 1
    subprocess.run(['ffmpeg', '-nostdin', '-loglevel', 'error', '-y',
                    '-f', 'f32le', '-ar', str(RATE), '-ac', str(channels), '-i', '-',
                    '-map_metadata', '-1', '-c:a', 'libvorbis', '-q:a', str(quality),
                    '-fflags', '+bitexact', '-flags:a', '+bitexact', str(fresh)],
                   input=data.T.astype('<f4').tobytes(), check=True)
    decoded = decode(fresh, channels).T.squeeze()
    if abs(len(decoded) - data.shape[-1]) > 1024 or np.max(np.abs(decoded)) >= .999:
        raise ValueError(f'Check length or clipping in {fresh}')
    fresh.replace(dest)
    print(f'{dest.stem:13} {len(decoded) / RATE:6.2f} s, peak {np.max(np.abs(decoded)):.3f}')


def build(folder, output, only):
    makers = json.loads(Path(__file__).with_name('takes.json').read_text(encoding='utf-8'))
    sources = {name: (take, maker) for maker in makers.values() for name, take in maker['sources'].items()}
    for name in only or sources:
        take, maker = sources[name]
        dest = output / maker.get('folder', '') / (name + '.ogg')
        dest.parent.mkdir(parents=True, exist_ok=True)
        if 'music' in take:
            data = music(folder, name, take)
        else:
            data = cut(read(folder / (name + '.wav')), take)
        write(data, dest, maker.get('quality', 8))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--only', nargs='+')
    args = parser.parse_args()
    build(args.input, args.output, args.only)
