//! He rides along on the cart, without a picture.
use super::super::tests::herd;
use super::*;
use crate::viewer::living::folk::tests::Stage;

const PLACES: &str = r#"{ "about": "", "lanes": [{ "name": "road", "points": [[4, -90], [9, 90]] }],
    "places": [
        { "id": "road-seat", "at": [-3, -60], "faces": [1, 0], "does": "work", "basis": "C" },
        { "id": "road-toll", "at": [12, 30], "faces": [-1, 0], "does": "watch", "basis": "C" },
        { "id": "road-wood", "at": [24, -6], "faces": [-1, 0], "does": "watch", "basis": "C" },
        { "id": "road-hides", "at": [18, 22], "faces": [-1, 0], "does": "away", "basis": "C" }
    ] }"#;
const ROUNDS: &str = r#"{ "about": "", "days": [
        { "id": "drives", "basis": "C", "legs": [
            { "from": 0, "to": "road-seat" }, { "from": 12, "to": "road-seat" }] },
        { "id": "toll", "basis": "C", "legs": [
            { "from": 0, "to": "road-toll" }, { "from": 12, "to": "road-toll" }] },
        { "id": "robs", "basis": "C", "legs": [
            { "from": 0, "to": "road-wood" }, { "from": 12, "to": "road-wood" }] },
        { "id": "hides", "basis": "C", "legs": [
            { "from": 0, "to": "road-hides" }, { "from": 12, "to": "road-hides" }] }
    ], "rounds": [
        { "who": "road-forester", "pace": 1.25, "work": "toll", "rest": "toll", "lodges": "road" },
        { "who": "road-robber-1", "pace": 1.25, "work": "robs", "rest": "robs", "lodges": "road" },
        { "who": "road-robber-2", "pace": 1.25, "work": "hides", "rest": "hides", "lodges": "road" },
        { "who": "road-watch-1", "pace": 1.25, "work": "toll", "rest": "toll", "lodges": "road" },
        { "who": "bethoc", "pace": 1.25, "work": "drives", "rest": "drives", "lodges": "road" },
        { "who": "gillecrist", "pace": 1.25, "work": "drives", "rest": "drives", "lodges": "road" },
        { "who": "simon-tait", "pace": 1.25, "work": "drives", "rest": "drives", "lodges": "road" }
    ] }"#;
const DRIVER: usize = 2;

/// A stretch of the way, with him on it or beside it, on a day on which this
/// happens there, or nothing at all.
fn along(place: Place, who: &str, up: bool, (what, home): (Option<Event>, bool)) -> Stage {
    let leg = &JOURNEY.legs[JOURNEY.leg(place).unwrap()];
    let ends = [0., leg.long()].map(|gone| leg.at(gone, false)[0]);
    let edge = Vec2::splat(40.);
    let ends = [ends[0].min(ends[1]) - edge, ends[0].max(ends[1]) + edge];
    let floor = Footing::level(ends, ends[0] + 0.3 * edge).unwrap();
    let [at, way] = leg.at(3., false);
    let eye = at - 4. * way.perp();
    let mut cast = vec!["william", who, &leg.guide];
    cast.extend((what == Some(Event::Robbers)).then_some("road-robber-2"));
    // Their places are those of the forest, moved to where this leg begins.
    let by = at - Vec2::new(0., -73.);
    let mut places: serde_json::Value = serde_json::from_str(PLACES).unwrap();
    for name in ["places", "lanes"] {
        for it in places[name].as_array_mut().unwrap() {
            let lane = name == "lanes";
            let point = if lane {
                &mut it["points"][0]
            } else {
                &mut it["at"]
            };
            let moved = [0, 1].map(|k| point[k].as_f64().unwrap() as f32 + by[k]);
            *point = serde_json::json!(moved);
            if lane {
                it["points"][1] = serde_json::json!((Vec2::from(moved) + Vec2::Y).to_array());
            }
        }
    }
    let floor = floor.rising(Vec2::new(0.02, -0.03));
    let mut it = Stage::elsewhere(&cast, [&places.to_string(), ROUNDS], floor, eye);
    let men = it.living.cast.len();
    let own = [&leg.horse, &leg.his].into_iter().flatten();
    let own: Vec<_> = own.map(String::as_str).collect();
    let mut horses = herd(&own, &mut it.floor);
    horses.walks = (0..men).map(|_| it.bout.duel.walk(0)).collect();
    horses.walk = horses.walks.first().cloned();
    horses.men = men;
    horses.carrier = Carrier::at(place, &it.living.cast, &horses.all, &mut it.floor);
    horses.ponies = ponies::Ponies::at(place, &it.living.cast, &horses.all);
    it.living.systems.horses = horses;
    it.living.systems.place = place;
    let parish = &mut it.living.parish;
    parish.arrives(place);
    for _ in 0..400 {
        let now = leg.happens(false, parish.now.day_number());
        if now.map(|(_, it)| it.what) == what {
            break;
        }
        parish.now = parish.now.after(86_400.);
    }
    let travels = Travels {
        leg: JOURNEY.leg(place).unwrap(),
        up,
        home,
        ..Travels::default()
    };
    parish.travels = Some(travels);
    parish.stands_at(travels);
    it.draw(0.);
    it
}

