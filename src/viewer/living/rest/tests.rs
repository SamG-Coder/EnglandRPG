use super::*;
use crate::{
    parish::Thing,
    people::{Locomotion, joint, tests::level},
    viewer::player::Player,
};

/// The house without its walls, a man in it and nobody else.
struct Stage {
    living: Living,
    player: Player,
    floor: Footing,
    control: scene::Camera,
    frame: Option<Frame>,
}

impl Stage {
    fn new(sort: fn(&Seat) -> bool) -> (Self, &'static Seat) {
        let seat = seats().iter().find(|s| sort(s)).unwrap();
        let (feet, front) = (Vec2::from(seat.feet), Vec2::from(seat.front));
        let at = feet + 0.7 * front + 0.4 * front.perp();
        let to = Vec3::from(seat.at) - at.extend(0.);
        let half = Vec2::splat(30.);
        let floor = Footing::level([feet - half, feet + half], at).unwrap();
        let walk = Arc::new(level(0.));
        let control = chase::control(floor.step(at.extend(0.), Vec3::ZERO), to);
        let mut living =
            Living::new(vec!["william".into()], &["short-linen".into()], None).unwrap();
        living.systems.rest.walk = Some(walk.clone());
        living.systems.rest.seats = seats().into();
        living.systems.eat.walk = Some(walk.clone());
        let player = Player::standing(walk, control);
        let mut stage = Self {
            living,
            player,
            floor,
            control,
            frame: None,
        };
        stage.draw(0.);
        (stage, seat)
    }

    fn around(&mut self) -> (&mut Living, Around<'_>) {
        let around = Around {
            floor: &mut self.floor,
            bout: None,
            errand: None,
            gate: None,
            view: self.control,
            lens: self.control,
            weather: Default::default(),
        };
        (&mut self.living, around)
    }

    /// One picture, as the viewer makes it.
    fn draw(&mut self, dt: f32) {
        let dt = self.living.pass(dt);
        let eye = self.control.eye;
        self.control.eye = match self.living.way() {
            Some(way) => self.player.go(way, &self.floor, eye, dt),
            None => {
                self.player.relax(None);
                eye
            }
        };
        let motion = (self.player).stride(Some(self.control.eye), &self.floor, dt);
        let mut frames = vec![motion.frame];
        let (living, around) = self.around();
        living.advance(dt, around, &mut frames).unwrap();
        self.frame = frames.pop();
    }

    fn press(&mut self, key: K) -> bool {
        let (living, around) = self.around();
        living.press(key, around)
    }

    fn rest(&self) -> &Rest {
        &self.living.systems.rest
    }

    /// Go on until it is so, and return how many seconds that took.
    fn until(&mut self, hz: f32, so: impl Fn(&Self) -> bool) -> f32 {
        for k in 0..(40. * hz) as usize {
            if so(self) {
                return k as f32 / hz;
            }
            self.draw(1. / hz);
        }
        panic!("he waits in vain");
    }
}

/// He is somewhere else at once.
fn cutting(stage: &mut Stage) {
    stage.player = Player::standing(Arc::new(level(0.)), stage.control);
    stage.draw(0.);
}

fn stool(seat: &Seat) -> bool {
    seat.bed.is_none()
}

fn bed(seat: &Seat) -> bool {
    seat.bed.is_some()
}

fn rest_and_rise(lies: bool) {
    let seat = seats().iter().find(|s| bed(s) == lies).unwrap();
    let front = Vec2::from(seat.front);
    let at = Vec2::from(seat.feet) + 0.7 * front + 0.4 * front.perp();
    let mut it = folk::tests::Stage::small(at);
    it.living.systems.rest.walk = Some(it.bout.duel.walk(0));
    it.living.systems.rest.seats = seats().into();
    it.living.go_on_to(21.);
    it.view = chase::control(it.view.eye, Vec3::from(seat.at) - it.view.eye);
    it.run(30., 1.);
    assert!(it.press(K::KeyX));
    let mut feet = soles::Soles::new(&it, 0);
    feet.until(&mut it, |s| s.living.systems.rest.body.down.at == 1.);
    if lies {
        feet.until(&mut it, |s| s.living.hint().contains("Sleep"));
        assert!(it.press(K::KeyX));
        feet.until(&mut it, |s| s.living.dark() > 0.);
        let [right, left] = feet.lifted();
        assert!(right[0] < 1.2 && right[1] < 0.6, "right {right:?}");
        assert!(left[0] < 1.5 && left[1] < 0.8, "left {left:?}");
        feet.until(&mut it, |s| s.living.passage.is_none());
        feet.until(&mut it, |s| s.living.systems.rest.body.asleep.at == 0.);
    }
    assert_eq!(it.living.hint(), "X   Get up");
    if lies {
        feet.check(&mut it, "bed", [[5.8, 30.], [5.2, 11.]]);
    } else {
        feet.check(&mut it, "sit", [[3.3, 18.], [3.2, 18.]]);
    }
    assert!(it.press(K::KeyX));
    let mut feet = soles::Soles::new(&it, 0);
    feet.until(&mut it, |s| !s.living.keeps_him());
    if lies {
        feet.check(&mut it, "rise", [[0.5, 0.4]; 2]);
    } else {
        feet.check(&mut it, "stand", [[0.1, 0.3], [0.1, 0.4]]);
    }
}

