//! The player in the hands of others. They hold him as they like, and neither
//! his legs nor his arms are his own. The whip leaves its marks on him and
//! the axe takes his head. From then on his body falls by itself, over the
//! block that it lay on.
use super::{
    Duel, Fighter, Footing, Frame,
    anatomy::SKIN,
    flesh::Flesh,
    response::{Limb, Site, State},
    wound,
};
use crate::people::{Ground, Wall, joint};
use glam::{Mat4, Vec2, Vec3};
use serde_json::json;

mod trunk;
pub(crate) use trunk::{Posed, Trunk};

/// A round block that stands on the ground, with a hollow right across its
/// top, as a body, a head and blood find it.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) struct Wood {
    /// Its middle on the ground, and the way that his head points.
    pub at: Vec3,
    pub ahead: Vec2,
    /// Half its width, and its height.
    pub half: f32,
    pub high: f32,
    /// How far ahead of the middle the hollow is, how wide and how deep.
    pub hollow: [f32; 3],
}

impl Wood {
    /// How high the wood is over this place, if it is there at all.
    pub fn top(&self, p: Vec2) -> Option<f32> {
        let p = p - self.at.truncate();
        let [ahead, wide, deep] = self.hollow;
        let t = ((self.ahead.dot(p) - ahead) / (0.5 * wide)).clamp(-1., 1.);
        let high = self.at.z + self.high - deep * (1. - t * t).powf(1.15);
        (p.length() < self.half).then_some(high)
    }

    /// What of it stops a body.
    fn wall(&self) -> Wall {
        let half = Vec2::splat(0.86 * self.half);
        let at = self.at.truncate();
        Wall {
            low: (at - half).extend(self.at.z - 0.2),
            high: (at + half).extend(self.at.z + self.high),
        }
    }
}

/// The ground with the block on it.
pub(super) struct Place<'a> {
    pub floor: &'a Footing,
    pub wood: Option<Wood>,
}

impl Ground for Place<'_> {
    fn height(&self, p: Vec2) -> f32 {
        self.floor.height(p)
    }

    fn stands(&self, at: Vec2) -> Vec2 {
        self.floor.stands(at)
    }

    fn walls(&self, low: Vec2, high: Vec2, found: &mut Vec<Wall>) {
        self.floor.walls(low, high, found);
        let there = |w: &Wall| {
            let past = w.low.truncate().cmpgt(high) | w.high.truncate().cmplt(low);
            !past.any()
        };
        found.extend(self.wood.iter().map(Wood::wall).filter(there));
    }
}

/// The way of the axe through the neck, as it is in the bind pose: from the
/// back to the front, and as far down as a neck slants. `Sever::new` takes no
/// other one.
const INWARD: Vec3 = Vec3::new(0., -0.8762, -0.4819);
/// How wide it opens him, how deep it goes, and how fast it is then.
const WIDE: f32 = 0.125;
const DEEP: f32 = 0.130;
const SPEED: f32 = 12.;
/// What it parts there, in square metres. C
const AREA: wound::Depths = wound::Depths {
    cloth: 0.,
    skin: 12e-4,
    muscle: 55e-4,
    vessels: 2.5e-4,
    organs: 3e-4,
    bone: 9e-4,
};
/// Share of his blood that he loses each second after it.
const POURS: f32 = 0.10;
/// How fast the head leaves him, ahead and up, in metres a second.
const ROLLS: [f32; 2] = [0.55, 0.15];

impl Fighter {
    /// Where the axe comes upon his skin.
    fn nape(&self) -> Vec3 {
        let middle = Vec3::new(0., 0.01, 1.517 + 0.85 * self.walk.stature);
        let there = |p: &Vec3| {
            let layers =
                [joint::NECK, joint::HEAD, joint::CHEST].map(|j| self.anatomy.layer(*p, j));
            layers.iter().any(|it| it & SKIN != 0)
        };
        let way = (20..=130)
            .rev()
            .map(|mm| middle - INWARD * (0.001 * mm as f32));
        way.into_iter()
            .find(there)
            .unwrap_or(middle - INWARD * 0.06)
    }
}

