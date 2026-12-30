//! Wood for the fire. He cuts the rods of a hazel stool, binds them into a
//! faggot and sells it to somebody who burns it (`trade`). He gets better at it
//! by doing it: fewer strokes for a rod, and a better faggot in the end.
//! assets/life/wood.json says where the stools are, and assets/life/rods.json
//! what stands on one of them.
use super::{At, Basis, Lying, Parish, Place as Where, Skill, Thing, man::Man};
use serde::{Deserialize, Serialize};
use std::sync::LazyLock;

pub const FAGGOT: &str = "faggot";
const HATCHET: &str = "hatchet";
/// So many rods stand on a stool and go into one faggot, which has so many
/// bonds.
pub const RODS: usize = 12;
pub const BONDS: usize = 2;

/// Metres of green hazel that one stroke goes through at first, and those of a
/// master. The arm of a strong man adds a share to it.
const BITES: [f32; 2] = [0.009, 0.026];
const STRONG: f32 = 0.3;
/// How poor the first ones are that he binds, as wear.
const POOR: f32 = 0.6;
/// What he learns by it, as a share of the time.
const LEARNS: [(Skill, f32); 2] = [(Skill::Wood, 1.), (Skill::Strength, 0.5)];

/// How something is turned and where it is, as tools/blender/rods.py writes it.
#[derive(Clone, Copy, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Place {
    pub turn: [f32; 4],
    pub at: [f32; 3],
}

/// One rod: which part of the model it is, how thick at the cut, in metres, and
/// where it is on the stool and in the faggot.
#[derive(Clone, Copy, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Rod {
    pub part: usize,
    pub thick: f32,
    pub stands: Place,
    pub bound: Place,
}

/// A stool that he may cut.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Hazel {
    pub id: String,
    /// Its middle, and the way that he looks when he cuts there.
    pub at: [f32; 2],
    pub faces: [f32; 2],
    #[serde(rename = "basis")]
    _basis: Basis,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Woods {
    #[serde(rename = "about")]
    _about: String,
    stools: Vec<Hazel>,
}

static WOODS: LazyLock<Woods> = LazyLock::new(|| {
    let text = include_str!("../../assets/life/wood.json");
    serde_json::from_str(text).expect("assets/life/wood.json")
});

/// Those on the slope behind Castle Urquhart.
static GLEN: LazyLock<Woods> = LazyLock::new(|| {
    let text = include_str!("../../assets/life/highlands-wood.json");
    serde_json::from_str(text).expect("assets/life/highlands-wood.json")
});

static ALL: LazyLock<[Rod; RODS]> = LazyLock::new(|| {
    let text = include_str!("../../assets/life/rods.json");
    serde_json::from_str(text).expect("assets/life/rods.json")
});

/// The rods of a stool, in the order in which he takes them.
pub fn rods() -> &'static [Rod; RODS] {
    &ALL
}

/// The stools that he may cut in this place.
pub fn stools(place: Where) -> &'static [Hazel] {
    match place {
        Where::Wharram => &WOODS.stools,
        Where::Urquhart => &GLEN.stools,
        _ => &[],
    }
}

/// What he has done at a stool. Nothing grows there again this autumn.
#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields, default)]
pub struct Stool {
    /// So many of its rods are off.
    pub cut: usize,
    /// So many bonds are round them. With the last one they are a faggot, and
    /// no longer belong to the stool.
    pub bonds: usize,
}

impl Stool {
    pub fn is_empty(&self) -> bool {
        self.bonds >= BONDS
    }
}

impl Man {
    /// Where he has something to cut with.
    pub fn hatchet(&self) -> Option<At> {
        let mut all = self.loose();
        all.find(|(_, it)| it.kind == HATCHET).map(|(at, _)| at)
    }
}

impl Parish {
    pub fn stool(&self, id: &str) -> Stool {
        self.stools.get(id).copied().unwrap_or_default()
    }

    /// How many strokes a rod takes that is so thick.
    pub fn strokes(&self, thick: f32) -> u32 {
        let grown = |skill| self.man.skills.grown(skill);
        let own = BITES[0] + (BITES[1] - BITES[0]) * grown(Skill::Wood);
        let bite = own * (1. + STRONG * grown(Skill::Strength));
        (thick / bite).ceil().max(1.) as u32
    }

    /// The next rod of this stool is off.
    pub fn cuts(&mut self, id: &str) {
        let stool = self.stools.entry(id.into()).or_default();
        stool.cut = (stool.cut + 1).min(RODS);
    }

    /// One more bond is round them. With the last one a faggot lies there.
    pub fn binds(&mut self, id: &str, at: [f32; 3], turn: f32) {
        let stool = self.stools.entry(id.into()).or_default();
        if stool.cut < RODS || stool.is_empty() {
            return;
        }
        stool.bonds += 1;
        if !stool.is_empty() {
            return;
        }
        let worn = POOR * (1. - self.man.skills.grown(Skill::Wood));
        let faggot = Thing {
            worn,
            ..Thing::new(FAGGOT)
        };
        self.lay(faggot, at, turn);
    }

