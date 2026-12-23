use super::*;
use crate::{parish::Thing, people::tests::level, viewer::player::Player};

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

fn stool(seat: &Seat) -> bool {
    seat.bed.is_none()
}

fn bed(seat: &Seat) -> bool {
    seat.bed.is_some()
}

#[test]
fn he_goes_to_a_stool_sits_down_and_gets_up_again() {
    let (mut stage, seat) = Stage::new(stool);
    assert_eq!(stage.living.hint(), "X   Sit down");
    assert!(stage.press(K::KeyX));
    let going = stage.until(60., |s| s.living.keeps_him());
    assert!((1. ..5.).contains(&going), "{going}");
    let sitting = stage.until(60., |s| s.rest().body.down.at >= 1.);
    assert!((1.8..2.8).contains(&sitting), "{sitting}");
    stage.draw(1. / 60.);
    // His sword lies beside him for so long.
    assert!(stage.living.parish.man.aside);
    assert_eq!(stage.living.hint(), "X   Get up");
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
            let off = off(a.down, b.down).max(off(a.laid, b.laid));
            assert!(off < 2e-3, "{hz}: {a:?} {b:?}");
        }
    }
}
