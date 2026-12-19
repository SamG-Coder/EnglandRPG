"""Separate timber perimeters and end grain on the frozen aperture topology."""

from dataclasses import dataclass
import struct

import numpy as np

from grain_finish import daub, linen
from grain_surface import BOARD, FRAME, LEAF, surface


# Section numbers refer to the generator's contiguous stock, including pegs.
# No texture should cross a boundary into the static straps or moving iron.
SELECT = {
    "Opening": (0, 1, 2, 3, 8, 9, 10, 11, 12, 13, 14),
    "Shutter": (0, 1, 2, 3, 22),
    "Working board": (0, 1, 3, 5, 6, 7, 9, 11, 12, 13, 14),
    "Frame": (0, 1, 2, 3, 4),
    "Upright": (0, 1, 2),
    "Roof": (0, 3, 6, 7, 8, 11, 14, 15, 16, 17, 18, 19, 22, 25, 28, 31, 34,
             37, 40, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59)
}


def array(collection, prop, width=1, dtype=np.int32):
    values = np.empty((len(collection), width), dtype)
    collection.foreach_get(prop, values.ravel())
    return values[:, 0] if width == 1 else values


@dataclass
class Piece:
    kind: str
    number: int
    first: int
    face: int
    section: tuple
    along: np.ndarray

    @property
    def around(self):
        return self.section[0]

    @property
    def length(self):
        return self.along[-1]


