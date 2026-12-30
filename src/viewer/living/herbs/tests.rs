//! Plants and bunches in the small village of the tests, without a picture.
use super::*;
use crate::{
    footing::Obstacle,
    menu::Shelf,
    parish::{Skill, money::Purse},
    people::{
        stroke::search::{bends, ease},
        work::Grip,
    },
    viewer::living::folk::tests::Stage,
};

const HERE: Vec2 = Vec2::new(10., 0.);
const RAIL_HERE: Vec3 = Vec3::new(16., 5., HANGS);
/// What stands round the rail in his house, as the prepared village has it:
/// the wall, the chest, the post with its brace, and the clothes that hang on
/// it. The small village has the same round its own.
const ROUND_RAIL: [[f32; 4]; 5] = [
    [-17.45, 17.68, -4.05, 18.04],
    [-11.36, 16.97, -10.26, 17.53],
    [-8.72, 17.59, -8.48, 17.90],
    [-9.49, 17.55, -8.54, 17.90],
    [-9.06, 17.21, -8.24, 17.59],
];

fn plant(id: &str) -> &'static Plant {
    Plant::all().iter().find(|it| it.id == id).unwrap()
}

/// One of each that comes out of the ground, and fruit from low to high.
fn stage() -> Stage {
    stage_with("alan")
}

fn stage_with(who: &str) -> Stage {
    let mut it = Stage::with(who, HERE);
    for solid in ROUND_RAIL {
        let [lo, hi] = [[solid[0], solid[1]], [solid[2], solid[3]]].map(Vec2::from);
        it.floor.put(Obstacle {
            centre: 0.5 * (lo + hi) - RAIL + RAIL_HERE.truncate(),
            along: Vec2::X,
            half: 0.5 * (hi - lo),
        });
    }
    let mut spots = vec![];
    for (k, id) in ["yarrow", "waybread", "mugwort"].into_iter().enumerate() {
        let at = Vec3::new(9. + 2. * k as f32, 3., 0.);
        spots.push(Spot::new(plant(id), k, at, 0.7 + 2. * k as f32, 1.));
    }
    for (k, id) in ["sloes", "elderberries", "sloes", "elderberries"]
        .into_iter()
        .enumerate()
    {
        let (turn, high) = (0.8 * k as f32, 1.03 + 0.24 * k as f32);
        let at = Vec3::new(9. + 2. * k as f32, -4., high);
        let mut spot = Spot::new(plant(id), k, at, turn, 1.);
        spot.out = Some(Vec2::from_angle(turn + FRAC_PI_2));
        spots.push(spot);
    }
    it.living.systems.herbs = Herbs {
        walks: vec![it.bout.duel.walk(0)],
        spots,
        rail: Some(RAIL_HERE),
        ..Herbs::default()
    };
    it.living.parish.man.pack.clear();
    it.draw(0.);
    it
}

/// How many bunches and handfuls he has.
fn has(it: &Stage) -> u32 {
    it.living.parish.man.pack.iter().map(|it| it.count).sum()
}

/// He looks at this place from here, and does what is offered there.
fn does(it: &mut Stage, from: Vec2, at: Vec3, line: &str) {
    it.moves(from);
    it.view = chase::control(it.view.eye, (at - it.view.eye).normalize());
    it.draw(1. / 60.);
    it.draw(1. / 60.);
    let hint = it.living.hint();
    assert!(hint.contains(line), "{line}: {hint}");
    if let Some(peg) = (0..PEGS).find(|&i| hung(RAIL_HERE, i).offset == at) {
        let full = it.living.parish.herbs.hung.contains_key(&peg);
        let dot = it.living.dot(it.view.eye, None, 0.15);
        assert_eq!(dot, full.then_some((at, 1.)));
    }
    assert!(it.press(K::KeyX), "{line}");
}

