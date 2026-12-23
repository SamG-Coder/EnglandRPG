//! Bare hands in a fight: both fists before him, a straight blow and one from
//! the side, and how his head and his trunk give way when he is hit. The wrist
//! of a fist is straight, so an arm is given by where its knuckles are, and
//! the same numbers serve for a tall man and a short one. How the parts of him
//! follow each other in a blow was measured on people of today
//! (`docs/engineering/fists.md`). Nobody has written down how a neighbour of
//! 1368 stood when he used his fists. He stands upright here, with his hands
//! lower and further out than a boxer, and his left foot goes first, as it
//! does for a man who strikes with the right. C
use super::{
    Frame, Rigid, Walk,
    carry::{flipped, seen},
    digits::{self, ACROSS, PALM, PIVOTS},
    poise::Poise,
    skeleton::*,
    stride::side,
};
use glam::{Quat, Vec3};

/// One arm, as if it were the right one. The left one is the same in a mirror.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) struct Fist {
    /// The front of the knuckles from the middle between his shoulders: to his
    /// left, behind him and up, in metres.
    pub at: Vec3,
    /// The side on which he has his elbow.
    pub elbow: Vec3,
    /// How far the forearm is rolled. Below nothing the palm looks down.
    pub roll: f32,
    /// How far the shoulder comes along, up to one.
    pub along: f32,
    /// How far the hand goes with his chest when that sways, up to one. One
    /// that strikes goes to its mark instead.
    pub own: f32,
}

/// How he holds himself with his fists before him.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) struct Boxing {
    /// The right one first.
    pub fists: [Fist; 2],
    /// Radians by which the right side of his hips and of his chest is
    /// forward, and by which he leans.
    pub turn: [f32; 2],
    pub lean: f32,
    /// How far his hips go from the middle of his feet.
    pub hips: Vec3,
    /// How far the heel behind him comes up on the ball of the foot, in
    /// radians. The foot turns there with his hips by half as much.
    pub heel: f32,
}

/// What the hand does that strikes.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) struct Swing {
    pub hand: usize,
    /// How far it comes from the side, and how much of himself he puts into
    /// it, both up to one.
    pub aside: f32,
    pub heavy: f32,
}

/// The digits of a fist with nothing in it, in the terms of `digits::all`. The
/// tips of the fingers lie on the palm, and the thumb over the bones of the
/// first two of them, on the outside. A search found it.
const CLENCHED: [[f32; 6]; 5] = [
    [1.453, 0.993, 0.386, 0.144, 0., 0.],
    [1.093, 1.511, 0.802, -0.013, 0., 0.],
    [0.946, 1.716, 0.982, -0.137, 0., 0.],
    [0.901, 1.691, 1.030, -0.200, 0., 0.],
    [0.345, 0.618, 1.200, -0.221, 0.407, -0.710],
];
/// Deviation and flexion of the fitted hand with which the first two knuckles
/// lie on the line of the forearm.
const STRAIGHT: [f32; 2] = [-0.140, 0.135];
/// From the wrist to the front of those knuckles.
const FRONT: f32 = 0.119;
/// The arm never locks, and the fist never comes nearer to the shoulder.
const EASY: f32 = 0.975;
const LEAST: f32 = 0.20;
/// The toes bend no further than this under a heel that comes up.
const TOES: f32 = 0.70;
/// How far the shoulder goes forward, and up, with a blow. Radians at the
/// collar bone.
const SHRUG: [f32; 2] = [0.30, 0.13];
/// When hips, chest and shoulder begin and are done in a blow, as shares of
/// the time in which the hand would go the whole way. The hips begin and the
/// hand is last, about 0.2 s later. R from Kim 2020
const CHAIN: [[f32; 2]; 3] = [[0.05, 1.], [0.16, 1.], [0.42, 1.]];

