//! Rods, faggots and his hands on them, without a picture.
use super::*;
use crate::{
    menu::Shelf,
    parish::{Asked, Date, Moment, Skill, Thing, Wants, money::written},
    people::{
        joint,
        stroke::search::{bends, turns},
    },
    viewer::{input, living::folk::tests::Stage},
};
use std::{collections::BTreeMap, time::Duration};

const PLACES: &str = r#"{ "about": "", "lanes": [{ "name": "lane", "points": [[-30, 9], [-10, 9]] }],
    "places": [
    { "id": "barn", "at": [-10, 9], "faces": [-1, 0], "does": "work", "basis": "C" }
] }"#;
const ROUNDS: &str = r#"{ "about": "", "days": [
    { "id": "out", "basis": "C", "legs": [
        { "from": 0.2, "to": "barn" }, { "from": 12, "to": "barn" }] }
], "rounds": [
    { "who": "alan", "pace": 1.35, "work": "out" }
] }"#;

/// The player and the man who buys for the brewer, on level ground.
fn stage(hour: f64) -> Stage {
    let eye = Vec2::new(-24., 15.);
    let ends = [Vec2::new(-42., 0.), Vec2::new(0., 40.)];
    let floor = Footing::level(ends, eye).unwrap();
    let mut it = Stage::elsewhere(&["william", "alan"], [PLACES, ROUNDS], floor, eye);
    let walk = it.bout.duel.walk(0);
    it.living
        .systems
        .wood
        .settle(Some(walk), Place::Wharram, &mut it.floor);
    let (year, month, day) = (1368, 9, 6);
    it.living.parish.now = Moment::at(Date { year, month, day }, hour);
    it.living.parish.man.sword = None;
    it.living.parish.man.pack.clear();
    it.draw(0.);
    it
}

fn wood(it: &Stage) -> &Wood {
    &it.living.systems.wood
}

/// He looks at this place and does what is offered there.
fn does(it: &mut Stage, at: Vec3, line: &str) {
    let way = at - it.view.eye;
    it.view = chase::control(it.view.eye, way.normalize());
    it.draw(1. / 60.);
    it.draw(1. / 60.);
    let hint = it.living.hint();
    assert!(hint.contains(line), "{line}: {hint}");
    assert!(it.press(K::KeyX), "{line}");
}

/// Somebody who watches him at it: how far his hands were from what they held,
/// how far his arms were bent and turned, and how fast things went.
#[derive(Default)]
struct Watch {
    pains: BTreeMap<String, [[f32; 7]; 2]>,
    last: Option<Vec<Mat4>>,
    fast: f32,
    /// The balls of his feet, and how fast and how far the lower one of them,
    /// which carries him, went while he was at work in one place.
    feet: Option<[Vec3; 2]>,
    slid: BTreeMap<String, [f32; 2]>,
}

