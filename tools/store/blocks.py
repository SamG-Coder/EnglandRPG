"""The blocks of a package: where files are cut, how a block is packed, and how it comes back.

A package is a folder with

    list.json         what is in it, see below
    store/*.pack      the packed blocks, one behind the other and nothing else
    licence-open.txt  files that need a decision before anybody gets them

list.json has

    version   1
    packs     the names of the files in store/
    blocks    [SHA-256 of the unpacked bytes, pack, first byte there, packed bytes, unpacked bytes, kind, width]
    files     path   relative to the folder of the game, with /
              size   in bytes
              sha256 of the whole file
              date   of its last change, in nanoseconds since 1970 and true to 100
              blocks the numbers of its blocks in their order. [number, low] stands for a block
                     of whole numbers, and `low` has to be added to each of them.

A block comes once, however many files have it. There are four kinds:

    RAW       the bytes as they are, if they do not get smaller
    PLAIN     zstd
    PLANES    rows of `width` bytes. First come the first bytes of all rows, then the second ones and
              so on, each less the one before it. All of it through zstd.
    STEPS     whole numbers of four bytes, each less the one before it, and every step folded so that
              small ones stay small either way (0, -1, 1, -2, ...). Then as with PLANES, without the steps.

Files are cut where something new begins in them: a part of a place, a map, somebody's form. So
what stays the same from one version to the next stays a block of its own."""
import hashlib
import json
import re
import struct
from compression import zstd
from pathlib import Path

import numpy as np

VERSION = 1
RAW, PLAIN, PLANES, STEPS = range(4)
MOST = 1 << 22                   # bytes in one block, unpacked
CORNER, FACE = 64, 12            # bytes of a corner and of a face in the files of places and people
LEVEL = 12                       # of zstd. It unpacks as fast as any other.
# What src/crowd.rs keeps of each corner (three times), face, ring (four times) and piece.
FORM = (('corners', 24), ('corners', 20), ('corners', 16), ('faces', FACE), ('rings', 16), ('rings', 8), ('rings', 4), ('rings', 12), ('pieces', 4))


class Damaged(Exception):
    """A block or a file is not what the list says."""


def shared(low, bytes_, width, steps=False):
    """Pieces of a stretch, each with its bytes, their width and whether they are whole numbers."""
    each = MOST//width*width
    return [(min(each, bytes_-at), width, steps) for at in range(0, bytes_, each)]