impl Fist {
    fn towards(self, to: Self, t: f32) -> Self {
        Self {
            at: self.at.lerp(to.at, t),
            elbow: self.elbow.lerp(to.elbow, t),
            roll: self.roll + (to.roll - self.roll) * t,
            along: self.along + (to.along - self.along) * t,
            own: self.own + (to.own - self.own) * t,
        }
    }
}

const fn fist(at: [f32; 3], elbow: [f32; 3], roll: f32, along: f32) -> Fist {
    Fist {
        at: Vec3::from_array(at),
        elbow: Vec3::from_array(elbow),
        roll,
        along,
        own: 1.,
    }
}

impl Boxing {
    pub const GUARD: Self = Self {
        fists: [
            fist([-0.125, -0.335, -0.075], [-0.40, 0.25, -1.], -0.30, 0.10),
            fist([-0.115, -0.450, -0.050], [-0.35, 0.10, -1.], -0.30, 0.25),
        ],
        turn: [-0.12, -0.24],
        lean: 0.05,
        hips: Vec3::ZERO,
        heel: 0.,
    };

    /// Both forearms stand before his face, close to each other, and he looks
    /// out above them. The elbows are down before his ribs. C
    pub const BLOCK: Self = Self {
        fists: [
            fist([-0.060, -0.222, 0.200], [0.02, -0.30, -1.], -0.55, 0.30),
            fist([-0.055, -0.240, 0.185], [0.02, -0.30, -1.], -0.55, 0.30),
        ],
        turn: [-0.05, -0.08],
        lean: 0.13,
        hips: Vec3::new(0., 0., -0.015),
        heel: 0.,
    };

    /// Each fist has gone this share of the way to the block, and the trunk as
    /// far as the one that lags behind.
    pub fn blocks(self, shares: [f32; 2]) -> Self {
        let trunk = shares[0].min(shares[1]);
        Self {
            fists: [0, 1].map(|i| self.fists[i].towards(Self::BLOCK.fists[i], shares[i])),
            ..self.towards(Self::BLOCK, trunk)
        }
    }

    pub fn towards(self, to: Self, t: f32) -> Self {
        Self {
            fists: [0, 1].map(|i| self.fists[i].towards(to.fists[i], t)),
            turn: [0, 1].map(|i| self.turn[i] + (to.turn[i] - self.turn[i]) * t),
            lean: self.lean + (to.lean - self.lean) * t,
            hips: self.hips.lerp(to.hips, t),
            heel: self.heel + (to.heel - self.heel) * t,
        }
    }

    /// He draws that hand back. The other one stays before his chin.
    pub fn drawn(swing: Swing) -> Self {
        let Swing { hand, aside, heavy } = swing;
        let mut it = Self::GUARD;
        let quick = [
            fist([-0.165, -0.255, -0.090], [-0.55, 0.45, -0.9], -0.20, 0.),
            fist([-0.150, -0.350, -0.070], [-0.50, 0.30, -1.], -0.20, 0.10),
        ][hand];
        let full = fist([-0.275, -0.070, -0.060], [-0.80, 0.80, -0.35], -0.15, 0.);
        let wide = fist([-0.330, -0.190, -0.060], [-1., 0.60, -0.45], -0.20, 0.);
        it.fists[hand] = quick.towards(wide, 0.7 * aside).towards(full, heavy);
        it.fists[1 - hand] = Self::cover(1 - hand);
        let [short, far] = [[-0.34, -0.66], [-0.08, 0.34]][hand];
        let turn = short + (far - short) * heavy;
        it.turn = [0.55 * turn, turn];
        it.hips = Vec3::new(0., 0.050, -0.012) * heavy;
        it.lean = 0.05 - 0.03 * heavy;
        it
    }

