"""python tools/play/test_assemble.py: a play folder is put together, and every difference to another one is told."""
import json
import tempfile
import unittest
from pathlib import Path

import assemble
import pack


def quiet(_):
    pass


def text(path, told):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(told), encoding='utf8')


class Assemble(unittest.TestCase):
    def setUp(self):
        self.room = tempfile.TemporaryDirectory()
        at = self.at = Path(self.room.name)
        self.lists, self.people, self.places, self.target = at/'lists', at/'people', at/'places', at/'play'
        for name in ('village/will', 'town/ann'):
            text(self.people/name/'resident.json', dict(version=1, items=[dict(slot='body', asset='skin', vertices=1, triangles=1, sections=[])]))
            (self.people/name/'skin.bin').write_bytes(bytes(76))
        text(self.people/'pony'/'grey.json', dict(version=1, items=[dict(asset='coat', vertices=1, triangles=1, sections=[])]))
        for name in ('coat.bin', 'coat.hold'):
            (self.people/'pony'/name).write_bytes(bytes(76))
        for name in ('hill/hill.json', 'lane/lane.json'):
            text(self.places/name, dict(version=1, vertices=1, triangles=1, parts=[]))
            (self.places/name).with_suffix('.bin').write_bytes(bytes(76))
        text(at/'elsewhere'/'town'/'town.json', dict(version=1))
        (at/'elsewhere'/'town'/'town.bin').write_bytes(bytes(76))
        (at/'fixtures'/'cup').mkdir(parents=True)
        (at/'fixtures'/'cup'/'cup.bin').write_bytes(b'cup')
        (at/'fixtures'/'cup'/'cup.blend').write_bytes(b'BLENDER')
        men = [dict(who='william', body='village/will'), dict(who='ann', body='town/ann', doubles=['joan'])]
        bodies = {'village/will': dict(preset=1, made=['python tools/people/prepare.py']), 'town/ann': {'from': 'LIGHT/ann', 'made': ['python tools/people/no-such.py']},
                  'pony/grey.json': dict(made=None)}
        casts = dict(hill=dict(men=men, beasts=[dict(who='grey', body='pony/grey.json')], land=['lane/lane.json']), town=dict(men=men[::-1]))
        text(self.lists/'people.json', dict(crowds=['hill'], casts=casts, bodies=bodies, sources={'LIGHT/ann': dict(seed=7, made=['python tools/people/light.py'])}))
        places = dict(hill=dict(scene='hill/hill.json', cast='hill', made=['x']), town=dict(scene='town/town.json', cast='town', made=None))
        start = dict(village=['<scene hill>', '--view', '--live', 'hill.json', '<place town>'], demos=[dict(name='Fight', about='Two', args=['--resident', '<body village/will>'])])
        text(self.lists/'places.json', dict(places=places, additions={}, start=start))
        self.program = at/'build'/'EnglandRPG.exe'
        self.program.parent.mkdir()
        self.program.write_bytes(b'MZ')
        text(self.program.parent/'fg-sync'/'layer.json', {})

    def tearDown(self):
        self.room.cleanup()

    def play(self, **how):
        return assemble.Play(self.people, self.places, self.target, also=[self.at/'elsewhere'], lists=self.lists, fixtures=self.at/'fixtures', **how)

    def made(self):
        play = self.play()
        play.write(self.program, say=quiet)
        (self.target/'game'/'hill.crowd').write_bytes(b'crowd')
        return play

    def test_every_name_leads_to_its_file(self):
        self.made()
        game, play = self.target/'game', assemble.load(self.target/'play.json')
        args = play['village']
        self.assertEqual(args[1:4], ['--view', '--live', 'hill.json'])
        self.assertEqual(args[4:6], ['--place', 'town'])
        for name in (args[0], args[3], args[6], args[7], play['demos'][0]['args'][1]):
            self.assertTrue((game/name).is_file(), name)
            self.assertFalse(Path(name).is_absolute(), name)
        cast = assemble.load(game/'hill.json')
        for name in (*(m['body'] for m in cast['men']+cast['beasts']), *cast['land']):
            self.assertTrue((game/name).is_file(), name)
        self.assertEqual(cast['men'][1]['doubles'], ['joan'])
        self.assertTrue((game/'fixtures'/'cup'/'cup.bin').is_file())
        self.assertFalse((game/'fixtures'/'cup'/'cup.blend').exists())
        self.assertTrue((self.target/'fg-sync'/'layer.json').is_file())

    def test_a_package_finds_all_of_it(self):
        self.made()
        need = pack.Needed(self.target)
        self.assertEqual(need.missing, [])
        for name in ('people/will/skin.bin', 'people/ann/resident.json', 'beasts/pony/coat.hold', 'places/hill/hill.bin', 'places/town/town.bin', 'places/lane/lane.bin', 'game/hill.crowd'):
            self.assertIn(name, need.files)

    def test_the_same_folder_shows_no_difference(self):
        self.assertEqual(self.made().check(), [])
        self.assertEqual(self.play().check(), [])

    def test_names_may_be_written_in_another_way(self):
        self.made()
        file = self.target/'game'/'hill.json'
        cast = assemble.load(file)
        cast['men'][0]['body'] = str(self.people/'village'/'will'/'resident.json')
        text(file, cast)
        self.assertEqual(self.play().check(), [])

    def test_every_difference_is_told(self):
        self.made()
        game = self.target/'game'
        cast = assemble.load(game/'hill.json')
        cast['men'][1]['body'] = cast['men'][0]['body']
        cast['men'][1]['doubles'] = []
        cast['men'].append(dict(who='odd', body=cast['men'][0]['body']))
        del cast['land']
        text(game/'hill.json', cast)
        (game/'town.json').unlink()
        (game/'hill.crowd').unlink()
        (game/'fixtures'/'cup'/'cup.bin').write_bytes(b'mug')
        (game/'note.txt').write_text('x')
        play = assemble.load(self.target/'play.json')
        play['village'].append('--mute')
        play['env'] = dict(SOMETHING='here')
        play['demos'] = []
        text(self.target/'play.json', play)
        (self.target/'EnglandRPG.exe').unlink()
        told = '\n'.join(self.play().check())
        for line in ('SOMETHING is set there', 'only there --mute', 'demos: only here Fight', 'hill.json land: only here lane.json', 'hill.json men: only there odd', 'ann has another body',
                     'others look like ann', 'hill.crowd is not there', 'town.json is not there', 'cup.bin has other bytes', 'game/note.txt is only there', 'EnglandRPG.exe is not there'):
            self.assertIn(line, told)
        self.assertEqual(len(told.split('\n')), 12)

    def test_it_writes_nothing_if_something_is_missing(self):
        (self.people/'town'/'ann'/'resident.json').unlink()
        with self.assertRaises(SystemExit) as reason:
            self.play().write(say=quiet)
        self.assertIn('town/ann/resident.json', str(reason.exception))
        self.assertFalse(self.target.exists())

    def test_it_says_what_is_on_record(self):
        told = assemble.records(self.lists)
        self.assertEqual((told['people'], told['none']), (3, ['pony/grey.json']))
        self.assertEqual(told['last'], ['town/ann', 'village/will'])
        self.assertEqual(told['every'], ['village/will'])
        self.assertEqual(told['lost'], {'tools/people/no-such.py': {'town/ann'}})
        self.assertEqual(told['ground'], ['hill'])


