//! Horses that are led and tied up, without a picture.
use super::*;
use crate::viewer::living::folk::tests::Stage;
use std::f32::consts::{FRAC_PI_2, PI};

const ITEMS: [&str; 9] = [
    "skin",
    "mane",
    "halter",
    "lead",
    "bridle",
    "reins",
    "reins-held",
    "blanket",
    "saddle",
];

pub fn herd(names: &[&str], floor: &mut Footing) -> Horses {
    let build = Arc::new(Build::pony(1.).unwrap());
    let items = ITEMS.map(String::from);
    let mut all = Horses::default();
    for who in names {
        (all.brings(who, build.clone(), &items, floor)).unwrap();
    }
    all
}

/// The player stands there, with this horse left at some other place.
fn stage(who: &str, eye: Vec2, place: [Vec2; 2]) -> Stage {
    with_saddle(who, eye, place, false)
}

fn with_saddle(who: &str, eye: Vec2, place: [Vec2; 2], saddled: bool) -> Stage {
    let mut it = Stage::small(eye);
    brings(&mut it, who, place, saddled);
    it.draw(0.);
    it
}

/// This horse has been left there.
pub fn brings(it: &mut Stage, who: &str, [at, faces]: [Vec2; 2], saddled: bool) {
    let men = it.living.cast.len();
    let walk = it.bout.duel.walk(0);
    let horses = herd(&[who], &mut it.floor);
    it.living.systems.horses = Horses {
        men,
        walk: Some(walk),
        ..horses
    };
    let own = Kept::of(who).unwrap();
    it.living.parish.leaves(own, [at, faces], None, saddled);
}

fn horse(it: &Stage) -> &Horse {
    &it.living.systems.horses.all[0]
}

/// He looks that way, and his keys lead him so.
fn looks(it: &mut Stage, way: Vec2) {
    let eye = it.view.eye;
    it.view = chase::control(eye, way.extend(0.));
}

fn holds(it: &mut Stage, key: K, down: bool) {
    let act = crate::viewer::input::Act::Key(key, down);
    it.bout.hear(act, std::time::Duration::ZERO, 0.);
}

/// He presses a key for a moment, shorter than any picture lasts.
fn taps(it: &mut Stage, key: K) {
    holds(it, key, true);
    holds(it, key, false);
}

/// How near the horse has come to him, and how far his halter was away.
#[derive(Debug)]
struct Seen {
    near: f32,
    far: f32,
    fast: f32,
    /// Seconds in a row for which the rope has held him while she stood.
    held: f32,
}

/// He goes on for so many seconds. Nothing of the horse is ever in a wall.
fn goes(it: &mut Stage, hz: f32, seconds: f32) -> Seen {
    let mut seen = Seen {
        near: f32::MAX,
        far: 0.,
        fast: 0.,
        held: 0.,
    };
    let mut held = 0.;
    for _ in 0..(seconds * hz) as u32 {
        let was = it.view.eye.truncate();
        it.draw(1. / hz);
        let him = horse(it);
        let body = body(him.at(), him.strider.bearing());
        let eye = it.view.eye.truncate();
        let halter = him.point("halter").unwrap().truncate();
        seen.near = seen.near.min(body.distance(eye));
        seen.far = seen.far.max(halter.distance(eye));
        seen.fast = seen.fast.max(him.strider.speed());
        let stands = him.strider.speed() == 0. && was.distance(eye) < 0.1 / hz;
        let tight = halter.distance(eye) > rope::REACH - 0.1;
        held = if stands && tight { held + 1. / hz } else { 0. };
        seen.held = seen.held.max(held);
        let own = him.solid;
        let was = std::mem::replace(&mut it.floor.moving[own], neighbours::NOWHERE);
        assert!(it.floor.holds(body), "in a wall at {}", body.centre);
        it.floor.moving[own] = was;
    }
    seen
}

#[test]
fn he_wears_what_he_is_given_and_keeps_his_skin() {
    let mut floor = Footing::level([Vec2::splat(-9.), Vec2::splat(9.)], Vec2::ZERO).unwrap();
    let mut horses = herd(&["bay"], &mut floor);
    horses.wear(0, &["saddle"]).unwrap();
    assert_eq!(horses.all[0].dress, 0b1_0000_0011);
    assert!(horses.wear(0, &["halter", "crown"]).is_err());
    assert_eq!(horses.all[0].dress, 0b1_0000_0011);
    horses.wear(0, &[]).unwrap();
    assert_eq!(horses.all[0].dress, 0b0011);
    assert!(horses.wear(1, &[]).is_err());
    let build = horses.all[0].build.clone();
    assert!(horses.brings("mule", build, &[], &mut floor).is_err());
}

#[test]
fn nobody_moves_a_horse_that_nobody_sees() {
    let eye = Vec3::new(0., 0., 1.6);
    let lens = scene::Camera::new(eye, Vec3::new(0., 10., 1.6), 75.).unwrap();
    for (x, y, so) in [
        (0., 30., true),
        (25., 30., true),
        (0., -6., true),
        (0., -30., false),
        (60., 5., false),
        (0., 130., false),
    ] {
        assert_eq!(seen(&lens, Vec3::new(x, y, 0.)), so, "{x} {y}");
    }
}