impl Watch {
    fn sees(&mut self, it: &mut Stage, hz: f32, until: impl Fn(&Stage) -> bool) -> f32 {
        // He may have been put somewhere else meanwhile.
        self.feet = None;
        for k in 0..(200. * hz) as usize {
            it.draw(1. / hz);
            let own = wood(it);
            let doing = match own.job.as_ref().map(|it| &it.does) {
                Some(Does::Cuts(it)) => match (it.stroke, it.lays) {
                    (_, Some(at)) => format!("lays {at:.1}"),
                    (Some(at), _) => format!("cuts {at:.1}"),
                    _ => "reaches".into(),
                },
                Some(Does::Binds(_, at)) => format!("binds {at:.1}"),
                Some(Does::Lifts(at)) => format!("lifts {at:.1}"),
                Some(Does::Lowers(at)) => format!("lowers {at:.1}"),
                Some(Does::Goes(..)) => "goes".into(),
                None => "walks".into(),
            };
            // His last step goes into the beginning of the work. When the
            // rod is out of his hand he steps to the next one.
            let stands = match own.job.as_ref().map(|it| &it.does) {
                Some(Does::Cuts(it)) => {
                    it.stroke.is_some() || it.lays.is_some_and(|at| at <= strokes::LETS_GO)
                }
                Some(Does::Binds(_, at) | Does::Lifts(at) | Does::Lowers(at)) => *at > 0.4,
                _ => false,
            };
            let walk = own.walk.as_ref().unwrap();
            for i in [0, 1] {
                if let Some(missed) = own.missed[i] {
                    let [bend, roll, elbow] = bends(walk, &it.frames[0], i).map(f32::abs);
                    let worst = &mut self.pains.entry(doing.clone()).or_default()[i];
                    let [out, across] = turns(walk, &it.frames[0], i);
                    let now = [missed, bend, roll, elbow, out, -out, across];
                    *worst = std::array::from_fn(|k| worst[k].max(now[k]));
                }
            }
            let frame = &it.frames[0];
            let feet = [0, 1].map(|i| {
                let ball = Vec3::new(0., -0.17, 0.02);
                let bone = frame.joints[joint::limb(i) + joint::TOE];
                frame.root + frame.facing.unwrap() * bone.point(ball)
            });
            if let Some(last) = self.feet.replace(feet) {
                let lower = |feet: &[Vec3; 2]| usize::from(feet[1].z < feet[0].z);
                let i = lower(&feet);
                let far = last[i].truncate().distance(feet[i].truncate());
                if i == lower(&last) && stands && far > 0. {
                    let [fast, whole] = self.slid.entry(doing).or_default();
                    *fast = fast.max(far * hz);
                    *whole += far;
                }
            }
            // Every rod goes from its place to the next one without a leap.
            let rods = own.sight.stools.iter().filter_map(|it| it.rods.as_ref());
            let rods: Vec<_> = rods.flatten().copied().collect();
            if let Some(last) = self.last.replace(rods.clone())
                && last.len() == rods.len()
            {
                for (a, b) in last.iter().zip(&rods) {
                    for z in [0., 0.7, 2.] {
                        let [a, b] = [a, b].map(|m| m.transform_point3(Vec3::Z * z));
                        self.fast = self.fast.max(a.distance(b) * hz);
                    }
                }
            }
            if until(it) {
                return k as f32 / hz;
            }
        }
        panic!("it is never so far: {:?}", wood(it).job);
    }

    /// Nothing of it hurts.
    fn judge(&self) {
        for (doing, hands) in &self.pains {
            println!("{doing:>12}: {hands:.3?}");
        }
        for (doing, hands) in &self.pains {
            for [missed, bend, roll, elbow, out, into, across] in hands {
                assert!(
                    *missed < 0.01 && *bend < 40. && *roll < 78. && *elbow < 136.,
                    "{doing}: {hands:?}"
                );
                // No elbow is wrung before his belly.
                assert!(
                    *out < 45. && *into < 80. && *across < 30.,
                    "{doing}: {hands:?}"
                );
            }
        }
    }
}

fn hold_down(it: &mut Stage, down: bool) {
    it.bout.hear(input::Act::Strike(down), Duration::ZERO, 0.);
}

fn cut(it: &Stage) -> usize {
    it.living
        .parish
        .stool(&wood::stools(Place::Wharram)[0].id)
        .cut
}

#[test]
fn whoever_asks_him_at_the_hazel_gets_his_answer_before_the_work() {
    let mut it = stage(9.);
    let stool = wood(&it).spots[0].stool.offset;
    let [at, front] = wood(&it).spots[0].stand(0);
    it.moves(at - 0.8 * front);
    it.living.parish.man.carry(Thing::new("hatchet"));
    does(&mut it, stool + 0.6 * Vec3::Z, "Cut the rods");
    let begun = |it: &Stage| it.living.hint().starts_with("X   Hold to cut");
    Watch::default().sees(&mut it, 60., begun);
    // Alan stands beside him, and has seen something of his with him.
    let beside = 1.5 * front.perp();
    (it.living.systems.folk).bring("alan", [at + beside, -beside]);
    it.draw(1. / 60.);
    let parish = &mut it.living.parish;
    let stone = Thing {
        whose: Some("alan".into()),
        ..Thing::new("whetstone")
    };
    parish.lay(stone, [0.; 3], 0.);
    parish.take(parish.lying.len() - 1).unwrap();
    assert!(parish.man.put_away());
    let deed = parish.deeds.len() - 1;
    assert!(parish.finds(deed, "alan", at));
    parish.asked = Some(Asked {
        who: "alan".into(),
        deed,
        wants: Wants::Back,
    });
    for _ in 0..120 {
        it.draw(1. / 60.);
        assert!(!begun(&it) && it.living.parish.asked.is_some());
    }
    assert!(it.living.hint().starts_with("X   Give it back"));
    // The rods are still there afterwards.
    assert!(it.press(K::KeyX) && it.living.parish.asked.is_none());
    it.draw(1. / 60.);
    assert!(begun(&it), "{}", it.living.hint());
}