def timber_sections(obj, key):
    """Recover the actual section and arclength, including the curved blades."""
    me = obj.data
    me.calc_loop_triangles()
    p = array(me.vertices, 'co', 3, np.float32).astype(float)
    triangles = array(me.loop_triangles, 'vertices', 3)
    delta = np.zeros(len(p), dtype=np.int64)
    np.add.at(delta, triangles.min(1), 1)
    np.add.at(delta, triangles.max(1), -1)
    ends = np.flatnonzero(delta.cumsum() == 0)+1
    points = array(me.loops, 'vertex_index')
    starts = array(me.polygons, 'loop_start')
    # Islands and their face runs stay in original generating order.
    face_starts = np.searchsorted(np.maximum.accumulate(points[starts]), np.r_[0, ends])
    for i in SELECT[key]:
        first = ends[i-1] if i else 0
        face = face_starts[i]
        perimeter = me.polygons[face].vertices[-1]-first
        count = ends[i]-first-2
        if perimeter < 4 or count % perimeter:
            raise ValueError(f"Stock layout changed for {key} {i}")
        rings = p[first:ends[i]-2].reshape(-1, perimeter, 3)
        if face_starts[i+1]-face != (len(rings)+1)*perimeter:
            raise ValueError("Expected a capped perimeter strip")
        centres = rings.mean(1)
        axis = centres[-1]-centres[0]
        axis /= np.linalg.norm(axis)
        u = rings[0, 1]-rings[0, 0]
        u /= np.linalg.norm(u)
        cross = np.stack([u, np.cross(axis, u)], axis=1)
        xy = (rings[0]-centres[0]) @ cross
        xy = np.vstack([xy, xy[0]])
        around = np.r_[0., np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
        along = np.r_[0., np.cumsum(np.linalg.norm(np.diff(centres, axis=0), axis=1))]
        if np.any(np.diff(along) <= 0.) or np.any(np.diff(around) <= 0.):
            raise ValueError("Non-positive stock interval")
        yield Piece(key, i, first, face, (around, xy), along)


@dataclass
class Patch:
    atlas: object
    base: np.ndarray
    extent: np.ndarray
    length: float

    def uv(self, x, y):
        coords = np.stack(np.broadcast_arrays(x, y), axis=-1)
        if coords.min() < -1e-6 or coords.max() > 1.+1e-6:
            raise ValueError("Outside texture patch")
        return (self.base+self.extent*coords)/[self.atlas.width, self.atlas.height]


class Atlas:
    def __init__(self, name, width, height, offset):
        self.name, self.width, self.height, self.offset = name, width, height, offset
        if offset > 16777216 or np.float32(offset) != offset:
            raise OverflowError("Texture offset would lose precision")
        self.data = np.empty((3, height, width, 4), dtype=np.uint8)
        self.data[:] = np.array([[205, 205, 205, 255], [128, 128, 255, 255],
                                 [255, 195, 0, 255]], np.uint8)[:, None, None]
        self.slots = []

    @property
    def words(self):
        return 2+3*self.width*self.height

    def patch(self, cell, length, repeat, generate):
        x, y, w, h = cell
        for left, bottom, right, top in self.slots:
            if max(left, x) < min(right, x+w) and max(bottom, y) < min(top, y+h):
                raise ValueError("Overlapping charts")
        self.slots.append((x, y, x+w, y+h))
        guard = 3
        extent = np.array([w, h])-2*guard
        signal = generate(*extent)
        # Perimeters wrap inside their own guard. The length direction and
        # the end cuts are bounded, even with repeat addressing in the shader.
        signal = np.pad(signal, [(0, 0), (0, 0), (guard, guard), (0, 0)],
                        mode='wrap' if repeat else 'edge')
        signal = np.pad(signal, [(0, 0), (guard, guard), (0, 0), (0, 0)], mode='edge')
        self.data[:, y:y+h, x:x+w] = signal
        return Patch(self, np.array([x, y])+guard, extent, length)

    def put(self, cell, piece, cut, kind, index, length=None, cap=None):
        length = length or piece.length

        def generate(w, h):
            return surface(piece.section, length, cut, kind, index, w, h, cap=cap)

        return self.patch(cell, length, cap is None, generate)

    def write(self, fp):
        if fp.tell() != self.offset*4:
            raise ValueError("Byte and word offsets diverged")
        fp.write(struct.pack('<II', self.width, self.height))
        fp.write(self.data.tobytes())


def make_atlases(pieces):
    """Patches unique to each hero length, plus four families of structural stock."""
    atlases, layouts = [], {}

    def add(label, w, h):
        a = Atlas(label, w, h, sum(v.words for v in atlases))
        atlases.append(a)
        return a

    boards = add("Trestle board", 1536, 2048)
    leaf = add("Shutter", 2048, 1024)
    ends = add("End sections", 960, 320)
    beams = add("Frame and finishes", 2048, 3072)
    for kind, name, a, offset, widths, cuts, x0 in [
        ('board', "Working board", boards, 12, (512, 512, 512), BOARD, 320),
        ('leaf', "Shutter", leaf, 0, (682, 716, 650), LEAF, 640)
    ]:
        x = 0
        for j, (cut, w) in enumerate(zip(cuts, widths)):
            k = (name, j+offset)
            p = pieces[k]
            face = a.put((x, 0, w, a.height), p, cut, kind, j)
            pair = [ends.put((x0, 53*(j*2+i), 320, 53), p, cut, kind, j, cap=i)
                    for i in range(2)]
            layouts[k] = face, pair, 0., False
            x += w
        print("MAPPED", a.name, a.width, a.height, flush=True)
    beam_slots = []
    x = 0
    for j, (w, k, length) in enumerate([
        (648, ("Roof", 3), 4.72), (528, ("Opening", 0), 4.54),
        (296, ("Upright", 0), 3.61), (192, ("Shutter", 3), 1.82)
    ]):
        face = beams.put((x, 0, w, 2048), pieces[k], FRAME[j], 'beam', j, length)
        end = ends.put((160*(j % 2), 160*(j//2), 160, 160), pieces[k], FRAME[j], 'beam', j, cap=0)
        beam_slots.append((face, [end, end]))
        x += w
    print("MAPPED", beams.name, beams.width, beams.height, flush=True)
    for j, (k, piece) in enumerate(pieces.items()):
        if k in layouts:
            continue
        # V positions vary per member. No individual timber repeats along its
        # length. Related members share stock without matching cut positions.
        perimeter = piece.around[-1]
        family = int(np.searchsorted([.242, .468, .731], perimeter))
        face, pair = beam_slots[3-family]
        if piece.length > face.length:
            raise ValueError(f"Chart shorter than {k}")
        start = ((j*.618033989+.391) % 1.)*(face.length-piece.length)
        layouts[k] = face, pair, start, bool((j*17+13) % 5 < 2)
    layouts["Walls"] = beams.patch((0, 2048, 2048, 1024), 2.4, False, daub)
    layouts["Linen"] = beams.patch((1664, 0, 384, 896), .709, False, linen)
    return atlases, layouts