/// Until his hand hangs down again. Returns how many seconds he stood there
/// and how fast the thing went at the most.
fn watch(it: &mut Stage, hz: f32, name: &str) -> [f32; 2] {
    let (mut stood, mut fast, mut last) = (0., 0f32, None);
    let (mut missed, mut worst, mut hurts) = (0f32, [0f32; 3], 0f32);
    for _ in 0..(15. * hz) as usize {
        it.draw(1. / hz);
        let herbs = &it.living.systems.herbs;
        let Some(job) = &herbs.job else {
            println!(
                "{name:>14} {hz} Hz: {stood:.1} s, {fast:.1} m/s, {:.0} mm, {worst:.0?}, {hurts:.2}",
                1e3 * missed
            );
            assert!(missed < 0.01, "{name}: {missed}");
            assert!(
                worst[0] < 40. && worst[1] < 78. && worst[2] < 136.,
                "{name}"
            );
            return [stood, fast];
        };
        if job.approach.is_none() {
            stood += 1. / hz;
        }
        if let Some(far) = herbs.missed {
            let now = bends(&herbs.walks[0], &it.frames[0], 0).map(f32::abs);
            missed = missed.max(far);
            if now[0] > worst[0] {
                hurts = job.at;
            }
            worst = std::array::from_fn(|k| worst[k].max(now[k]));
        }
        // It never jumps, neither when he takes it nor when it is stowed.
        let at = herbs.held.map(|it| it.at.w_axis.truncate());
        if let (Some(a), Some(b)) = (last, at) {
            fast = fast.max(b.distance(a) * hz);
        }
        last = at;
    }
    panic!("{name}: it never ends: {:?}", it.living.systems.herbs.job);
}

#[test]
fn soles_at_the_plants_and_peg() {
    let mut it = stage();
    let spots = it.living.systems.herbs.spots.clone();
    let limits = [
        [[8.4, 5.], [2.4, 18.]],
        [[3.6, 4.], [5.3, 0.8]],
        [[3.6, 4.], [5.4, 0.7]],
        [[3.5, 5.], [1.7, 5.]],
        [[5.7, 37.], [12.8, 6.]],
        [[4.7, 12.], [7.3, 40.]],
        [[8.6, 58.], [8.1, 39.]],
    ];
    assert_eq!(limits.len(), spots.len());
    for (i, spot) in spots.iter().enumerate() {
        let side = if i < 3 { -1.2 } else { 1.2 };
        let from = spot.at.truncate() + Vec2::new(0.2, side);
        does(&mut it, from, spot.middle(), "Pick the");
        let before = has(&it);
        let mut feet = soles::Soles::new(&it, 0);
        feet.until(&mut it, |s| s.living.systems.herbs.job.is_none());
        assert_eq!(has(&it), before + 1);
        feet.check(&mut it, &format!("{} {i}", spot.plant.id), limits[i]);
    }
    let from = RAIL_HERE.truncate() - 1.2 * Vec2::Y;
    for (line, limits) in [
        ("to dry", [[4.1, 1.1], [1.5, 10.]]),
        ("Take down the dry", [[4.4, 0.8], [15.0, 0.5]]),
    ] {
        does(&mut it, from, hung(RAIL_HERE, 0).offset, line);
        let mut feet = soles::Soles::new(&it, 0);
        feet.until(&mut it, |s| s.living.systems.herbs.job.is_none());
        assert_eq!(
            it.living.parish.herbs.hung.contains_key(&0),
            line == "to dry"
        );
        feet.check(&mut it, line, limits);
        if line == "to dry" {
            it.living.parish.pass(7. * 86400., false);
        }
    }
}

#[test]
fn he_picks_what_he_looks_at_and_it_never_hurts() {
    for hz in [30., 60., 144.] {
        let mut it = stage();
        let spots = it.living.systems.herbs.spots.clone();
        for (i, spot) in spots.iter().enumerate() {
            let side = if i < 3 { -1.2 } else { 1.2 };
            let from = spot.at.truncate() + Vec2::new(0.2, side);
            let line = format!("Pick the {}", it.living.parish.calls(spot.plant));
            does(&mut it, from, spot.middle(), &line);
            let before = has(&it);
            let [stood, fast] = watch(&mut it, hz, &spot.plant.id);
            assert!((2.8..4.).contains(&stood) && fast < 5., "{stood} {fast}");
            assert_eq!(has(&it), before + 1);
            // It is gone from there.
            it.draw(1. / hz);
            assert!(!it.living.parish.grows(spot.plant, &spot.key));
            assert!(!it.living.hint().contains("Pick"), "{}", it.living.hint());
        }
        let way = it.living.parish.man.skills.way(Skill::Herbs);
        assert!(way > 0., "{way}");
    }
}