#[test]
fn soles_as_he_cuts_binds_lifts_and_lowers() {
    let mut it = stage(9.);
    let spot = &wood(&it).spots[0];
    let [stool, heap] = [spot.stool.offset, spot.heap.offset];
    let [at, front] = spot.stand(0);
    it.moves(at - 0.8 * front);
    it.living.parish.man.carry(Thing::new("hatchet"));
    does(&mut it, stool + 0.6 * Vec3::Z, "Cut the rods");
    let mut feet = soles::Soles::new(&it, 0);
    feet.until(&mut it, |s| wood(s).at_work());
    hold_down(&mut it, true);
    feet.until(&mut it, |s| wood(s).job.is_none());
    hold_down(&mut it, false);
    assert_eq!(cut(&it), RODS);
    feet.check(&mut it, "cut", [[10.8, 5.], [5.3, 4.]]);

    does(&mut it, heap, "Bind the rods");
    let mut feet = soles::Soles::new(&it, 0);
    feet.until(&mut it, |s| wood(s).job.is_none());
    feet.check(&mut it, "bind", [[7.4, 16.], [6.8, 32.]]);

    let load = it
        .living
        .parish
        .lying
        .iter()
        .find(|x| x.thing.kind == FAGGOT)
        .unwrap();
    let at = load.at;
    does(&mut it, at.into(), "Lift the faggot");
    let mut feet = soles::Soles::new(&it, 0);
    feet.until(&mut it, |s| wood(s).job.is_none());
    assert!(it.living.parish.man.shoulder.is_some());
    feet.check(&mut it, "lift wood", [[1.0, 0.9], [0.3, 0.5]]);

    it.moves(Vec2::new(-26., 12.));
    let at = it.view.eye + Vec3::new(0.1, 1., -1.6);
    does(&mut it, at, "Set down the faggot");
    let mut feet = soles::Soles::new(&it, 0);
    feet.until(&mut it, |s| wood(s).job.is_none());
    assert!(it.living.parish.man.shoulder.is_none());
    feet.check(&mut it, "lower wood", [[0.1, 0.3], [0.1, 0.3]]);
}

#[test]
fn he_cuts_a_stool_binds_the_rods_and_sells_them_to_the_brewer() {
    for hz in [60., 30.] {
        let mut it = stage(9.);
        let [stool, heap] = {
            let spot = &wood(&it).spots[0];
            [spot.stool.offset, spot.heap.offset]
        };
        // Without anything to cut with he cannot begin.
        let [at, front] = wood(&it).spots[0].stand(0);
        let start = at - 0.8 * front;
        it.moves(start);
        does(&mut it, stool + 0.6 * Vec3::Z, "Cut the rods");
        assert!(wood(&it).job.is_none() && cut(&it) == 0);
        it.living.parish.man.carry(Thing::new("hatchet"));
        does(&mut it, stool + 0.6 * Vec3::Z, "Cut the rods");
        let mut watch = Watch::default();
        watch.sees(
            &mut it,
            hz,
            |it| matches!(&wood(it).job, Some(Job { does: Does::Cuts(it), .. }) if it.at_work()),
        );
        // Nothing falls while he does not hold the key down.
        for _ in 0..60 {
            it.draw(1. / 60.);
        }
        assert_eq!(cut(&it), 0);
        let since = it.living.parish.now;
        hold_down(&mut it, true);
        let took = watch.sees(&mut it, hz, |it| wood(it).job.is_none());
        hold_down(&mut it, false);
        let hours = it.living.parish.now.since(since) / 3600.;
        println!("{took:.0} s for {} rods, {hours:.2} hours", cut(&it));
        assert_eq!(cut(&it), RODS);
        assert!((25.0..100.).contains(&took) && (0.4..1.8).contains(&hours));

        does(&mut it, heap, "Bind the rods");
        let took = watch.sees(&mut it, hz, |it| {
            wood(it).job.is_none() && it.living.parish.stool("home").is_empty()
        });
        println!("{took:.1} s to bind them");
        let lies = |it: &Stage| {
            let mut all = it.living.parish.lying.iter();
            all.position(|it| it.thing.kind == FAGGOT)
        };
        let at = it.living.parish.lying[lies(&it).unwrap()].at;
        does(&mut it, at.into(), "Lift the faggot");
        watch.last = None;
        let took = watch.sees(&mut it, hz, |it| {
            wood(it).job.is_none() && it.living.parish.man.shoulder.is_some()
        });
        println!("{took:.1} s to lift it");
        assert!(lies(&it).is_none() && it.living.is_laden());

        // He sets it down and takes it up again where he likes.
        it.moves(Vec2::new(-26., 12.));
        let feet = it.view.eye - 1.6 * Vec3::Z;
        does(
            &mut it,
            feet + Vec3::new(0.1, 1., 0.),
            "Set down the faggot",
        );
        watch.sees(&mut it, hz, |it| it.living.parish.man.shoulder.is_none());
        let at = it.living.parish.lying[lies(&it).unwrap()].at;
        it.draw(1. / hz);
        does(&mut it, at.into(), "Lift the faggot");
        watch.sees(&mut it, hz, |it| {
            wood(it).job.is_none() && it.living.parish.man.shoulder.is_some()
        });
        // Alan buys for the brewer. What he has sold he sets down for her.
        it.moves(Vec2::new(-11.7, 9.));
        it.draw(1. / hz);
        let alan = it.at(1).extend(it.view.eye.z);
        does(&mut it, alan, "Trade with Alan");
        let (_, rows) = it.living.deals(Shelf::Sell);
        let row = rows.iter().position(|row| row.name == "Faggot of hazel");
        let (row, had) = (row.unwrap(), it.living.parish.man.purse.sum());
        println!("{:?}", rows[row]);
        assert!(!it.living.deal(Shelf::Sell, row));
        let paid = it.living.parish.man.purse.sum() - had;
        assert!((1..=2).contains(&paid) && rows[row].amount == written(paid));
        watch.sees(&mut it, hz, |it| it.living.parish.man.shoulder.is_none());
        // She brings it in when he is gone.
        assert!(lies(&it).is_some());
        it.moves(Vec2::new(-38., 30.));
        it.draw(1. / hz);
        it.draw(1. / hz);
        let joan = &it.living.parish.chests["joan"].things;
        assert!(lies(&it).is_none() && joan.iter().any(|it| it.kind == FAGGOT));

        watch.judge();
        println!("the rods go {:.1} m/s", watch.fast);
        assert!(watch.fast < 9.);
        for (doing, [fast, far]) in &watch.slid {
            if *far > 0.0002 {
                println!("{doing:>12}: his foot goes {far:.4} m, {fast:.3} m/s");
            }
            assert!(*fast < 0.05 && *far < 0.01, "{doing}: {far} m, {fast} m/s");
        }
        assert!(it.living.parish.man.skills.way(Skill::Wood) > 0.1);
        assert!(it.living.parish.man.skills.way(Skill::Strength) > 0.01);
    }
}

