//! Somebody whom others hold: bent into the boards of a pillory, or on his
//! knees at the block with his hands tied behind him. The wood says where his
//! neck and his wrists are, and his feet or his knees bear him. The pose is
//! made from the one that standing alone gives him, so that he goes on
//! breathing and looking.
use super::{
    Frame, Rigid, Walk,
    carry::{flipped, seen},
    digits::{self, ACROSS, PALM},
    eat::{facing, part},
    skeleton::*,
    stride::side,
};
use glam::{Quat, Vec2, Vec3, Vec3Swizzles};

/// The boards of a pillory in the world.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Board {
    /// On the ground under the hole for the neck, and the way he looks there.
    pub at: Vec3,
    pub ahead: Vec2,
    /// The middles of the holes above the ground, and how far those for the
    /// wrists are from the one for the neck.
    pub high: f32,
    pub wide: f32,
}

/// How he is held there.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub(crate) struct Held {
    /// From standing behind it, at nothing, to being shut in, at one.
    pub shut: f32,
    /// How far he starts up under a blow, and how far his head hangs, each up
    /// to one.
    pub strain: f32,
    pub weary: f32,
}

/// The block in the world.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Block {
    /// On the ground under the hollow for the throat, and the way that his
    /// head points on it.
    pub at: Vec3,
    pub ahead: Vec2,
    /// The bottom of that hollow above the ground.
    pub high: f32,
}

/// The middle of the neck between its two joints, as he was fitted.
fn throat(h: f32) -> Vec3 {
    Vec3::Z * (1.487 + 0.98 * h)
}

/// The boards are so far before his feet, in metres.
pub(crate) const BEFORE: f32 = 0.25;
/// How far pelvis, waist and chest are bent forward there, in radians, more or
/// less as tall as he is, and how far his knees are bent.
const STOOPS: [f32; 3] = [0.42, 0.65, 0.87];
const BENT: f32 = 0.42;
/// What a blow does to them, and to his head and his knees.
const STARTS: [f32; 3] = [0.10, -0.16, -0.12];
const GIVES: f32 = 0.24;
/// His head against his chest: at rest, when he is tired, and under a blow.
/// There is a board behind it, so a blow turns it to the side more than back.
const HEADS: [f32; 3] = [-0.16, 0.26, -0.24];
const WINCES: [f32; 2] = [0.34, 0.16];
/// How far his shoulders come forward. He is bent, so that keeps them off the
/// wood, and his arms go out from them without a fold.
const COMES: f32 = 0.15;
/// The joint of the wrist is so far beyond the board, and the hand hangs from
/// it by so much, in radians.
const BEYOND: f32 = 0.045;
const HANGS: f32 = 0.42;
/// Where his elbows want to be there, as the right one sees it.
const ELBOW: Vec3 = Vec3::new(-0.35, 1., -0.55);
/// How high neck and hands go before they come back over the lower board.
const OVER: f32 = 0.14;

/// His knees are so far behind the hollow of the block, and so far from each
/// other, their joints so high above the ground and the ankles behind them.
pub(crate) const BEHIND: f32 = 0.555;
const KNEES: f32 = 0.115;
const KNEE: f32 = 0.062;
const ANKLE: f32 = 0.100;
/// How far his feet are turned back there, in radians.
const SOLES: f32 = 2.62;
/// How far pelvis, waist and chest are bent forward on his knees, and with his
/// throat on the wood. His hips go back on the way there.
const KNEELS: [f32; 3] = [0.10, 0.16, 0.24];
const LAID: [f32; 3] = [1.42, 1.62, 1.80];
const BACK: f32 = 0.26;
/// His neck against his chest in both, and his head against his neck. On the
/// wood he stretches his throat, and his chin is over the rim of the hollow.
const NECKS: [f32; 2] = [0., -0.35];
const BOWED: [f32; 2] = [0.24, -0.09];
/// From the bottom of the hollow to the middle of the neck. Chin and breast
/// lie on the wood then, on either side of it.
const NECK_LIES: f32 = 0.155;
/// So far behind these places his hands are in both, for his shirt hangs from
/// his shoulders and lies on his back when he is down.
const OFF: [f32; 2] = [0.078, 0.022];
/// His tied hands, as the right one of each pair and as his waist sees them:
/// the wrist, the way that the fingers point, and the way that the palm looks.
const TIED: [[Vec3; 3]; 2] = [
    [
        Vec3::new(-0.030, 0.128, 1.015),
        Vec3::new(0.80, 0.10, -0.60),
        Vec3::new(0.05, 1., 0.12),
    ],
    [
        Vec3::new(-0.036, 0.172, 1.040),
        Vec3::new(0.80, 0.10, -0.60),
        Vec3::new(0.05, 1., 0.12),
    ],
];
const TIED_ELBOW: Vec3 = Vec3::new(-0.9, 0.55, 0.);