#[test]
fn both_hands_have_to_be_free_and_he_can_go_away_again() {
    let mut it = stage();
    let spot = it.living.systems.herbs.spots[0].clone();
    let from = spot.at.truncate() - 1.5 * Vec2::Y;
    let man = &mut it.living.parish.man;
    man.held = Some(Thing::new("loaf"));
    does(&mut it, from, spot.middle(), "Pick");
    assert_eq!(
        it.living.cue().unwrap().0,
        "Both your hands have to be free"
    );
    it.living.parish.man.held = None;
    does(&mut it, from, spot.middle(), "Pick");
    assert!(it.living.way().is_some() && !it.living.keeps_him());
    it.press(K::KeyW);
    assert!(it.living.way().is_none());
    assert!(it.living.parish.grows(spot.plant, &spot.key));
}

#[test]
fn a_neighbour_who_knows_it_tells_him_its_name() {
    let mut it = stage();
    it.put(["stand", "stack"]);
    let yarrow = plant("yarrow");
    let head = |it: &Stage| it.living.systems.herbs.heads[2];
    let near = |it: &Stage| it.at(2) + Vec2::new(-1.2, -0.6);
    it.moves(near(&it));
    it.view = chase::control(it.view.eye, (head(&it) - it.view.eye).normalize());
    it.draw(1. / 60.);
    assert!(!it.living.hint().contains("Ask"), "{}", it.living.hint());
    it.living.parish.picks(yarrow, "somewhere");
    let (from, at) = (near(&it), head(&it));
    does(&mut it, from, at, "about the plant with flat white heads");
    let line = it.living.cue().unwrap().0;
    assert!(line.contains(&yarrow.told["alan"]), "{line}");
    assert!(it.living.parish.knows_plant(yarrow));
    it.draw(1. / 60.);
    it.draw(1. / 60.);
    assert!(!it.living.hint().contains("Ask"), "{}", it.living.hint());
}

#[test]
fn a_bunch_hangs_on_its_peg_until_it_is_dry() {
    for hz in [30., 144.] {
        let mut it = stage();
        let from = RAIL_HERE.truncate() - 1.2 * Vec2::Y;
        for (id, place) in [
            ("yarrow", "bank"),
            ("waybread", "lane"),
            ("mugwort", "wall"),
            ("yarrow", "verge"),
            ("waybread", "yard"),
        ] {
            it.living.parish.picks(plant(id), place);
        }
        for peg in 0..PEGS {
            let at = hung(RAIL_HERE, peg).offset;
            does(&mut it, from, at, "to dry");
            let [stood, fast] = watch(&mut it, hz, "hangs up");
            assert!(stood < 4. && fast < 5., "{stood} {fast}");
            assert!(it.living.parish.herbs.hung.contains_key(&peg));
            assert!(it.living.systems.herbs.hung[peg].is_some_and(|it| it.dry == 0));
        }
        assert!(it.living.parish.man.pack.is_empty());
        it.living.parish.pass(7. * 86400., false);
        // It has dried behind his back.
        it.view = chase::control(it.view.eye, Vec3::NEG_Y);
        it.draw(1. / hz);
        assert!(it.living.systems.herbs.hung[0].is_some_and(|it| it.dry == 2));
        for peg in 0..PEGS {
            let at = hung(RAIL_HERE, peg).offset;
            does(&mut it, from, at, "Take down the dry");
            let [stood, fast] = watch(&mut it, hz, "takes down");
            assert!(stood < 4.2 && fast < 5., "{stood} {fast}");
        }
        assert!(it.living.parish.herbs.hung.is_empty());
        let pack = &it.living.parish.man.pack;
        assert!(pack.len() == 3 && pack.iter().all(|it| it.kind.ends_with("-dry")));
    }
}