fn on(place: Place, who: &str, up: bool, what: Option<Event>) -> Stage {
    along(place, who, up, (what, false))
}

/// The forest of Galtres on a quiet day.
fn forest(up: bool) -> Stage {
    on(Place::Galtres, "road-forester", up, None)
}

/// Time goes by until he can answer somebody.
fn is_asked(it: &mut Stage) {
    for _ in 0..200 {
        it.run(60., 1.);
        if it.living.hint().contains("   N   ") {
            return;
        }
    }
    panic!("nobody asks him at {} m", carrier(it).gone);
}

fn carrier(it: &Stage) -> &Carrier {
    it.living.systems.horses.carrier.as_ref().unwrap()
}

fn stands_on_the_ground(it: &Stage) {
    let root = it.frames[0].root;
    let high = root.z - it.floor.ground_height(root.truncate());
    assert!(high.abs() < 0.03, "{high} at {root}");
}

fn hips(frame: &Frame) -> Vec3 {
    frame.joint(crate::people::joint::WAIST).point(Vec3::Z)
}

#[test]
fn the_way_takes_them_both_along_and_ends_where_the_next_one_begins() {
    for hz in [30., 60., 144.] {
        let mut it = forest(true);
        let first = it.frames[0].root;
        assert!(it.living.keeps_him() && first.z > 0.75, "{first}");
        it.run(hz, 20.);
        let gone = carrier(&it).gone;
        assert!((20. ..30.).contains(&gone), "{gone}");
        assert!(!it.living.may_change());
        let [him, driver] = [0, DRIVER].map(|i| hips(&it.frames[i]));
        // They sit side by side, he on the right.
        assert!((him.distance(driver) - 0.66).abs() < 0.12);
        assert!(him.x > driver.x);
        // He looks round freely, and that turns nobody.
        let front = it.frames[0].facing.unwrap() * Vec3::NEG_Y;
        assert!(front.y > 0.95, "{front}");
        let seat = it.living.seat().unwrap();
        assert!(seat.distance(it.view.eye) < 0.03, "{seat} {}", it.view.eye);
        // The parish knows how far they have come.
        assert_eq!(it.living.parish.travels.unwrap().gone, gone);
        it.run(hz, 115.);
        assert!(it.living.may_change(), "{}", carrier(&it).gone);
        assert!(!it.living.has_waited());
        it.run(hz, 40.);
        // Without the next leg they stand at the end of this one.
        let left = carrier(&it).leg.long() - carrier(&it).gone;
        assert!((0.5..3.).contains(&left), "{left}");
        assert!(it.living.has_waited() && carrier(&it).speed == 0.);
    }
}