    /// This share of the time has gone in which the hand would go the whole way
    /// `to` a place, from where it was drawn back to. His hips begin, the
    /// chest and the shoulder follow, and the hand is fastest near the end.
    pub fn struck(from: Self, swing: Swing, to: Vec3, time: f32) -> Self {
        let Swing { hand, aside, heavy } = swing;
        let to = if hand == 1 { flipped(to) } else { to };
        let [hips, chest, shoulder] = CHAIN.map(|[a, b]| ease((time - a) / (b - a)));
        let turn = [0.48 + 0.20 * heavy, -0.48 - 0.12 * heavy][hand];
        let mix = |a: f32, b: f32, t: f32| a + (b - a) * t;
        let straight = fist(to.into(), [-0.60, 0.30, -0.80], -0.85, 1.);
        let round = fist(to.into(), [-1., 0.35, 0.05], -0.35, 0.65);
        let mut end = straight.towards(round, aside);
        end.own = 0.;
        let way = Self::way(time);
        let mut own = from.fists[hand].towards(end, way);
        // From the side it goes round, and the elbow comes up before it.
        let bow = 4. * way * (1. - way);
        own.at += Vec3::new(-0.20 * aside, 0.02 * aside, -0.012 * (1. - aside)) * bow;
        own.elbow = from.fists[hand].elbow.lerp(end.elbow, shoulder);
        own.along = mix(from.fists[hand].along, end.along, shoulder);
        let mut fists = from.fists;
        fists[hand] = own;
        fists[1 - hand] = fists[1 - hand].towards(Self::cover(1 - hand), chest);
        Self {
            fists,
            turn: [
                mix(from.turn[0], 0.55 * turn, hips),
                mix(from.turn[1], turn, chest),
            ],
            lean: mix(from.lean, 0.12 + 0.07 * heavy, chest),
            hips: (from.hips).lerp(Vec3::new(0., -0.05 - 0.05 * heavy, -0.012), hips),
            heel: mix(from.heel, [0.20 + 0.35 * heavy, 0.10][hand], hips),
        }
    }

    /// How far the hand has gone by then. It is fastest after three quarters of
    /// the time, and a tenth of its way behind the skin it still has three
    /// quarters of that speed.
    pub fn way(time: f32) -> f32 {
        time.powi(4) * (5. - 4. * time)
    }

    fn cover(hand: usize) -> Fist {
        [
            fist([-0.105, -0.285, -0.020], [-0.35, 0.25, -1.], -0.35, 0.05),
            fist([-0.095, -0.345, -0.010], [-0.35, 0.15, -1.], -0.35, 0.10),
        ][hand]
    }
}

fn ease(t: f32) -> f32 {
    let t = t.clamp(0., 1.);
    t * t * (3. - 2. * t)
}

impl Walk {
    /// The middle between his shoulders when he stands upright, which the
    /// places of the fists are measured from.
    pub(crate) fn between_shoulders(&self) -> Vec3 {
        Vec3::Z * (1.409 + 0.956 * self.stature)
    }