#[test]
fn a_horse_goes_with_whoever_leads_him() {
    for hz in [30., 60., 144., 240.] {
        // Her head is before him.
        let mut it = stage("brown", Vec2::new(5., 0.), [Vec2::new(5., 2.2), -Vec2::Y]);
        looks(&mut it, Vec2::Y);
        it.draw(0.01);
        assert_eq!(it.living.hint(), "X   Lead John Carter's brown mare");
        assert!(it.press(K::KeyX));
        assert_eq!(it.living.parish.rope.as_deref(), Some("brown"));
        // He turns round and goes away with her.
        looks(&mut it, -Vec2::Y);
        holds(&mut it, K::KeyW, true);
        let seen = goes(&mut it, hz, 8.);
        assert!(seen.near > 0.2, "{hz} {seen:?}");
        assert!(
            seen.far < rope::REACH + 0.1 && seen.fast < 2.4,
            "{hz} {seen:?}"
        );
        let man = it.view.eye.truncate();
        assert!(man.y < -10., "{hz} {man}");
        // By then she walks at his right hand.
        let her = &horse(&it).strider;
        let head = her.at() + 1.07 * ahead(her.bearing());
        let off = head - man;
        assert!(off.x < -0.25 && off.x > -1., "{hz} {off}");
        assert!(off.y.abs() < 0.9, "{hz} {off}");
        // Round a corner, and a run.
        looks(&mut it, Vec2::X);
        let seen = goes(&mut it, hz, 3.);
        assert!(
            seen.near > 0.15 && seen.far < rope::REACH + 0.1,
            "{hz} {seen:?}"
        );
        looks(&mut it, Vec2::Y);
        holds(&mut it, K::ShiftLeft, true);
        let seen = goes(&mut it, hz, 5.);
        assert!(seen.near > 0.1 && seen.fast > 2.5, "{hz} {seen:?}");
        // He stops, and she stands beside him.
        holds(&mut it, K::KeyW, false);
        holds(&mut it, K::ShiftLeft, false);
        goes(&mut it, hz, 4.);
        assert_eq!(horse(&it).strider.speed(), 0., "{hz}");
        assert!(it.living.systems.horses.lead.is_some());
        // Both of them are far from where she was, so it is known of him.
        assert_eq!(it.living.parish.deeds.len(), 1);
        it.living.save().unwrap();
        assert!(it.press(K::KeyX), "{}", it.living.hint());
        assert!(it.living.parish.rope.is_none());
        let at = horse(&it).at();
        assert_eq!(it.living.parish.left["brown"].at, at.to_array());
        goes(&mut it, hz, 1.);
        assert_eq!(horse(&it).at(), at);
        // She is solid again for whoever runs into her.
        let solid = horse(&it).solid;
        assert!(it.floor.moving[solid].distance(at) < 0.01);
    }
}

#[test]
fn where_a_horse_cannot_go_the_rope_holds_the_man() {
    let mut it = stage("grey", Vec2::new(5., 0.), [Vec2::new(5., 2.2), -Vec2::Y]);
    // A gap in a fence that is wide enough for a man only.
    it.floor = it
        .floor
        .with_solids(&[[-20., -6.1, 4.7, -6.], [5.4, -6.1, 20., -6.]]);
    looks(&mut it, Vec2::Y);
    it.draw(0.01);
    assert!(it.press(K::KeyX), "{}", it.living.hint());
    looks(&mut it, -Vec2::Y);
    it.moves(Vec2::new(5.05, 0.));
    holds(&mut it, K::KeyW, true);
    let seen = goes(&mut it, 60., 12.);
    assert!(seen.far < rope::REACH + 0.1, "{seen:?}");
    let (man, her) = (it.view.eye.truncate(), horse(&it).at());
    assert!(man.y < -6. && her.y > -6., "{man} {her}");
    // He gets back to her through the gap, and both of them away from there.
    let gap = Vec2::new(5.05, -6.9);
    looks(&mut it, gap - man);
    for _ in 0..60 {
        if (it.view.eye.x - gap.x).abs() > 0.1 {
            let man = it.view.eye.truncate();
            looks(&mut it, gap - man);
            goes(&mut it, 60., 0.1);
        }
    }
    looks(&mut it, Vec2::Y);
    goes(&mut it, 60., 9.);
    let (man, her) = (it.view.eye.truncate(), horse(&it).at());
    assert!(man.y > 3. && her.distance(man) < 3., "{man} {her}");
}