/// Everything that the card gets of them can be shown.
fn keeps_its_shape(it: &Stage) {
    use crate::{accel::stands, motion::Kind};
    let What::Cart(cart, horse) = &carrier(it).what else {
        panic!("no cart");
    };
    let gone = carrier(it).gone;
    assert!(stands(Kind::Equipment, cart.sword().matrix()), "{gone}");
    assert!(stands(Kind::Object, cart.pose()), "{gone}");
    let wheels = cart.wheels();
    assert!(wheels.into_iter().all(|at| stands(Kind::Object, at)));
    let horse = &it.living.systems.horses.all[*horse];
    let frame = horse.last.as_ref().unwrap();
    let trunk = Build::carries(frame, crate::beasts::TRUNK);
    assert!(stands(Kind::Object, trunk.matrix()));
    for (i, side) in [(0, -1.), (1, 1.)] {
        let ring = trunk.point(RING * Vec3::new(side, 1., 1.));
        let ends = [horse.build.rings(frame)[i], ring, cart.fists()[i]];
        for ends in ends.windows(2) {
            let mut pieces = strap([ends[0], ends[1]]);
            assert!(pieces.all(|at| stands(Kind::Object, at)), "{ends:?}");
        }
    }
    let sword = it.bout.sword().unwrap().matrix();
    assert!(stands(Kind::Equipment, sword), "{gone}: {sword}");
    for (i, frame) in it.frames.iter().enumerate() {
        assert!(stands(Kind::Skinned, frame.placement(false)), "{i} {gone}");
        let mut joints = frame.joints.iter();
        assert!(joints.all(|it| stands(Kind::Skinned, it.matrix())), "{i}");
    }
}

#[test]
fn whatever_goes_along_keeps_its_shape() {
    let legs = [
        (Place::Galtres, "road-forester", None, 0.),
        (Place::Galtres, "road-forester", Some(Event::Wheel), 95.),
        (Place::Border, "road-watch-1", Some(Event::Search), 84.),
    ];
    let models = crate::scene::objects::list().unwrap();
    let room = "fixtures/room/room.json".as_ref();
    let scene = Scene::load_for_view(room, None, None, &[], &[], &models).unwrap();
    let mut objects = Objects::new(&scene);
    let mut pose = scene.pose(crate::motion::Time::default()).unwrap();
    for (place, who, what, gone) in legs {
        let mut it = on(place, who, true, what);
        if let Some(travels) = &mut it.living.parish.travels {
            travels.gone = gone;
        }
        for _ in 0..30 * 24 {
            it.draw(1. / 30.);
            keeps_its_shape(&it);
            carrier(&it).show(&mut objects, &it.living.systems.horses.all);
            pose.actors = it.frames.clone();
            (it.living.systems.hands).show(&it.living.parish, &mut objects, &mut pose);
            objects.show(&mut pose);
            for (part, at) in scene.parts.iter().zip(&pose.transforms) {
                assert!(at.is_finite(), "{}: {at}", part.name);
            }
        }
    }
}

#[test]
fn he_gets_down_on_the_way_and_they_wait_for_him() {
    let mut it = forest(true);
    it.run(60., 8.);
    assert!(
        it.living.hint().contains("Get down"),
        "{}",
        it.living.hint()
    );
    assert!(it.press(K::KeyX));
    it.run(60., 7.);
    assert!(!it.living.keeps_him() && !it.living.parish.sits_on_the_way());
    let (at, stands) = (it.at(0), carrier(&it).gone);
    stands_on_the_ground(&it);
    it.run(60., 5.);
    assert!(carrier(&it).gone - stands < 0.05);
    // He goes to his place on his own feet and up again.
    let seat = carrier(&it).perch(false, &it.floor).seat;
    it.view = chase::control(it.view.eye, (seat.truncate() - at).extend(-0.3));
    it.run(60., 0.2);
    assert_eq!(it.living.hint(), "X   Climb up");
    assert!(it.press(K::KeyX));
    it.run(60., 9.);
    assert!(it.living.parish.sits_on_the_way() && carrier(&it).speed > 0.8);
}

#[test]
fn whoever_walks_away_in_york_can_set_out_again() {
    for home in [true, false] {
        let mut it = along(Place::York, "road-forester", true, (None, home));
        it.run(60., 12.);
        assert!(it.press(K::KeyX));
        it.run(60., 7.);
        // He has got down before the end, and could still go on.
        assert!(!it.living.keeps_him() && it.living.parish.travels.is_some());
        assert_eq!(it.living.hint(), "X   Climb up");
        let way = carrier(&it).what.way();
        let away = it.view.eye.truncate() + 34. * way.perp() - 38. * way;
        it.moves(away);
        it.view = chase::control(it.view.eye, (away - it.at(DRIVER)).extend(0.));
        it.run(60., 8.);
        assert!(it.living.parish.travels.is_none() && it.living.parish.may_set_out().is_some());
        // The cart stands before the gate again, and looks to the north.
        let own = carrier(&it);
        assert!(
            !own.travels.home && own.gone <= own.ends()[0] + 0.5,
            "{}",
            own.gone
        );
    }
}

