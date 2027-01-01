"""Checks for the roster of the village. None of them needs an export."""

import itertools
import json
import unittest
from pathlib import Path

import casts
import heads
import apart
import villagers

PEOPLE = {p["id"]: p for p in json.loads((Path(__file__).resolve().parents[2] / "assets/story/residents.json").read_text(encoding="utf8"))["people"]}
#: They have full bodies of their own.
FULL = {"william", "nicholas", "alan", "henry-rogerson", "richard", "john-carter", "margaret"}
#: They belong to the story, and story.py makes them.
STORY = {"hugh", "cecily"}
AGES = {p.name: p.age for p in villagers.MEN} | {row[0]: row[1] for row in villagers.WOMEN}


class Village(unittest.TestCase):
    def test_every_grown_villager_has_somebody_and_no_child_has(self):
        grown = {name for name, p in PEOPLE.items() if p["age"] >= 18}
        self.assertEqual(set(AGES) | FULL | STORY, grown)
        self.assertFalse(set(AGES) & (FULL | STORY))

    def test_ages_are_those_of_the_story(self):
        for name, age in AGES.items():
            self.assertEqual(age, PEOPLE[name]["age"], name)

    def test_men_are_men_and_women_are_women(self):
        for p in villagers.MEN:
            self.assertEqual(PEOPLE[p.name]["sex"], "m")
        for row in villagers.WOMEN:
            self.assertEqual(PEOPLE[row[0]]["sex"], "f")

    def test_who_lives_in_one_house_was_not_made_from_one_body(self):
        body = {p.name: p.body for p in villagers.MEN} | {row[0]: row[2] for row in villagers.WOMEN}
        for a, b in itertools.combinations(body, 2):
            if PEOPLE[a]["house"] == PEOPLE[b]["house"]:
                self.assertNotEqual(body[a], body[b], (a, b))

    def test_no_two_women_have_the_same_head(self):
        shapes = {row[0]: heads.shape(villagers.head_of(row[0])) for row in villagers.WOMEN}
        for a, b in itertools.combinations(shapes, 2):
            self.assertGreater(apart.distance(shapes[a], shapes[b]), 1.2, (a, b))

    def test_all_wear_a_dye_that_they_can_pay_for(self):
        cheap = {"undyed", "brown", "grey", "dark-grey", "russet", "sheep"}
        rows = [(p.name, p.dyes["cote"][1]) for p in villagers.MEN if "cote" in p.dyes] + [(r[0], r[5]) for r in villagers.WOMEN]
        self.assertGreater(sum(dye in cheap for _, dye in rows) / len(rows), 0.55)
        self.assertFalse([name for name, dye in rows if dye in ("murrey", "sanguine", "black", "white")])

    def test_nobody_takes_the_head_of_a_namesake_in_york(self):
        self.assertFalse(set(casts.BETWEEN) & set(casts.CASTS))

    def test_everybody_has_a_look_of_their_own(self):
        self.assertEqual(len({casts.named(villagers.head_of(r[0])).hair for r in villagers.WOMEN}), len(villagers.WOMEN))


if __name__ == "__main__":
    unittest.main()
