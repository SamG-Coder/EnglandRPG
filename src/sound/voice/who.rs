//! Whose voice is whose. It follows from what somebody is: a man, a woman or a
//! child, how old, and a throw of dice that his name decides. Whoever lives
//! close by has another one. `assets/life/voices.json` has the limits within
//! which a voice stays that of a person, and those who have one of their own.
use super::turn::Manner;
use serde::Deserialize;
use std::{collections::BTreeMap, sync::LazyLock};

/// So much hoarseness, breath and nose together a voice can bear.
const MUCH: f32 = 0.75;
/// Who has been recorded.
const YOUNG_MAN: &str = "young-man";
const OLD_MAN: &str = "old-man";
const YOUNG_WOMAN: &str = "young-woman";
const OLD_WOMAN: &str = "old-woman";

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Book {
    #[serde(rename = "about")]
    _about: String,
    /// Up to this age somebody is a child, and from this one on the older of
    /// two recorded voices is his.
    child: u32,
    old: u32,
    limits: BTreeMap<String, Limits>,
    /// Two who live close to each other are at least so far apart: semitones,
    /// and the share of the throat's length, which count together.
    apart: [f32; 2],
    /// Those with a voice of their own. What is not said here is thrown.
    own: BTreeMap<String, Own>,
}

/// The least and the most of each.
#[derive(Clone, Copy, Deserialize)]
#[serde(deny_unknown_fields)]
struct Limits {
    pitch: [f32; 2],
    tract: [f32; 2],
    range: [f32; 2],
    pace: [f32; 2],
    bright: [f32; 2],
}

#[derive(Clone, Copy, Default, Deserialize)]
#[serde(deny_unknown_fields, default)]
struct Own {
    pitch: Option<f32>,
    tract: Option<f32>,
    range: Option<f32>,
    pace: Option<f32>,
    pauses: Option<f32>,
    lilt: Option<f32>,
    breath: Option<f32>,
    rough: Option<f32>,
    tremor: Option<f32>,
    bright: Option<f32>,
    chest: Option<f32>,
    nose: Option<f32>,
}

static BOOK: LazyLock<Book> = LazyLock::new(|| {
    let file = include_str!("../../../assets/life/voices.json");
    serde_json::from_str(file).expect("the voices of the people")
});

/// Somebody, as far as his voice goes.
#[derive(Clone, Copy, Debug)]
pub struct Soul<'a> {
    pub id: &'a str,
    pub man: bool,
    pub age: u32,
    pub house: Option<&'a str>,
}

/// In which recorded voices his lines are looked for, the best one first, and
/// how his differs from it.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Throat {
    pub from: [&'static str; 2],
    pub how: Manner,
}

/// Numbers between minus one and one that follow from a name.
struct Dice(u64);

impl Dice {
    fn of(name: &str, throw: u32) -> Self {
        let all = name.bytes().chain(throw.to_le_bytes());
        let seed = |sum: u64, b: u8| (sum ^ u64::from(b)).wrapping_mul(0x0100_0000_01b3);
        Self(all.fold(0xcbf2_9ce4_8422_2325, seed))
    }

    fn next(&mut self) -> f32 {
        self.0 = self.0.wrapping_add(0x9e37_79b9_7f4a_7c15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xbf58_476d_1ce4_e5b9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94d0_49bb_1331_11eb);
        z ^= z >> 31;
        (z >> 40) as f32 * (2. / (1 << 24) as f32) - 1.
    }

    fn within(&mut self, limits: [f32; 2]) -> f32 {
        among(limits, self.next())
    }
}

/// From the least at minus one to the most at one.
fn among([least, most]: [f32; 2], share: f32) -> f32 {
    least + (most - least) * (0.5 + 0.5 * share.clamp(-1., 1.))
}

fn ramp(a: f32, b: f32, x: f32) -> f32 {
    ((x - a) / (b - a)).clamp(0., 1.)
}

