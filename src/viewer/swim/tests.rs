use super::*;
use crate::{people::tests::level, scene::Camera, viewer::chase};
use std::sync::Arc;

/// A man at the western shore of the pond who looks across it.
struct Scene {
    floor: Footing,
    player: Player,
    swim: Swimmer,
    control: Camera,
    seconds: f32,
}

/// What he does in one step.
const STILL: [f32; 2] = [0., 0.];
const AHEAD: [f32; 2] = [0., 1.];
const BACK: [f32; 2] = [0., -1.];

impl Scene {
    fn new(means: Means) -> Self {
        let floor = Footing::basin();
        let at = Vec3::new(-62.9, -300.5, 0.);
        let control = chase::control(floor.step(at, Vec3::ZERO), Vec3::X);
        Self {
            player: Player::standing(Arc::new(level(0.)), control),
            floor,
            swim: Swimmer {
                means,
                ..Default::default()
            },
            control,
            seconds: 0.,
        }
    }

    /// One step as in `Bout::step`. Returns his pose.
    fn step(&mut self, axes: [f32; 2], runs: bool) -> Frame {
        let dt = 1. / 120.;
        let mut keys = CameraKeys::pressed(axes, runs);
        let Self {
            floor,
            player,
            swim,
            control,
            ..
        } = self;
        control.eye = swim.lowers(control.eye);
        let from = control.eye;
        floor.wades = true;
        let eye = if swim.floats() {
            swim.goes(player, &keys, floor, [from, control.forward], dt)
        } else {
            let depth = floor.depth(from.truncate());
            keys.wades(swim.slows(depth, 0., keys.pace()));
            player.relax(None);
            player.walk(&keys, floor, *control, dt).0
        };
        control.eye = swim.stays_dry(floor, [from, eye]);
        swim.step(floor, player, control.eye, dt);
        floor.wades = false;
        let mut motion = player.stride(Some(control.eye), floor, dt);
        swim.pose(player, &mut motion.frame);
        control.eye = swim.lifts(control.eye);
        self.seconds += dt;
        motion.frame
    }

    fn goes(&mut self, axes: [f32; 2], seconds: f32) {
        for _ in 0..(seconds * 120.) as usize {
            self.step(axes, false);
        }
    }

    fn depth(&self) -> f32 {
        self.floor.depth(self.control.eye.truncate())
    }

    /// He wades in until the water carries him.
    fn goes_in(&mut self) {
        while !self.swim.floats() {
            self.step(AHEAD, false);
            assert!(self.seconds < 40., "at {} m", self.depth());
        }
    }
}

#[test]
fn he_wades_in_ever_slower_and_then_he_swims() {
    let mut it = Scene::new(Means::default());
    assert_eq!(it.depth(), 0.);
    let mut paces = vec![];
    while !it.swim.floats() {
        let before = it.control.eye.truncate();
        it.step(AHEAD, false);
        let pace = 120. * it.control.eye.truncate().distance(before);
        paces.push((it.depth(), pace));
        assert!(it.seconds < 30.);
    }
    let near = |depth: f32| {
        let all = paces.iter().filter(|it| (it.0 - depth).abs() < 0.04);
        let all: Vec<_> = all.map(|it| it.1).collect();
        all.iter().sum::<f32>() / all.len() as f32
    };
    let [knee, waist, chest] = [0.45, 0.9, 1.2].map(near);
    assert!((0.95..1.35).contains(&knee), "{knee}");
    assert!((0.65..0.95).contains(&waist), "{waist}");
    assert!((0.50..0.80).contains(&chest), "{chest}");
    it.goes(AHEAD, 3.);
    assert!(it.swim.how().afloat == 1. && !it.swim.is_under());
}

#[test]
fn each_push_drives_him_and_the_water_brakes_him_again() {
    let swims = |means: Means, runs: bool| {
        let mut it = Scene::new(means);
        it.goes_in();
        it.goes(AHEAD, 5.);
        let (from, start) = (it.control.eye.truncate(), it.seconds);
        let (mut low, mut high) = (9f32, 0f32);
        for _ in 0..600 {
            it.step(AHEAD, runs);
            low = low.min(it.swim.velocity.length());
            high = high.max(it.swim.velocity.length());
        }
        let far = it.control.eye.truncate().distance(from);
        (far / (it.seconds - start), low, high)
    };
    let (mean, low, high) = swims(Means::default(), false);
    assert!((0.48..0.66).contains(&mean), "{mean}");
    assert!(
        low < 0.75 * mean && high > 1.25 * mean,
        "{low} {mean} {high}"
    );
    let hard = swims(Means::default(), true).0;
    assert!(hard > 1.1 * mean && hard < 1.6 * mean, "{hard}");
    let skilled = Means {
        skill: 1.,
        ..Default::default()
    };
    let naked = Means {
        cloth: 0.,
        weight: 0.,
        ..Default::default()
    };
    assert!(swims(skilled, false).0 > 1.2 * mean);
    assert!(swims(naked, false).0 > 1.06 * mean);
}