/// Fingers that hang, and that close under a blow, in the terms of
/// `digits::all`.
const LIMP: [[f32; 6]; 5] = [
    [0.32, 0.40, 0.22, 0., 0., 0.],
    [0.28, 0.40, 0.22, 0., 0., 0.],
    [0.24, 0.36, 0.20, 0., 0., 0.],
    [0.14, 0.30, 0.18, 0., 0., 0.],
    [-0.05, 0.08, 0.10, 0., 0., 0.],
];
const CLENCHED: [[f32; 6]; 5] = [
    [0.90, 1.10, 0.60, 0., 0., 0.],
    [0.85, 1.20, 0.62, 0., 0., 0.],
    [0.80, 1.20, 0.65, 0., 0., 0.],
    [0.62, 1.15, 0.60, 0., 0., 0.],
    [0.35, 0.40, 0.45, -0.20, 0.05, 0.],
];

fn mix<const N: usize>(a: [f32; N], b: [f32; N], t: f32) -> [f32; N] {
    std::array::from_fn(|i| a[i] + (b[i] - a[i]) * t)
}

/// He faces this way.
fn towards(ahead: Vec2) -> Quat {
    Quat::from_rotation_z(ahead.x.atan2(-ahead.y))
}

/// Where the value is that this function takes from below to above nothing.
fn search([mut low, mut high]: [f32; 2], over: impl Fn(f32) -> f32) -> f32 {
    for _ in 0..18 {
        let half = 0.5 * (low + high);
        if over(half) > 0. {
            high = half;
        } else {
            low = half;
        }
    }
    0.5 * (low + high)
}

/// Pelvis, waist and chest bent forward by so much each, as the world sees it.
struct Trunk([f32; 3]);

impl Trunk {
    /// The heights of hips, waist, chest and throat as he was fitted.
    fn joints(h: f32) -> [f32; 4] {
        [
            0.876 + 0.696 * h,
            0.965 + 0.69 * h,
            1.175 + 0.79 * h,
            throat(h).z,
        ]
    }

    /// From his hips to his throat.
    fn reach(&self, h: f32) -> Vec3 {
        let z = Self::joints(h);
        (0..3).fold(Vec3::ZERO, |sum, i| {
            sum + Quat::from_rotation_x(self.0[i]) * Vec3::Z * (z[i + 1] - z[i])
        })
    }

    /// His hips are there. `stood` is how standing alone has pelvis, waist and
    /// chest, each as the one below it sees it. The sway of it stays in him.
    fn place(&self, h: f32, hips: Vec3, stood: [Rigid; 3]) -> [Rigid; 3] {
        let z = Self::joints(h);
        let [a, b, c] = self.0;
        let hip = Vec3::new(0., 0.004, z[0]);
        let rotation = Quat::from_rotation_x(a) * stood[0].rotation;
        let pelvis = Rigid {
            rotation,
            offset: hips - rotation * hip,
        };
        let bend = |i: usize, by: f32| {
            Rigid::about(Vec3::Z * z[i], Quat::from_rotation_x(by)).then(stood[i])
        };
        let waist = pelvis.then(bend(1, b - a));
        [pelvis, waist, waist.then(bend(2, c - b))]
    }
}