impl Duel {
    /// Others hold the player like this until it is said again, or nobody
    /// does. `wood` is the block that he kneels at.
    pub(crate) fn hold_him(&mut self, frame: Option<&Frame>, wood: Option<Wood>) {
        let man = &mut self.fighters[0];
        // He falls as he lay, and stays bound.
        if !man.response.down() {
            man.captive = frame.map(|frame| Box::new(frame.clone()));
        }
        if self.wood != wood {
            self.wood = wood;
            self.flesh.wood = wood;
            self.effects.stands(wood);
        }
    }

    /// The plane of the axe, and what it does to the speed of the head.
    fn stroke_of_the_axe(&self) -> ([Vec3; 2], Vec3) {
        let nape = self.fighters[0].nape();
        let ahead = self.wood.map_or(Vec2::ZERO, |wood| wood.ahead);
        let push = (ahead * ROLLS[0]).extend(ROLLS[1]);
        ([nape, Vec3::X.cross(INWARD)], push)
    }

    /// His head lies on the block. What the axe will bare takes its shape now.
    pub(crate) fn await_axe(&mut self) {
        let (plane, push) = self.stroke_of_the_axe();
        self.flesh.foresee(self.who[0], joint::NECK, plane, push);
    }

    /// The axe has come down.
    pub(crate) fn behead(&mut self) {
        let Some(frame) = self.fighters[0].last.clone() else {
            return;
        };
        if self.fighters[0].response.down() {
            return;
        }
        let (plane, push) = self.stroke_of_the_axe();
        let place = frame.joint(joint::NECK);
        let [along, down] = [Vec3::X, INWARD].map(|v| place.rotation * v);
        let point = place.point(plane[0]);
        let hit = wound::Hit {
            joint: joint::NECK,
            point,
            velocity: down * SPEED,
            entry: plane[0],
            along: 0.5,
            layers: SKIN,
            spine: Vec3::X,
            inward: INWARD,
            length: WIDE,
            depth: DEEP,
            through: Default::default(),
            area: AREA,
            joules: 60.,
            energy: 1.2,
            age: 0.,
            again: false,
            held: 0,
        };
        let edge = Mat4::from_cols(
            down.extend(0.),
            along.cross(down).extend(0.),
            along.extend(0.),
            point.extend(1.),
        );
        let (time, room) = (self.time(), self.room(0));
        let make = self.fighters[0].sword.make;
        (self.effects).contact(None, room, hit, &frame, (edge, make));
        self.mark_all();
        let f = &mut self.fighters[0];
        f.response.state = State::Catastrophic;
        f.response.flow = POURS;
        f.response.wounds += 1;
        f.response.impact = down * 0.12;
        f.response.limbs[Site::Neck.index()] = Limb {
            muscle: 1.,
            bone: 1.,
            broken: true,
            off: true,
        };
        wound::keep(&mut f.wounds, hit.wound(time));
        f.stumps.push((Flesh::bone(joint::NECK), plane[0]));
        self.sever(0, joint::NECK, plane, push);
        self.record(json!({"kind":"beheaded","time":time,"point":point.to_array()}));
    }

    /// What the cords of a whip find when they come upon him.
    pub(crate) fn trunk(&self) -> Trunk {
        Trunk::of(&self.fighters[0].anatomy)
    }

    /// Hours have gone by, and what lies on anybody has dried.
    pub(crate) fn dry(&mut self, seconds: f32) {
        self.effects.dry(seconds);
    }

    /// One stroke of the whip. Each line is where a cord lay on him, in the
    /// bind pose, from its end that hit him hardest to the other one.
    pub(crate) fn lash(&mut self, lines: Vec<Vec<Vec3>>) {
        let Some(frame) = self.fighters[0].last.clone() else {
            return;
        };
        let room = self.room(0);
        self.mark_all();
        self.effects.lash(room, &frame, lines);
    }
}

#[cfg(test)]
mod tests {
    use super::super::{STEP, tests::mannequins};
    use super::*;
    use crate::{
        footing::EYE,
        people::{BEHIND, Block, JOINTS, Rigid},
    };