#[test]
fn whoever_shuts_his_eyes_is_soon_on_the_next_leg() {
    let mut it = forest(true);
    it.run(60., 3.);
    assert!(!it.living.may_change());
    assert!(it.press(K::KeyT));
    it.run(60., 0.5);
    assert!(!it.living.may_change());
    it.run(60., 2.5);
    assert!(it.living.may_change());
    // X opens them again, and he sees the rest of this one.
    assert!(it.press(K::KeyX));
    it.run(60., 1.);
    assert!(!it.living.may_change() && it.living.parish.sits_on_the_way());
}

#[test]
fn nobody_is_driven_over() {
    let mut it = forest(true);
    it.run(60., 4.);
    let horse = it.living.systems.horses.all[0].at();
    it.living
        .systems
        .folk
        .bring("road-forester", [horse + Vec2::Y * 6., Vec2::NEG_Y]);
    it.run(60., 8.);
    let horse = &it.living.systems.horses.all[0];
    let him = body(horse.at(), horse.strider.bearing());
    assert!(him.distance(it.at(1)) > 0.4, "{}", him.distance(it.at(1)));
}

#[test]
fn he_pays_in_york_and_both_of_them_climb_up() {
    let mut it = on(Place::York, "road-forester", false, None);
    let parish = &mut it.living.parish;
    (parish.travels, parish.man.purse) = (None, parish::Purse::of(400));
    // Simon stands at the back of his cart.
    let behind = carrier(&it).what.solids()[0].centre - 2.4 * carrier(&it).what.way();
    let way = carrier(&it).what.way();
    it.living.systems.folk.bring("simon-tait", [behind, way]);
    it.run(60., 0.5);
    let perch = carrier(&it).perch(false, &it.floor);
    let beside = perch.from.truncate() - 0.9 * perch.faces;
    it.moves(beside);
    let look = perch.seat - it.view.eye;
    it.view = chase::control(it.view.eye, look);
    it.run(60., 0.3);
    assert_eq!(it.living.hint(), "X   Ride north with Simon for 3s");
    assert!(it.press(K::KeyX));
    let mut last = it.at(DRIVER);
    let mut fastest = 0f32;
    for _ in 0..60 * 25 {
        it.draw(1. / 60.);
        fastest = fastest.max(60. * it.at(DRIVER).distance(last));
        last = it.at(DRIVER);
    }
    // He has gone there on his own feet.
    assert!(fastest < 4., "{fastest} m/s");
    assert_eq!(it.living.parish.man.purse.sum(), 400 - 144);
    assert!(it.living.parish.sits_on_the_way() && carrier(&it).guide_up >= 1.);
    assert!(carrier(&it).speed > 0.5);
}

#[test]
fn the_men_of_the_warden_look_and_let_him_go_on() {
    let search = Some(Event::Search);
    for (key, pence, left) in [(K::KeyX, 200, 80), (K::KeyN, 200, 196), (K::KeyN, 2, 2)] {
        let mut it = on(Place::Border, "road-watch-1", true, search);
        it.living.parish.man.purse = parish::Purse::of(4 * pence);
        is_asked(&mut it);
        let stands = carrier(&it).gone;
        assert!(it.press(key));
        it.run(60., 1.);
        assert_eq!(it.living.parish.man.purse.sum(), 4 * left);
        assert!((carrier(&it).gone - stands).abs() < 0.05);
        it.run(60., 14.);
        assert!(carrier(&it).gone > stands + 3. && carrier(&it).happens.is_none());
        assert_eq!(it.living.parish.travels.unwrap().past, 1);
        assert!(it.living.parish.errands.is_empty());
    }
}

#[test]
fn whoever_says_nothing_is_not_kept_for_ever() {
    for what in [Event::Toll, Event::Robbers] {
        let who = if what == Event::Toll {
            "road-forester"
        } else {
            "road-robber-1"
        };
        let mut it = on(Place::Galtres, who, true, Some(what));
        it.living.parish.man.purse = parish::Purse::of(400);
        is_asked(&mut it);
        let stands = carrier(&it).gone;
        it.run(60., 60.);
        assert!(carrier(&it).gone > stands + 5., "{what:?}");
        let left = if what == Event::Toll { 400 } else { 200 };
        assert_eq!(it.living.parish.man.purse.sum(), left);
    }
}