impl Walk {
    /// Everything above the hips follows the trunk again.
    fn above(&self, j: &mut [Rigid; JOINTS], own: &[Rigid; JOINTS]) {
        let legs = [0, 1].map(|i| limb(i) + THIGH..=limb(i) + TOE);
        for i in NECK..JOINTS {
            if let Some(by) = carrier(i).filter(|_| !legs.iter().any(|leg| leg.contains(&i))) {
                j[i] = j[by].then(own[i]);
            }
        }
    }

    /// His hands go so far to these places, both seen as right ones.
    fn arms(
        &self,
        j: &mut [Rigid; JOINTS],
        own: &[Rigid; JOINTS],
        hands: [(Rigid, Vec3); 2],
        fingers: [[f32; 6]; 5],
        share: f32,
    ) {
        let undo = self.arm_bind(0);
        for (i, (hand, pole)) in hands.into_iter().enumerate() {
            let (arm, collar) = (limb(i) + ARM, j[limb(i) + CLAVICLE]);
            let bones = self.arm_at(seen(i, collar), hand, pole);
            let digits = digits::all(fingers, bones[2], self.stature);
            let joint = |r: Rigid| seen(i, r.then(undo));
            for (n, bone) in bones.into_iter().enumerate() {
                let by = if n == 0 { collar } else { joint(bones[n - 1]) };
                let goal = by.undo().then(joint(bone));
                j[arm + n] = j[arm + n - 1].then(own[arm + n].between(goal, share));
            }
            for (n, digit) in digits.into_iter().enumerate() {
                let k = finger(i, 0) + n;
                let (by, from) = if n % 3 == 0 {
                    (joint(bones[2]), j[limb(i) + HAND])
                } else {
                    (joint(digits[n - 1]), j[k - 1])
                };
                let goal = by.undo().then(joint(digit));
                j[k] = from.then(own[k].between(goal, share));
            }
        }
    }

    /// A right hand with its wrist there, its fingers and its palm that way.
    pub(super) fn hand_with(&self, wrist: Vec3, fingers: Vec3, palm: Vec3) -> Rigid {
        let palm = palm.reject_from_normalized(fingers.normalize()).normalize();
        let across = fingers.normalize().cross(palm);
        let rotation = facing(across, palm) * facing(ACROSS, PALM).conjugate();
        let own = self.right_arm()[2];
        Rigid {
            rotation,
            offset: wrist - rotation * own,
        }
    }