#[test]
fn soles_at_the_stool() {
    rest_and_rise(false);
}

#[test]
fn soles_at_the_bed() {
    rest_and_rise(true);
}

#[test]
fn he_can_spend_his_patience_again_after_a_corner() {
    let (mut stage, _) = Stage::new(stool);
    assert!(stage.press(K::KeyX));
    let approach = &mut stage.living.systems.rest.approach;
    approach.corners = vec![stage.control.eye.truncate()];
    approach.age = PATIENCE;
    stage.draw(1. / 60.);
    assert!(stage.rest().way().is_some());
    assert!(stage.rest().approach.corners.is_empty());
    assert_eq!(stage.rest().approach.age, 0.);
}

#[test]
fn he_goes_to_a_stool_sits_down_and_gets_up_again() {
    let (mut stage, seat) = Stage::new(stool);
    assert_eq!(stage.living.hint(), "X   Sit down");
    let dot = stage.living.dot(stage.control.eye, None, 0.15);
    assert_eq!(dot, Some((seat.at.into(), 1.)));
    assert!(stage.press(K::KeyX));
    let going = stage.until(60., |s| s.living.keeps_him());
    assert!((1. ..5.).contains(&going), "{going}");
    let sitting = stage.until(60., |s| s.rest().body.down.at >= 1.);
    assert!((1.8..2.8).contains(&sitting), "{sitting}");
    stage.draw(1. / 60.);
    // His sword lies beside him for so long.
    assert!(stage.living.parish.man.aside);
    assert_eq!(stage.living.hint(), "X   Get up");
    assert_eq!(stage.living.dot(stage.control.eye, dot, 0.01), None);
    assert!(stage.living.aside().z < -0.3);
    assert!(stage.press(K::KeyX));
    stage.until(60., |s| !s.living.keeps_him());
    assert_eq!(stage.living.aside(), Vec3::ZERO);
    stage.draw(1. / 60.);
    assert!(!stage.living.parish.man.aside);
    let feet = stage.control.eye.truncate();
    assert!(feet.distance(seat.feet.into()) < 0.005);
}

#[test]
fn he_does_not_stand_about_before_he_sits_down() {
    // He comes from ahead of the stool and from beside it.
    for (side, ahead) in [(0.4, 0.7), (-0.9, 0.3), (0., 0.9), (0.9, -0.2)] {
        let (mut stage, seat) = Stage::new(stool);
        let (feet, front) = (Vec2::from(seat.feet), Vec2::from(seat.front));
        let at = feet + ahead * front + side * front.perp();
        let to = Vec3::from(seat.at) - at.extend(0.);
        stage.control = chase::control(stage.floor.step(at.extend(0.), Vec3::ZERO), to);
        cutting(&mut stage);
        assert!(stage.press(K::KeyX));
        const HZ: f32 = 120.;
        let (mut time, mut arrived, mut faced, mut stood) = (0., 0., 0., 0.);
        let mut feet_were = stage.frame.as_ref().unwrap().foot_centres();
        while stage.rest().body.down.at < 0.02 {
            stage.draw(1. / HZ);
            time += 1. / HZ;
            let frame = stage.frame.as_ref().unwrap();
            if stage.control.eye.truncate().distance(feet) > 0.04 {
                arrived = time;
            }
            let ahead = (frame.facing.unwrap() * Vec3::NEG_Y).truncate();
            if ahead.angle_to(front).abs() > 16f32.to_radians() {
                faced = time;
            }
            let now = frame.foot_centres();
            if (0..2).any(|i| now[i].distance(feet_were[i]) > 0.02 / HZ) {
                stood = time;
            }
            feet_were = now;
            assert!(time < 12.);
        }
        println!(
            "from {side} {ahead}: there {arrived:.2}, turned {faced:.2}, feet still {stood:.2}, \
             sits {time:.2}"
        );
        assert!(time - faced.max(arrived) < 0.4, "he stands about");
        // He still gets to the place itself, and turns all the way.
        stage.until(HZ, |s| s.rest().body.down.at >= 1.);
        assert!(stage.control.eye.truncate().distance(feet) < 0.002);
        let facing = stage.frame.as_ref().unwrap().facing.unwrap();
        assert!((facing * Vec3::NEG_Y).truncate().dot(front) > 0.9999);
    }
}

