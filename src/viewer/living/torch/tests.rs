//! One man alone with his torch, moved by the same keys as in the game.
use super::*;
use crate::{
    combat::{
        Make,
        tests::{at_rest, mannequins},
    },
    footing::EYE,
    parish::{Man, Person},
    people::{Walk, joint, tests::level},
    viewer::{input::Input, player::Player},
    weather::Sample,
};
use glam::{Mat4, Quat, Vec2};
use std::sync::Arc;

struct Alone {
    walk: Arc<Walk>,
    living: Living,
    floor: Footing,
    player: Player,
    input: Input,
    view: scene::Camera,
    /// Where the lens is: to his left, behind him and up from his feet.
    lens: Vec3,
    weather: Sample,
    bout: Option<Bout>,
    /// How many walk before him, and what he keeps before him.
    others: usize,
    fronts: Option<Vec3>,
    frame: Option<Frame>,
    hz: f32,
}

impl Alone {
    fn new(height: f32, hz: f32) -> Self {
        let mut living = Living::new(vec!["william".into()], &[], None).unwrap();
        living.parish.lying.clear();
        let walk: Arc<Walk> = Arc::new(level(height));
        living.systems.torch.men = vec![Bearer::new(walk.clone(), 0)];
        let edge = Vec2::splat(200.);
        let floor = Footing::level([-edge, edge], Vec2::ZERO).unwrap();
        let view = chase::control(floor.step(Vec3::ZERO, Vec3::ZERO), Vec3::NEG_Y);
        let mut input = Input::default();
        input.focus(true);
        let mut it = Self {
            walk: walk.clone(),
            living,
            floor,
            player: Player::standing(walk, view),
            input,
            view,
            lens: Vec3::new(-0.31, 3.4, 1.8),
            weather: Sample::default(),
            bout: None,
            others: 0,
            fronts: None,
            frame: None,
            hz,
        };
        it.go_on(&[]);
        it
    }

    fn around(&mut self) -> (Around<'_>, &mut Living) {
        let mut lens = self.view;
        if let Some(his) = &self.frame {
            lens.eye = his.root + his.facing.unwrap_or(Quat::IDENTITY) * self.lens;
        }
        let around = Around {
            floor: &mut self.floor,
            bout: self.bout.as_mut(),
            errand: None,
            gate: None,
            view: self.view,
            lens,
            weather: self.weather,
        };
        (around, &mut self.living)
    }

    fn press(&mut self, key: K) {
        let (around, living) = self.around();
        assert!(living.press(key, around));
    }

    /// One picture with these keys down.
    fn go_on(&mut self, keys: &[K]) {
        self.draw(keys, 1. / self.hz);
    }

    fn draw(&mut self, keys: &[K], dt: f32) {
        let dt = self.living.pass(dt);
        self.living.jumped();
        let keys = if self.living.keeps_him() { &[] } else { keys };
        self.input.hold_for_review(keys);
        let keys = self.input.camera_keys(dt);
        self.view.eye = match self.living.way() {
            Some(way) => self.player.go(way, &self.floor, self.view.eye, dt),
            None => {
                if self.fronts.is_none() {
                    self.player.relax(None);
                }
                (self.player.walk(&keys, &self.floor, self.view, dt)).0
            }
        };
        let mut motion = self.player.stride(Some(self.view.eye), &self.floor, dt);
        // His arm keeps off the sword at his side.
        let aside = at_rest(0., Default::default()).1;
        (self.walk).part_left(&mut motion.frame, aside);
        // The others walk before him in a row.
        let own = std::iter::once(motion.frame.clone());
        let row = (1..=self.others).map(|i| {
            let mut frame = motion.frame.clone();
            frame.root += Vec3::new(0.5, -2. * i as f32, 0.);
            frame
        });
        let mut frames: Vec<_> = own.chain(row).collect();
        self.frame = frames.first().cloned();
        let (around, living) = self.around();
        living.advance(dt, around, &mut frames).unwrap();
        self.frame = Some(frames.swap_remove(0));
    }

    fn lens_eye(&self) -> Vec3 {
        let frame = self.frame.as_ref().unwrap();
        frame.root + frame.facing.unwrap_or(Quat::IDENTITY) * self.lens
    }

    fn wait(&mut self, seconds: f32) {
        self.go(&[], seconds, |_| ());
    }

    fn go(&mut self, keys: &[K], seconds: f32, mut each: impl FnMut(&Self)) {
        for _ in 0..(seconds * self.hz).round() as usize {
            self.go_on(keys);
            each(self);
        }
    }