    /// Neck and wrists are in the boards, or he comes out of them. The frame
    /// holds how he would stand there, and gets his place as well.
    pub(crate) fn pilloried(&self, frame: &mut Frame, board: Board, how: Held) {
        let h = self.stature;
        let shut = how.shut.clamp(0., 1.);
        let ground = frame.root.z;
        frame.root = (board.at - (BEFORE * board.ahead).extend(0.)).with_z(ground);
        frame.facing = Some(towards(board.ahead));
        if shut <= 0. {
            return;
        }
        let hole = Vec3::new(0., -BEFORE, board.at.z + board.high - ground);
        let j = &mut frame.joints;
        let mut own: [Rigid; JOINTS] =
            std::array::from_fn(|i| carrier(i).map_or(j[i], |by| j[by].undo().then(j[i])));

        // His neck goes up out of the lower board, and then back over it.
        let stood = j[NECK].point(throat(h));
        let free = [part(0.35, 1., shut), part(0.15, 0.72, shut)];
        let lifts = OVER * (1. - free[0]) * free[1];
        let mut neck = Vec3::new(
            stood.x * (1. - free[1]),
            stood.y + (hole.y - stood.y) * free[1],
            stood.z + (hole.z - stood.z) * free[1] + lifts,
        );
        // His knees give, his hips go back over his feet, and he bends until
        // his neck is there.
        let legs = [0, 1].map(|i| Leg::new(side(i), h));
        let ends = |i: usize| {
            let foot = j[limb(i) + FOOT].point(legs[i].ankle);
            (j[PELVIS].point(legs[i].hip), foot)
        };
        let [(hip, foot), (other, second)] = [0, 1].map(ends);
        let (hip, foot) = (0.5 * (hip + other), 0.5 * (foot + second));
        let Leg { a, b, .. } = legs[0];
        let open = |long: f32| (long * long - a * a - b * b) / (2. * a * b);
        let straight = open(hip.distance(foot)).clamp(-1., 1.).acos();
        let knee = straight + (BENT + GIVES * how.strain - straight) * free[1];
        let bent = |deep: f32| {
            Trunk(std::array::from_fn(|i| {
                STOOPS[i] * deep + STARTS[i] * how.strain * free[1]
            }))
        };
        // How far his hips are from under his neck when he stands wears off.
        let leans = (stood - hip - Trunk([0.; 3]).reach(h)) * (1. - free[1]);
        // A short man gets no higher than his legs let him.
        let upright = (neck - leans - Trunk([0.; 3]).reach(h) - foot).yz();
        let most = (a + b - 0.002).max(hip.distance(foot));
        neck.z -= 1.05 * (upright.length() - most).max(0.);
        let away = |deep: f32| (neck - leans - bent(deep).reach(h) - foot).yz().length();
        let long = (a * a + b * b + 2. * a * b * knee.cos()).sqrt();
        // Upright he is as near to them at the most, so that one stoop fits.
        let long = long.max(away(0.));
        let trunk = bent(search([0., 1.8], |deep| away(deep) - long));
        let stands = [j[PELVIS], own[WAIST], own[CHEST]];
        let [pelvis, waist, chest] = trunk.place(h, neck - leans - trunk.reach(h), stands);
        // What sway there is in his back must not move his neck in the hole.
        let off = neck - chest.then(own[NECK]).point(throat(h));
        for (i, by) in [(PELVIS, pelvis), (WAIST, waist), (CHEST, chest)] {
            j[i] = Rigid {
                offset: by.offset + off,
                ..by
            };
        }

        let head = HEADS[0] + HEADS[1] * how.weary + HEADS[2] * how.strain;
        let [turn, tilt] = WINCES.map(|by| by * how.strain * free[1]);
        let turn = Quat::from_rotation_z(turn) * Quat::from_rotation_y(tilt);
        let turn = turn * Quat::from_rotation_x(head * free[1]);
        own[HEAD] = Rigid::about(Vec3::Z * (1.524 + h), turn).then(own[HEAD]);
        for i in [0, 1] {
            let k = limb(i) + CLAVICLE;
            let ahead = Quat::from_rotation_z(side(i) * COMES * free[1]);
            let joint = Vec3::new(0., 0., 1.362 + 0.92 * h);
            own[k] = Rigid::about(joint, ahead).then(own[k]);
        }
        self.above(j, &own);
        for (i, leg) in legs.iter().enumerate() {
            leg.solve(j[PELVIS], &mut j[limb(i)..]);
        }

        // The hands go the same way as the neck, a little later.
        let up = OVER * (1. - part(0.55, 1., shut));
        let back = 0.30 * (1. - part(0.40, 0.80, shut));
        let hole = hole + Vec3::new(-board.wide, back, up);
        let [_, elbow, _] = self.right_arm();
        let hands = [0, 1].map(|i| {
            let collar = seen(i, j[limb(i) + CLAVICLE]);
            let mut along = Vec3::new(-0.05, -0.93, 0.34).normalize();
            let mut hand = Rigid::ID;
            for _ in 0..8 {
                let wrist = hole + along * BEYOND;
                let palm = Vec3::NEG_Z.reject_from_normalized(along).normalize();
                let (sin, cos) = (HANGS * (1. - 0.6 * how.strain)).sin_cos();
                hand = self.hand_with(wrist, along * cos + palm * sin, palm * cos - along * sin);
                let bones = self.arm_at(collar, hand, ELBOW);
                along = (wrist - bones[1].point(elbow)).normalize();
            }
            (hand, ELBOW)
        });
        let fingers = std::array::from_fn(|d| mix(LIMP[d], CLENCHED[d], how.strain));
        self.arms(j, &own, hands, fingers, part(0.10, 0.62, shut));
    }