#[test]
fn every_stool_has_its_models_and_room_around_it() {
    let it = stage(9.);
    let own = wood(&it);
    assert_eq!(own.spots.len(), wood::stools(Place::Wharram).len());
    assert_eq!(own.sight.stools.len(), own.spots.len());
    let models = crate::scene::objects::list().unwrap();
    for name in ["hazel-stool", "hazel-rods"] {
        let model = models.iter().find(|it| it.name == name).unwrap();
        for place in [Place::Wharram, Place::Urquhart] {
            assert!(model.copies >= wood::stools(place).len(), "{name}");
        }
    }
    let free = |a: Vec2, b: Vec2| rest::free(&it.floor, it.view.eye.z, [a, b]);
    for spot in &own.spots {
        let ways = [spot.stand(0)[0], spot.bond(0)[0], spot.bond(1)[0]];
        for pair in ways.windows(2) {
            assert!(free(pair[0], pair[1]), "{}", spot.hazel.id);
        }
        // Nobody stands in the rods of the next one.
        for other in own.spots.iter().filter(|it| it.hazel.id != spot.hazel.id) {
            let far = other.heap.offset.distance(spot.stool.offset);
            assert!(far > 1.4, "{} and {}", spot.hazel.id, other.hazel.id);
        }
    }
}

#[test]
fn nobody_holds_on_to_a_faggot_in_the_dark() {
    let mut it = stage(9.);
    it.living.parish.man.shoulder = Some(Thing::new(FAGGOT));
    for _ in 0..30 {
        it.draw(1. / 60.);
    }
    assert!(wood(&it).load.is_some() && it.living.is_laden());
    let had = it.living.parish.lying.len();
    it.living.passage = Some(Passage {
        seconds: 60.,
        asleep: false,
        age: FADE + 0.1,
        line: "",
    });
    it.draw(1. / 60.);
    let parish = &it.living.parish;
    assert!(parish.man.shoulder.is_none() && parish.lying.len() == had + 1);
    assert!(!it.living.is_laden() && wood(&it).load.is_none());
}