#[test]
fn whoever_gives_robbers_nothing_is_not_kept_either() {
    let mut it = on(Place::Galtres, "road-robber-1", true, Some(Event::Robbers));
    it.living.parish.man.purse = parish::Purse::of(400);
    is_asked(&mut it);
    // The other one has come out of the wood as well, though his own place in it
    // lies before the eyes of whoever looks along the road.
    let ahead = carrier(&it).what.way().extend(-0.1);
    let hides = Vec2::new(18., 22.).extend(0.);
    assert!(neighbours::seen(
        hides,
        true,
        &chase::control(it.view.eye, ahead)
    ));
    it.run(60., 4.);
    assert!(!it.living.parish.hidden.contains("road-robber-2"));
    let near = it.at(3).distance(it.view.eye.truncate());
    assert!(near < 9., "{near}");
    assert!(it.press(K::KeyN));
    it.run(60., 5.);
    // The cart stands, and he is on his own feet.
    assert!(!it.living.keeps_him() && carrier(&it).happens.is_some());
    let stands = carrier(&it).gone;
    let mut seconds = 0;
    while carrier(&it).happens.is_some() {
        it.run(60., 1.);
        seconds += 1;
        assert!(seconds < 90, "they never leave him alone");
    }
    assert!(it.living.parish.fight.foes.is_empty() && it.living.parish.errands.is_empty());
    // Whether he looks at the seat or at the man on it, he can climb up again.
    let perch = carrier(&it).perch(false, &it.floor);
    it.moves(perch.from.truncate() - 0.5 * perch.faces);
    for looks in [perch.seat, it.frames[DRIVER].root + 0.7 * Vec3::Z] {
        it.view = chase::control(it.view.eye, looks - it.view.eye);
        it.run(60., 0.3);
        assert_eq!(it.living.hint(), "X   Climb up");
    }
    // It waits for him, whatever has become of his money.
    assert!((carrier(&it).gone - stands).abs() < 0.05);
    // He has not lifted a hand, so they have taken what they wanted, and go.
    assert_eq!(it.living.parish.man.purse.sum(), 200);
    it.run(60., 12.);
    let far = [1, 3].map(|who| it.at(who).distance(it.view.eye.truncate()));
    assert!(far.iter().all(|far| *far > 5.), "{far:?}");
    assert!(!it.bout.duel.on_guard());
    assert_eq!(it.living.parish.travels.unwrap().past, 1);
}

#[test]
fn a_wheel_comes_off_and_goes_on_again_with_him_or_without() {
    for helps in [true, false] {
        let mut it = on(Place::Galtres, "road-forester", true, Some(Event::Wheel));
        let pence = it.living.parish.man.purse.sum();
        for _ in 0..200 {
            it.run(60., 1.);
            if carrier(&it).happens.is_some() {
                break;
            }
        }
        it.run(60., 3.);
        let What::Cart(cart, _) = &carrier(&it).what else {
            panic!("no cart");
        };
        assert!(cart.off > 0.99);
        let stands = carrier(&it).gone;
        if helps {
            assert!(it.press(K::KeyX));
            it.run(60., 14.);
            let place = carrier(&it).lifting();
            it.moves(place[0] - 0.8 * place[1]);
            it.view = chase::control(it.view.eye, place[1].extend(-0.5));
            it.run(60., 0.3);
            assert_eq!(it.living.hint(), "X   Lift the cart");
            assert!(it.press(K::KeyX));
            it.run(60., 24.);
            assert!(carrier(&it).happens.is_none());
            assert_eq!(it.living.parish.man.purse.sum(), pence + 4);
            assert!(!it.living.keeps_him());
        } else {
            it.run(60., 100.);
            assert!(carrier(&it).happens.is_none());
            it.run(60., 30.);
            assert!(carrier(&it).gone > stands + 3.);
        }
    }
}

