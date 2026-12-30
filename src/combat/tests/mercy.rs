//! Giving up: how somebody lays down his sword and what the other one does
//! then.
use super::*;
use crate::people::{Rigid, joint};

/// The two stand before each other in the village. The player has his sword in
/// his hand, and the other man has one at his side or none.
struct Meeting {
    duel: Duel,
    floor: Footing,
    gait: Locomotion,
    eye: Vec3,
    steps: usize,
}

impl Meeting {
    fn new(statures: &[f32], makes: [Option<&'static Make>; 2]) -> Self {
        let (mut duel, floor) = shells(statures);
        duel.agree(Some(Truce {
            eye: Vec3::new(0., -2.2, EYE),
            look: Vec2::Y,
            armed: [false; 2],
            free: true,
        }));
        let eye = Vec3::Z * EYE;
        duel.reset(eye, Vec3::NEG_Y, &floor).unwrap();
        duel.gird(makes[0], true);
        duel.arm(1, makes[1]);
        Self {
            duel,
            floor,
            gait: Locomotion::new(Vec3::ZERO, 0.),
            eye,
            steps: 0,
        }
    }

    fn time(&self) -> f32 {
        self.steps as f32 * STEP
    }

    /// The player looks at the other one and goes so fast towards him.
    fn step(&mut self, speed: f32) {
        let dt = if self.steps == 0 { 0. } else { STEP };
        self.steps += 1;
        let duel = &mut self.duel;
        let goal = self.eye + Vec3::NEG_Y * speed * dt;
        self.eye = duel.constrain(&self.floor, self.eye, goal, dt);
        duel.look(Vec3::NEG_Y);
        if duel.on_guard() {
            self.gait.face(Vec2::NEG_Y);
        } else {
            self.gait.regard(None);
        }
        let feet = self.eye - Vec3::Z * EYE;
        let walk = duel.walk(0);
        let frame = self.gait.step(&walk, feet, dt, |_| 0.).frame;
        duel.step(&self.floor, frame, self.eye, dt);
    }

    fn man(&self, i: usize) -> &Fighter {
        &self.duel.fighters[i]
    }

    /// How far up his hands are, the right one first.
    fn hands(&self, i: usize) -> [f32; 2] {
        self.man(i).plea.map_or([0.; 2], |plea| plea.hands())
    }
}

/// How fast his joints turn and his hands go, at most. Fingers that open are
/// quicker than the rest of him, and his eyes and lids are not looked at.
#[derive(Default)]
struct Pace {
    last: Option<([Rigid; JOINTS], [Vec3; 2])>,
    turn: (f32, usize),
    finger: f32,
    hand: f32,
}

impl Pace {
    fn follow(&mut self, man: &Fighter) {
        let frame = man.last.as_ref().unwrap();
        let joints: [Rigid; JOINTS] = std::array::from_fn(|i| frame.joint(i));
        let h = man.walk.stature;
        let hands = [-1., 1.].map(|side| {
            let palm = Vec3::new(0.232 * side, -0.037, 0.743 + 0.478 * h);
            let hand = joint::limb(usize::from(side > 0.)) + joint::HAND;
            man.walk.spot(frame, hand, palm)
        });
        if let Some((old, before)) = self.last.replace((joints, hands)) {
            let turn = |i: usize| old[i].rotation.angle_between(joints[i].rotation) / STEP;
            for i in 0..joint::finger(0, 0) {
                if turn(i) > self.turn.0 {
                    self.turn = (turn(i), i);
                }
            }
            let fingers = (joint::finger(0, 0)..joint::finger(2, 0)).map(turn);
            self.finger = fingers.fold(self.finger, f32::max);
            for (a, b) in before.iter().zip(hands) {
                self.hand = self.hand.max(a.distance(b) / STEP);
            }
        }
    }