class Lists(unittest.TestCase):
    """The two lists of the game itself."""

    def setUp(self):
        self.people, self.places = (assemble.load(assemble.HERE/f'{name}.json') for name in ('people', 'places'))

    def test_everybody_has_a_body_that_is_listed(self):
        for name, cast in self.people['casts'].items():
            self.assertEqual(cast['men'][0]['who'], 'william')
            who = [one for man in cast['men'] for one in (man['who'], *man.get('doubles', []))]
            self.assertEqual(len(who), len(set(who)), name)
            for one in cast['men']+cast.get('beasts', []):
                self.assertIn(one['body'], self.people['bodies'])
        for one in [*self.people['bodies'].values(), *self.people['sources'].values()]:
            self.assertIn('made', one)
            if one.get('from', '').startswith(('LIGHT/', 'FULL/')):
                self.assertIn(one['from'], self.people['sources'])

    def test_every_place_has_a_cast_and_every_piece_of_land_a_line(self):
        for place in self.places['places'].values():
            self.assertIn(place['cast'], self.people['casts'])
            self.assertTrue((assemble.ROOT/place['page']).is_file(), place['page'])
        named = {name for cast in self.people['casts'].values() for key in ('yard', 'rooms') if key in cast for name in [cast[key]]}
        named |= {name for cast in self.people['casts'].values() for name in cast.get('land', [])}
        self.assertEqual(named, set(self.places['additions']))

    def test_the_lists_name_no_folder_of_a_computer(self):
        for name in ('people', 'places'):
            self.assertFalse(pack.blocks.is_private((assemble.HERE/f'{name}.json').read_bytes()))


if __name__ == '__main__':
    unittest.main()