def corners_and_faces(path, size):
    """Of a mesh: 64 bytes a corner, then 12 a face. The list beside it says how many there are, and its parts."""
    head, people = path.with_suffix('.json'), [path.parent/'resident.json', *sorted(path.parent.glob('*.json'))]
    corners, parts = None, []
    if head.is_file():
        told = json.loads(head.read_bytes())
        if isinstance(told, dict) and CORNER*told.get('vertices', -1)+FACE*told.get('triangles', -1) == size:
            corners, parts = told['vertices'], [p['triangles'] for p in told.get('parts', [])]
    for beside in people if corners is None else []:
        told = json.loads(beside.read_bytes()) if beside.is_file() and beside.stat().st_size < 1 << 20 else {}
        for item in told.get('items', []) if isinstance(told, dict) else []:
            if item.get('asset') == path.stem and CORNER*item['vertices']+FACE*item['triangles'] == size:
                corners = item['vertices']
        if corners is not None:
            break
    if corners is None:
        return None
    first, cuts = corners*CORNER, {0, corners}
    if sum(parts) == (size-first)//FACE and parts:
        # Each part has corners of its own, one part behind the other.
        faces, at = np.memmap(path, '<u4', 'r', first, ((size-first)//FACE, 3)), 0
        for n in parts:
            if n:
                cuts.add(int(faces[at:at+n].min()))
            at += n
        del faces
    else:
        parts = [(size-first)//FACE]
    cuts = sorted(cuts)
    return [p for a, b in zip(cuts, cuts[1:]) for p in shared(a, CORNER*(b-a), CORNER)]+[p for n in parts for p in shared(0, FACE*n, FACE, True)]


def maps(path, size):
    """Records of pictures: width, height, then two or three planes of four bytes a texel. Zeros lie between some."""
    words, at, out = np.memmap(path, '<u4', 'r') if size % 4 == 0 and size else [], 0, []
    while at < len(words):
        gap = at
        while at < len(words) and words[at] == 0:
            at += 1
        out += shared(0, 4*(at-gap), 1)
        if at+2 > len(words):
            break
        width, height, planes = int(words[at]) & 0x7fffffff, int(words[at+1]), 2 if words[at] >> 31 else 3
        out += [(8, 1, False)]+shared(0, 4*planes*width*height, 1)
        at += 2+planes*width*height
    return out


def crowd(path, size):
    """The near forms of a crowd as the card keeps them, and their maps (src/crowd.rs)."""
    with path.open('rb') as file:
        mark, at, n = struct.unpack('<8sQQ', file.read(24))
        if mark != b'ERPGNEAR':
            return None
        file.seek(at)
        told = json.loads(file.read(n))
    known = []
    for form in told['forms']:
        here = form['at']
        for what, width in FORM:
            bytes_ = form['sizes'][what]*width
            known.append((here, shared(0, bytes_, width, what == 'faces')))
            here += bytes_
    known += [(sheet['at'], shared(0, 4*sheet['words'], 1)) for sheet in told['sheets']]
    out, at = [], 0
    for first, pieces in sorted(known, key=lambda k: k[0]):
        out += shared(0, first-at, 1)+pieces
        at = first+sum(p[0] for p in pieces)
    return out+shared(0, size-at, 1)


def tree(path, size):
    """A tree of TreeGen: a list, maps, and for bark and leaves one array behind the other (src/tree.rs)."""
    with path.open('rb') as file:
        mark, n = struct.unpack('<4sI', file.read(8))
        if mark != b'TGE1':
            return None
        told = json.loads(file.read(n))
    out = [(8+n, 1, False)]
    for material in told['materials']:
        for each in material['maps']:
            out += shared(0, 4*each['width']*each['height'], 4)
    for part in told['levels'][0]['parts']:
        for width in (12, 12, 12, 8, 4):
            out += shared(0, width*part['n'], width)
        out += shared(0, 4*part['i'], 4, True)
    return out


CUTS = {'.bin': corners_and_faces, '.maps': maps, '.crowd': crowd, '.treegen': tree}


def cut(path, size):
    """The pieces of a file. Whatever is not understood is cut into equal ones."""
    pieces = None
    if (how := CUTS.get(Path(path).suffix)) is not None and size:
        try:
            pieces = how(Path(path), size)
        except (ValueError, KeyError, TypeError, IndexError, struct.error):
            pieces = None
    if pieces is None or sum(p[0] for p in pieces) != size:
        widths = {'.heights': 2, '.land': 4, '.hold': 4, '.tint': 4, '.bin': 4, '.cloth': 4}
        pieces = shared(0, size, widths.get(Path(path).suffix, 1)) if size else []
    return [p for p in pieces if p[0]]


def planes(data, width):
    rows = np.frombuffer(data, 'u1').reshape(-1, width).T
    return np.concatenate([rows[:, :1], np.diff(rows, axis=1)], 1).tobytes()


def folded(data):
    step = np.diff(np.frombuffer(data, '<u4'), prepend=np.uint32(0)).view('<i4')
    return ((step << 1) ^ (step >> 31)).astype('<u4').view('u1').reshape(-1, 4).T.tobytes()


def undo(kind, width, packed, size):
    """The bytes of a block again."""
    if kind == RAW:
        return bytes(packed)
    try:
        data = zstd.decompress(packed)
    except zstd.ZstdError as reason:
        raise Damaged(f'zstd: {reason}') from reason
    if len(data) != size:
        raise Damaged('another length')
    if kind == PLANES:
        data = np.cumsum(np.frombuffer(data, 'u1').reshape(width, -1), axis=1, dtype='u1').T.tobytes()
    elif kind == STEPS:
        fold = np.ascontiguousarray(np.frombuffer(data, 'u1').reshape(4, -1).T).view('<u4').ravel()
        data = np.cumsum((fold >> 1) ^ (np.uint32(0)-(fold & 1)), dtype='<u4').tobytes()
    return data


def pack(data, width, steps, level=LEVEL):
    """Kind, width and packed bytes of a block, by the way that suits it. It has come back whole once."""
    kind, form = PLAIN, data
    if steps:
        kind, form = STEPS, folded(data)
    elif width > 1 and len(data) % width == 0:
        # A look at the middle tells whether the planes are worth it.
        from_ = len(data)//2//width*width
        some = data[max(0, from_-(1 << 17)//width*width):][:(1 << 18)//width*width]
        if len(zstd.compress(planes(some, width), 1)) < len(zstd.compress(some, 1)):
            kind, form = PLANES, planes(data, width)
    packed = zstd.compress(form, level)
    if len(packed) >= .99*len(data):
        kind, packed = RAW, data
    if undo(kind, width, packed, len(data)) != data:
        raise Damaged('a block does not come back')
    return kind, width if kind == PLANES else 1, packed


def lowered(data):
    """Whole numbers from their lowest one on, and that one. So a part is the same wherever its corners lie."""
    numbers = np.frombuffer(data, '<u4')
    low = int(numbers.min())
    return (numbers-np.uint32(low)).tobytes(), low


def raised(data, low):
    return (np.frombuffer(data, '<u4')+np.uint32(low)).tobytes()


def mark(data):
    return hashlib.sha256(data).hexdigest()


# A letter with a colon before a slash, or a folder of somebody, as in C:\Users\somebody.
PRIVATE = re.compile(rb'(?<![A-Za-z])[A-Za-z]:(?:\\+|/(?!/))|[\\/]Users[\\/]', re.I)


def is_private(data):
    """Whether some text names a folder of the computer where it was made."""
    return PRIVATE.search(data) is not None


def read_list(folder):
    told = json.loads((Path(folder)/'list.json').read_text(encoding='utf8'))
    if told.get('version') != VERSION:
        raise Damaged('a package of another version')
    return told