/// What he takes is the first part of a plant, the second one stays, and broad
/// leaves follow. A bunch is there three times, green, limp and dry, and has a
/// loop.
#[test]
fn every_model_has_the_parts_that_are_moved() {
    let models = crate::scene::objects::list().unwrap();
    let parts = |name: &str| {
        let model = models.iter().find(|it| it.name == name).expect(name);
        crate::scene::objects::open(&model.file).unwrap().len()
    };
    for plant in Plant::all() {
        for (form, name) in plant.models.iter().enumerate() {
            let leaves = plant.leaves.get(form).map_or(0, Vec::len);
            assert!((1..=2).contains(&(parts(name) - leaves)), "{name}");
        }
        assert_eq!(plant.bunch.is_some(), plant.hangs(), "{}", plant.id);
        if let Some(name) = &plant.bunch {
            assert_eq!(parts(name), Bunch::STATES + 1, "{name}");
        }
    }
}

#[test]
fn what_he_has_dried_is_worth_money_to_the_carter() {
    let mut it = stage_with("john-carter");
    it.put(["stand", "stack"]);
    it.draw(1. / 60.);
    it.living.parish.man.purse = Purse::of(0);
    let dry = Thing {
        count: 2,
        worn: 0.2,
        ..Thing::new("yarrow-dry")
    };
    it.living.parish.man.pack = vec![Thing::new("mugwort"), dry];
    let from = it.at(2) + Vec2::new(-1.2, -0.6);
    let at = it.at(2).extend(1.);
    // As long as there is one that he does not know, he asks about it first.
    for line in [
        "Ask John Carter about the plant with red stems",
        "Ask John Carter about the plant with flat white heads",
        "Trade with John Carter",
    ] {
        does(&mut it, from, at, line);
    }
    let shelf = it.living.deals(Shelf::Sell).1;
    let row = |name| shelf.iter().position(|it| it.name == name).unwrap();
    let [fresh, dry] = ["Fresh mugwort", "Dried yarrow × 2"].map(row);
    assert_eq!([fresh, dry].map(|i| shelf[i].amount), ["", "½d"]);
    assert_eq!(shelf[fresh].notes[2], "He takes it when it is dry.");
    for sold in [2, 4] {
        it.living.deal(Shelf::Sell, dry);
        assert_eq!(it.living.parish.man.purse.sum(), sold);
    }
    assert_eq!(it.living.parish.man.pack.len(), 1);
}

/// From beside the hearth, from the door and from close by.
#[test]
#[ignore = "needs the prepared village and the yard"]
fn every_peg_of_his_house_can_be_reached() {
    let floor = crate::footing::yard_tests::floor();
    for solid in ROUND_RAIL {
        let same = |[lo, hi]: [Vec2; 2]| {
            let there = [lo.x, lo.y, hi.x, hi.y];
            (there.iter().zip(solid)).all(|(a, b)| (a - b).abs() < 0.01)
        };
        assert!(floor.solids().any(same), "{solid:?} is not there");
    }
    let herbs = Herbs {
        rail: Some(RAIL.extend(HANGS)),
        ..Herbs::default()
    };
    for from in [[-9.4, 15.6], [-7.4, 14.], [-9.6, 16.5]].map(Vec2::from) {
        assert!(floor.clear(from), "{from}");
        let eye = floor.step(from.extend(0.), Vec3::ZERO);
        for id in (0..PEGS).flat_map(|peg| [HANG + peg, FETCH + peg]) {
            let there = herbs.at_peg(id, &floor, eye);
            assert!(there.is_some(), "peg {} from {from}", id % HANG);
        }
    }
}

