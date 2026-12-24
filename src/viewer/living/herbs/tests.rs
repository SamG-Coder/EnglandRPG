//! Plants and bunches in the small village of the tests, without a picture.
use super::*;
use crate::{
    parish::Skill,
    people::{
        stroke::search::{bends, ease},
        work::Grip,
    },
    viewer::living::folk::tests::Stage,
};

const HERE: Vec2 = Vec2::new(10., 0.);
const RAIL_HERE: Vec3 = Vec3::new(16., 5., HANGS);

fn plant(id: &str) -> &'static Plant {
    Plant::all().iter().find(|it| it.id == id).unwrap()
}

/// One of each that comes out of the ground, and fruit from low to high.
fn stage() -> Stage {
    let mut it = Stage::small(HERE);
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
        for id in ["yarrow", "waybread", "mugwort"] {
            it.living.parish.picks(plant(id), id);
        }
        for peg in 0..3 {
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
        for peg in 0..3 {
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
fn every_place_of_the_village_can_be_reached() {
    let floor = crate::footing::yard_tests::floor();
    let spots = grown(vec![], &floor);
    let mut few = vec![];
    for spot in &spots {
        let name = format!("{} at {}", spot.plant.id, spot.at);
        let round = (0..16).filter(|k| {
            let from = spot.at.truncate() + 1.3 * Vec2::from_angle(TAU * *k as f32 / 16.);
            let eye = floor.step(from.extend(0.), Vec3::ZERO);
            floor.clear(from) && spot.stands(&floor, eye).is_some()
        });
        let round = round.count();
        println!("{name}: from {round} of 16 sides");
        if round < 4 {
            few.push(name);
        }
    }
    assert!(few.is_empty(), "{few:?}");
    let keys: BTreeSet<_> = spots.iter().map(|it| &it.key).collect();
    assert_eq!(keys.len(), spots.len());
}

#[test]
#[ignore = "finds new keys and prints them"]
fn find_the_easiest_way_to_hold_his_hand_there() {
    let all = [
        ("stem", &hands::STEM[..], Grip::Shaft),
        ("fruit", &hands::FRUIT[..], Grip::Full),
        ("peg", &hands::PEG[..], Grip::Shaft),
    ];
    for (name, keys, grip) in all {
        for key in keys {
            ease(name, *key, 0.9, |key, walk, frame| {
                reaches(key, grip, 1., walk, frame)
            });
        }
    }
}