#[test]
fn whoever_wants_to_walk_turns_back_or_gets_up() {
    let (mut stage, _) = Stage::new(stool);
    stage.press(K::KeyX);
    stage.draw(0.3);
    assert!(stage.living.way().is_some());
    // The key is still a step, so nobody has taken it.
    assert!(!stage.press(K::KeyS));
    assert!(stage.living.way().is_none() && !stage.living.keeps_him());
    let (mut stage, _) = Stage::new(bed);
    stage.press(K::KeyX);
    stage.until(60., |s| s.rest().body.laid.at > 0.5);
    assert!(!stage.press(K::KeyW));
    let up = stage.until(60., |s| !s.living.keeps_him());
    assert!((2. ..5.).contains(&up), "{up}");
}

#[test]
fn he_may_sit_with_a_torch_but_takes_no_fire_to_bed() {
    let torch = Thing::new("torch");
    let (mut stage, _) = Stage::new(stool);
    stage.living.parish.man.torch = Some(torch.clone());
    stage.press(K::KeyX);
    stage.until(60., |s| s.rest().body.down.at >= 1.);
    assert_eq!(stage.living.parish.man.torch, Some(torch.clone()));
    let (mut stage, _) = Stage::new(bed);
    stage.living.parish.man.torch = Some(torch.clone());
    let carried = |s: &Stage| s.living.parish.man.pack.iter().any(|t| t.alike(&torch));
    stage.living.parish.man.pack.clear();
    stage.press(K::KeyX);
    stage.draw(1. / 60.);
    assert!(stage.living.parish.man.torch.is_none() && carried(&stage));
    // Nor does he light it there.
    stage.until(60., |s| s.rest().body.laid.at >= 1.);
    stage.press(K::KeyL);
    stage.draw(1. / 60.);
    assert!(stage.living.parish.man.torch.is_none() && carried(&stage));
}

#[test]
fn he_sits_down_before_a_bite_if_he_looks_at_a_seat() {
    let loaf = Thing::new("loaf");
    let bite = "X   Take a bite of the loaf of whole wheat";
    // Behind him at the bed is the stool by the table.
    for (sort, line, back) in [
        (stool as fn(&Seat) -> bool, "X   Sit down", bite),
        (bed, "X   Lie down", "X   Sit down"),
    ] {
        let (mut stage, seat) = Stage::new(sort);
        let man = &mut stage.living.parish.man;
        man.pack.clear();
        man.hold(loaf.clone());
        let eye = stage.control.eye;
        let to = Vec3::from(seat.at) - eye;
        // Straight at it, level, and with his back to it.
        for (look, hint) in [(to, line), (to.with_z(0.), line), (-to.with_z(0.), back)] {
            stage.control = chase::control(eye, look);
            stage.draw(1. / 60.);
            assert_eq!(stage.living.hint(), hint);
        }
    }
    let (mut stage, _) = Stage::new(stool);
    let man = &mut stage.living.parish.man;
    man.pack.clear();
    man.hold(loaf.clone());
    stage.draw(1. / 60.);
    stage.press(K::KeyX);
    stage.until(60., |s| s.rest().body.down.at >= 1.);
    stage.draw(1. / 60.);
    assert_eq!(stage.living.parish.man.held, Some(loaf));
    assert!(stage.living.hint().starts_with(bite));
}

#[test]
fn he_eats_on_the_stool_and_takes_no_bread_to_bed() {
    let loaf = Thing::new("loaf");
    let (mut stage, _) = Stage::new(stool);
    stage.press(K::KeyX);
    stage.until(60., |s| s.rest().body.down.at >= 1.);
    let man = &mut stage.living.parish.man;
    man.pack.clear();
    // Two bites are left of it. Whoever presses X once more does not get up.
    man.hold(Thing {
        worn: 8. / 9.,
        ..loaf.clone()
    });
    stage.draw(1. / 60.);
    while stage.living.parish.man.held.is_some() {
        let line = "X   Take a bite of the loaf of whole wheat       W   Get up";
        assert_eq!(stage.living.hint(), line);
        stage.press(K::KeyX);
        stage.draw(1. / 60.);
    }
    assert_eq!(stage.living.hint(), "X   Get up");
    assert!(stage.living.keeps_him());
    let (mut stage, _) = Stage::new(bed);
    let man = &mut stage.living.parish.man;
    man.pack.clear();
    man.hold(loaf.clone());
    stage.press(K::KeyX);
    stage.draw(1. / 60.);
    assert_eq!(stage.living.parish.man.pack, [loaf]);
}