/// How far the horse goes in ninety stretches, and for how many seconds the
/// rope has held him because she stood.
fn wanders(mut seed: u32) -> [f32; 2] {
    // He goes to and fro in a corner of a yard, turns about, and runs.
    let mut it = stage("grey", Vec2::new(3., 0.), [Vec2::new(3., 2.2), -Vec2::Y]);
    let walls = [
        [-3., -9., 9., -8.7],
        [-3., -9., -2.7, 5.],
        [8.7, -9., 9., 5.],
        [-3., 4.7, 9., 5.],
        [2., -4., 4., -2.5],
    ];
    it.floor = it.floor.with_solids(&walls);
    looks(&mut it, Vec2::Y);
    it.draw(0.01);
    assert!(it.press(K::KeyX), "{}", it.living.hint());
    holds(&mut it, K::KeyW, true);
    let mut random = || {
        seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
        (seed >> 8) as f32 / 16777216.
    };
    let mut way = PI;
    let (mut long, mut held) = (0., 0_f32);
    for i in 0..90 {
        // Towards the middle more often than not.
        let man = it.view.eye.truncate();
        let home = (Vec2::new(5., 1.) - man).to_angle();
        way = if i % 3 == 0 { home } else { way } + (random() - 0.5) * 2. * FRAC_PI_2;
        looks(&mut it, Vec2::from_angle(way));
        holds(&mut it, K::ShiftLeft, random() > 0.8);
        let before = horse(&it).at();
        let seen = goes(&mut it, 60., 1. + 2. * random());
        assert!(seen.far < rope::REACH + rope::GIVES, "{i} {seen:?}");
        long += before.distance(horse(&it).at());
        held = held.max(seen.held);
    }
    assert!(it.living.systems.horses.lead.is_some(), "he has let go");
    [long, held]
}

#[test]
fn wherever_he_goes_with_a_horse_neither_is_ever_stuck() {
    let all: Vec<_> = std::thread::scope(|scope| {
        let runs = [7, 11, 12, 13, 14, 15].map(|seed| scope.spawn(move || wanders(seed)));
        runs.into_iter().map(|it| it.join().unwrap()).collect()
    });
    println!("{all:.1?}");
    assert!(all.iter().all(|it| it[0] > 60. && it[1] < 2.), "{all:.1?}");
}

#[test]
fn he_is_tied_to_a_ring_and_stays_there() {
    let mut floor = Footing::level([Vec2::new(-30., -99.), Vec2::splat(30.)], Vec2::ZERO).unwrap();
    // The ground there lies about as low as in the village, so that the ring is
    // as high as his hand.
    floor = floor.rising(Vec2::Y * 0.1062);
    let horses = herd(&["bay", "brown"], &mut floor);
    let mut it = stage("grey", Vec2::new(5., 0.), [Vec2::new(5., 2.2), -Vec2::Y]);
    it.floor = floor;
    let walk = it.living.systems.horses.walk.take();
    it.living.systems.horses = Horses {
        men: it.living.cast.len(),
        walk,
        ..horses
    };
    // On a Tuesday the bay is before the cart to York, on a Wednesday he is not.
    it.living.go_on_to(13.);
    it.living.go_on_to(13.);
    assert!(!it.living.parish.is_hitched("bay"));
    let ring = ties().next().unwrap().truncate();
    // By now the bay is in the close and the brown mare at the second ring.
    let before = ring + Vec2::new(0.2, 1.3);
    it.moves(before + Vec2::new(-0.9, -0.4));
    it.draw(0.);
    let bay = Kept::of("bay").unwrap();
    (it.living.parish).leaves(bay, [before + Vec2::Y * 0.4, -Vec2::Y], None, false);
    let stands = it.living.parish.stands(bay).unwrap();
    (it.living.systems.horses.all[0].put(0, stands, &it.floor)).unwrap();
    it.draw(0.01);
    looks(&mut it, Vec2::new(1., -0.3));
    it.draw(0.01);
    assert!(it.press(K::KeyX), "{}", it.living.hint());
    it.draw(0.01);
    assert_eq!(it.living.hint(), "X   Tie her up");
    assert!(it.press(K::KeyX));
    it.draw(0.01);
    let kept = it.living.parish.left["bay"].clone();
    assert!(Vec3::from(kept.tie.unwrap()).truncate().distance(ring) < 0.01);
    assert!(it.living.parish.rope.is_none());
    // Nobody misses a horse that never left the yard.
    assert!(it.living.parish.deeds.is_empty());
}

#[test]
fn whoever_looks_after_them_moves_them_while_nobody_looks() {
    let mut floor = Footing::level([Vec2::new(-30., -99.), Vec2::splat(30.)], Vec2::ZERO).unwrap();
    let mut it = Stage::small(Vec2::new(5., 0.));
    let horses = herd(&["bay", "brown", "grey"], &mut floor);
    it.floor = floor;
    it.living.systems.horses = Horses {
        men: it.living.cast.len(),
        ..horses
    };
    it.living.go_on_to(5.);
    it.draw(0.01);
    let at = |it: &Stage, i: usize| it.living.systems.horses.all[i].at();
    let home = |it: &Stage, who: &str| {
        let own = Kept::of(who).unwrap();
        own.home(it.living.parish.now).unwrap().place.at
    };
    let night = [0, 1, 2].map(|i| at(&it, i));
    it.living.go_on_to(9.);
    it.draw(0.01);
    for (i, who) in ["bay", "brown", "grey"].into_iter().enumerate() {
        assert_ne!(at(&it, i), night[i], "{who}");
        assert_eq!(at(&it, i), home(&it, who), "{who}");
    }
    // While he stands beside her nobody takes her in.
    it.moves(home(&it, "brown") + Vec2::X * 2.);
    it.living.parish.now = it.living.parish.now.next(18.6);
    it.draw(0.01);
    assert_ne!(at(&it, 1), home(&it, "brown"));
}