    /// He is on his knees with his hands tied behind him, and goes down until
    /// his throat lies on the wood, at one.
    pub(crate) fn kneel(&self, frame: &mut Frame, block: Block, down: f32) {
        let h = self.stature;
        let ground = frame.root.z;
        frame.root = (block.at - (BEHIND * block.ahead).extend(0.)).with_z(ground);
        frame.facing = Some(towards(block.ahead));
        let j = &mut frame.joints;
        let mut own: [Rigid; JOINTS] =
            std::array::from_fn(|i| carrier(i).map_or(j[i], |by| j[by].undo().then(j[i])));
        let legs = [0, 1].map(|i| Leg::new(side(i), h));
        let knee = Vec3::Z * KNEE;
        // The hips are over the knees, a thigh away from them.
        let spread = KNEES - legs[1].hip.x;
        let long = (legs[0].a.powi(2) - spread * spread).sqrt();
        let over = |lean: f32| knee + long * Vec3::new(0., lean.sin(), lean.cos());

        let neck = Vec3::new(0., -BEHIND, block.at.z + block.high + NECK_LIES - ground);
        let laid = |tilt: f32| Trunk(LAID.map(|bend| bend + tilt));
        // His neck bends back below the throat, so that this lies higher than
        // it would with a straight one.
        let nape = 1.443 + 0.956 * h;
        let bent = |turn: f32| Quat::from_rotation_x(turn) * Vec3::Z * (throat(h).z - nape);
        let hips = |tilt: f32| {
            let chest = laid(tilt).0[2];
            neck + bent(chest) - bent(chest + NECKS[1]) - laid(tilt).reach(h)
        };
        let tilt = search([-0.6, 0.6], |tilt| hips(tilt).distance(knee) - long);
        let end = hips(tilt) - knee;
        let lean = end.y.atan2(end.z);

        let t = down.clamp(0., 1.);
        let trunk = Trunk(mix(KNEELS, laid(tilt).0, t));
        let hips = over(0.04 + (lean - 0.04) * t + 4. * BACK * t * (1. - t));
        let stands = [j[PELVIS], own[WAIST], own[CHEST]];
        let still = stands.map(|it| it.between(Rigid::ID, t));
        [j[PELVIS], j[WAIST], j[CHEST]] = trunk.place(h, hips, still);
        let turn = Quat::from_rotation_x(NECKS[0] + (NECKS[1] - NECKS[0]) * t);
        own[NECK] = Rigid::about(Vec3::Z * nape, turn).then(own[NECK].between(Rigid::ID, t));
        let head = Quat::from_rotation_x(BOWED[0] + (BOWED[1] - BOWED[0]) * t);
        own[HEAD] = Rigid::about(Vec3::Z * (1.524 + h), head).then(own[HEAD]);
        self.above(j, &own);

        let pelvis = j[PELVIS];
        for (i, leg) in legs.iter().enumerate() {
            let (k, s) = (limb(i), side(i));
            let hip = pelvis.point(leg.hip);
            let knee = Vec3::new(s * KNEES, 0., KNEE);
            let rise = (ANKLE - KNEE) / leg.b;
            let ankle = knee + leg.b * Vec3::new(0., (1. - rise * rise).sqrt(), rise);
            j[k + THIGH] = bone(leg.hip, leg.knee, hip, knee);
            j[k + SHIN] = bone(leg.knee, leg.ankle, knee, ankle);
            let rotation = Quat::from_rotation_z(-0.10 * s) * Quat::from_rotation_x(SOLES);
            j[k + FOOT] = Rigid {
                rotation,
                offset: ankle - rotation * leg.ankle,
            };
            j[k + TOE] = j[k + FOOT];
        }

        let off = OFF[0] + (OFF[1] - OFF[0]) * t;
        self.arms(j, &own, self.tied(j[WAIST], off), LIMP, 1.);
    }

    /// He stands or walks, and his hands are taken behind his back and tied
    /// there, at one.
    pub(crate) fn tie(&self, frame: &mut Frame, share: f32) {
        let j = &mut frame.joints;
        let own: [Rigid; JOINTS] =
            std::array::from_fn(|i| carrier(i).map_or(j[i], |by| j[by].undo().then(j[i])));
        self.arms(j, &own, self.tied(j[WAIST], OFF[0]), LIMP, share);
    }

