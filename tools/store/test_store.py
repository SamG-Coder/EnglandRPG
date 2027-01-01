"""python tools/store/test_store.py: a package gives back what was packed, and says so if it cannot."""
import io
import json
import os
import struct
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np

import blocks
import pack
import unpack

SPECIES = 'sloe'
DATE = 1_798_000_000_123_456_700  # true to 100 nanoseconds and no more


def quiet(_):
    pass


def mesh(path, n, seed, low=0):
    """A field of n by n corners, as the files of places and people hold it."""
    x, y = np.meshgrid(np.arange(n+1), np.arange(n+1))
    v = np.zeros(((n+1)**2, 16), '<f4')
    v[:, 0], v[:, 1], v[:, 2] = x.ravel()*.1, y.ravel()*.1, np.random.default_rng(seed).random(len(v))*.01
    v[:, 6], v[:, 14] = 1., -1.
    a = (np.arange(n)[:, None]*(n+1)+np.arange(n)).ravel()
    f = np.concatenate([np.stack([a, a+1, a+n+2], 1), np.stack([a, a+n+2, a+n+1], 1)]).astype('<u4')+low
    path.write_bytes(v.tobytes()+f.tobytes())
    return dict(vertices=len(v), triangles=len(f))


def chart(path, side, seed):
    texels = np.random.default_rng(seed).integers(0, 40, 3*side*side, '<u4')
    path.write_bytes(np.array([side, side], '<u4').tobytes()+texels.tobytes())


def text(path, told):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(told), encoding='utf8')


def body(folder, seed):
    """Somebody with a shirt, whose cloth is the same for all."""
    folder.mkdir(parents=True)
    skin, shirt = mesh(folder/'skin.bin', 40, seed), mesh(folder/'shirt.bin', 30, 7)
    chart(folder/'linen.maps', 64, 3)
    (folder/'shirt.cloth').write_bytes(b'WVE1'+bytes(4000))
    (folder/'anatomy.hga').write_bytes(bytes(50_000))
    (folder/'MODEL-CREDIT.txt').write_text('Somebody has made this.\n')
    (folder/'walking-route.json').write_text('{"from": "C:/Users/somebody/fits"}')
    items = [dict(slot='body', asset='skin', **skin, sections=[]), dict(slot='shirt', asset='shirt', **shirt, swatch='linen', sections=[])]
    text(folder/'resident.json', dict(version=1, items=items))
    return folder/'resident.json'


def tree(path):
    side, n, i = 8, 30, 36
    told = json.dumps(dict(materials=[dict(maps=[dict(width=side, height=side)]*3)]*2, levels=[dict(parts=[dict(name='bark', n=n, i=i), dict(name='leaf', n=n, i=i)])])).encode()
    rows = np.random.default_rng(5).random(12*n).astype('<f4').tobytes()+np.arange(i).astype('<u4').tobytes()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b'TGE1'+struct.pack('<I', len(told))+told+bytes(2*3*4*side*side)+rows*2)


def crowd(path):
    sizes = dict(corners=100, faces=60, rings=10, pieces=8)
    form = bytes(100*60)+np.arange(180).astype('<u4').tobytes()+bytes(10*40)+np.arange(8).astype('<u4').tobytes()
    told = json.dumps(dict(version=1, forms=[dict(key='k', sizes=sizes, at=4096)], sheets=[dict(at=16384, words=500)])).encode()
    data = bytearray(16384+2000)
    data[4096:4096+len(form)] = form
    path.write_bytes(struct.pack('<8sQQ', b'ERPGNEAR', len(data), len(told))+bytes(data[24:])+told)


