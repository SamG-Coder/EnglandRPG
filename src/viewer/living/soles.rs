//! Follow each boot through the last step, the work and the release.
use super::{folk::tests::Stage, *};
use crate::people::landmarks::Landmark;

const HZ: usize = 30;

#[derive(Default)]
struct Plant {
    from: usize,
    to: usize,
    cm: f32,
    degrees: f32,
    middle: Vec2,
    ahead: Vec2,
}

#[derive(Default)]
struct Foot {
    down: Option<Plant>,
    plants: Vec<Plant>,
}

impl Foot {
    fn lift(&mut self) {
        if let Some(it) = self.down.take()
            && it.to - it.from > HZ / 10
        {
            self.plants.push(it);
        }
    }

    fn see(&mut self, n: usize, middle: Vec2, ahead: Vec2, low: f32) {
        assert!(low.is_finite() && middle.is_finite() && ahead.is_finite());
        if low.abs() > 0.01 {
            self.lift();
            return;
        }
        let it = self.down.get_or_insert(Plant {
            from: n,
            middle,
            ahead,
            ..Plant::default()
        });
        it.to = n;
        it.cm += 100. * it.middle.distance(middle);
        it.degrees += it.ahead.angle_to(ahead).abs().to_degrees();
        (it.middle, it.ahead) = (middle, ahead);
    }
}

pub(super) struct Soles {
    who: usize,
    marks: [[Landmark; 3]; 2],
    feet: [Foot; 2],
    n: usize,
}

impl Soles {
    pub fn new(it: &Stage, who: usize) -> Self {
        // As in Stage::of, the bystander has the second man's build.
        let mut marks = it.bout.duel.walk(who.min(1)).landmarks();
        let mut soles = Self {
            who,
            marks: ["right", "left"].map(|side| {
                ["heel", "ball", "toe"].map(|part| {
                    let name = format!("{side} {part}");
                    let i = marks.iter().position(|p| p.name == name).unwrap();
                    marks.swap_remove(i)
                })
            }),
            feet: Default::default(),
            n: 0,
        };
        soles.see(it);
        soles
    }

    fn see(&mut self, it: &Stage) {
        let frame = &it.frames[self.who];
        for (foot, marks) in self.feet.iter_mut().zip(&self.marks) {
            // The toe bends apart from the foot. Test both edges of each.
            let mut low = f32::MAX;
            let [heel, _, toe] = marks.each_ref().map(|mark| {
                let bone = frame.joint(mark.joint);
                for side in [-0.04, 0.04] {
                    let p = bone.point(mark.at + side * Vec3::X);
                    low = low.min(p.z - it.floor.ground_height(p.truncate()));
                }
                bone.point(mark.at).truncate()
            });
            foot.see(self.n, (heel + toe) * 0.5, toe - heel, low);
        }
    }

    pub fn until(&mut self, it: &mut Stage, done: impl Fn(&Stage) -> bool) {
        for _ in 0..120 * HZ {
            self.run(it, 1);
            if done(it) {
                return;
            }
        }
        panic!("he never finishes: {}", it.living.hint());
    }

    pub fn run(&mut self, it: &mut Stage, pictures: usize) {
        for _ in 0..pictures {
            it.draw(1. / HZ as f32);
            self.n += 1;
            self.see(it);
        }
    }

    /// The final contact before he lifts his legs onto the bed.
    pub fn lifted(&self) -> [[f32; 2]; 2] {
        self.feet.each_ref().map(|foot| {
            assert!(foot.down.is_none());
            let last = foot.plants.last().expect("he stood first");
            [last.cm, last.degrees]
        })
    }

    /// Centimetres and degrees for the right foot, then the left.
    /// Keep the last half second in case he shifts when he lets go.
    pub fn check(mut self, it: &mut Stage, action: &str, limits: [[f32; 2]; 2]) {
        self.run(it, HZ / 2);
        for ((name, mut foot), [cm, degrees]) in
            ["right", "left"].into_iter().zip(self.feet).zip(limits)
        {
            foot.lift();
            assert!(!foot.plants.is_empty(), "{action} {name} never stood");
            for p in foot.plants {
                let from = p.from as f32 / HZ as f32;
                let to = p.to as f32 / HZ as f32;
                let line = format!(
                    "{action} {name} {from:.2}..{to:.2} s {:.3} cm {:.3} deg",
                    p.cm, p.degrees
                );
                println!("{line}");
                assert!(
                    p.cm <= cm && p.degrees <= degrees,
                    "{line} exceeds {cm} cm or {degrees} deg"
                );
            }
        }
    }
}

#[test]
fn soles_count_only_unbroken_contact_and_keep_the_turn_back() {
    let mut foot = Foot::default();
    for n in 0..=HZ / 10 {
        foot.see(n, Vec2::ZERO, Vec2::Y, 0.01);
    }
    foot.see(4, Vec2::Y, Vec2::X, 0.011);
    assert!(foot.plants.is_empty());

    for n in 5..=9 {
        let out = if n == 7 { 1. } else { 0. };
        foot.see(n, Vec2::X * (0.02 * out), Vec2::from_angle(0.2 * out), 0.);
    }
    foot.lift();
    let [p] = &foot.plants[..] else {
        panic!("one plant")
    };
    assert!((p.cm - 4.).abs() < 1e-4);
    assert!((p.degrees - 0.4_f32.to_degrees()).abs() < 1e-4);
}

#[test]
fn soles_while_he_draws_and_puts_away_his_sword() {
    let mut it = Stage::small(Vec2::new(10., 0.));
    it.run(HZ as f32, 1.);
    for drawn in [true, false] {
        assert!(it.press(K::KeyZ));
        let mut soles = Soles::new(&it, 0);
        soles.run(&mut it, 3 * HZ);
        assert_eq!(it.bout.duel.armed(), drawn);
        assert_eq!(it.bout.duel.bare(), !drawn);
        soles.check(
            &mut it,
            if drawn { "draw" } else { "sheathe" },
            [[0.1, 0.3]; 2],
        );
    }
}