    /// He has it in his fist and it burns.
    fn alight(hz: f32) -> Self {
        let mut it = Self::new(0., hz);
        let torch = Thing {
            lit: true,
            ..Thing::new("torch")
        };
        it.living.parish.man.pack.clear();
        it.living.parish.man.torch = Some(torch);
        it.wait(4.);
        assert_eq!(it.torch().flames.len(), 1);
        it
    }

    fn torch(&self) -> &Torch {
        &self.living.systems.torch
    }

    fn his(&self) -> &Man {
        &self.living.parish.man
    }

    /// How far his flame and its sparks are from his skin and his hair.
    fn away(&self) -> f32 {
        let [flame, sparks] = self.apart();
        flame.min(sparks)
    }

    fn apart(&self) -> [f32; 2] {
        let frame = self.frame.as_ref().unwrap();
        let home = frame.placement(false);
        let place = |k: usize, p: Vec3| home.transform_point3(frame.joints[k].point(p));
        let head = [1.57, 1.655].map(|z| place(joint::HEAD, Vec3::new(0., -0.02, z)));
        let shoulders = [-1., 1.].map(|s| place(joint::CHEST, Vec3::new(0.204 * s, 0.019, 1.409)));
        let near = |p: Vec3, wide: f32| {
            let along = head[1] - head[0];
            let t = ((p - head[0]).dot(along) / along.length_squared()).clamp(0., 1.);
            let head = p.distance(head[0] + t * along) - 0.14;
            let shoulder = shoulders.map(|s| p.distance(s) - 0.075);
            head.min(shoulder[0]).min(shoulder[1]) - wide
        };
        let torch = self.torch();
        let flame = torch.flames.iter().flat_map(|f| f.line.iter().take(7));
        let flame = flame.map(|p| near(p.truncate(), 0.06));
        let sparks = torch.sparks.iter().map(|s| near(s.ends[1], 0.));
        [
            flame.fold(f32::MAX, f32::min),
            sparks.fold(f32::MAX, f32::min),
        ]
    }
}

#[test]
fn neither_flame_nor_sparks_come_near_his_head_in_a_run_with_turns() {
    use K::{KeyA as A, KeyD as D, KeyS as S, KeyW as W, ShiftLeft as RUN};
    // From one way into the next, with and without a stop.
    let run: [(&str, &[K], f32); 16] = [
        ("stands", &[], 1.),
        ("walks", &[W], 2.),
        ("runs", &[W, RUN], 2.5),
        ("turns left in the run", &[A, RUN], 1.2),
        ("turns right", &[W, RUN], 1.2),
        ("turns right again", &[D, RUN], 1.2),
        ("turns round", &[A, RUN], 1.2),
        ("runs slantwise", &[W, A, RUN], 0.6),
        ("and to the other side", &[W, D, RUN], 0.6),
        ("turns round once more", &[S, RUN], 1.2),
        ("stops", &[], 1.),
        ("walks off to his side", &[A], 1.),
        ("turns round in a walk", &[D], 1.),
        ("and back", &[A], 1.),
        ("goes the other way", &[W], 1.),
        ("stops again", &[], 1.),
    ];
    for hz in [30., 60., 144.] {
        let mut it = Alone::alight(hz);
        let mut all = f32::MAX;
        for (what, keys, seconds) in run {
            let mut near = [f32::MAX; 2];
            it.go(keys, seconds, |now| {
                let now = now.apart();
                near = [0, 1].map(|i| near[i].min(now[i]));
            });
            println!("{hz}: {what}: {:.2?} m", near);
            all = all.min(near[0]).min(near[1]);
        }
        assert!(all > 0.30, "{hz}: {all}");
    }
}

#[test]
fn nor_do_they_when_he_turns_on_the_spot() {
    use K::{KeyA as A, KeyD as D, KeyS as S, KeyW as W};
    for hz in [30., 60., 144.] {
        let mut it = Alone::alight(hz);
        let mut nearest = f32::MAX;
        // One turn round to each side, with small steps.
        for way in [1., -1.] {
            for i in 0..(3. * hz) as usize {
                let turn = way * std::f32::consts::TAU * i as f32 / (3. * hz);
                let front = Quat::from_rotation_z(turn) * Vec3::NEG_Y;
                it.player.face(front);
                it.fronts = Some(front);
                it.go_on(&[]);
                nearest = nearest.min(it.away());
            }
        }
        println!("{hz}: turns slowly: {:.0} cm", 100. * nearest);
        // And as quickly as he can, with a single step each time.
        it.fronts = None;
        for key in [S, D, A, W, S, A, S, W] {
            let mut near = [f32::MAX; 2];
            for (keys, seconds) in [(&[key][..], 0.2), (&[], 0.7)] {
                it.go(keys, seconds, |now| {
                    let now = now.apart();
                    near = [0, 1].map(|i| near[i].min(now[i]));
                });
            }
            println!("{hz}: steps {key:?}: {near:.2?} m");
            nearest = nearest.min(near[0]).min(near[1]);
        }
        assert!(nearest > 0.30, "{hz}: {nearest}");
    }
}