#[test]
fn nothing_about_him_jumps_on_the_way_in_and_out() {
    let mut it = Scene::new(Means::default());
    let eyes = |it: &Scene, frame: &Frame| {
        let him = it.player.man().bridge();
        [
            frame.joint(crate::people::joint::HEAD).point(him),
            frame.joint(0).point(Vec3::Z * 0.9),
            it.control.eye,
        ]
    };
    let mut last: Option<[Vec3; 3]> = None;
    let mut swum = 0;
    let turn = |it: &Scene| if it.seconds < 22. { AHEAD } else { BACK };
    while it.seconds < 60. {
        // On the way back he looks back.
        if it.seconds > 22. {
            it.control.forward = Vec3::NEG_X;
        }
        let axes = if it.seconds > 22. { AHEAD } else { turn(&it) };
        let frame = it.step(axes, false);
        let now = eyes(&it, &frame);
        if let Some(last) = last {
            for (n, (a, b)) in last.iter().zip(&now).enumerate() {
                assert!(a.distance(*b) < 0.022, "{n} at {} s: {a} {b}", it.seconds);
            }
        }
        last = Some(now);
        swum += usize::from(it.swim.how().afloat == 1.);
    }
    assert!(swum > 1200 && it.depth() == 0. && !it.swim.floats());
}

#[test]
fn whoever_goes_back_keeps_himself_up_where_he_is() {
    let mut it = Scene::new(Means::default());
    it.goes_in();
    it.goes(AHEAD, 6.);
    it.goes(BACK, 5.);
    let there = it.control.eye.truncate();
    it.goes(BACK, 5.);
    assert!(it.control.eye.truncate().distance(there) < 0.12);
    assert!(it.swim.how().ahead == 0. && it.swim.floats() && !it.swim.is_under());
}

#[test]
fn mail_drags_him_under_and_he_can_walk_out() {
    let mail = Means {
        weight: 105.,
        cloth: 0.7,
        ..Default::default()
    };
    let mut it = Scene::new(mail);
    while !it.swim.is_under() {
        it.step(AHEAD, false);
        assert!(it.seconds < 40.);
    }
    assert!(!it.swim.floats() && it.swim.is_dragged());
    it.goes(AHEAD, 5.);
    assert!(it.swim.air < 0.9 && !it.swim.has_drowned());
    it.control.forward = Vec3::NEG_X;
    it.goes(AHEAD, 20.);
    assert!(
        !it.swim.is_under() && !it.swim.has_drowned(),
        "{}",
        it.depth()
    );
    it.goes(STILL, 4.);
    assert_eq!(it.swim.air, 1.);
    // Whoever stays there drowns.
    it.control.forward = Vec3::X;
    it.goes(AHEAD, 60.);
    assert!(it.swim.has_drowned());
}

#[test]
fn whoever_has_no_breath_left_struggles_and_goes_down() {
    let mut it = Scene::new(Means::default());
    it.goes_in();
    it.goes(AHEAD, 9.);
    it.goes(STILL, 60.);
    assert!(it.swim.breath > 0.4, "{}", it.swim.breath);
    it.swim.breath = 0.01;
    it.goes(STILL, 5.);
    assert!(it.swim.breath == 0. && it.swim.how().struggles > 0.9);
    assert!(!it.swim.has_drowned() && it.swim.air > 0.5);
    it.goes(STILL, 45.);
    assert!(it.swim.has_drowned() && it.swim.how().sunk > 0.4);
    it.swim.revive();
    assert!(!it.swim.has_drowned());
}

#[test]
fn he_gets_better_at_it_and_lasts_longer() {
    let lasts = |skill: f32| {
        let mut it = Scene::new(Means {
            skill,
            ..Default::default()
        });
        it.goes_in();
        it.goes(AHEAD, 8.);
        let before = it.swim.breath;
        it.goes(BACK, 10.);
        before - it.swim.breath
    };
    assert!(lasts(1.) < 0.5 * lasts(0.));
}