    /// His fists have gone this share of the way up, from wherever his arms
    /// are. Both feet stay, and his head follows the other man.
    pub(crate) fn box_with(
        &self,
        frame: &mut Frame,
        it: &Boxing,
        poise: &mut Poise,
        (share, effort, dt): (f32, f32, f32),
    ) {
        if share <= 0. {
            return;
        }
        let h = self.stature;
        let before = frame.joints;
        let own = carried(&before);
        let j = &mut frame.joints;
        let [hips, chest] = it.turn.map(|turn| turn * share);
        self.push_off(j, it.heel * share);
        self.drive(j, it.hips * share, hips, 1.);
        self.bend_spine(j, [chest - hips, it.lean * share, 0.]);
        follow(j, &own);
        let mood = poise.feel(self, frame.time, effort, dt);
        self.heed(frame, poise, &mood, dt);
        let j = &mut frame.joints;
        let chest = j[CHEST].rotation;
        let middle = self.between_shoulders();
        let sway = j[CHEST].point(middle) - middle;
        for i in 0..2 {
            let see = |v: Vec3| if i == 1 { flipped(v) } else { v };
            let (k, s, fist) = (limb(i), side(i), it.fists[i]);
            let [forward, up] = SHRUG;
            let lift = up * fist.along + 0.22 * fist.at.z.clamp(-0.20, 0.30);
            j[k + CLAVICLE] = j[CHEST].child(
                Vec3::Z * (1.362 + 0.92 * h),
                Quat::from_rotation_z(-s * forward * fist.along)
                    * Quat::from_rotation_y(-s * (lift + mood.shoulder())),
            );
            let at = see(middle + fist.own * sway) + fist.at;
            // The elbow goes along with the trunk by half.
            let pole = Quat::IDENTITY.slerp(chest, 0.5) * see(fist.elbow);
            let bones = self.fist_at(seen(i, j[k + CLAVICLE]), at, see(pole), fist.roll);
            let undo = self.arm_bind(0);
            for (n, bone) in bones.into_iter().enumerate() {
                j[k + ARM + n] = seen(i, bone.then(undo));
            }
            for (n, digit) in (digits::all(CLENCHED, bones[2], h).into_iter()).enumerate() {
                j[finger(i, 0) + n] = seen(i, digit.then(undo));
            }
        }
        frame.leave(&before, share);
    }

    /// The heel of the right foot, which is behind him, comes up so far.
    fn push_off(&self, j: &mut [Rigid; JOINTS], by: f32) {
        let [foot, toe] = [FOOT, TOE].map(|n| limb(0) + n);
        let bent = j[foot].rotation.angle_between(j[toe].rotation);
        let by = by.min(TOES - bent).max(0.);
        let ball = Vec3::new(0.087 * side(0), -0.135, self.sole_z + 0.036);
        let turn = Rigid::about(j[foot].point(ball), Quat::from_rotation_z(0.5 * by));
        j[toe] = turn.then(j[toe]);
        j[foot] = (turn.then(j[foot])).child(ball, Quat::from_rotation_x(by));
    }

    /// A right arm whose knuckles are at this place, or as near to it as they
    /// get. The forearm and the hand are one straight piece.
    fn fist_at(&self, collar: Rigid, at: Vec3, pole: Vec3, roll: f32) -> [Rigid; 3] {
        let [shoulder, elbow, wrist] = self.right_arm();
        let axis = (wrist - elbow).normalize();
        let end = wrist + FRONT * axis;
        let from = collar.point(shoulder);
        let most = EASY * (shoulder.distance(elbow) + elbow.distance(end));
        let at = from + (at - from).clamp_length(LEAST, most);
        let [upper, hinge] = self.folded(collar, end, at, pole);
        // The sleeve takes most of the roll, as with a sword.
        let fore = hinge.child(elbow, Quat::from_axis_angle(axis, 0.72 * roll));
        let turned = hinge.child(elbow, Quat::from_axis_angle(axis, roll));
        [upper, fore, turned.child(wrist, straight())]
    }

    /// The first three knuckles of one hand, on the front of the fist, in the
    /// world.
    pub(crate) fn knuckles(&self, frame: &Frame, i: usize) -> [Vec3; 3] {
        let [_, elbow, wrist] = self.right_arm();
        let out = straight().conjugate() * (wrist - elbow).normalize();
        let hand = frame.joint(limb(i) + HAND).then(self.arm_bind(i).undo());
        [3, 2, 1].map(|d| {
            let at = Vec3::from_array(PIVOTS[d][0]) * Vec3::new(-0.001, 0.001, 0.001)
                + Vec3::Z * (0.478 * self.stature)
                + 0.014 * out;
            hand.point(if i == 1 { flipped(at) } else { at })
        })
    }

