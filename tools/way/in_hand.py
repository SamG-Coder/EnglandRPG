"""The sheaf that people carry and pitch, from the same maker as those of the stooks.

    python tools/way/in_hand.py fixtures/life

It has the form that src/scene/objects.rs reads. Its origin is the middle of the band, and
its ears lie towards +z. All of its colours are in its corners, so its chart is one white
square, which takes hardly any room."""
import struct
import sys
import zlib
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city')]
import harvest  # noqa: E402

SIDE = 16


def packed(mesh, layer='straw'):
    """One surface of a mesh, with no more digits than anybody could see."""
    v, f = mesh.arrays()
    out = np.zeros((len(v), 16), '<f4')
    out[:, :3], out[:, 4:7] = np.round(v[:, :3]*8192.)/8192., np.round(v[:, 3:6]*64.)/64.
    out[:, 3], out[:, 7], out[:, 8:11] = np.round(v[:, 9]*32.)/32., .04, np.round(v[:, 6:9]*1024.)/1024.
    out[:, 12:14], out[:, 14] = .5, -1.
    planes = b''.join(np.full((SIDE, SIDE, 4), rgba, 'u1').tobytes() for rgba in ((255, 255, 255, 255), (128, 128, 255, 255), (255, 255, 0, 255)))
    return b''.join([layer.encode().ljust(16, b'\0'), struct.pack('<II', SIDE, SIDE), planes, struct.pack('<II', len(v), len(f)), out.tobytes(), f.astype('<u4').tobytes()])


def main():
    mesh = harvest.held()
    file = Path(sys.argv[1])/'sheaf.bin'
    file.write_bytes(b'OB01'+zlib.compress(struct.pack('<I', 1)+packed(mesh), 9))
    v, f = mesh.arrays()
    print(file, len(v), 'corners', len(f), 'triangles', file.stat().st_size, 'bytes', v[:, :3].min(0).round(2), v[:, :3].max(0).round(2))


if __name__ == '__main__':
    main()
