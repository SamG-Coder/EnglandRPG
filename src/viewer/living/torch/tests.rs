//! One man alone with his torch, moved by the same keys as in the game.
use super::*;
use crate::{
    combat::tests::mannequins,
    parish::Man,
    people::{Walk, joint, tests::level},
    viewer::{input::Input, player::Player},
    weather::Sample,
};
use glam::{Quat, Vec2};
use std::sync::Arc;

struct Alone {
    living: Living,
    floor: Footing,
    player: Player,
    input: Input,
    view: scene::Camera,
    /// Where the lens is: to his left, behind him and up from his feet.
    lens: Vec3,
    weather: Sample,
    bout: Option<Bout>,
    /// How many walk before him.
    others: usize,
    frame: Option<Frame>,
    hz: f32,
}

impl Alone {
    fn new(height: f32, hz: f32) -> Self {
        let mut living = Living::new(vec!["william".into()], &[], None).unwrap();
        let walk: Arc<Walk> = Arc::new(level(height));
        living.systems.torch.men = vec![Bearer::new(walk.clone(), 0)];
        let edge = Vec2::splat(200.);
        let floor = Footing::level([-edge, edge], Vec2::ZERO).unwrap();
        let view = chase::control(floor.step(Vec3::ZERO, Vec3::ZERO), Vec3::NEG_Y);
        let mut input = Input::default();
        input.focus(true);
        let mut it = Self {
            living,
            floor,
            player: Player::standing(walk, view),
            input,
            view,
            lens: Vec3::new(-0.31, 3.4, 1.8),
            weather: Sample::default(),
            bout: None,
            others: 0,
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
        self.view.eye = (self.player.walk(&keys, &self.floor, self.view, dt)).0;
        let motion = self.player.stride(Some(self.view.eye), &self.floor, dt);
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
        let shoulders =
            [-1., 1.].map(|s| place(joint::CHEST, Vec3::new(0.204 * s, 0.019, 1.409)));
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
                it.player.face(Quat::from_rotation_z(turn) * Vec3::NEG_Y);
                it.go_on(&[]);
                nearest = nearest.min(it.away());
            }
        }
        println!("{hz}: turns slowly: {:.0} cm", 100. * nearest);
        // And as quickly as he can, with a single step each time.
        it.player.relax();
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
    assert!(torch.rod.lies() && torch.thing.lit && last.z < 0.1);
    let flame = it.torch().flames[0];
    assert!(flame.size == 1. && flame.line[0].z < 0.1 && flame.line[7].z > 0.3);
    // It burns down there, and leaves its stump.
    it.living.systems.torch.fallen[0].thing.worn = 0.999;
    it.wait(12.);
    let left = &it.torch().fallen[0].thing;
    assert!(left.kind == "stump" && !left.lit);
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
    assert!(it.living.parish.lights.values().all(|light| light.lit && light.worn == 0.));
    // A lantern hangs below the hand and throws its light from there.
    let (thing, [at, _]) = torch.men[2].shown().unwrap();
    assert!(thing.kind == "lantern" && at.x_axis.z > 0.99);
    it.living.parish.lights.clear();
    it.wait(3.);
    let torch = it.torch();
    assert!(torch.men.iter().all(|man| man.shown().is_none()) && torch.flames.is_empty());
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

#[test]
fn it_never_appears_in_his_fist_or_goes_out_of_it_before_the_lens() {
    let mut nearest = f32::MAX;
    for k in 0..24 {
        let (sin, cos) = (k as f32 * std::f32::consts::TAU / 24.).sin_cos();
        for (far, up) in [(3.4, 1.8), (1.65, 1.7), (2.6, 3.4)] {
            let mut it = Alone::new(0., 60.);
            it.lens = Vec3::new(far * sin, far * cos, up);
            let seen = |it: &Alone| {
                let frame = it.frame.as_ref().unwrap();
                let lens = frame.root + frame.facing.unwrap() * it.lens;
                let (_, [at, _]) = it.torch().men[0].shown()?;
                let along = (0..=14).map(|i| -0.155 + 0.0507 * i as f32);
                let points = along.map(|z| at.transform_point3(Vec3::Z * z));
                Some(points.filter(|p| !hides(frame, lens, *p)).count())
            };
            it.press(K::KeyL);
            let mut first = None;
            it.go(&[], 2., |it| first = first.or(seen(it)));
            assert_eq!(first, Some(0), "comes from {}", it.lens);
            assert!(seen(&it).unwrap() > 0 || k > 6);
            it.press(K::KeyL);
            let mut last = None;
            it.go(&[], 2., |it| last = seen(it).or(last));
            assert!(it.torch().men[0].shown().is_none() && it.his().torch.is_none());
            assert_eq!(last, Some(0), "goes from {}", it.lens);
            nearest = nearest.min(it.away());
        }
    }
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
    // Without one he only hears so.
    it.living.parish.man.pack.clear();
    it.press(K::KeyL);
    assert_eq!(it.living.cue().unwrap().0, "You have no torch");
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
        let hearth = Vec3::new(0.12, -0.80, 0.);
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
        assert!((1.0..2.4).contains(&lit) && !it.living.keeps_him());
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

#[test]
fn heavy_rain_puts_it_out_and_a_roof_keeps_it_alight() {
    let roof = Interior {
        center: [0., 0., 1.5],
        half: [3., 3., 1.5],
        angle: 0.,
        stops: 2.,
        ends: [0.; 2],
        openings: vec![],
    };
    let after = |rate: f32, roof: Vec<Interior>| {
        let mut it = Alone::alight(60.);
        it.living.systems.torch.rooms = roof;
        it.weather.rate = rate;
        let mut seconds = 0.;
        it.go(&[], 60., |now| {
            let lit = now.his().torch.as_ref().unwrap().lit;
            seconds += f32::from(u8::from(lit)) / 60.;
        });
        let cue = it.living.cue().map_or("", |(line, _)| line);
        (seconds, it.torch().flames.len(), cue)
    };
    assert_eq!(after(0.52, vec![]).2, "");
    assert_eq!(after(1., vec![roof]).2, "");
    let (seconds, seen, cue) = after(1., vec![]);
    assert!((18.0..28.).contains(&seconds) && cue == "The rain has put out your torch");
    // It has smoked and glowed for half a minute, and then it was cold.
    assert_eq!(seen, 0);
}