    /// Nobody leaps. On its way into his guard the sword hand is quickest.
    fn even(&self) -> bool {
        self.hand < 4.5 && self.turn.0 < 16. && self.finger < 30.
    }
}

/// He lets the blade sink, holds it away from him, opens his hand and shows
/// both. The sword falls clear of him and stays where he can pick it up. The
/// other man, who was after him, strikes no more and puts his own away, and
/// then the hands come down.
#[test]
fn combat_he_lays_down_his_sword_and_shows_his_hands() {
    let mut wrong = vec![];
    for statures in [[0.015, -0.035], [-0.09, 0.105], [0.105, -0.09]] {
        for make in Make::all() {
            let mut it = Meeting::new(&statures, [Some(make), Some(Default::default())]);
            it.duel.skill(0.);
            it.duel.rouse();
            while it.time() < 1.6 {
                it.step(0.);
            }
            assert!(it.duel.on_guard() && it.man(1).sword.held());
            let mut pace = Pace::default();
            let (mut fell, mut up, mut away, mut over) = (0., [0f32; 2], 0., 0.);
            let (mut bent, start) = (0f32, it.time());
            let swings = it.man(1).swings;
            while it.time() < start + 14. {
                let t = it.time() - start;
                it.duel.gird(Some(make), false);
                it.duel.hold_key(t < 0.8, STEP);
                it.step(0.);
                let man = it.man(0);
                pace.follow(man);
                if man.sword.held() {
                    bent = bent.max(strokes::bend(man));
                    fell = t;
                }
                for (up, hand) in up.iter_mut().zip(it.hands(0)) {
                    if *up == 0. && hand >= 1. {
                        *up = t;
                    }
                }
                if away == 0. && t > 1. && it.man(1).bare {
                    away = t;
                }
                if over == 0. && t > 1. && man.plea.is_none() {
                    over = t;
                }
            }
            let man = it.man(0);
            let lies = man.sword.blade();
            let feet = [0, 1].map(|i| {
                let side = [-1., 1.][i];
                let sole = Vec3::new(0.09 * side, -0.05, 0.02);
                let frame = man.last.as_ref().unwrap();
                man.walk.spot(frame, joint::limb(i) + joint::FOOT, sole)
            });
            let near = (0..=20)
                .map(|k| lies.base.lerp(lies.tip, k as f32 / 20.).truncate())
                .flat_map(|p| feet.map(|f| p.distance(f.truncate())))
                .fold(f32::MAX, f32::min);
            println!(
                "{} {statures:?}: falls after {fell:.2} s, hands up {up:.2?}, his at his side \
                 {away:.2}, down again {over:.2}; lies {near:.2} m from his feet at {:.2}, wrist \
                 {bent:.0} degrees, hand {:.1} m/s, joint {} {:.1} rad/s, fingers {:.1}",
                make.id, lies.base, pace.hand, pace.turn.1, pace.turn.0, pace.finger
            );
            let hurt = |i: usize| it.man(i).response.wounds + it.man(i).contacts;
            let rests = it.duel.lost().is_some() && !it.duel.on_guard() && it.duel.idle();
            let strikes = it.man(1).swings - swings;
            let shows = up.iter().all(|t| (0.8..2.6).contains(t)) && up[1] < up[0];
            for (right, what) in [
                ((0.7..1.6).contains(&fell), "it falls too soon or too late"),
                (bent < 32., "his wrist is bent"),
                (shows, "his hands come up too soon or too late"),
                (away > up[0], "the other one does not wait for his hands"),
                (over > away && over < 8., "his hands stay up"),
                (pace.even(), "a leap"),
                (hurt(0) + hurt(1) == 0, "somebody is hurt"),
                (near > 0.12 && near < 1.2, "it does not lie beside him"),
                (lies.base.z < 0.1 && rests, "it is not over"),
                (strikes <= 1, "the other one goes on striking"),
                (
                    it.duel.news() == [([0, 1], Did::GaveUp)],
                    "nobody hears of it",
                ),
            ] {
                if !right {
                    wrong.push(format!("{} {statures:?}: {what}", make.id));
                }
            }
        }
    }
    assert!(wrong.is_empty(), "{wrong:#?}");
}

/// Whoever comes too close to a man without a sword and holds his own up
/// sees his hands. He lowers his guard then, and so it ends.
#[test]
fn combat_a_man_without_a_sword_gives_up() {
    for makes in [
        [Some(Default::default()), None],
        [Some(Default::default()), Make::of("forfeit")],
    ] {
        let mut it = Meeting::new(&[0.015, -0.035], makes);
        let lost = makes[1].is_some();
        let mut pace = Pace::default();
        let (mut drawn, mut fell) = (0., 0.);
        let (mut gives, mut lowers, mut over) = (0., 0., 0.);
        while it.time() < 16. {
            let t = it.time();
            if drawn == 0. && it.man(1).sword.held() {
                drawn = t;
            }
            // Before he has struck with it.
            if fell == 0. && drawn > 0. && t > drawn + 0.3 {
                it.duel.fighters[1].sword.drop();
                fell = t;
            }
            match it.steps {
                30 => it.duel.press(true),
                31 => it.duel.cancel(),
                32 => it.duel.press(false),
                _ => {}
            }
            it.step(0.);
            pace.follow(it.man(1));
            if gives == 0. && it.man(1).plea.is_some() {
                gives = t;
            }
            if gives > 0. && lowers == 0. && !it.duel.on_guard() {
                lowers = t;
            }
            if gives > 0. && over == 0. && it.man(1).plea.is_none() {
                over = t;
            }
        }
        println!(
            "loses it at {fell:.2} s, gives up after {gives:.2} s, the player lowers his sword at \
             {lowers:.2} s and his hands come down by {over:.2} s, hand {:.1} m/s, joint {} \
             {:.1} rad/s, fingers {:.1}",
            pace.hand, pace.turn.1, pace.turn.0, pace.finger
        );
        assert_eq!(fell > 0., lost);
        assert!(gives > fell + 0.4 && gives < fell + 2.);
        assert!(lowers > gives + 1. && lowers < gives + 2.);
        assert!(over > gives + 2.5 && over < gives + 6.);
        assert!(pace.even(), "a leap");
        assert_eq!(it.man(1).swings, 0);
        assert_eq!(it.duel.news(), [([1, 0], Did::GaveUp)]);
        assert!(!it.duel.gives_up(1) && it.duel.lost_by(1).is_some() == lost);
    }
}

/// Whenever he makes up his mind, no cut lands on him after that. A blade that
/// is in him already still comes out at the other side. Until then the other
/// man goes on as before.
#[test]
fn combat_nobody_strikes_a_man_who_gives_up() {
    let (mut swings, mut gave_up) = (0, 0);
    for k in 0..24 {
        let mut it = Meeting::new(&[0.015, -0.035], [Some(Default::default()); 2]);
        it.duel.skill(0.);
        it.duel.rouse();
        let start = 1.6 + 0.13 * k as f32;
        let mut before = None;
        while it.time() < start + 3. {
            let t = it.time() - start;
            it.duel.gird(Some(Default::default()), t < 0.);
            it.duel.hold_key((0. ..0.8).contains(&t), STEP);
            it.step(0.);
            if it.duel.gives_up(0) && !it.man(1).touch[0].engaged() {
                before.get_or_insert([it.man(0).contacts, it.man(0).response.wounds]);
            }
        }
        swings += it.man(1).swings;
        let man = it.man(0);
        if let Some(before) = before {
            gave_up += 1;
            assert_eq!(
                [man.contacts, man.response.wounds],
                before,
                "at {start:.2} s"
            );
        } else {
            assert!(man.response.down(), "at {start:.2} s");
        }
    }
    println!("{swings} cuts in 24 meetings, gave up in {gave_up}");
    assert!(swings > 12 && gave_up > 16);
}

/// Whoever has to know it hears once who did what to whom.
#[test]
fn combat_everybody_can_know_what_has_happened() {
    let mut it = Meeting::new(&[0.015, -0.035], [Some(Default::default()); 2]);
    it.duel.rouse();
    while it.time() < 1.6 {
        it.step(0.);
    }
    assert!(it.man(1).sword.held() && it.duel.news().is_empty());
    it.duel.fighters[1].struck_by = Some(0);
    it.duel.fighters[1].sword.drop();
    let mut states = [State::Standing; 2];
    it.duel.reckon([true; 2], states);
    it.duel.reckon([true, false], states);
    assert_eq!(it.duel.news(), [([0, 1], Did::Disarmed)]);
    for (state, did) in [(State::Fallen, Did::Felled), (State::BledOut, Did::Killed)] {
        it.duel.fighters[1].response.state = state;
        it.duel.reckon([true, false], states);
        states[1] = state;
        it.duel.reckon([true, false], states);
        assert_eq!(it.duel.news(), [([0, 1], did)]);
    }
}
