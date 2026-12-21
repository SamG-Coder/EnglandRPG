"""Repeating relief for cloth and hide, drawn from yarns, fibres and creases.

Lengths are millimetres of real material. Every field wraps at all four
edges. Nothing here is lit. Only the light lost inside the relief itself is
kept in the colour, because a path cannot enter a hollow it never sees.
"""

import struct

import numpy as np
from mesh import unit
from scipy import fft
from scipy.spatial import cKDTree


def smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _frequencies(side):
    return (
        fft.fftfreq(side).astype("f")[:, None],
        fft.rfftfreq(side).astype("f")[None],
    )


def _low(spectrum, side, sizes, angle=0.0):
    """Gaussian low pass. Two sizes draw the kernel out along `angle`."""
    v, u = _frequencies(side)
    if np.ndim(sizes) == 0:
        power = sizes**2 * (u * u + v * v)
    else:
        c, s = np.cos(angle), np.sin(angle)
        power = (sizes[0] * (c * u + s * v)) ** 2 + (sizes[1] * (c * v - s * u)) ** 2
    kernel = np.exp(-2.0 * np.pi**2 * power).astype("f")
    return fft.irfft2(spectrum * kernel, s=(side, side), workers=-1)


class Tile:
    """A square repeat with its own random stream."""

    def __init__(self, seed, side, length):
        self.rng = np.random.default_rng(seed)
        self.side = side
        self.texel = length / side

    def positions(self):
        return (np.arange(self.side, dtype="f") + 0.5) / self.side

    def blur(self, field, *sizes):
        spectrum = fft.rfft2(field, workers=-1)
        result = [_low(spectrum, self.side, s / self.texel) for s in sizes]
        return result if len(sizes) > 1 else result[0]

    def noise(self, size, angle=0.0):
        """Unit noise with a feature size, or a (length, width) along `angle`."""
        white = self.rng.standard_normal((self.side, self.side), dtype="f")
        size = np.asarray(size) / self.texel
        field = _low(fft.rfft2(white, workers=-1), self.side, size, angle)
        return (field - field.mean()) / field.std()

    def strands(self, count, length, curl, angle=None, spread=0.0, tone=None):
        """Cover and tone of separate curved fibres scattered over the tile."""
        rng, side = self.rng, self.side
        steps = max(4, round(length / self.texel * 1.5))
        span = length / self.texel * rng.lognormal(0.0, 0.45, count).clip(0.3, 2.6)
        heading = rng.uniform(0.0, 2.0 * np.pi, count)
        if angle is not None:
            heading = angle + rng.normal(0.0, spread, count)
        t = np.linspace(-0.5, 0.5, steps, dtype="f")
        a, b, phase = rng.normal(size=(3, count, 1)).astype("f")
        way = heading.astype("f")[:, None] + curl * (a * t + b * np.sin(7.9 * t + 6.3 * phase))
        step = (span / steps).astype("f")[:, None]
        x = rng.uniform(0.0, side, (count, 1)).astype("f") + np.cumsum(np.cos(way), 1) * step
        y = rng.uniform(0.0, side, (count, 1)).astype("f") + np.cumsum(np.sin(way), 1) * step
        value = rng.standard_normal(count) if tone is None else tone(rng, count)
        # Both ends taper into the cloth instead of stopping dead.
        weight = np.minimum(1.0, 5.0 * (0.5 - abs(t)))[None] * step
        cover = self.splat(x, y, np.broadcast_to(weight, x.shape))
        paint = self.splat(x, y, weight * value[:, None].astype("f"))
        return cover, paint / np.maximum(cover, 1.0e-4)

    def splat(self, x, y, weight, size=None):
        """Drop samples between texels, then give every mark the same soft width."""
        side = self.side
        i, j = np.floor(x).astype(int), np.floor(y).astype(int)
        u, v = x - i, y - j
        field = np.zeros(side * side)
        for a, b, w in (
            (0, 0, (1.0 - u) * (1.0 - v)),
            (1, 0, u * (1.0 - v)),
            (0, 1, (1.0 - u) * v),
            (1, 1, u * v),
        ):
            at = ((j + b) % side) * side + (i + a) % side
            field += np.bincount(at.ravel(), (w * weight).ravel(), side * side)
        field = field.reshape(side, side).astype("f")
        return self.blur(field, 0.5 * self.texel if size is None else size)

    def dots(self, count, size):
        """Separate round pits or grains, one unit deep where they do not meet."""
        x, y = self.rng.uniform(0.0, self.side, (2, count))
        weight = 2.0 * np.pi * (size / self.texel) ** 2 * self.rng.uniform(0.4, 1.0, count)
        return np.clip(self.splat(x, y, weight, size), 0.0, 1.0)

    def cells(self, size, warp=0.45):
        """How far each point stands inside its own cell, zero at the boundary."""
        n = max(2, round(self.side * self.texel / size))
        grid = np.stack(np.meshgrid(np.arange(n), np.arange(n)), -1).reshape(-1, 2)
        sites = (grid + 0.5 + self.rng.uniform(-0.46, 0.46, grid.shape)) % n
        x = self.positions() * n
        point = np.stack(np.meshgrid(x, x), -1)
        # Bend the straight borders of the cells at two smaller scales.
        for scale in (1.3, 0.45):
            bend = np.stack([self.noise(scale * size), self.noise(scale * size)], -1)
            point = point + 0.5 * warp * scale * bend
        near, _ = cKDTree(sites, boxsize=n).query(point % n, k=2, workers=-1)
        return (near[..., 1] - near[..., 0]).astype("f")

    def openness(self, height, *scales):
        """Share of the sky seen from each point of the relief."""
        shut = sum(
            gain * np.maximum(mean - height, 0.0) / size
            for (size, gain), mean in zip(
                scales, self.blur(height, *(size for size, _ in scales)), strict=True
            )
        )
        return np.exp(-shut)

    def along(self, count, size):
        """Unit histories down each of `count` separate yarns."""
        white = self.rng.standard_normal((count, self.side), dtype="f")
        k = fft.rfftfreq(self.side).astype("f") * (size / self.texel)
        line = fft.irfft(fft.rfft(white, axis=1) * np.exp(-2.0 * np.pi**2 * k * k), self.side)
        return line / line.std()

    def yarns(self, pattern, *, half, thick, crimp, uneven, slub=0.0, lots=0.0, sway=0.08):
        """Yarns running down the tile, passing over and under each pick.

        `pattern` is +1 where yarn i lies over pick j and -1 where it dives.
        Returns the height of the nearest surface, how far across its yarn it
        lies, and the yarn's own shade.
        """
        count, picks = pattern.shape
        width = np.exp(uneven * (0.085 * self.along(count, 5.0) + 0.10 * self.along(count, 1.1)))
        # A hand spinner feeds in a thick lump now and then.
        width *= 1.0 + slub * np.maximum(self.along(count, 3.0) - 2.15, 0.0)
        drift = sway * (0.6 * self.along(count, 8.0) + 0.55 * self.along(count, 2.0))
        shade = lots * self.rng.standard_normal((count, 1)).clip(-2.2, 2.2).astype("f")
        shade = shade + 0.6 * lots * (self.along(count, 11.0) + self.along(count, 2.6))
        y = self.positions() * picks - 0.5
        j = np.floor(y).astype(int)
        w = smooth(y - j)
        rise = pattern[:, j % picks] * (1.0 - w) + pattern[:, (j + 1) % picks] * w
        base = crimp * rise
        body = thick * width**0.6
        x = self.positions() * count
        shape = (self.side, self.side)
        top = np.full(shape, -9.0, "f")
        across, tone = np.zeros(shape, "f"), np.zeros(shape, "f")
        for k in (-1, 0, 1):
            cell = np.floor(x).astype(int) + k
            i = cell % count
            r = ((x - cell - 0.5)[:, None] - drift[i]) / (half * width[i])
            arch = np.sqrt(np.maximum(0.0, 1.0 - r * r))
            h = np.where(arch > 0.0, base[i] + body[i] * arch, -9.0)
            pick = h > top
            top[pick], across[pick], tone[pick] = h[pick], r[pick], shade[i][pick]
        return top.T, across.T, tone.T