class Store(unittest.TestCase):
    def setUp(self):
        self.room = tempfile.TemporaryDirectory()
        at = self.at = Path(self.room.name)
        self.play, land, men = at/'some project'/'play-7', at/'some project'/'town-3', at/'elsewhere'/'men-4'
        land.mkdir(parents=True)
        (self.play/'game'/'fixtures').mkdir(parents=True)
        (self.play/'EnglandRPG.exe').write_bytes(b'MZ'+np.random.default_rng(1).bytes(70_000))
        (self.play/'EnglandRPG.before-3.exe').write_bytes(b'MZ')
        one, two = body(men/'william', 1), body(men/'alan', 2)
        for n, path in enumerate([*men.rglob('*.*')]):
            os.utime(path, ns=(DATE, DATE+100*n))
        for name in ('william', 'alan'):
            os.utime(men/name/'linen.maps', ns=(DATE, DATE))
        here = mesh(land/'town.bin', 50, 9)
        half = here['triangles']//2
        chart(land/'town.maps', 64, 4)
        parts = [dict(name='Ground', triangles=half), dict(name='House', triangles=half)]
        text(land/'town.json', dict(version=1, parts=parts, **here, site=dict(plants=[dict(species=SPECIES, root=[1, 1, 0])])))
        text(land/'town.plants.json', [dict(species=SPECIES, root=[2, 1, 0])])
        tree(land/'trees'/f'{SPECIES}.treegen')
        cast = self.play/'game'/'cast.json'
        text(cast, dict(version=1, men=[dict(who='william', body=str(one)), dict(who='alan', body=str(two))]))
        crowd(cast.with_suffix('.crowd'))
        (self.play/'game'/'fixtures'/'cup.blend').write_bytes(b'BLENDER')
        (self.play/'game'/'state.json').write_text('{"what": "one player did"}')
        self.libraries = at/'sdk'
        self.libraries.mkdir()
        (self.libraries/'nvngx_dlss.dll').write_bytes(bytes(5000))
        args = [str(land/'town.json'), '--plantings', str(land/'town.plants.json'), '--live', 'cast.json', '--live-state', str(self.play/'game'/'state.json')]
        text(self.play/'play.json', dict(folder='game', env=dict(ENGLANDRPG_DLSS_DIR=str(self.libraries), ENGLANDRPG_DLSSNR=str(at/'none.dll')), village=args))
        self.package, self.target = at/'package', at/'somewhere else'

    def tearDown(self):
        self.room.cleanup()

    def pack(self, folder=None, **how):
        return pack.make(self.play, folder or self.package, threads=2, say=quiet, **how)

    def test_everything_comes_back_with_its_date(self):
        told, _ = self.pack()
        self.assertEqual(unpack.check(self.package, threads=2, say=quiet), [])
        unpack.unpack(self.package, self.target, threads=2, say=quiet)
        self.assertEqual(unpack.check(self.package, self.target, threads=2, say=quiet), [])
        names = {f['path'] for f in told['files']}
        found = {p.relative_to(self.target).as_posix() for p in self.target.rglob('*') if p.is_file()}
        self.assertEqual(names, found)
        men = self.at/'elsewhere'/'men-4'
        for path in men.rglob('*.bin'):
            again = self.target/'people'/path.relative_to(men)
            self.assertEqual(again.read_bytes(), path.read_bytes())
            self.assertEqual(again.stat().st_mtime_ns, path.stat().st_mtime_ns)
        for name in (f'places/town/trees/{SPECIES}.treegen', 'places/town/town.plants.json', 'people/alan/anatomy.hga', 'people/alan/shirt.cloth', 'licences/MODEL-CREDIT.txt'):
            self.assertIn(name, names)
        for name in ('game/state.json', 'game/fixtures/cup.blend', 'EnglandRPG.before-3.exe', 'people/alan/walking-route.json'):
            self.assertNotIn(name, names)

    def test_the_game_finds_its_files_from_any_folder(self):
        self.pack()
        unpack.unpack(self.package, self.target, threads=2, say=quiet)
        play = json.loads((self.target/'play.json').read_text())
        self.assertEqual(play['env'], {})
        args = play['village']
        for name in (args[0], args[2], args[4]):
            self.assertTrue((self.target/play['folder']/name).is_file(), name)
        self.assertEqual(args[6], 'state.json')
        for one in json.loads((self.target/'game'/'cast.json').read_text())['men']:
            self.assertTrue((self.target/'game'/one['body']).is_file())

    def test_nothing_private_is_in_the_list(self):
        self.pack()
        for name in ('list.json', 'licence-open.txt'):
            data = (self.package/name).read_bytes()
            self.assertFalse(blocks.is_private(data), name)
            for word in (b'some project', b'elsewhere', b'play-7', b'men-4', b'town-3', os.environ.get('USERNAME', 'nobody at all').encode()):
                self.assertNotIn(word, data)
        self.assertTrue(blocks.is_private(rb'see C:\Users\me') and blocks.is_private(b'"D:/work/x"'))
        self.assertFalse(blocks.is_private(b'https://example.org/a b:c'))

    def test_what_is_equal_lies_there_once(self):
        told, _ = self.pack()
        rows = {f['path']: f for f in told['files']}
        shirts = [rows[f'people/{who}/shirt.bin'] for who in ('alan', 'william')]
        self.assertEqual(shirts[0]['blocks'], shirts[1]['blocks'])
        self.assertEqual(len({b[0] for b in told['blocks']}), len(told['blocks']))
        unpack.unpack(self.package, self.target, threads=2, say=quiet)
        at = self.target/'people'
        # One file with two names, but never where the dates are not the same.
        self.assertNotEqual(shirts[0]['date'], shirts[1]['date'])
        self.assertFalse(os.path.samefile(at/'alan'/'shirt.bin', at/'william'/'shirt.bin'))
        self.assertEqual(rows['people/alan/linen.maps']['date'], rows['people/william/linen.maps']['date'])

    def test_large_twins_become_one_file(self):
        men = self.at/'elsewhere'/'men-4'
        for name in ('alan', 'william'):
            chart(men/name/'linen.maps', 256, 3)
            os.utime(men/name/'linen.maps', ns=(DATE, DATE))
        self.pack()
        unpack.unpack(self.package, self.target, threads=2, say=quiet)
        self.assertTrue(os.path.samefile(*(self.target/'people'/name/'linen.maps' for name in ('alan', 'william'))))
        self.assertEqual(unpack.check(self.package, self.target, threads=2, say=quiet), [])

    def test_a_damaged_block_is_noticed(self):
        self.pack()
        for path in sorted((self.package/'store').glob('people-*.pack')):
            data = bytearray(path.read_bytes())
            data[len(data)//3] ^= 1
            path.write_bytes(data)
        wrong = unpack.check(self.package, threads=2, say=quiet)
        self.assertTrue(wrong and all(line.startswith('people/') for line in wrong), wrong)
        with self.assertRaises(blocks.Damaged):
            unpack.unpack(self.package, self.target, threads=2, say=quiet)
        # What was written until then is whole.
        self.assertEqual(list(self.target.rglob('*.part')), [])

    def test_an_update_has_what_is_new(self):
        old, before = self.pack()
        path = self.at/'some project'/'town-3'/'town.maps'
        chart(path, 64, 8)
        new = self.at/'update'
        told, after = self.pack(new, since=self.package)
        fresh = [name for name in told['packs'] if name not in old['packs']]
        self.assertEqual(sorted(p.name for p in (new/'store').iterdir()), fresh)
        self.assertEqual(fresh, ['places-town-2.pack'])
        self.assertLess(after['written'], before['written']/3)
        with self.assertRaises(blocks.Damaged):
            unpack.check(new, threads=2, say=quiet)
        self.assertEqual(unpack.check(new, old=[self.package], threads=2, say=quiet), [])
        unpack.unpack(new, self.target, old=[self.package], threads=2, say=quiet)
        self.assertEqual((self.target/'places'/'town'/'town.maps').read_bytes(), path.read_bytes())

    def test_libraries_wait_for_a_decision(self):
        told, _ = self.pack()
        self.assertFalse([f for f in told['files'] if f['path'].endswith('.dll')])
        words = (self.package/'licence-open.txt').read_text()
        self.assertIn('dlss/nvngx_dlss.dll', words.split('Left out')[1])
        told, _ = self.pack(self.at/'with', with_=['dlss'])
        self.assertIn('dlss/nvngx_dlss.dll', {f['path'] for f in told['files']})
        self.assertIn('because it was asked for', (self.at/'with'/'licence-open.txt').read_text())

    def test_another_build_brings_its_runtime(self):
        other = self.at/'builds'/'for-others.exe'
        other.parent.mkdir()
        other.write_bytes(b'MZ another')
        (other.parent/'vcruntime140.dll').write_bytes(b'MZ runtime')
        need = pack.Needed(self.play, program=other)
        self.assertEqual(need.files['EnglandRPG.exe'][0], pack.whole(other))
        self.assertIn('vcruntime140.dll', need.files)
        self.assertEqual(need.missing, [])

    def test_every_kind_of_block_comes_back(self):
        noise = np.random.default_rng(2)
        ramp = np.repeat(np.arange(4000, dtype='<u4'), 3)
        for data, width, steps in ((noise.bytes(9000), 1, False), (ramp.tobytes(), 12, True), (bytes(777), 1, False), (ramp.astype('<f4').tobytes(), 12, False),
                                   (np.array([0, 2**32-1, 5, 2**31], '<u4').tobytes(), 4, True), (noise.bytes(6400), 64, False)):
            kind, wide, packed = blocks.pack(data, width, steps)
            self.assertEqual(blocks.undo(kind, wide, packed, len(data)), data)
        data, low = blocks.lowered(ramp.tobytes())
        self.assertEqual(blocks.raised(data, low), ramp.tobytes())
        # The same faces are the same block, wherever their corners begin.
        self.assertEqual(blocks.lowered((ramp+7).tobytes()), (data, low+7))

    def test_a_part_is_a_block_of_its_own(self):
        land, play = self.at/'some project'/'town-3', self.play/'game'
        size = (land/'town.bin').stat().st_size
        pieces = blocks.cut(land/'town.bin', size)
        self.assertEqual(sum(p[0] for p in pieces), size)
        self.assertEqual(len([p for p in pieces if p[2]]), 2)
        for path, widths in ((play/'cast.crowd', {24, 20, 16, 12, 8, 4, 1}), (land/'trees'/f'{SPECIES}.treegen', {12, 8, 4, 1}), (land/'town.maps', {1})):
            pieces = blocks.cut(path, path.stat().st_size)
            self.assertEqual(sum(p[0] for p in pieces), path.stat().st_size)
            self.assertEqual({p[1] for p in pieces}, widths)
        (land/'odd.crowd').write_bytes(b'something else')
        self.assertEqual(blocks.cut(land/'odd.crowd', 14), [(14, 1, False)])

    def test_no_file_leaves_the_folder(self):
        for name in ('../x', '/x', 'a/../../x', 'C:/x', 'a\\..\\x', ''):
            with self.assertRaises(blocks.Damaged):
                unpack.inside(self.target, name)

    def test_it_says_what_is_missing(self):
        (self.at/'elsewhere'/'men-4'/'alan'/'linen.maps').unlink()
        with self.assertRaises(SystemExit) as reason, redirect_stdout(io.StringIO()):
            self.pack()
        self.assertIn('people/alan/linen.maps', str(reason.exception))


if __name__ == '__main__':
    unittest.main()