    /// A blow has turned his trunk and his head by so much, each as a vector
    /// of rotation that he sees.
    pub(crate) fn throw(&self, frame: &mut Frame, [trunk, head]: [Vec3; 2]) {
        if trunk.length_squared() + head.length_squared() < 1e-8 {
            return;
        }
        let h = self.stature;
        let j = &mut frame.joints;
        let mut own = carried(j);
        for (i, z, by) in [
            (WAIST, 0.965 + 0.69 * h, 0.5 * trunk),
            (CHEST, 1.175 + 0.79 * h, 0.5 * trunk),
            (NECK, 1.443 + 0.956 * h, 0.45 * head),
            (HEAD, 1.524 + h, 0.55 * head),
        ] {
            let up = carrier(i).map_or(Quat::IDENTITY, |by| j[by].rotation);
            let turn = Quat::from_scaled_axis(up.conjugate() * by);
            own[i] = Rigid::about(Vec3::Z * z, turn).then(own[i]);
        }
        for i in [WAIST, CHEST] {
            j[i] = j[i - 1].then(own[i]);
        }
        follow(j, &own);
    }
}

fn straight() -> Quat {
    let [aside, bent] = STRAIGHT;
    Quat::from_axis_angle(PALM.normalize(), aside) * Quat::from_axis_angle(ACROSS.normalize(), bent)
}

/// Every joint as the one that carries it sees it.
fn carried(j: &[Rigid; JOINTS]) -> [Rigid; JOINTS] {
    std::array::from_fn(|i| carrier(i).map_or(j[i], |by| j[by].undo().then(j[i])))
}

/// Everything above the chest goes along with it.
fn follow(j: &mut [Rigid; JOINTS], own: &[Rigid; JOINTS]) {
    let legs = [0, 1].map(|i| limb(i) + THIGH..=limb(i) + TOE);
    for i in NECK..JOINTS {
        if let Some(by) = carrier(i).filter(|_| !legs.iter().any(|leg| leg.contains(&i))) {
            j[i] = j[by].then(own[i]);
        }
    }
}