/// Where he begins, the keys of each leg, and seconds for each.
type Case = (&'static str, [f32; 2], &'static [&'static [K]], f32);

#[test]
fn no_wall_comes_into_his_fire() {
    use K::{KeyS as S, KeyW as W, ShiftLeft as RUN};
    // Out of the door and in again, then along a wall on his left, and at
    // last he looks at one from close by.
    let ways: [Case; 5] = [
        ("walks through a door", [0., 0.], &[&[W], &[S]], 2.4),
        (
            "runs through a door",
            [0., 0.],
            &[&[W, RUN], &[S, RUN]],
            1.6,
        ),
        ("walks past a door", [-2.2, -2.7], &[&[K::KeyA]], 2.4),
        ("walks along a wall", [2.76, 1.2], &[&[W]], 0.9),
        ("stands before a wall", [0.9, 2.56], &[&[]], 1.5),
    ];
    let mut fails = vec![];
    for hz in [30., 60., 144.] {
        for (what, [x, y], legs, seconds) in ways {
            let mut it = Alone::alight(hz);
            it.living.systems.torch.walls = walls::house(-x, -y);
            it.wait(1.);
            let (mut nearest, mut touched) = (f32::MAX, 0);
            for keys in legs {
                it.go(keys, seconds, |now| {
                    let torch = now.torch();
                    let (_, [at, _]) = torch.men[0].shown().unwrap();
                    let head = at.transform_point3(Vec3::Z * 0.52);
                    let flame = torch.flames[0].line.iter().take(5).map(|p| p.truncate());
                    let mut fire = flame.chain([head]);
                    touched += usize::from(fire.any(|p| torch.walls.touch(p, 0.02)));
                    nearest = nearest.min(now.away());
                });
            }
            println!("{hz}: {what}: {nearest:.2} m, {touched} pictures in a wall");
            if touched > 0 || nearest < 0.30 {
                fails.push((hz, what));
            }
        }
    }
    assert!(fails.is_empty(), "{fails:?}");
}

#[test]
fn a_torch_that_he_lets_go_in_a_fight_lies_there_and_burns_on() {
    let mut it = Alone::alight(60.);
    let mut bout = Bout::new(Box::new(mannequins().0), it.view);
    bout.duel.begin(true);
    it.bout = Some(bout);
    it.press(K::KeyL);
    assert!(it.his().torch.is_none() && it.his().pack.is_empty());
    let mut last = it.torch().fallen[0].rod.at().w_axis;
    it.go(&[], 3., |now| {
        let at = now.torch().fallen[0].rod.at().w_axis;
        assert!(at.distance(last) < 0.12, "it jumps from {last} to {at}");
        last = at;
        assert!(now.torch().men[0].shown().is_none());
    });
    let [torch] = &it.torch().fallen[..] else {
        panic!("one torch lies there");
    };
    let [lies] = &it.living.parish.lying[..] else {
        panic!("the village has it on its list");
    };
    let middle = last.truncate() + 0.195 * torch.rod.at().z_axis.truncate();
    assert!(torch.rod.lies() && lies.thing.lit && last.z < 0.1);
    assert!((middle - Vec3::from(lies.at)).truncate().length() < 0.01);
    let flame = it.torch().flames[0];
    assert!(flame.size == 1. && flame.line[0].z < 0.1 && flame.line[7].z > 0.3);
    // It burns down there, and leaves its stump.
    it.living.parish.lying[0].thing.worn = 0.999;
    it.wait(12.);
    let left = &it.living.parish.lying[0].thing;
    assert!(left.kind == "stump" && !left.lit && it.torch().fallen.len() == 1);
}

#[test]
fn a_torch_that_lay_there_before_is_seen_as_it_lay_and_burns_down() {
    let mut it = Alone::new(0., 60.);
    // One lies on the ground and burns, and one lies cold on a table.
    let burns = Thing {
        lit: true,
        ..Thing::new("torch")
    };
    it.living.parish.lay(burns, [3., 1., 0.], 0.7);
    it.living
        .parish
        .lay(Thing::new("torch"), [2., -1., 0.8], -2.);
    it.living.parish.lay(Thing::new("loaf"), [2., -2., 0.], 0.);
    it.wait(1.);
    let torch = it.torch();
    assert_eq!((torch.fallen.len(), torch.flames.len()), (2, 1));
    for lies in &it.living.parish.lying[..2] {
        let own = torch.fallen.iter().find(|own| own.at == lies.at).unwrap();
        let (at, turn) = own.rod.spot();
        assert!(own.rod.lies() && Vec3::from(at).distance(lies.at.into()) < 1e-3);
        assert!((turn - lies.turn).sin().abs() < 1e-3 && (turn - lies.turn).cos() > 0.);
        let [low, high] = [-0.155, 0.545].map(|z| own.rod.at().transform_point3(Vec3::Z * z).z);
        assert!((low - at[2] - 0.012).abs() < 2e-3 && (high - at[2] - 0.034).abs() < 2e-3);
    }
    // Two hours go by while nobody looks.
    burn_down(&mut it.living.parish, 7200., &it.living.kinds);
    assert_eq!(it.living.parish.lying[0].thing, Thing::new("stump"));
    // His right hand takes the one from the table, and his left hand what is
    // left on the ground.
    let mut takes = |stands: [f32; 2], lies: [f32; 2], line: &str| {
        let way = Vec2::from(lies) - Vec2::from(stands);
        let eye = Vec2::from(stands).extend(EYE);
        it.view = chase::control(eye, way.extend(0.));
        it.wait(0.1);
        assert_eq!(it.living.hint(), line);
        it.press(K::KeyX);
        it.wait(0.1);
        (it.torch().fallen.len(), it.torch().deed.is_some())
    };
    let table = takes([2., -0.5], [2., -1.], "X   Take the torch");
    assert_eq!(table, (1, false));
    let ground = takes([2.5, 1.], [3., 1.], "X   Take the burned torch");
    assert_eq!(ground, (1, true));
    assert_eq!(it.his().held, Some(Thing::new("torch")));
}

#[test]
fn he_goes_to_a_torch_that_lies_there_and_takes_it_up_burning() {
    for (k, hz) in [30., 60., 144., 60., 60., 60.].into_iter().enumerate() {
        let mut it = Alone::alight(hz);
        // It lies beside him in one direction or another.
        let turn = Quat::from_rotation_z(k as f32 * 1.1);
        let flat = Quat::from_rotation_arc(Vec3::Z, turn * Vec3::NEG_Y);
        let at = it.view.eye.truncate() + (turn * Vec3::new(0.3, -0.5, 0.)).truncate();
        let lies = Mat4::from_rotation_translation(flat, at.extend(0.02));
        {
            let torch = &mut it.living.systems.torch;
            let (_, fire, copy) = torch.men[0].let_go(torch.next).unwrap();
            torch.next += 1;
            let rod = Rod::let_go(lies, lies, 1. / 60.);
            let (at, turn) = rod.spot();
            let thing = it.living.parish.man.torch.take().unwrap();
            it.living.parish.lay(thing, at, turn);
            torch.fallen.push(Fallen {
                at,
                rod,
                fire,
                copy,
            });
        }
        it.view = chase::control(it.view.eye, at.extend(0.) - it.view.eye);
        it.wait(1.5);
        assert_eq!(it.living.hint(), "X   Take the torch", "{k}");
        it.press(K::KeyX);
        let mut last = it.torch().fallen[0].rod.at().w_axis.truncate();
        let (mut seconds, mut nearest) = (0., f32::MAX);
        while it.living.systems.torch.deed.is_some() || it.his().torch.is_none() {
            it.go_on(&[]);
            seconds += 1. / hz;
            assert!(seconds < 6., "{k}: he does not get there");
            assert_eq!(it.torch().flames.len(), 1, "it burns all the time");
            nearest = nearest.min(it.away());
        }
        assert!(it.torch().fallen.is_empty() && it.living.parish.lying.is_empty());
        assert!(it.his().torch.as_ref().unwrap().lit);
        // It does not jump into his hand.
        it.go(&[], 1.5, |now| {
            let (_, [at, _]) = now.torch().men[0].shown().unwrap();
            let at = at.w_axis.truncate();
            assert!(
                at.distance(last) < 4.5 / hz + 0.02,
                "{k}: from {last} to {at}"
            );
            last = at;
            nearest = nearest.min(now.away());
        });
        println!(
            "{k}: has it after {seconds:.1} s, {:.2} m from his face",
            nearest
        );
        assert!(last.z > 1. && nearest > 0.2);
        assert!(!it.living.keeps_him() && it.living.way().is_none());
    }
}

#[test]
fn others_carry_their_own_lights_and_only_the_nearest_are_seen() {
    let mut it = Alone::new(0., 60.);
    let walk: Arc<Walk> = Arc::new(level(0.02));
    let cast: Vec<String> = (0..7).map(|i| format!("man {i}")).collect();
    for i in 1..7 {
        (it.living.systems.torch.men).push(Bearer::new(walk.clone(), i));
        let kind = if i % 2 == 0 { "lantern" } else { "torch" };
        let light = Thing {
            lit: true,
            ..Thing::new(kind)
        };
        (it.living.parish.lights).insert(cast[i as usize].clone(), light);
    }
    it.living.cast = cast;
    it.others = 6;
    it.wait(4.);
    let torch = it.torch();
    assert!(torch.men.iter().skip(1).all(|man| man.shown().is_some()));
    assert_eq!(torch.flames.len(), CARRIED);
    let far = |f: &Flame| f.line[0].truncate().distance(it.lens_eye());
    let shown: Vec<f32> = torch.flames.iter().map(far).collect();
    println!("lights at {shown:.1?} metres");
    assert!(shown.is_sorted() && shown[3] < 12.);
    let lanterns = torch.flames.iter().filter(|f| f.lantern.is_some()).count();
    assert!((1..4).contains(&lanterns));
    // They last as long as their bearers need them.
    assert!(
        it.living
            .parish
            .lights
            .values()
            .all(|light| light.lit && light.worn == 0.)
    );
    // A lantern hangs below the hand and throws its light from there.
    let (thing, [at, _]) = torch.men[2].shown().unwrap();
    assert!(thing.kind == "lantern" && at.x_axis.z > 0.99);
    it.living.parish.lights.clear();
    it.wait(3.);
    let torch = it.torch();
    assert!(torch.men.iter().all(|man| man.shown().is_none()) && torch.flames.is_empty());
}

#[test]
fn whoever_keeps_watch_has_a_lantern_until_he_goes_home() {
    let mut it = Alone::new(0., 60.);
    let cast = ["william", "walter"].map(String::from);
    let Living {
        parish, systems, ..
    } = &mut it.living;
    let torch = &mut systems.torch;
    torch.men.push(Bearer::new(it.walk.clone(), 1));
    for (place, light) in [
        ("no such place", None),
        ("watch-north", Some("lantern")),
        ("watch-south", Some("lantern")),
        ("no such place", None),
    ] {
        parish.folk.clear();
        let walter = Person {
            at: [0.; 2],
            faces: [0.; 2],
            place: place.into(),
            does: None,
            called: None,
        };
        parish.folk.insert(cast[1].clone(), walter);
        torch.hand_out(parish, &cast, Vec3::ZERO);
        let has = parish.lights.get("walter").filter(|it| it.lit);
        assert_eq!(has.map(|it| it.kind.as_str()), light, "{place}");
        assert!(parish.lights.len() < 2);
    }
}

#[test]
fn the_lords_men_have_a_lantern_only_when_it_is_dark() {
    let mut it = Alone::new(0., 60.);
    let cast = ["william", "philip-spynk"].map(String::from);
    let Living {
        parish, systems, ..
    } = &mut it.living;
    let torch = &mut systems.torch;
    torch.men.push(Bearer::new(it.walk.clone(), 1));
    let philip = Person {
        at: [0.; 2],
        faces: [0.; 2],
        place: "manor-door".into(),
        does: Some(parish::Act::Watch),
        called: None,
    };
    parish.folk.insert(cast[1].clone(), philip);
    // As it gets dark he takes it up while nobody is near, and in the morning
    // he puts it down in the same way.
    let [near, far] = [Vec3::ZERO, Vec3::new(40., 0., 0.)];
    for (hour, lens, light) in [
        (12., near, false),
        (18.7, near, false),
        (18.7, far, true),
        (18.75, near, true),
        (23., near, true),
        (5.2, near, true),
        (5.2, far, false),
        (7., near, false),
        (22., near, true),
    ] {
        parish.now = parish.now.next(hour);
        torch.hand_out(parish, &cast, lens);
        assert_eq!(parish.lights.contains_key(&cast[1]), light, "{hour}");
    }
}

/// What of a body hides something from the lens: his trunk with his shirt,
/// his neck and his head, as he stands there with his arms before him.
fn hides(frame: &Frame, lens: Vec3, p: Vec3) -> bool {
    let turn = frame.facing.unwrap_or(Quat::IDENTITY).conjugate();
    let [a, b] = [lens, p].map(|p| turn * (p - frame.root));
    (0..=600).any(|i| {
        let q = a.lerp(b, i as f32 / 600.);
        let across = |wide: f32, deep: f32| Vec2::new(q.x / wide, q.y / deep).length() < 1.;
        match q.z {
            0.72..1.40 => across(0.165, 0.165),
            1.40..1.50 => across(0.12, 0.10),
            1.50..1.76 => across(0.075, 0.095),
            _ => false,
        }
    })
}

/// How much of the shaft is seen from the lens, and where it is against the
/// hand that holds it.
fn glimpse(it: &Alone) -> Option<(usize, Vec3)> {
    let frame = it.frame.as_ref().unwrap();
    let (_, [at, _]) = it.torch().men[0].shown()?;
    let along = (0..=14).map(|i| at.transform_point3(Vec3::Z * (-0.155 + 0.0507 * i as f32)));
    let seen = along.filter(|p| !hides(frame, it.lens_eye(), *p)).count();
    let hand = frame.joint(joint::limb(1) + joint::HAND);
    Some((seen, hand.undo().point(at.w_axis.truncate())))
}

/// Metres between two straight lines.
fn between(a: [Vec3; 2], b: [Vec3; 2]) -> f32 {
    let on = |[a, b]: [Vec3; 2], i: usize| a.lerp(b, i as f32 / 40.);
    let all = (0..=40).flat_map(|i| (0..=40).map(move |k| on(a, i).distance(on(b, k))));
    all.fold(f32::MAX, f32::min)
}

/// How much room the longest swords for one hand and for two leave at his side
/// to the shaft and to the arm that holds it.
fn room_beside_the_sword(it: &Alone) -> [f32; 2] {
    let frame = it.frame.as_ref().unwrap();
    let swords = ["forfeit", "long"].map(|kind| at_rest(0., Make::of(kind).unwrap()).0);
    let place = |line: &[Vec3; 2]| line.map(|p| frame.joint(joint::WAIST).point(p));
    let swords = swords.as_flattened().iter().map(place);
    let near = |line| (swords.clone().map(|own| between(line, own))).fold(f32::MAX, f32::min);
    let bone = |k: usize, p: [f32; 3]| frame.joint(joint::limb(1) + k).point(p.into());
    let wrist = bone(joint::FOREARM, [0.246, -0.041, 0.854]);
    let fore = near([bone(joint::FOREARM, [0.220, 0.016, 1.111]), wrist]) - 0.035;
    let hand = near([wrist, bone(joint::HAND, [0.232, -0.037, 0.743])]) - 0.030;
    let shaft = it.torch().men[0].shown().map(|(_, [at, _])| {
        let part = |z: [f32; 2]| near(z.map(|z| at.transform_point3(Vec3::Z * z)));
        (part([-0.155, 0.35]) - 0.012).min(part([0.35, 0.54]) - 0.034)
    });
    [shaft.unwrap_or(f32::MAX), fore.min(hand)]
}

#[test]
fn it_never_appears_in_his_fist_or_goes_out_of_it_before_the_lens() {
    let (mut nearest, mut early, mut step) = ([f32::MAX; 2], [0; 2], 0f32);
    for k in 0..24 {
        let (sin, cos) = (k as f32 * std::f32::consts::TAU / 24.).sin_cos();
        for (far, up) in [(3.4, 1.8), (1.65, 1.7), (2.6, 3.4)] {
            let mut it = Alone::new(0., 60.);
            it.lens = Vec3::new(far * sin, far * cos, up);
            let mut fist = None;
            for coming in [true, false] {
                it.press(K::KeyL);
                let mut all = vec![];
                it.go(&[], 2.5, |it| {
                    all.push((glimpse(it), room_beside_the_sword(it)))
                });
                let has = all.last().unwrap().0;
                assert_eq!(has.is_some(), coming, "from {}", it.lens);
                let fist = *fist.get_or_insert_with(|| has.unwrap().1);
                // It starts at his belt or ends there, where nobody sees it,
                // and slides between that place and his fist.
                let mut there: Vec<_> = all.iter().filter_map(|(glimpse, _)| *glimpse).collect();
                if !coming {
                    there.reverse();
                }
                assert_eq!(there[0].0, 0, "it is seen at his belt from {}", it.lens);
                for pair in there.windows(2) {
                    step = step.max(pair[0].1.distance(pair[1].1));
                }
                for (glimpse, room) in all {
                    let held = glimpse.is_some_and(|(_, at)| at.distance(fist) < 0.01);
                    // From behind him, where the lens of the game is, and
                    // from before him little of it is seen before he has it.
                    let side = match cos {
                        0.9.. if sin < 0.1 => Some(0),
                        ..-0.9 => Some(1),
                        _ => None,
                    };
                    if let Some((side, (seen, _))) = side.zip(glimpse).filter(|_| !held) {
                        early[side] = early[side].max(seen);
                    }
                    let shaft = if held { room[0] } else { f32::MAX };
                    nearest = [nearest[0].min(shaft), nearest[1].min(room[1])];
                }
            }
        }
    }
    println!("the shaft and his arm keep {nearest:.3?} m from the sword at his side");
    println!("{early:?} of 15 points on it are seen before it is in his fist");
    println!("it moves {step:.3} m in a picture at the most");
    assert!(nearest[0] > 0.01 && nearest[1] > 0.);
    assert!(early[0] < 3 && early[1] < 7 && step < 0.08);
}

#[test]
fn l_takes_it_in_hand_unlit_and_puts_it_away_and_nothing_is_lost() {
    let mut it = Alone::new(0.03, 60.);
    let before = it.his().clone();
    it.press(K::KeyL);
    assert!(it.his().pack.is_empty() && it.his().torch == Some(Thing::new("torch")));
    it.wait(2.);
    assert!(it.torch().flames.is_empty() && it.torch().sparks.is_empty());
    assert!(it.torch().men[0].shown().is_some() && !it.living.keeps_him());
    it.press(K::KeyL);
    let after = Man {
        body: before.body,
        ..it.his().clone()
    };
    assert_eq!(after, before);
    it.wait(2.);
    assert!(it.torch().men[0].shown().is_none());
    // One that he has just picked up needs not go into the pack before.
    let man = &mut it.living.parish.man;
    man.pack.clear();
    man.hold(Thing::new("torch"));
    it.press(K::KeyL);
    let man = &mut it.living.parish.man;
    assert!(man.held.is_none() && man.torch.take().is_some());
    // Without one he only hears so, and other things stay in his hand.
    man.hold(Thing::new("loaf"));
    it.press(K::KeyL);
    assert_eq!(it.living.cue().unwrap().0, "You have no torch");
    assert!(it.his().torch.is_none() && it.his().held.is_some());
}

#[test]
fn what_he_takes_behind_a_page_is_in_his_hand_at_once() {
    let mut it = Alone::new(0., 60.);
    let mut clock = it.frame.as_ref().unwrap().time;
    for kind in ["torch", "lantern", "torch"] {
        it.living.parish.man.torch = Some(Thing::new(kind));
        for _ in 0..2 {
            it.draw(&[], 0.);
            let (thing, [at, _]) = it.torch().men[0].shown().unwrap();
            // A torch stands in his hand, and a lantern hangs from it.
            let up = if hangs(thing) {
                at.x_axis.z
            } else {
                at.z_axis.z
            };
            assert!(thing.kind == kind && up > 0.93, "{kind} {up}");
        }
        // His clothes see a new moment.
        let time = it.frame.as_ref().unwrap().time;
        assert!(time > clock + 0.5);
        clock = time;
    }
    it.living.parish.man.torch = None;
    it.draw(&[], 0.);
    assert!(it.torch().men[0].shown().is_none());
}

#[test]
fn he_presses_a_burning_one_out_on_the_ground_before_he_puts_it_away() {
    for hz in [30., 60., 144.] {
        let mut it = Alone::alight(hz);
        it.press(K::KeyL);
        let (mut low, mut kept, mut sparks) = (f32::MAX, 0., 0);
        // He walks on in vain while he does it.
        it.go(&[K::KeyW], 3., |now| {
            kept += f32::from(u8::from(now.living.keeps_him())) / hz;
            sparks = sparks.max(now.torch().sparks.len());
            if let Some((torch, [at, _])) = now.torch().men[0].shown() {
                let head = at.transform_point3(Vec3::Z * bearer::HEAD).z;
                low = low.min(head);
                assert!(!torch.lit || head > 0.);
            }
        });
        println!("{hz}: kept {kept:.2} s, head down to {low:.2}, {sparks} sparks");
        assert!((1.0..2.2).contains(&kept) && low < 0.12 && sparks > 8);
        assert_eq!(it.his().torch, None);
        assert_eq!(it.his().pack.len(), 1);
        assert!(!it.his().pack[0].lit && it.his().pack[0].worn > 0.);
        assert!(it.torch().flames.is_empty() && it.view.eye.y < -1.);
    }
}

#[test]
fn he_lights_it_at_a_hearth_and_it_burns_down_over_the_hours() {
    for hz in [30., 60., 144.] {
        let mut it = Alone::new(0., hz);
        // To his right, so that he has to take a step and turn.
        let hearth = Vec3::new(-0.45, -0.85, 0.);
        it.living.systems.torch.hearths = vec![hearth];
        it.wait(0.2);
        assert_eq!(it.living.hint(), "");
        it.press(K::KeyL);
        it.wait(1.5);
        assert_eq!(it.living.hint(), "X   Light the torch");
        it.press(K::KeyX);
        let mut lit = None;
        let mut seconds = 0.;
        it.go(&[], 4., |now| {
            seconds += 1. / hz;
            if now.his().torch.as_ref().unwrap().lit && lit.is_none() {
                lit = Some(seconds);
                let (_, [at, _]) = now.torch().men[0].shown().unwrap();
                let head = at.transform_point3(Vec3::Z * 0.48);
                assert!(head.truncate().distance(hearth.truncate()) < 0.12, "{head}");
                assert!((0.3..0.75).contains(&head.z), "{head}");
            }
        });
        let lit = lit.unwrap();
        println!("{hz}: alight after {lit:.2} seconds");
        assert!((1.5..3.4).contains(&lit) && !it.living.keeps_him());
        assert!(it.living.hint().is_empty());
        assert_eq!(it.torch().flames.len(), 1);
        assert!(it.torch().flames[0].size == 1. && it.away() > 0.3);

        // Two minutes are half an hour of the village.
        let worn = it.his().torch.as_ref().unwrap().worn;
        it.wait(120.);
        let half = it.his().torch.as_ref().unwrap().worn - worn;
        assert!((half - 0.5).abs() < 0.01, "{half}");
        // He waits for another hour. What is left then is a cold stump.
        let mut passage = Passage {
            seconds: 3600.,
            asleep: false,
            age: 0.,
            line: "",
        };
        passage.age = FADE;
        it.living.passage = Some(passage);
        it.wait(1.);
        assert_eq!(it.his().torch, Some(Thing::new("stump")));
        assert!(it.torch().flames.is_empty());
        assert_eq!(it.living.cue().unwrap().0, "Your torch has burned down");
        it.wait(5.);
        assert!(it.living.hint().is_empty());
        it.press(K::KeyL);
        assert_eq!(it.his().pack, [Thing::new("stump")]);
    }
}

/// Stones and a pot lie round the real fires. He finds a way to them from
/// every side.
#[test]
fn he_goes_round_the_stones_to_light_it() {
    for k in 0..8 {
        let turn = k as f32 * std::f32::consts::FRAC_PI_4;
        let hearth = 1.42 * Vec2::from_angle(turn);
        let mut it = Alone::new(0., 60.);
        let [x, y] = hearth.into();
        it.floor = (it.floor.clone()).with_solids(&[[x - 0.88, y - 0.46, x + 0.55, y + 0.77]]);
        it.view = chase::control(it.view.eye, hearth.extend(0.));
        it.living.systems.torch.hearths = vec![hearth.extend(0.)];
        it.press(K::KeyL);
        it.wait(1.5);
        assert_eq!(it.living.hint(), "X   Light the torch", "from {hearth}");
        it.press(K::KeyX);
        let mut seconds = 0.;
        it.go(&[], 9., |now| {
            seconds += f32::from(u8::from(!now.his().torch.as_ref().unwrap().lit)) / 60.;
            assert!(now.floor.clear(now.view.eye.truncate()));
        });
        println!("{hearth:.2}: alight after {seconds:.2} seconds");
        assert!(seconds < 6. && !it.living.keeps_him());
    }
}

#[test]
fn heavy_rain_puts_it_out_and_a_roof_keeps_it_alight() {
    let after = |rate: f32, roof: Walls| {
        let mut it = Alone::alight(60.);
        it.living.systems.torch.walls = roof;
        it.weather.rate = rate;
        let mut seconds = 0.;
        it.go(&[], 60., |now| {
            let lit = now.his().torch.as_ref().unwrap().lit;
            seconds += f32::from(u8::from(lit)) / 60.;
        });
        let cue = it.living.cue().map_or("", |(line, _)| line);
        (seconds, it.torch().flames.len(), cue)
    };
    assert_eq!(after(0.52, Walls::default()).2, "");
    assert_eq!(after(1., walls::house(0., 0.)).2, "");
    let (seconds, seen, cue) = after(1., Walls::default());
    assert!((18.0..28.).contains(&seconds) && cue == "The rain has put out your torch");
    // It has smoked and glowed for half a minute, and then it was cold.
    assert_eq!(seen, 0);
}
