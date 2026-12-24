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

fn herd(names: &[&str], floor: &mut Footing) -> Horses {
    let build = Arc::new(Build::pony(1.).unwrap());
    let items = ITEMS.map(String::from);
    let mut all = Horses::default();
    for who in names {
        (all.brings(who, build.clone(), &items, floor)).unwrap();
    }
    all
}

/// The player stands there, with this horse left at some other place.
fn stage(who: &str, eye: Vec2, [at, faces]: [Vec2; 2]) -> Stage {
    let mut it = Stage::small(eye);
    let men = it.living.cast.len();
    let walk = it.bout.duel.walk(0);
    let horses = herd(&[who], &mut it.floor);
    it.living.systems.horses = Horses {
        men,
        walk: Some(walk),
        ..horses
    };
    let own = Kept::of(who).unwrap();
    it.living.parish.leaves(own, [at, faces], None, false);
    it.draw(0.);
    it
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
    it.living.go_on_to(13.);
    let ring = ties().next().unwrap().truncate();
    // By now the bay is in the close and the brown mare at the second ring.
    let before = ring + Vec2::new(0.2, 1.3);
    it.moves(before + Vec2::new(-0.9, -0.4));
    it.draw(0.);
    let bay = Kept::of("bay").unwrap();
    (it.living.parish).leaves(bay, [before + Vec2::Y * 0.4, -Vec2::Y], None, false);
    let stands = it.living.parish.stands(bay);
    (it.living.systems.horses.all[0].put(0, stands, &it.floor)).unwrap();
    it.draw(0.01);
    looks(&mut it, Vec2::new(1., -0.3));
    it.draw(0.01);
    assert!(it.press(K::KeyX), "{}", it.living.hint());
    it.draw(0.01);
    assert_eq!(it.living.hint(), "X   Tie him up");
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
        own.home(it.living.parish.now).place.at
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