#[cfg(test)]
impl Walk {
    /// Shoulder, elbow and wrist of one arm in the world.
    pub(crate) fn arm_joints(&self, frame: &Frame, i: usize) -> [Vec3; 3] {
        let bones = [ARM, FOREARM, HAND].map(|n| frame.joint(limb(i) + n));
        let undo = self.arm_bind(i).undo();
        let own = self.right_arm();
        std::array::from_fn(|n| {
            let at = if i == 1 { flipped(own[n]) } else { own[n] };
            bones[n].then(undo).point(at)
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::people::tests::level;

    /// Degrees between upper arm and forearm.
    fn elbow([shoulder, elbow, wrist]: [Vec3; 3]) -> f32 {
        (shoulder - elbow).angle_between(wrist - elbow).to_degrees()
    }

    fn posed(walk: &Walk, it: &Boxing) -> Frame {
        let mut frame = walk.sample(0.);
        walk.box_with(&mut frame, it, &mut Poise::default(), (1., 0., 0.));
        frame
    }

    /// The marks that he can reach: a chin, a temple and a belly.
    const MARKS: [Vec3; 3] = [
        Vec3::new(0., -0.80, 0.12),
        Vec3::new(0.05, -0.78, 0.20),
        Vec3::new(0., -0.76, -0.30),
    ];

    #[test]
    fn the_wrist_stays_straight_and_nothing_leaps_on_the_way() {
        for h in [-0.09, 0., 0.105] {
            let walk = level(h);
            let mut worst = [0f32; 3];
            for hand in 0..2 {
                for (aside, heavy) in [(0., 0.), (1., 0.), (0., 1.), (1., 1.)] {
                    for mark in MARKS {
                        let swing = Swing { hand, aside, heavy };
                        let drawn = Boxing::drawn(swing);
                        let mut last: Option<Frame> = None;
                        for n in 0..=60 {
                            let time = n as f32 / 60.;
                            let it = Boxing::struck(drawn, swing, mark, time);
                            let frame = posed(&walk, &it);
                            for i in 0..2 {
                                let arm = walk.arm_joints(&frame, i);
                                let front = walk.knuckles(&frame, i);
                                let row = front[0].midpoint(front[1]);
                                let bent = (arm[2] - arm[1]).angle_between(row - arm[2]);
                                worst[0] = worst[0].max(bent);
                                worst[1] = worst[1].max(elbow(arm));
                            }
                            if let Some(last) = last.replace(frame.clone()) {
                                let turned = |k: usize| {
                                    let [a, b] = [&last, &frame].map(|f| f.joints[k].rotation);
                                    a.angle_between(b)
                                };
                                let most = (0..JOINTS).map(turned).fold(0., f32::max);
                                worst[2] = worst[2].max(most);
                            }
                        }
                    }
                }
            }
            let [bent, open, leap] = worst;
            println!("{h}: wrist {bent:.2} rad, elbow {open:.0} degrees, {leap:.3} rad at once");
            assert!(bent < 0.12, "a bent wrist");
            assert!(open < 165., "the elbow locks");
            assert!(leap < 0.20, "something leaps");
        }
    }

    /// The heel behind him comes up with a heavy blow, and the ball of the
    /// foot stays where it is.
    #[test]
    fn he_pushes_off_with_the_foot_behind_him() {
        let walk = level(0.);
        let swing = Swing {
            hand: 0,
            aside: 0.,
            heavy: 1.,
        };
        let drawn = Boxing::drawn(swing);
        let [before, after] = [0., 1.].map(|time| {
            let frame = posed(&walk, &Boxing::struck(drawn, swing, MARKS[0], time));
            let foot = frame.joint(limb(0) + FOOT);
            let ball = Vec3::new(0.087 * side(0), -0.135, walk.sole_z + 0.036);
            [foot.point(ball), foot.point(ball + Vec3::Y * 0.20)]
        });
        let up = after[1].z - before[1].z;
        println!("the heel comes up by {:.0} mm", 1000. * up);
        assert!((0.05..0.15).contains(&up));
        assert!(after[0].distance(before[0]) < 0.002);
    }

    /// Both forearms are up before his face, close to each other but not in
    /// each other, and no joint is bent further than is comfortable.
    #[test]
    fn his_forearms_cover_his_face() {
        for h in [-0.09, 0., 0.105] {
            let walk = level(h);
            let frame = posed(&walk, &Boxing::BLOCK);
            let arms = [0, 1].map(|i| walk.arm_joints(&frame, i));
            let head = frame.joint(HEAD).point(Vec3::Z * (1.60 + h)) - frame.root;
            let gap = |n: usize| arms[0][n].distance(arms[1][n]);
            println!(
                "{h}: elbows {:.0} and {:.0} degrees, {:.2} m apart, wrists {:.2} m, \
                 {:.2?} and {:.2?}, his face {head:.2}",
                elbow(arms[0]),
                elbow(arms[1]),
                gap(1),
                gap(2),
                arms[0][2] - frame.root,
                arms[1][2] - frame.root,
            );
            for arm in arms {
                assert!((35. ..75.).contains(&elbow(arm)));
                assert!((arm[2] - frame.root).z > head.z - 0.16);
            }
            assert!((0.09..0.20).contains(&gap(2)) && gap(1) < 0.34);
        }
    }

    #[test]
    fn the_guard_is_that_of_a_man_who_stands_upright() {
        for h in [-0.09, 0., 0.105] {
            let walk = level(h);
            let frame = posed(&walk, &Boxing::GUARD);
            for i in 0..2 {
                let arm = walk.arm_joints(&frame, i);
                let front = walk.knuckles(&frame, i)[0] - frame.root;
                println!(
                    "{h} hand {i}: elbow {:.0} degrees, fist {front:.2}",
                    elbow(arm)
                );
                assert!((50. ..100.).contains(&elbow(arm)));
            }
        }
    }
}