#[test]
fn nobody_reaches_a_halter_that_is_far_away() {
    let mut it = stage("brown", Vec2::new(5., 0.), [Vec2::new(5., 3.6), Vec2::Y]);
    looks(&mut it, Vec2::Y);
    it.draw(0.01);
    assert_eq!(it.living.hint(), "");
    assert!(!it.press(K::KeyX));
}

#[test]
fn soles_as_he_gets_on_and_off() {
    let her = [Vec2::new(5., 0.), Vec2::Y];
    let mut it = with_saddle("brown", Vec2::new(3.9, 0.3), her, true);
    looks(&mut it, Vec2::X);
    it.run(30., 1.);
    assert!(it.press(K::KeyX));
    let mut feet = soles::Soles::new(&it, 0);
    feet.until(&mut it, |s| s.living.hint() == "X   Get off");
    feet.check(&mut it, "mount", [[5.4, 5.], [0.5, 2.]]);
    assert!(it.press(K::KeyX));
    let mut feet = soles::Soles::new(&it, 0);
    feet.until(&mut it, |s| s.living.systems.horses.ride.is_none());
    assert!(it.living.parish.mounted.is_none());
    feet.check(&mut it, "dismount", [[4.2, 0.5], [0.2, 0.3]]);
}

/// He sits on the brown mare, who looks to the north, after so many seconds at
/// most.
fn mounted(hz: f32) -> Stage {
    let her = [Vec2::new(5., 0.), Vec2::Y];
    let mut it = with_saddle("brown", Vec2::new(3.9, 0.3), her, true);
    looks(&mut it, Vec2::X);
    it.draw(0.01);
    assert_eq!(it.living.hint(), "X   Get on John Carter's brown mare");
    assert!(it.press(K::KeyX));
    let (mut last, mut way) = (0., None);
    for _ in 0..(9. * hz) as u32 {
        it.draw(1. / hz);
        // Whoever gets on goes up without a leap, and so does the lens.
        let seen = it.living.up();
        assert!(seen - last < 1.8 / hz / 2. + 1e-3, "{hz} {last} {seen}");
        last = seen;
        hangs(&it, &mut way, hz);
    }
    assert_eq!(last, 1., "{hz}");
    assert!(it.living.keeps_him());
    assert_eq!(it.living.hint(), "X   Get off");
    it
}

/// His hips are over the saddle, and he is where she has him.
fn sits(it: &Stage) {
    let her = horse(it);
    let seat = her.point("seat").unwrap();
    let pelvis = it.frames[0].joint(crate::people::joint::PELVIS);
    let hips = pelvis.point(0.93 * Vec3::Z);
    let off = (hips - seat).truncate().length();
    assert!(off < 0.08 && hips.z > seat.z, "{hips} {seat}");
    let at = her.strider.place().0;
    assert!(it.view.eye.distance(at + EYE * Vec3::Z) < 1e-3);
}

/// His sword is in what holds it, and both hang down at his left side.
/// He turns it no faster than somebody turns it who gets on or off.
fn hangs(it: &Stage, before: &mut Option<Vec3>, hz: f32) {
    let at = it.living.systems.hands.hangs().unwrap();
    assert!(it.bout.sheath() == Some(at));
    let waist = it.frames[0].joint(crate::people::joint::WAIST);
    let way = waist.then(at).rotation * Vec3::Z;
    let left = Vec2::from_angle(horse(it).strider.bearing());
    let far = (waist.then(at).offset - waist.point(Vec3::Z)).truncate();
    assert!(it.living.up() < 0.5 || far.dot(left) > 0.05, "{far}");
    let turns = before.map_or(0., |before| before.angle_between(way) * hz);
    assert!(way.z < -0.35 && turns < 12., "{hz} {way} {turns}");
    *before = Some(way);
}