/// The stones that lie nearest to the way over the pass: two corners of each.
const STONES: [[f32; 4]; 12] = [
    [0.75, -66.50, 1.50, -66.],
    [-1.25, -47., -0.25, -46.],
    [-2.50, -34., -1.75, -33.50],
    [-6.50, -26., -5.75, -25.25],
    [-3.25, -17.25, -2.25, -16.25],
    [-2., -0.50, -0.75, 0.50],
    [0.25, 13., 1., 13.75],
    [3., 29.50, 4.25, 30.50],
    [0.50, 31.50, 1.75, 32.50],
    [0.50, 35.50, 1.75, 36.50],
    [1.50, 60.25, 3., 61.50],
    [-2., 78., -1.25, 78.75],
];

#[test]
fn between_the_stones_of_the_pass_nobody_is_stuck_on_either_way() {
    for home in [false, true] {
        let mut it = along(Place::Drumochter, "road-forester", true, (None, home));
        for [x, y, u, v] in STONES {
            let [low, high] = [Vec2::new(x, y), Vec2::new(u, v)];
            it.floor.put(Obstacle {
                centre: 0.5 * (low + high),
                along: Vec2::X,
                half: 0.5 * (high - low),
            });
        }
        it.run(60., 1.);
        let mut last = it.living.parish.travels.unwrap().gone;
        for _ in 0..13 {
            it.run(60., 10.);
            let gone = it.living.parish.travels.unwrap().gone;
            assert!(
                gone > last + 4. || it.living.may_change(),
                "{home} {last} {gone}"
            );
            last = gone;
        }
        it.run(60., 40.);
        assert!(it.living.may_change(), "{home} {last}");
    }
}

#[test]
fn the_ponies_go_over_the_pass_and_wait_for_whoever_stays_behind() {
    let mut it = on(Place::Drumochter, "road-forester", true, None);
    let legs = |it: &Stage| it.living.parish.travels.unwrap().gone;
    it.run(60., 1.);
    assert!(it.living.keeps_him() && it.living.parish.mounted.as_deref() == Some("garron"));
    let begun = legs(&it);
    // No key is down, and she follows by herself.
    it.run(60., 40.);
    let gone = legs(&it);
    assert!(gone > begun + 20., "{begun} {gone}");
    let apart = it.at(2).distance(it.view.eye.truncate());
    assert!((2.5..14.).contains(&apart), "{apart}");
    it.run(60., 150.);
    assert!(it.living.may_change(), "{}", legs(&it));
}

#[test]
fn the_boat_brings_him_to_the_shore_beside_the_castle() {
    let mut it = on(Place::Urquhart, "road-forester", true, None);
    it.run(60., 20.);
    assert!(carrier(&it).gone > 20.);
    // Nobody steps out in the middle of the loch.
    assert!(!it.living.hint().contains("ashore"));
    let [him, rows] = [0, 2].map(|i| it.frames[i].facing.unwrap() * Vec3::NEG_Y);
    assert!(him.dot(rows) < -0.98);
    it.run(60., 260.);
    let left = carrier(&it).leg.long() - carrier(&it).gone;
    assert!(left < 0.1 && carrier(&it).speed == 0., "{left}");
    assert!(!it.living.may_change());
    // Even if he looks at the man who has rowed him.
    let rows = it.frames[2].root + 0.7 * Vec3::Z;
    it.view = chase::control(it.view.eye, rows - it.view.eye);
    it.run(60., 0.3);
    assert_eq!(it.living.hint(), "X   Step ashore");
    assert!(it.press(K::KeyX));
    it.run(60., 6.);
    assert!(!it.living.keeps_him() && it.living.parish.travels.is_none());
    // His feet are on the shingle.
    stands_on_the_ground(&it);
    // Nobody takes him farther north from here, and south only once the boat
    // has turned round, which he does not see.
    let seat = carrier(&it).perch(false, &it.floor).seat;
    let looks = |it: &mut Stage| {
        it.view = chase::control(it.view.eye, seat - it.view.eye);
        it.run(60., 0.3);
        it.living.hint().to_owned()
    };
    assert!(!looks(&mut it).contains("Gillecrist for"));
    let (stood, way) = (it.view.eye.truncate(), carrier(&it).what.way());
    it.moves(stood + 34. * way.perp() - 34. * way);
    it.view = chase::control(it.view.eye, it.view.eye - seat);
    it.run(60., 8.);
    assert!(carrier(&it).travels.home && it.living.parish.may_set_out().is_some());
}