#[test]
fn he_sleeps_through_one_night_and_wakes_in_the_morning() {
    for hz in [30., 60., 144.] {
        let (mut stage, _) = Stage::new(bed);
        stage.living.go_on_to(21.);
        let evening = stage.living.parish.now;
        assert_eq!(stage.living.hint(), "X   Lie down");
        stage.press(K::KeyX);
        stage.until(hz, |s| s.living.hint().contains("Sleep"));
        assert!(stage.press(K::KeyX));
        stage.until(hz, |s| s.living.dark() > 0.);
        assert_eq!(stage.rest().body.asleep.at, 1.);
        stage.until(hz, |s| s.living.passage.is_none());
        let hours = stage.living.parish.now.since(evening) / 3600.;
        assert!((8. ..8.1).contains(&hours), "{hours}");
        assert!(stage.living.parish.man.body.tired < 0.01);
        stage.until(hz, |s| s.rest().body.asleep.at == 0.);
        assert_eq!(stage.living.hint(), "X   Get up");
        assert!(stage.living.dark() == 0. && stage.living.keeps_him());
        stage.press(K::KeyX);
        stage.until(hz, |s| !s.living.keeps_him());
    }
}

#[test]
fn every_movement_is_the_same_at_any_rate() {
    let along = |hz: usize| {
        let (mut stage, _) = Stage::new(bed);
        stage.press(K::KeyX);
        stage.until(hz as f32, |s| s.living.keeps_him());
        let mut all = vec![];
        for k in 0..8 * hz {
            stage.draw(1. / hz as f32);
            if (k + 1) % (hz / 6) == 0 {
                all.push(stage.rest().shown().posture());
            }
        }
        all
    };
    let slow = along(30);
    for hz in [60, 144] {
        for (a, b) in along(hz).iter().zip(&slow) {
            let off = |x: f32, y: f32| (x - y).abs();
            let off = off(a.down, b.down)
                .max(off(a.laid, b.laid))
                .max(off(a.rises, b.rises));
            assert!(off < 2e-3, "{hz}: {a:?} {b:?}");
        }
    }
}

/// Sensors on the breastbones of 20 people took 3.14 seconds from sitting to
/// lying and 3.44 back, with a spread of 0.42. docs/engineering/lying-down.md
/// has more about them.
#[test]
fn he_takes_as_long_as_people_do() {
    let walk = level(0.);
    let seat = seats().iter().find(|s| bed(s)).unwrap();
    let front = Vec2::from(seat.front);
    let feet = Vec2::from(seat.feet).extend(seat.at[2] - 0.36);
    let mut gait = Locomotion::new(feet, front.x.atan2(-front.y));
    let stood = gait.step(&walk, feet, 1. / 60., |_| feet.z).frame;
    let mut body = Body::default();
    let sits = |body: &mut Body, goal: Goal| {
        for _ in 0..1200 {
            body.step(goal, 1. / 120.);
        }
    };
    for (first, then, long, turns) in [
        (Goal::Sit, Goal::Lie, 3140., [60.4, 35.8]),
        (Goal::Lie, Goal::Sit, 3440., [60.7, 20.2]),
    ] {
        sits(&mut body, first);
        let trunk = (0..720).map(|_| {
            body.step(then, 1. / 120.);
            let mut frame = stood.clone();
            walk.rest(&mut frame, seat, body.posture());
            [joint::PELVIS, joint::CHEST, joint::HEAD].map(|part| frame.joint(part).rotation)
        });
        let trunk: Vec<_> = trunk.collect();
        let mut ends = [f32::MAX, 0f32];
        for part in 0..3 {
            let speed = trunk.windows(2).map(|two| {
                let turn = two[0][part].conjugate() * two[1][part];
                2. * turn.xyz().length() * 120.
            });
            let speed: Vec<_> = speed.map(f32::to_degrees).collect();
            let most = speed.iter().fold(0f32, |a, &b| a.max(b));
            let on = |v: &f32| *v > 0.05 * most;
            let [from, to] = [speed.iter().position(on), speed.iter().rposition(on)];
            let [from, to] = [from, to].map(Option::unwrap);
            ends = [ends[0].min(from as f32), ends[1].max(to as f32)];
            if part == 1 {
                let all: f32 = speed[from..to].iter().map(|v| v * v).sum();
                let mean = (all / (to - from) as f32).sqrt();
                println!("{then:?}: his chest turns at {mean:.0} degrees a second");
                assert!((mean - turns[0]).abs() < turns[1], "{then:?}: {mean}");
            }
        }
        let took = (ends[1] - ends[0]) / 0.120;
        println!("{then:?}: {took:.0} milliseconds");
        assert!((took - long).abs() < 420., "{then:?}: {took}");
    }
}