#[test]
fn he_gets_on_a_horse_rides_and_gets_off() {
    let mut ways = vec![];
    for hz in [30., 60., 144.] {
        let mut it = mounted(hz);
        sits(&it);
        let mut way = vec![];
        looks(&mut it, Vec2::Y);
        holds(&mut it, K::KeyW, true);
        let seen = goes(&mut it, hz, 4.);
        assert!((1.4..1.6).contains(&seen.fast), "{hz} {seen:?}");
        sits(&it);
        way.push(horse(&it).at());
        // She turns with his view, in a bend.
        looks(&mut it, Vec2::X);
        goes(&mut it, hz, 3.);
        assert!(ahead(horse(&it).strider.bearing()).x > 0.99, "{hz}");
        way.push(horse(&it).at());
        looks(&mut it, -Vec2::Y);
        goes(&mut it, hz, 2.5);
        // From here on he has no key down. She keeps the gait that he wants.
        holds(&mut it, K::KeyW, false);
        taps(&mut it, K::ShiftLeft);
        let seen = goes(&mut it, hz, 2.5);
        assert!((3.2..3.5).contains(&seen.fast), "{hz} {seen:?}");
        taps(&mut it, K::ShiftLeft);
        let seen = goes(&mut it, hz, 2.6);
        assert!((7.2..7.6).contains(&seen.fast), "{hz} {seen:?}");
        // Another press changes nothing any more.
        taps(&mut it, K::ShiftLeft);
        goes(&mut it, hz, 0.5);
        sits(&it);
        hangs(&it, &mut None, hz);
        way.push(horse(&it).at());
        // Each short press on the other key takes her back by one gait. There is
        // more room to the north.
        looks(&mut it, Vec2::Y);
        taps(&mut it, K::KeyS);
        goes(&mut it, hz, 6.);
        let speed = horse(&it).strider.speed();
        assert!((3.2..3.6).contains(&speed), "{hz} {speed}");
        taps(&mut it, K::KeyS);
        goes(&mut it, hz, 1.6);
        let speed = horse(&it).strider.speed();
        assert!((1.4..1.6).contains(&speed), "{hz} {speed}");
        taps(&mut it, K::KeyS);
        goes(&mut it, hz, 1.5);
        assert!(horse(&it).strider.speed().abs() < 0.05, "{hz}");
        // Whoever holds it down brings her to a stand from any gait.
        looks(&mut it, -Vec2::Y);
        (0..3).for_each(|_| taps(&mut it, K::ShiftLeft));
        // The yard has no room for more than half a gallop from here.
        goes(&mut it, hz, 4.);
        let speed = horse(&it).strider.speed();
        assert!(speed > 4.2, "{hz} {speed}");
        holds(&mut it, K::KeyS, true);
        goes(&mut it, hz, 3.4);
        assert!(horse(&it).strider.speed() <= 0.);
        way.push(horse(&it).at());
        // Then she steps back.
        goes(&mut it, hz, 1.5);
        assert!(horse(&it).strider.speed() < -0.5, "{hz}");
        holds(&mut it, K::KeyS, false);
        goes(&mut it, hz, 1.);
        // It is known by now that he has gone off with her.
        assert_eq!(it.living.parish.deeds.len(), 1);

        assert!(it.press(K::KeyX));
        let mut way = None;
        for _ in 0..(3.5 * hz) as u32 {
            it.draw(1. / hz);
            hangs(&it, &mut way, hz);
        }
        assert!(it.living.systems.horses.ride.is_none() && !it.living.keeps_him());
        assert!(it.living.parish.mounted.is_none());
        assert_eq!(it.living.parish.rope.as_deref(), Some("brown"));
        let her = body(horse(&it).at(), horse(&it).strider.bearing());
        let man = it.view.eye.truncate();
        assert!((0.2..0.6).contains(&her.distance(man)), "{hz} {man}");
        assert!((it.at(0)).distance(man) < 0.1);
        // He is on his own feet again, with her rope in his hand.
        looks(&mut it, Vec2::X);
        holds(&mut it, K::KeyW, true);
        goes(&mut it, hz, 3.);
        assert!(it.view.eye.truncate().distance(man) > 2., "{hz}");
        assert_eq!(it.living.parish.deeds.len(), 1);
        ways.push(way);
    }
    for way in &ways[1..] {
        for (a, b) in way.iter().zip(&ways[0]) {
            assert!(a.distance(*b) < 0.6, "{ways:.2?}");
        }
    }
}

#[test]
fn she_stops_before_a_wall_and_goes_round_a_post() {
    for hz in [30., 144.] {
        for fast in [false, true] {
            let mut it = mounted(hz);
            it.floor = it.floor.with_solids(&[[-20., 24., 29., 24.4]]);
            looks(&mut it, Vec2::Y);
            holds(&mut it, K::KeyW, true);
            (0..2 * u32::from(fast)).for_each(|_| taps(&mut it, K::ShiftLeft));
            goes(&mut it, hz, if fast { 11. } else { 20. });
            let her = horse(&it);
            assert!(her.strider.speed().abs() < 0.1, "{hz} {fast}");
            let nose = her.at().y + BEFORE + HALF.x;
            assert!((22.3..24.).contains(&nose), "{hz} {fast} {nose}");
            // He turns her away from there.
            looks(&mut it, -Vec2::Y);
            goes(&mut it, hz, 7.);
            assert!(horse(&it).at().y < 19., "{hz} {fast} {}", horse(&it).at());

            let mut it = mounted(hz);
            it.floor = it.floor.with_solids(&[[4.8, 13., 5.1, 13.3]]);
            looks(&mut it, Vec2::Y);
            holds(&mut it, K::KeyW, true);
            (0..2 * u32::from(fast)).for_each(|_| taps(&mut it, K::ShiftLeft));
            goes(&mut it, hz, if fast { 8. } else { 14. });
            assert!(horse(&it).at().y > 16., "{hz} {fast} {}", horse(&it).at());
        }
    }
}