impl Soul<'_> {
    fn kind(&self) -> &'static str {
        match self {
            it if it.age <= BOOK.child => "child",
            Self { man: true, .. } => "man",
            _ => "woman",
        }
    }

    fn from(&self) -> [&'static str; 2] {
        // Until a boy's voice breaks it is that of a woman.
        let (young, old) = if self.man && self.age > BOOK.child {
            (YOUNG_MAN, OLD_MAN)
        } else {
            (YOUNG_WOMAN, OLD_WOMAN)
        };
        if self.age < BOOK.old {
            [young, old]
        } else {
            [old, young]
        }
    }

    fn throws(&self, throw: u32) -> Throat {
        let mut dice = Dice::of(self.id, throw);
        let limits = &BOOK.limits[self.kind()];
        let age = self.age as f32;
        // A high voice comes from a short throat more often than not. The other
        // way round it soon sounds like a trick.
        // Neither is anybody of nineteen as deep as one of forty.
        let young = ramp(32., 17., age);
        let high = dice.next() + 0.8 * young;
        let long = 0.85 * dice.next() - 0.35 * high - 0.5 * young;
        let mut how = Manner {
            pitch: among(limits.pitch, high),
            tract: among(limits.tract, long),
            range: dice.within(limits.range),
            pace: dice.within(limits.pace),
            bright: dice.within(limits.bright),
            pauses: 1. + 0.3 * dice.next(),
            lilt: 1.3 * dice.next(),
            drag: 0.09 * dice.next(),
            // Most have little of these, and some a good deal.
            breath: 0.5 * dice.next().powi(2),
            rough: 0.5 * dice.next().powi(2),
            nose: (1.1 * dice.next() - 0.3).max(0.),
            chest: 3. * dice.next(),
            rings: [2700. + 650. * dice.next(), 5. * dice.next()],
            tremor: 0.,
            seed: (dice.next().to_bits() >> 3) | 1,
        };
        if self.kind() == "child" {
            // The smaller the child, the shorter and the higher.
            let small = ramp(BOOK.child as f32, 5., age);
            (how.tract, how.pitch) = (how.tract - 0.03 * small, how.pitch + 0.7 * small);
            (how.rough, how.breath) = (0.2 * how.rough, 0.5 * how.breath);
        }
        // Age makes a voice hoarse, thin, slow and at last unsteady.
        let old = ramp(50., 82., age);
        how.rough = (how.rough + 0.3 * old).min(0.55);
        how.breath = (how.breath + 0.2 * old).min(0.5);
        how.pace += 0.10 * old;
        how.tremor = 0.5 * ramp(60., 85., age);
        how.pitch += if self.man { 1.5 } else { -1. } * ramp(65., 85., age);
        // All of it at once is no voice any more.
        let much = ((how.rough + how.breath + how.nose) / MUCH).max(1.);
        for it in [&mut how.rough, &mut how.breath, &mut how.nose] {
            *it /= much;
        }
        if let Some(own) = BOOK.own.get(self.id) {
            let Own {
                pitch,
                tract,
                range,
                pace,
                pauses,
                lilt,
                breath,
                rough,
                tremor,
                bright,
                chest,
                nose,
            } = *own;
            for (to, own) in [
                (&mut how.pitch, pitch),
                (&mut how.tract, tract),
                (&mut how.range, range),
                (&mut how.pace, pace),
                (&mut how.pauses, pauses),
                (&mut how.lilt, lilt),
                (&mut how.breath, breath),
                (&mut how.rough, rough),
                (&mut how.tremor, tremor),
                (&mut how.bright, bright),
                (&mut how.chest, chest),
                (&mut how.nose, nose),
            ] {
                *to = own.unwrap_or(*to);
            }
        }
        Throat {
            from: self.from(),
            how,
        }
    }

    /// They hear each other every day: they live in one house or beside each
    /// other in a row. The people of a town have no houses here, so each of
    /// them is held against those who come before him.
    fn near(&self, other: &Self, steps: usize) -> bool {
        let row = |house: &str| -> Option<(String, i32)> {
            let (row, n) = house.rsplit_once('-')?;
            Some((row.to_owned(), n.parse().ok()?))
        };
        match (self.house, other.house) {
            (Some(a), Some(b)) if a == b => true,
            (Some(a), Some(b)) => match (row(a), row(b)) {
                (Some((a, i)), Some((b, k))) => a == b && (i - k).abs() < 2,
                _ => false,
            },
            _ => steps < 7,
        }
    }
}

/// How far apart two voices of neighbours should be. From one on they are heard
/// as two people.
const FAR: f32 = 1.5;
/// So many voices are tried for each of them.
const THROWS: u32 = 120;