    /// He has worked with wood for so many seconds.
    pub fn works_wood(&mut self, seconds: f64) {
        self.trains(&LEARNS, seconds);
    }

    /// He sets down what he has on his shoulder.
    pub fn sets_down(&mut self, at: [f32; 3], turn: f32) {
        if let Some(thing) = self.man.shoulder.take() {
            self.lay(thing, at, turn);
        }
    }

    /// Whoever has bought it brings it into the house, where it waits for the
    /// fire. Returns whether that is so with this one.
    pub fn stows(&mut self, i: usize) -> bool {
        let bought = |it: &Lying| {
            let who = it
                .thing
                .whose
                .as_ref()
                .filter(|_| it.thing.kind == FAGGOT)?;
            self.chests.contains_key(who).then(|| who.clone())
        };
        let Some(who) = self.lying.get(i).and_then(bought) else {
            return false;
        };
        let thing = Thing {
            whose: None,
            ..self.lying.remove(i).thing
        };
        super::things::heap(&mut self.chests.entry(who).or_default().things, thing);
        true
    }

    pub(super) fn wood_is_sound(&self) -> bool {
        (self.stools.values()).all(|it| it.cut <= RODS && it.bonds <= BONDS)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{DAY, Date, Kinds, Moment, Visit, money::Purse, traders};

    fn parish(day: i64, hour: f64) -> (Parish, Kinds) {
        let kinds = Kinds::read().unwrap();
        let mut it = Parish::begin(&kinds, &[]);
        (it.man.sword, it.man.purse) = (None, Purse::of(0));
        it.man.pack.clear();
        let (year, month) = (1368, 9);
        it.now = Moment::at(Date { year, month, day }, hour);
        (it.man.body.hunger, it.man.body.tired) = (0., 0.);
        (it, kinds)
    }

    /// He sells what he has on his shoulder. Returns what he gets for it.
    fn sells(it: &mut Parish, kinds: &Kinds) -> Result<u32, crate::parish::No> {
        let mut visit = Visit::new(traders().find(|it| it.who == "joan").unwrap());
        let all = visit.offers(it, kinds);
        let i = all.iter().position(|line| line.kind.id == FAGGOT).unwrap();
        if let Some(no) = all[i].no {
            return Err(no);
        }
        let before = it.man.purse.sum();
        assert!(visit.sell(it, kinds, i));
        Ok(it.man.purse.sum() - before)
    }

    #[test]
    fn every_stool_and_every_rod_is_where_it_should_be() {
        assert!(!stools(Where::Wharram).is_empty() && stools(Where::York).is_empty());
        let all = [Where::Wharram, Where::Urquhart].map(stools);
        let mut names: Vec<_> = all.iter().copied().flatten().map(|it| &it.id).collect();
        names.sort_unstable();
        assert!(names.windows(2).all(|two| two[0] != two[1]));
        for it in all.into_iter().flatten() {
            let [x, y] = it.faces;
            assert!((x.hypot(y) - 1.).abs() < 0.01, "{}", it.id);
        }
        let mut parts = rods().map(|rod| rod.part);
        parts.sort_unstable();
        assert!(parts.into_iter().eq(0..RODS));
        for rod in rods() {
            assert!((0.02..0.04).contains(&rod.thick));
            for it in [rod.stands, rod.bound] {
                assert!((it.turn.iter().map(|x| x * x).sum::<f32>() - 1.).abs() < 1e-3);
            }
            assert!((0.15..0.35).contains(&rod.stands.at[2]));
        }
    }

    #[test]
    fn a_rod_needs_fewer_strokes_the_better_he_is() {
        let (mut it, _) = parish(6, 9.);
        let all = |it: &Parish| rods().iter().map(|rod| it.strokes(rod.thick)).sum::<u32>();
        let first = all(&it);
        assert!(
            rods()
                .iter()
                .all(|rod| (3..=4).contains(&it.strokes(rod.thick)))
        );
        let mut last = first;
        for _ in 0..12 {
            it.practise(Skill::Wood, 40.);
            let now = all(&it);
            assert!(now <= last);
            last = now;
        }
        assert!(2 * last < first, "{first} strokes, then {last}");
        // A strong arm alone helps a little.
        let (mut it, _) = parish(6, 9.);
        it.practise(Skill::Strength, 600.);
        assert!(all(&it) < first && all(&it) > last);
    }

    #[test]
    fn twelve_rods_make_one_faggot_and_the_stool_is_bare() {
        let (mut it, kinds) = parish(6, 9.);
        let id = stools(Where::Wharram)[0].id.as_str();
        let had = it.lying.len();
        it.binds(id, [0.; 3], 0.);
        assert_eq!((it.lying.len(), it.stool(id).bonds), (had, 0));
        for _ in 0..RODS + 3 {
            it.cuts(id);
        }
        assert_eq!(it.stool(id).cut, RODS);
        it.binds(id, [1., 2., 0.], 0.5);
        assert_eq!((it.lying.len(), it.stool(id).is_empty()), (had, false));
        for _ in 0..2 {
            it.binds(id, [1., 2., 0.], 0.5);
        }
        assert_eq!((it.lying.len(), it.stool(id).is_empty()), (had + 1, true));
        assert_eq!(it.lying[had].thing.worn, POOR);
        it.check(&kinds).unwrap();
        // Kept with the rest, and nothing of it in a village that is new.
        let text = serde_json::to_string(&it).unwrap();
        assert_eq!(serde_json::from_str::<Parish>(&text).unwrap(), it);
        let new = serde_json::to_string(&Parish::begin(&kinds, &[])).unwrap();
        assert!(!new.contains("stools") && !new.contains("shoulder"));
    }

    #[test]
    fn he_learns_wood_and_gets_stronger_by_it() {
        let (mut it, _) = parish(6, 9.);
        let levels =
            |it: &Parish| [Skill::Wood, Skill::Strength].map(|skill| it.man.skills.level(skill));
        let before = levels(&it);
        // The first new level comes within half a day of work.
        let mut hours = 0.;
        while levels(&it)[0] == before[0] {
            it.works_wood(600.);
            hours += 1. / 6.;
        }
        assert!((2.0..5.).contains(&hours), "{hours} hours");
        while levels(&it)[1] == before[1] {
            it.works_wood(600.);
            hours += 1. / 6.;
        }
        assert!((12.0..40.).contains(&hours), "{hours} hours");
        assert_eq!(
            it.man.skills.level(Skill::Herbs),
            Skill::Herbs.about().start
        );
    }

    #[test]
    fn the_brewer_pays_for_wood_until_she_has_enough_and_then_burns_it() {
        // Wednesday, the day after a brewing.
        let (mut it, kinds) = parish(6, 9.);
        let faggot = |worn| Thing {
            worn,
            ..Thing::new(FAGGOT)
        };
        let coins = it.chests["joan"].purse.sum();
        let mut paid = vec![];
        let no = loop {
            it.man.shoulder = Some(faggot(POOR));
            match sells(&mut it, &kinds) {
                Ok(sum) => paid.push(sum),
                Err(no) => break no,
            }
            // It is hers, and he has it on his shoulder until he sets it down.
            let own = it.man.shoulder.as_ref().unwrap();
            assert_eq!(own.whose.as_deref(), Some("joan"));
            it.sets_down([0.; 3], 0.);
            let last = it.lying.len() - 1;
            assert!(it.man.shoulder.is_none() && it.stows(last) && !it.stows(0));
            assert!(paid.len() < 20);
        };
        assert_eq!(no, crate::parish::No::Enough);
        assert!((3..=8).contains(&paid.len()) && paid.iter().all(|sum| *sum == 1));
        assert_eq!(it.chests["joan"].purse.sum(), coins - paid.len() as u32);
        let has = |it: &Parish| {
            let own = it.chests["joan"]
                .things
                .iter()
                .filter(|it| it.kind == FAGGOT);
            own.map(|it| it.count).sum::<u32>()
        };
        assert_eq!(has(&it), paid.len() as u32);
        // Nobody can buy it from her again.
        let visit = Visit::new(traders().find(|it| it.who == "joan").unwrap());
        assert!(
            visit
                .wares(&it, &kinds)
                .iter()
                .all(|line| line.kind.id != FAGGOT)
        );
        // On Friday she brews, and then she needs some more.
        it.man.shoulder = None;
        it.pass(2. * DAY + 3600., false);
        assert!(has(&it) < paid.len() as u32);
        it.man.shoulder = Some(faggot(0.));
        assert_eq!(sells(&mut it, &kinds), Ok(2));
    }

    #[test]
    fn a_faggot_on_his_shoulder_does_not_go_into_the_pack() {
        let (mut it, kinds) = parish(6, 9.);
        it.man.shoulder = Some(Thing::new(FAGGOT));
        assert!(it.man.load(&kinds) > 5.);
        assert!(!it.man.pack_up(At::Shoulder) && it.man.shoulder.is_some());
        it.check(&kinds).unwrap();
        // Whoever takes one that somebody has bought has taken it from him.
        it.man.shoulder = Some(Thing {
            whose: Some("joan".into()),
            ..Thing::new(FAGGOT)
        });
        it.sets_down([0.; 3], 0.);
        let last = it.lying.len() - 1;
        assert!(it.deeds.is_empty() && it.shoulders(last));
        assert_eq!(it.deeds.len(), 1);
        assert!(!it.shoulders(last));
    }
}