#[test]
fn he_goes_on_where_he_has_saved_the_game() {
    let mut it = mounted(60.);
    looks(&mut it, Vec2::Y);
    holds(&mut it, K::KeyW, true);
    goes(&mut it, 60., 4.);
    let saved = serde_json::to_string(&it.living.parish).unwrap();
    let at = horse(&it).at();

    let away = [Vec2::new(-9., 9.), Vec2::Y];
    let mut again = with_saddle("brown", Vec2::new(12., 12.), away, false);
    again.living.parish = serde_json::from_str(&saved).unwrap();
    again.living.systems.horses.forget();
    again.view = again.living.stands(&again.floor);
    again.gets_up();
    again.run(60., 0.1);
    assert!(horse(&again).at().distance(at) < 0.05);
    assert_eq!(again.living.up(), 1.);
    sits(&again);
    let front = it.view.forward.truncate();
    assert!(again.view.forward.truncate().distance(front) < 0.05);
    // Nothing of it is told to the law again, and he can get off.
    let deeds = again.living.parish.deeds.len();
    assert!(again.press(K::KeyX));
    goes(&mut again, 60., 4.);
    assert!(again.living.parish.mounted.is_none());
    assert_eq!(again.living.parish.deeds.len(), deeds);
}

#[test]
fn whoever_sits_on_a_horse_has_no_hand_for_anything_else() {
    let mut it = mounted(60.);
    let had = it.living.parish.man.clone();
    for key in [K::KeyI, K::KeyL, K::KeyT, K::KeyZ] {
        assert!(it.press(key));
        assert_eq!(it.living.cue().unwrap().0, "Get off your horse first");
    }
    assert_eq!(it.living.parish.man.pack.len(), had.pack.len());
    // Between two walls there is no room to get off.
    it.floor = (it.floor).with_solids(&[[4., -2., 4.5, 2.], [5.5, -2., 6., 2.]]);
    assert!(it.press(K::KeyX));
    it.run(60., 0.2);
    let said = it.living.cue().unwrap().0;
    assert_eq!(said, "There is no room to get off here");
    it.run(60., 1.);
    assert_eq!(it.living.up(), 1.);
    // Somebody takes him somewhere else, and she stays where she is.
    let at = horse(&it).at();
    it.moves(Vec2::new(-15., 9.));
    it.run(60., 0.5);
    assert!(it.living.parish.mounted.is_none() && it.living.up() == 0.);
    assert_eq!(horse(&it).at(), at);
    assert!(it.view.eye.truncate().distance(Vec2::new(-15., 9.)) < 0.1);
}

#[test]
fn he_saddles_a_horse_that_he_may_take() {
    let her = [Vec2::new(5., 0.), Vec2::Y];
    let mut it = stage("brown", Vec2::new(3.9, 0.3), her);
    looks(&mut it, Vec2::X);
    it.draw(0.01);
    assert!(!it.living.hint().contains("addle"), "{}", it.living.hint());
    let brown = crate::parish::Thing::new("brown");
    it.living.parish.man.beasts.push(brown);
    it.draw(0.01);
    assert_eq!(it.living.hint(), "X   Saddle the brown mare");
    let before = it.living.parish.now;
    assert!(it.press(K::KeyX));
    it.run(60., 5.);
    assert!(it.living.parish.now.since(before) > 590.);
    assert!(it.living.parish.left["brown"].saddled);
    assert_eq!(it.living.hint(), "X   Get on the brown mare");
}

#[test]
fn between_the_houses_of_york_she_only_walks() {
    for hz in [30., 144.] {
        let mut it = mounted(hz);
        it.living.systems.place = Place::York;
        it.living.parish.arrives(Place::York);
        it.living.parish.left.get_mut("brown").unwrap().place = Place::York;
        // She is his own, so that nobody misses her.
        let brown = crate::parish::Thing::new("brown");
        it.living.parish.man.beasts.push(brown);
        looks(&mut it, Vec2::new(0.6, 0.8));
        holds(&mut it, K::KeyW, true);
        let said = |it: &mut Stage| it.living.cue().map(|(line, _)| line);
        let slow = Some("Between the houses you ride at a walk");
        goes(&mut it, hz, 3.);
        assert_ne!(said(&mut it), slow);
        holds(&mut it, K::ShiftLeft, true);
        let seen = goes(&mut it, hz, 4.);
        assert!((1.4..1.6).contains(&seen.fast), "{hz} {seen:?}");
        assert_eq!(said(&mut it), slow);
        holds(&mut it, K::ShiftLeft, false);
        // On the road before the gate she trots, and no more than that.
        let mut most: f32 = 0.;
        while horse(&it).at().dot(Vec2::new(0.6, 0.8)) < 34. {
            taps(&mut it, K::ShiftLeft);
            most = most.max(goes(&mut it, hz, 0.5).fast);
        }
        assert!((3.2..3.6).contains(&most), "{hz} {most}");
    }
}