#[test]
fn whoever_has_his_hands_full_stays_where_he_can_stand() {
    let mut it = Scene::new(Means {
        deepest: HANDS_FULL,
        ..Default::default()
    });
    it.goes(AHEAD, 25.);
    assert!((0.9..1.08).contains(&it.depth()), "{}", it.depth());
    it.control.forward = Vec3::NEG_X;
    it.goes(AHEAD, 12.);
    assert_eq!(it.depth(), 0.);
}

#[test]
fn all_others_stay_on_the_bank() {
    let it = Scene::new(Means::default());
    let mut eye = it.control.eye;
    for _ in 0..600 {
        eye = it.floor.step(eye, Vec3::X * 0.02);
    }
    assert!(it.floor.depth(eye.truncate()) < 0.3);
}

#[test]
fn what_drives_him_goes_back_through_the_water() {
    for (runs, minute, stroke) in [(false, 28. ..38., 0.9..1.2), (true, 46. ..58., 0.68..0.95)] {
        let mut it = Scene::new(Means::default());
        it.goes_in();
        it.goes(AHEAD, 3.);
        for _ in 0..240 {
            it.step(AHEAD, runs);
        }
        let from = (it.swim.how().stroke, it.control.eye.x);
        let mut last: Option<Vec<(Vec3, f32)>> = None;
        for _ in 0..600 {
            let frame = it.step(AHEAD, runs);
            let now = it.player.man().parts(&frame);
            let at = it.swim.how().stroke.rem_euclid(1.);
            // His hands, and then his feet.
            let works = match at {
                0.17..0.28 => Some([3, 10]),
                0.58..0.64 => Some([9, 16]),
                _ => None,
            };
            if let (Some(limbs), Some(last)) = (works, &last) {
                for i in limbs {
                    let speed = 120. * (now[i].0.x - last[i].0.x);
                    assert!((-2.4..-0.15).contains(&speed), "{i} at {at}: {speed}");
                }
            }
            last = Some(now);
        }
        let strokes = it.swim.how().stroke - from.0;
        let far = (it.control.eye.x - from.1) / strokes;
        assert!(minute.contains(&(12. * strokes)), "{}", 12. * strokes);
        assert!(stroke.contains(&far), "{far}");
    }
}

#[test]
fn whoever_stops_where_he_can_stand_stands() {
    let mut it = Scene::new(Means::default());
    it.goes_in();
    it.goes(AHEAD, 0.3);
    assert!(it.swim.floats() && it.depth() < CHIN);
    it.goes(STILL, 2.);
    assert!(!it.swim.floats() && it.swim.how().afloat == 0.);
    it.goes(STILL, 2.);
    assert!(!it.swim.floats());
    // He swims on from there.
    it.goes(AHEAD, 2.);
    assert!(it.swim.floats());
}

#[test]
fn nothing_hurts_and_no_foot_drags_along_the_bed() {
    let mut it = Scene::new(Means::default());
    let mut last: Option<Vec<(Vec3, f32)>> = None;
    let (mut changes, mut low, mut slid) = (0, 1_f32, 0.);
    while it.seconds < 42. {
        let (axes, runs) = match it.seconds {
            s if s < 12. => (AHEAD, false),
            s if s < 16. => (AHEAD, true),
            s if s < 21. => (BACK, false),
            _ => (AHEAD, false),
        };
        if it.seconds >= 21. {
            it.control.forward = Vec3::NEG_X;
        }
        let frame = it.step(axes, runs);
        let man = it.player.man();
        let [neck, wrists @ ..] = man.bends(&frame).map(f32::to_degrees);
        let afloat = it.swim.how().afloat;
        if afloat > 0. {
            assert!(neck < 52., "{neck} at {}", it.seconds);
            assert!(wrists.iter().all(|it| *it < 35.), "{wrists:?}");
        }
        let now = man.parts(&frame);
        if let (true, Some(last)) = (afloat > 0. && afloat < 1., &last) {
            changes += 1;
            let level = it.floor.water_level(it.control.eye.truncate()).unwrap();
            for i in [9, 16] {
                let over = now[i].0.z - (level - it.floor.depth(now[i].0.truncate()));
                low = low.min(over);
                // With less than this under him he takes steps.
                if over < 0.11 && afloat > 0.05 {
                    slid += now[i].0.truncate().distance(last[i].0.truncate());
                }
            }
        }
        last = Some(now);
    }
    // Once in and once out, with both feet together.
    assert!(changes > 200 && it.swim.how().afloat == 0.);
    assert!(low > 0.05 && slid < 0.3, "{low} {slid}");
}