    /// Both hands behind his back, so far off it, each as `arms` wants it.
    fn tied(&self, waist: Rigid, off: f32) -> [(Rigid, Vec3); 2] {
        [0, 1].map(|i| {
            let see = |v: Vec3| if i == 1 { flipped(v) } else { v };
            let back = seen(i, waist);
            let [at, along, palm] = TIED[i];
            let at = back.point(at + Vec3::new(0., off, 0.70 * self.stature));
            let [along, palm] = [along, palm].map(|v| back.rotation * v.normalize());
            let hand = self.hand_with(at, along, palm);
            (hand, see(waist.rotation * see(TIED_ELBOW)))
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::people::tests::level;

    const BOARD: Board = Board {
        at: Vec3::new(3., -7., 0.4),
        ahead: Vec2::NEG_X,
        high: 1.30,
        wide: 0.46,
    };
    const BLOCK: Block = Block {
        at: Vec3::new(3., -7., 0.4),
        ahead: Vec2::new(0.6, 0.8),
        high: 0.26,
    };
    const SHUT: Held = Held {
        shut: 1.,
        strain: 0.,
        weary: 0.,
    };

    fn heights() -> [Walk; 4] {
        [-0.07, -0.03, 0.015, 0.06].map(level)
    }

    /// He stands on ground that is a little lower than that under the wood.
    fn stands(walk: &Walk) -> Frame {
        let mut frame = walk.sample(0.4);
        frame.root.z = 0.38;
        frame
    }

    /// Shoulder, elbow, wrist, hip, knee and ankle hold together.
    fn is_whole(walk: &Walk, frame: &Frame) {
        let (h, j) = (walk.stature, &frame.joints);
        for i in [0, 1] {
            let (k, s) = (limb(i), Vec3::new(-side(i), 1., 1.));
            let undo = walk.arm_bind(i).undo();
            let [shoulder, elbow, wrist] = walk.right_arm().map(|p| p * s);
            let leg = Leg::new(side(i), h);
            let same = |a: Rigid, b: Rigid, p: Vec3| {
                let far = a.point(p).distance(b.point(p));
                assert!(far < 2e-3, "{h}: {far} at {p}");
            };
            let arm = [ARM, FOREARM, HAND].map(|n| j[k + n].then(undo));
            same(j[k + CLAVICLE], arm[0], shoulder);
            same(arm[0], arm[1], elbow);
            same(arm[1], arm[2], wrist);
            same(j[PELVIS], j[k + THIGH], leg.hip);
            same(j[k + THIGH], j[k + SHIN], leg.knee);
            same(j[k + SHIN], j[k + FOOT], leg.ankle);
        }
    }

    /// How far his elbow is bent.
    fn elbow(frame: &Frame, i: usize) -> f32 {
        let j = &frame.joints[limb(i)..];
        let along = |n: usize| j[n].rotation * Vec3::Z;
        along(ARM).angle_between(along(FOREARM)).to_degrees()
    }

    #[test]
    fn the_boards_hold_his_neck_and_his_wrists() {
        let h = Vec3::Z * BOARD.high;
        let across = BOARD.ahead.perp().extend(0.);
        for walk in heights() {
            for (strain, weary) in [(0., 0.), (0., 1.), (1., 0.)] {
                let stood = stands(&walk);
                let mut frame = stood.clone();
                let how = Held {
                    strain,
                    weary,
                    ..SHUT
                };
                walk.pilloried(&mut frame, BOARD, how);
                is_whole(&walk, &frame);
                let neck = frame.joint(NECK).point(throat(walk.stature));
                assert!(neck.distance(BOARD.at + h) < 1e-3, "{neck}");
                let mut bends = vec![];
                for i in [0, 1] {
                    // The forearm goes through the middle of its hole.
                    let undo = walk.arm_bind(i).undo();
                    let s = Vec3::new(-side(i), 1., 1.);
                    let [_, a, b] = walk.right_arm().map(|p| p * s);
                    let bone = frame.joint(limb(i) + FOREARM).then(undo);
                    let [a, b] = [a, b].map(|p| bone.point(p));
                    let off = |p: Vec3| (p - BOARD.at).truncate().dot(BOARD.ahead);
                    let t = off(a) / (off(a) - off(b));
                    assert!((0.5..1.).contains(&t), "{t}");
                    let there = a.lerp(b, t) - BOARD.at - h;
                    let wide = there.dot(across).abs();
                    assert!((wide - BOARD.wide).abs() < 4e-3 && there.z.abs() < 4e-3);
                    bends.push(Walk::wrist(&frame, i).to_degrees());
                    assert!((95.0..140.).contains(&elbow(&frame, i)));
                    let feet = limb(i) + FOOT..=limb(i) + TOE;
                    assert_eq!(frame.joints[feet.clone()], stood.joints[feet]);
                    let shin = frame.joints[limb(i) + SHIN].rotation;
                    let thigh = frame.joints[limb(i) + THIGH].rotation;
                    let knee = shin.angle_between(thigh).to_degrees();
                    assert!((4.0..46.).contains(&knee), "{knee}");
                }
                assert!(bends.iter().all(|bend| *bend < 42.), "{bends:?}");
            }
        }
    }

    #[test]
    fn he_comes_out_over_the_lower_board_without_a_jerk() {
        for walk in heights() {
            let stood = stands(&walk);
            let mut last = stood.clone();
            walk.pilloried(&mut last, BOARD, SHUT);
            for k in 1..=300 {
                let shut = 1. - k as f32 / 300.;
                let mut frame = stood.clone();
                walk.pilloried(&mut frame, BOARD, Held { shut, ..SHUT });
                is_whole(&walk, &frame);
                for (i, (a, b)) in last.joints.iter().zip(&frame.joints).enumerate() {
                    let turn = a.rotation.angle_between(b.rotation);
                    assert!(turn < 0.08, "joint {i} jumps {turn} at {shut}");
                }
                // While his neck is over the board it is above the lower one.
                let neck = frame.joint(NECK).point(throat(walk.stature)) - BOARD.at;
                let away = neck.truncate().dot(-BOARD.ahead);
                assert!(neck.z > BOARD.high - 2e-3 || away > 0.2, "{neck} at {shut}");
                last = frame;
            }
            assert_eq!(last.joints, stood.joints);
        }
    }

    #[test]
    fn he_kneels_and_his_throat_comes_to_lie_on_the_block() {
        for walk in heights() {
            let stood = stands(&walk);
            let mut last: Option<Frame> = None;
            for k in 0..=200 {
                let down = k as f32 / 200.;
                let mut frame = stood.clone();
                walk.kneel(&mut frame, BLOCK, down);
                is_whole(&walk, &frame);
                for i in [0, 1] {
                    let leg = Leg::new(side(i), walk.stature);
                    let knee = frame.joint(limb(i) + SHIN).point(leg.knee) - BLOCK.at;
                    assert!((knee.z + 0.02 - KNEE).abs() < 1e-3);
                    let bend = elbow(&frame, i);
                    assert!((40.0..115.).contains(&bend), "{bend}");
                    let wrist = Walk::wrist(&frame, i).to_degrees();
                    assert!(wrist < 48., "{wrist}");
                }
                if let Some(last) = &last {
                    for (a, b) in last.joints.iter().zip(&frame.joints) {
                        assert!(a.rotation.angle_between(b.rotation) < 0.05);
                    }
                }
                last = Some(frame);
            }
            let frame = last.unwrap();
            let neck = frame.joint(NECK).point(throat(walk.stature));
            let there = BLOCK.at + Vec3::Z * (BLOCK.high + NECK_LIES);
            assert!(neck.distance(there) < 8e-3, "{neck} {there}");
            // The crown of his head points away from him.
            let crown = frame.joint(HEAD).rotation * Vec3::Z;
            assert!(crown.dot(BLOCK.ahead.extend(0.)) > 0.9, "{crown}");
        }
    }
}