/// How far apart two voices are.
pub fn apart(a: &Throat, b: &Throat) -> f32 {
    if a.from[0] != b.from[0] {
        return 2. * FAR;
    }
    let [semitones, share] = BOOK.apart;
    let (a, b) = (&a.how, &b.how);
    let parts = [
        (a.pitch - b.pitch) / semitones,
        (a.tract / b.tract).ln() / share,
        (a.lilt - b.lilt) / 4.,
        (a.rough - b.rough) / 1.2,
        (a.breath - b.breath) / 1.4,
        (a.nose - b.nose) / 1.4,
        (a.bright - b.bright) / 12.,
        (a.chest - b.chest) / 12.,
    ];
    parts.iter().map(|it| it * it).sum::<f32>().sqrt()
}

/// Everybody's voice. The same people always get the same ones.
pub fn casts<'a>(people: impl Iterator<Item = Soul<'a>>) -> BTreeMap<String, Throat> {
    let mut all: Vec<Soul> = people.collect();
    // Those with a voice of their own come first, and the others keep away.
    all.sort_by_key(|it| (!BOOK.own.contains_key(it.id), it.id));
    let mut done: Vec<(Soul, Throat)> = vec![];
    for it in all {
        // Neighbours count most, and all others of the village a little.
        let others: Vec<(f32, Throat)> = (done.iter().rev().enumerate())
            .filter_map(|(steps, (other, throat))| {
                let near = it.near(other, steps);
                let here = it.house.is_some() && other.house.is_some();
                (near || here).then_some((if near { 1. } else { 1.5 }, *throat))
            })
            .collect();
        let far = |throat: &Throat| {
            let each = others.iter().map(|(by, other)| by * apart(throat, other));
            each.fold(f32::MAX, f32::min)
        };
        let mut best: Option<(f32, Throat)> = None;
        for throw in 0..THROWS {
            let throat = it.throws(throw);
            let far = far(&throat);
            if best.as_ref().is_none_or(|(most, _)| far > *most) {
                best = Some((far, throat));
            }
            if far >= FAR {
                break;
            }
        }
        done.extend(best.map(|(_, throat)| (it, throat)));
    }
    let named = |(it, throat): (Soul, Throat)| (it.id.to_owned(), throat);
    done.into_iter().map(named).collect()
}

/// Whoever is taller has a longer throat and speaks lower. `stature` is by how
/// many metres.
pub fn grown(mut it: Throat, stature: f32) -> Throat {
    it.how.tract *= 1. + 0.25 * stature;
    it.how.pitch -= 6. * stature;
    it
}

#[cfg(test)]
mod tests {
    use super::*;

    fn soul<'a>(id: &'a str, man: bool, age: u32, house: &'a str) -> Soul<'a> {
        Soul {
            id,
            man,
            age,
            house: Some(house),
        }
    }

    #[test]
    fn a_voice_follows_from_who_somebody_is() {
        let all = [
            soul("a-boy", true, 9, "west-1"),
            soul("a-man", true, 30, "west-1"),
            soul("an-old-man", true, 78, "west-1"),
            soul("an-old-woman", false, 70, "west-1"),
        ];
        let it = casts(all.into_iter());
        assert_eq!(it, casts(all.into_iter().rev()));
        assert_eq!(it["a-boy"].from[0], YOUNG_WOMAN);
        assert_eq!(it["a-man"].from[0], YOUNG_MAN);
        assert_eq!(it["an-old-woman"].from[0], OLD_WOMAN);
        let old = it["an-old-man"].how;
        assert!(old.tremor > 0.3 && it["a-man"].how.tremor == 0.);
        assert!(old.rough > it["a-man"].how.rough && it["a-boy"].how.tract < 0.95);
        let tall = grown(it["a-man"], 0.1).how;
        assert!(tall.tract > it["a-man"].how.tract && tall.pitch < it["a-man"].how.pitch);
    }

    #[test]
    fn six_men_of_one_house_are_six_voices() {
        let ids = ["a", "b", "c", "d", "e", "f"];
        let it = casts(ids.into_iter().map(|id| soul(id, true, 30, "east-2")));
        let all: Vec<_> = it.values().collect();
        for (i, a) in all.iter().enumerate() {
            for b in &all[..i] {
                assert!(apart(a, b) >= 1., "{a:?} and {b:?}");
            }
        }
    }
}