def reflect(dye, view):
    """Colour returned from a hollow once light has bounced between its walls."""
    return view / (1.0 - dye * (1.0 - view))


def halve(field):
    h, w = field.shape[0] // 2, field.shape[1] // 2
    return field.reshape(h, 2, w, 2, *field.shape[2:]).mean((1, 3))


def level(colour, mean, tile_side, width):
    """Keep the approved shade and remove any patch that would show the repeat."""
    v, u = _frequencies(tile_side)
    kernel = np.exp(-2.0 * np.pi**2 * width**2 * (u * u + v * v)).astype("f")
    broad = np.stack(
        [
            fft.irfft2(fft.rfft2(c, workers=-1) * kernel, s=(tile_side, tile_side), workers=-1)
            for c in np.moveaxis(colour, -1, 0)
        ],
        -1,
    )
    colour = colour / broad
    return colour * mean / colour.mean((0, 1))


def write(target, height, colour, roughness, texel, *, mode="wb"):
    """Linear colour, relief in mm and roughness to the native local map."""
    slope = [(np.roll(height, 1, k) - np.roll(height, -1, k)) / (2.0 * texel) for k in (1, 0)]
    normal = unit(np.stack([*slope, np.ones_like(height)], axis=-1))
    paint = np.clip(colour, 0.01, 1.0)
    paint = np.rint(255.0 * (1.055 * paint ** (1.0 / 2.4) - 0.055))
    h, w = height.shape
    planes = np.full((3, h, w, 4), 255, np.uint8)
    planes[0, :, :, :3] = paint if paint.ndim == 3 else paint[..., None]
    planes[1, :, :, :3] = np.rint(127.5 * (1.0 + normal))
    planes[2, :, :, 1] = np.rint(255.0 * np.clip(roughness, 0.0, 1.0))
    planes[2, :, :, 2] = 0
    with target.open(mode) as f:
        f.write(struct.pack("<2I", w, h))
        planes.tofile(f)