#[test]
fn there_is_a_rail_outside_the_bar_and_only_there() {
    let floor = || Footing::level([Vec2::splat(-30.), Vec2::splat(60.)], Vec2::ZERO).unwrap();
    assert!(Rail::at(Place::Wharram, &mut floor()).is_none());
    let mut york = floor();
    let rail = Rail::at(Place::York, &mut york).unwrap();
    let middle = rail.pose.w_axis.truncate();
    assert!(!york.clear(middle.truncate()));
    for ring in rail.rings {
        assert!((0.9..1.1).contains(&(ring.z - middle.z)));
        assert!(ring.truncate().distance(middle.truncate()) < 0.2);
    }
    // A horse on each side of it has room, and so has the road.
    let along = (rail.rings[1] - rail.rings[0]).truncate().normalize();
    for side in [-1., 1.] {
        let stands = middle.truncate() + side * 1.35 * along.perp();
        assert!(york.clear(stands), "{stands}");
    }
}

#[test]
fn nobody_walks_through_a_horse_that_is_led() {
    for hz in [30f32, 60., 144.] {
        // She stands across the way of the smith, or he leads her along it.
        for leads in [false, true] {
            let mut it = stage("brown", Vec2::ZERO, [Vec2::new(0., 2.2), -Vec2::Y]);
            looks(&mut it, Vec2::Y);
            it.draw(1. / hz);
            assert!(it.press(K::KeyX));
            let [from, to] = if leads {
                [Vec2::new(0.4, -14.), Vec2::new(0., 13.)]
            } else {
                [Vec2::new(-4., 2.2), Vec2::new(12., 2.4)]
            };
            let errand = crate::parish::Errand {
                to: to.into(),
                near: 1.,
                pace: 1.25,
                post: None,
            };
            it.living.systems.folk.bring("nicholas", [from, to - from]);
            if leads {
                looks(&mut it, -Vec2::Y);
                holds(&mut it, K::KeyW, true);
            }
            let mut near = f32::MAX;
            for k in 0..(22. * hz) as u32 {
                // He does not mind whose horse it is.
                (it.living.parish.errands).insert("nicholas".into(), errand);
                it.draw(1. / hz);
                let her = body(horse(&it).at(), horse(&it).strider.bearing());
                near = near.min(her.distance(it.at(1)));
                if k as f32 > 9. * hz {
                    holds(&mut it, K::KeyW, false);
                }
            }
            println!("{hz} {leads} {near} {}", it.at(1));
            assert!((0.1..1.5).contains(&near), "{hz} {leads} {near}");
            assert!(it.at(1).distance(to) < 1.6, "{hz} {leads} {}", it.at(1));
        }
    }
}

#[test]
fn she_never_goes_through_people() {
    for (hz, fast) in [(30., false), (60., true), (144., true)] {
        let mut it = mounted(hz);
        let errand = crate::parish::Errand {
            to: [5., 13.],
            near: 1.,
            pace: 1.25,
            post: None,
        };
        it.living.parish.errands.insert("nicholas".into(), errand);
        let stands = [Vec2::new(5., 12.), Vec2::Y];
        it.living.systems.folk.bring("nicholas", stands);
        looks(&mut it, Vec2::Y);
        holds(&mut it, K::KeyW, true);
        (0..2 * u32::from(fast)).for_each(|_| taps(&mut it, K::ShiftLeft));
        let mut near = f32::MAX;
        for _ in 0..(12. * hz) as u32 {
            it.draw(1. / hz);
            let her = body(horse(&it).at(), horse(&it).strider.bearing());
            near = near.min(her.distance(it.at(1)));
        }
        println!("{hz} {fast} {near} {} {}", horse(&it).at(), it.at(1));
        assert!((0.15..6.).contains(&near), "{hz} {fast} {near}");
    }
}

/// The toll keeper in the passage of Monk Bar. On one side of him there is no
/// more than a gap between him and the wall.
#[test]
fn she_passes_whoever_stands_by_a_wall_on_the_other_side() {
    let rides = |hz: f32, gap: f32, beside: f32, open: f32| {
        let mut it = mounted(hz);
        let man = horse(&it).at().x + beside * open;
        let walls = [man - gap * open, man + 2.8 * open];
        let walls = walls.map(|x| [x - 0.1, 9., x + 0.1, 20.]);
        it.floor = it.floor.with_solids(&walls);
        let errand = crate::parish::Errand {
            to: [man, 14.],
            near: 1.,
            pace: 1.25,
            post: None,
        };
        it.living.parish.errands.insert("nicholas".into(), errand);
        let stands = [Vec2::new(man, 14.), -Vec2::Y];
        it.living.systems.folk.bring("nicholas", stands);
        looks(&mut it, Vec2::Y);
        holds(&mut it, K::KeyW, true);
        goes(&mut it, hz, 14.);
        horse(&it).at()
    };
    std::thread::scope(|scope| {
        for gap in [0.9, 1.05, 1.2, 1.35, 1.5, 1.65, 1.8, 2.] {
            scope.spawn(move || {
                let mut stuck = vec![];
                for i in -5..=5 {
                    let beside = i as f32 * 0.12;
                    // Nearer than that to a wall she cannot turn at all.
                    if beside > gap - 0.75 {
                        continue;
                    }
                    let (hz, open) = [(30., 1.), (144., -1.), (60., 1.)][(i + 5) as usize % 3];
                    let at = rides(hz, gap, beside, open);
                    if at.y < 17. {
                        stuck.push((hz, beside, at));
                    }
                }
                assert!(stuck.is_empty(), "{gap}: {stuck:?}");
            });
        }
    });
}