#[test]
#[ignore = "needs the prepared village and the yard"]
fn every_place_of_the_village_can_be_reached() {
    let scene = crate::footing::yard_tests::scene();
    let mut floor = Footing::new(&scene).unwrap();
    floor.prepare_camera(&scene);
    let mut herbs = Herbs::default();
    herbs.settle(vec![], &scene, &floor);
    let spots = herbs.spots;
    let mut few = vec![];
    for spot in &spots {
        let round = (0..16).filter(|k| {
            let from = spot.at.truncate() + 1.3 * Vec2::from_angle(TAU * *k as f32 / 16.);
            let eye = floor.step(from.extend(0.), Vec3::ZERO);
            floor.clear(from) && spot.stands(&floor, eye).is_some()
        });
        // Fruit has its bush behind it.
        let enough = if spot.out.is_some() { 2 } else { 4 };
        let round = round.count();
        if round < enough {
            few.push(format!(
                "{} at {} from {round} sides",
                spot.plant.id, spot.at
            ));
        }
    }
    println!(
        "{} places, {} of them hard to reach",
        spots.len(),
        few.len()
    );
    assert!(few.is_empty(), "{few:?}");
    let keys: BTreeSet<_> = spots.iter().map(|it| &it.key).collect();
    assert_eq!(keys.len(), spots.len());
}

/// Where shaders/deform.comp has the wood of a bush at this time.
fn bent(p: Vec3, high: f32, t: f32) -> Vec3 {
    let along = Vec3::new(0.96, -0.28, 0.);
    let amp = (0.024 * high).min(0.14);
    let gust = |a: f32, b: f32| {
        let (a, b) = ((1.72 * t + a).sin(), (2.45 * t + b).sin());
        0.29 + 0.68 * a + 0.31 * b
    };
    let [a, b] = [[0.35, -0.22, 0.06], [-0.15, 0.17, 0.91]].map(|v| p.dot(v.into()));
    let p = p + along * (0.2 * amp * (p.z / high).powi(2) * gust(a, b));
    let q = 0.8 * amp * gust(0.06 * high, 0.91 * high) / (high * 11. / 12.);
    let low = high / 6.;
    let (u, over) = ((p.z / low).clamp(0., 1.), (p.z - low).max(0.));
    let far = low * u.powi(3) * (1. - 0.5 * u) + over;
    let sinks = low * u.powi(5) * (1.8 - 2. * u + 4. / 7. * u * u) + over;
    let slope = q * u * u * (3. - 2. * u);
    let (sin, cos) = slope.atan2(1. - 0.5 * slope * slope).sin_cos();
    let x = p.dot(along);
    p + along * (q * far + x * (cos - 1.)) - Vec3::Z * (0.5 * q * q * sinks + x * sin)
}

#[test]
fn fruit_goes_with_its_twig_in_the_wind() {
    let sway = Sway(15.4);
    for plant in Plant::all() {
        for twig in plant.on.values().flatten() {
            let twig = Vec3::from(twig.at());
            let far = sway.carries(twig);
            let off = (0..600).map(|k| {
                let t = 1000. + k as f32 / 10.;
                bent(twig, sway.0, t).distance(twig + sway.leans(t) * far)
            });
            let off = off.fold(0., f32::max);
            assert!(off < 1e-3, "{} at {twig} is {off} m off", plant.id);
        }
    }
}

#[test]
#[ignore = "finds new keys and prints them"]
fn find_the_easiest_way_to_hold_his_hand_there() {
    let all = [
        ("stem", &hands::STEM[..], Grip::Shaft, 0.9),
        ("fruit", &hands::FRUIT[..], Grip::Full, 0.9),
        ("peg", &hands::PEG[..], Grip::Shaft, 0.9),
        ("over", &hands::OVER[..], Grip::Full, 1.8),
        ("cup", &hands::CUP[..], Grip::Full, 1.2),
        ("side", &hands::SIDE[..], Grip::Full, 1.2),
        ("stows", &hands::STOWS[..], Grip::Full, 0.6),
    ];
    for (name, keys, grip, strict) in all {
        for key in keys {
            ease(name, *key, strict, |key, walk, frame| {
                hands::reaches(key, (grip, 0.), 1., walk, frame)
            });
        }
    }
}