    const AHEAD: Vec2 = Vec2::NEG_Y;
    const WOOD: Wood = Wood {
        at: Vec3::new(0., 0.09, 0.),
        ahead: AHEAD,
        half: 0.23,
        high: 0.28,
        hollow: [0.09, 0.15, 0.02],
    };

    /// He kneels with his head on the block, and both of them have taken
    /// their places.
    fn lying() -> (Duel, Footing, Frame) {
        let (mut duel, floor) = mannequins();
        let walk = duel.fighters[0].walk.clone();
        let mut frame = walk.sample(0.4);
        frame.root = Vec3::Y * BEHIND;
        let block = Block {
            at: Vec3::ZERO,
            ahead: AHEAD,
            high: 0.26,
        };
        walk.kneel(&mut frame, block, 1.);
        duel.fighters[0].disarm();
        duel.hold_him(Some(&frame), Some(WOOD));
        for i in 0..12 {
            step(&mut duel, &floor, &frame, if i == 0 { 0. } else { STEP });
        }
        (duel, floor, frame)
    }

    fn step(duel: &mut Duel, floor: &Footing, frame: &Frame, dt: f32) {
        duel.step(floor, frame.clone(), Vec3::new(0., BEHIND, EYE), dt);
    }

    fn joint(duel: &Duel, k: usize) -> Rigid {
        duel.fighters[0].last.as_ref().unwrap().joint(k)
    }

    #[test]
    fn he_is_as_they_hold_him_until_the_axe_comes() {
        let (mut duel, floor, frame) = lying();
        for _ in 0..240 {
            step(&mut duel, &floor, &frame, STEP);
            let last = duel.fighters[0].last.as_ref().unwrap();
            assert!((0..JOINTS).all(|k| last.joints[k] == frame.joints[k]));
        }
        assert!(!duel.down());
        let from = Vec3::new(0., BEHIND, EYE);
        let next = duel.constrain(&floor, from, from + Vec3::X, STEP);
        assert_eq!(next, from);
        duel.hold_him(None, None);
        step(&mut duel, &floor, &frame, STEP);
        assert!(!duel.down() && duel.fighters[0].captive.is_none());
    }

    #[test]
    fn his_body_falls_over_the_block_with_its_hands_bound() {
        let (mut duel, floor, frame) = lying();
        let high = |duel: &Duel| {
            let chest = joint(duel, joint::CHEST);
            chest.point(Vec3::new(0., -0.02, 1.30)).z
        };
        let apart = |duel: &Duel| {
            let [a, b] = [0, 1].map(|i| {
                let x = if i == 1 { 0.246 } else { -0.246 };
                joint(duel, joint::limb(i) + joint::HAND).point(Vec3::new(x, -0.041, 0.85))
            });
            a.distance(b)
        };
        let (before, bound) = (high(&duel), apart(&duel));
        duel.behead();
        assert!(duel.down());
        let mut line = String::new();
        for k in 1..=600 {
            step(&mut duel, &floor, &frame, STEP);
            if k % 30 == 0 {
                line += &format!(
                    "  {:.2}s {:.3} {:.3}",
                    k as f32 * STEP,
                    high(&duel),
                    apart(&duel)
                );
            }
            assert!(apart(&duel) < bound + 0.12, "{k} {bound} {line}");
        }
        println!("before {before:.3} {bound:.3} {line}");
        // His breast is not in the wood.
        assert!(high(&duel) > 0.10, "{line}");
        assert!(duel.fighters[0].response.limbs[Site::Neck.index()].off);
        assert_eq!(duel.fighters[0].stumps.len(), 1);
    }

    #[test]
    fn the_wood_is_as_high_as_the_model() {
        let top = |x: f32, y: f32| WOOD.top(Vec2::new(x, y));
        assert!((top(0., 0.).unwrap() - 0.26).abs() < 1e-3);
        assert!((top(0.1, 0.1).unwrap() - 0.28).abs() < 1e-3);
        assert_eq!(top(0., 0.33), None);
        assert_eq!(top(0.25, 0.09), None);
    }
}