/// The middle of the road to York, in the measures of the way.
fn road() -> Vec<[f32; 2]> {
    serde_json::from_str(include_str!("../../../../fixtures/way/road.json")).unwrap()
}

/// He rides along this road and keeps so many metres beside its middle.
/// Returns where she did not come on, and whether she did once he took her
/// back to the middle.
fn rides_along(
    floor: Footing,
    road: &crate::parish::Course,
    (hz, keys, aside): (f32, &[K], f32),
) -> Vec<(Vec2, bool)> {
    const SEES: f32 = 6.;
    let at = road.at(20.);
    let way = (road.at(22.) - at).normalize();
    let nobody = [
        r#"{ "about": "", "lanes": [], "places": [] }"#,
        r#"{ "about": "", "days": [], "rounds": [] }"#,
    ];
    let eye = at + 1.1 * way.perp() + 0.3 * way;
    let mut it = Stage::elsewhere(&["william", "john-carter"], nobody, floor, eye);
    brings(&mut it, "brown", [at, way], true);
    looks(&mut it, -way.perp());
    it.draw(0.);
    it.draw(0.01);
    assert!(it.press(K::KeyX), "{}", it.living.hint());
    (0..(9. * hz) as u32).for_each(|_| it.draw(1. / hz));
    assert_eq!(it.living.up(), 1.);
    it.living.systems.place = Place::Way;
    it.living.parish.arrives(Place::Way);
    it.living.parish.left.get_mut("brown").unwrap().place = Place::Way;
    keys.iter().for_each(|key| holds(&mut it, *key, true));
    let (mut last, mut since, mut back, mut stops) = (0., 0., 0., vec![]);
    loop {
        let at = horse(&it).at();
        let along = road.along(at)[0];
        if along > road.long() - 12. {
            return stops;
        }
        let to = road.at(along + SEES);
        let beside = (road.at(along + SEES + 1.) - to).normalize().perp();
        let aside = if back > 0. { 0. } else { aside };
        looks(&mut it, to + aside * beside - at);
        it.draw(1. / hz);
        (since, back) = (since + 1. / hz, back - 1. / hz);
        if along > last + 2. {
            (last, since) = (along, 0.);
        } else if since > 6. {
            if back > 0. {
                stops.last_mut().unwrap().1 = false;
                return stops;
            }
            stops.push((at, true));
            (since, back) = (0., 12.);
        }
    }
}

/// ENGLANDRPG_WAY is the way as a scene.
#[test]
#[ignore = "needs the scene of the way"]
fn she_comes_on_wherever_he_rides_on_the_way_to_york() {
    let scene = std::env::var_os("ENGLANDRPG_WAY").unwrap();
    let scene = crate::scene::Scene::load(std::path::Path::new(&scene)).unwrap();
    let (there, mut back) = (road(), road());
    back.reverse();
    let mut cases = vec![];
    for (name, line) in [("there", there), ("back", back)] {
        let line = serde_json::to_string(&line).unwrap();
        let line: crate::parish::Course = serde_json::from_str(&line).unwrap();
        for aside in [0., 0.5, -0.5, 1., -1., 1.3, -1.3, 1.6, -1.6, 2.2, -2.2] {
            cases.push((name, line.clone(), (60., aside)));
        }
        cases.extend([15., 30., 144.].map(|hz| (name, line.clone(), (hz, 0.))));
    }
    let next = std::sync::atomic::AtomicUsize::new(0);
    let all = std::sync::Mutex::new(vec![]);
    std::thread::scope(|scope| {
        for _ in 0..6 {
            scope.spawn(|| {
                while let Some((name, line, (hz, aside))) =
                    cases.get(next.fetch_add(1, std::sync::atomic::Ordering::Relaxed))
                {
                    let floor = Footing::new(&scene).unwrap();
                    let keys = [K::ShiftLeft, K::KeyW];
                    let stops = rides_along(floor, line, (*hz, &keys, *aside));
                    println!("{name}, {aside} m beside the middle, {hz} Hz: {stops:?}");
                    all.lock().unwrap().push((*aside, stops));
                }
            });
        }
    });
    for (aside, stops) in all.into_inner().unwrap() {
        assert!(stops.iter().all(|(_, comes)| *comes), "{aside} {stops:?}");
        assert!(aside != 0. || stops.is_empty(), "{stops:?}");
    }
}
