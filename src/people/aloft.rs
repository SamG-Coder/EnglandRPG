//! A torch or a lantern in his left hand. The arm is given by the angles of
//! its joints, so that it is as easy for a tall man as for a short one, and
//! what he holds goes where the hand is. In every hold the wrist is nearly
//! straight.
use super::{
    Frame, Rigid, Walk, carry::mirrored, digits, poise::Spring, ramp, skeleton::*, stride::side,
};
use glam::{Mat4, Quat, Vec3};

/// What he does with that hand.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) enum Grasp {
    /// He carries fire upright beside him, at so many metres a second. The
    /// faster he goes the farther it is from his clothes and his hair.
    Up(f32),
    /// He stretches it out before him through a door, below the lintel, as
    /// fast as that. Before a wall he keeps it close at his side.
    Through(f32),
    Beside,
    /// The same with his sword in the other hand, out of the way of it.
    Guard(f32),
    /// Before his breast, and at the small of his back.
    Before,
    Behind,
    /// Out at his side, on the way between his back and any other hold. So
    /// what he holds goes round his arm and round the sword at his hip.
    Round,
    /// He holds the torch into a fire on the ground.
    Lit,
    /// He presses its head on the ground.
    Out,
    /// He reaches for something that lies on the ground.
    Down,
    /// A lantern hangs from his hand by a level grip.
    Low,
}

/// The left arm in a mirror, in the joints of the sword arm.
const STAND: [f32; 7] = [0.14, 0.16, -0.17, 1.42, -0.13, -0.28, -0.15];
const WALK: [f32; 7] = [0.39, 0.33, -0.15, 1.23, 0., -0.20, -0.14];
const RUN: [f32; 7] = [0.71, 0.75, -0.10, 0.80, 0.25, -0.18, -0.14];
const THROUGH: [f32; 7] = [0.57, 0.10, 0.66, 0.44, 0.11, -0.27, -0.15];
const DASH: [f32; 7] = [0.84, 0.10, 0.75, 0.05, 0.20, -0.15, -0.14];
/// None of the strokes in the tests of the fight comes near it here.
const GUARD: [f32; 7] = [-0.53, 0.56, -0.82, 1.27, 0.45, -0.29, -0.16];
/// A search found these three. The way from one to the next is clear of the
/// sword at his side, of his other arm and of his face.
const BEFORE: [f32; 7] = [0.14, 0.41, 0.76, 1.62, -0.14, -0.48, 0.05];
const BEHIND: [f32; 7] = [-0.37, 1.00, 1.59, 1.82, -1.32, -0.50, 0.06];
const ROUND: [f32; 7] = [-0.76, 1.25, 0.85, 0.05, -1.14, -0.07, -0.11];
/// Metres a second from which he holds it as a walker or as a runner does,
/// and at which he does so altogether.
const WALKS: [f32; 2] = [0.2, 1.1];
const RUNS: [f32; 2] = [2.2, 3.6];

/// How he bends down as far as he can: his hips go back and down, and
/// pelvis, waist and chest bend forward. Neck and head go less far.
const HIPS: Vec3 = Vec3::new(0., 0.12, -0.40);
const BENDS: [f32; 5] = [0.55, 0.30, 0.35, -0.12, -0.20];

impl Grasp {
    /// The joints of the arm, how much of the swing of a walking arm is left
    /// in it, and how far he bends down for it.
    fn pose(self) -> ([f32; 7], f32, f32) {
        match self {
            Self::Up(speed) => {
                let walks = between(STAND, WALK, ramp(WALKS[0], WALKS[1], speed));
                (between(walks, RUN, ramp(RUNS[0], RUNS[1], speed)), 0.16, 0.)
            }
            Self::Through(speed) => {
                let runs = ramp(RUNS[0], RUNS[1], speed);
                (between(THROUGH, DASH, runs), 0.16, 0.)
            }
            Self::Beside => ([-0.27, 0.10, -0.89, 1.60, -0.08, -0.42, -0.16], 0.16, 0.),
            Self::Guard(speed) => {
                let runs = ramp(RUNS[0], RUNS[1], speed);
                (between(GUARD, RUN, runs), 0.16 * runs, 0.)
            }
            Self::Before => (BEFORE, 0., 0.),
            Self::Behind => (BEHIND, 0., 0.),
            Self::Round => (ROUND, 0., 0.),
            Self::Lit => ([0.56, 0.10, 0.47, 0.22, -0.23, -0.12, -0.12], 0., 0.45),
            Self::Out => ([0.62, 0.39, 0.48, 0.05, -0.43, -0.12, -0.13], 0., 0.75),
            Self::Down => ([1.14, 0.15, 0.35, 0.22, 0.17, -0.30, -0.15], 0., 1.12),
            Self::Low => ([0.07, 0.14, 0.30, 0.15, -0.25, -0.21, -0.145], 0.35, 0.),
        }
    }
}

fn between(a: [f32; 7], b: [f32; 7], t: f32) -> [f32; 7] {
    std::array::from_fn(|i| a[i] + (b[i] - a[i]) * t)
}

/// How quickly the arm and the back get there, and how they settle. He pulls
/// it away from a wall faster.
const PACE: [f32; 2] = [7., 6.];
const AWAY: f32 = 10.;
const SETTLE: f32 = 0.93;
/// Radians, and shares of the arm and of a bow, that count as there.
const THERE: f32 = 0.06;
/// The same for a hold that he only passes.
const ABOUT: f32 = 0.30;

/// A torch at his belt stands so far beside the upright line through his
/// trunk, with the place of the hand at this height, and its end stays so
/// far below the top of his shoulders.
const BESIDE: f32 = 0.195;
const BELT: f32 = 0.895;
const UNDER: f32 = 0.13;

/// The arm on its way from one hold to the next. He can change his mind at
/// any time.
#[derive(Clone, Copy, Default)]
pub(crate) struct LeftArm {
    /// Its joints, the swing that is left, and how much of the arm does this
    /// at all. The rest goes on walking.
    arm: Option<Spring<9>>,
    deep: Option<Spring<1>>,
}

impl LeftArm {
    /// An arm that has been in this hold for a while.
    pub fn settled(hold: Option<Grasp>) -> Self {
        let mut it = Self::default();
        if let Some(hold) = hold {
            it.aim(Some(hold), 0.);
            it.aim(Some(hold), 1e3);
        }
        it
    }

    /// Go on towards a hold, or let the arm hang again.
    pub fn aim(&mut self, hold: Option<Grasp>, dt: f32) {
        let goal = |(joints, swing, _): ([f32; 7], f32, f32), share: f32| {
            let mut all = [0.; 9];
            all[..7].copy_from_slice(&joints);
            (all[7], all[8]) = (swing, share);
            all
        };
        let pace = match hold {
            Some(Grasp::Through(_) | Grasp::Beside) => AWAY,
            _ => PACE[0],
        };
        let follow = |from: Option<Spring<9>>, to| Spring::follow(from, to, pace, SETTLE, dt);
        let deep = hold.map_or(0., |hold| hold.pose().2);
        self.arm = match (hold, self.arm) {
            (Some(hold), None) => Some(follow(None, goal(hold.pose(), 0.))),
            (Some(hold), arm) => Some(follow(arm, goal(hold.pose(), 1.))),
            (None, Some(arm)) => {
                let mut rest = arm.at;
                rest[8] = 0.;
                Some(follow(Some(arm), rest)).filter(|arm| arm.at[8] > 0.004)
            }
            (None, None) => None,
        };
        let from = self.deep.or_else(|| Some(Spring::still([0.])));
        self.deep = Some(Spring::follow(from, [deep], PACE[1], SETTLE, dt));
    }

    /// Whether his hand is where this hold wants it.
    pub fn near(&self, hold: Grasp) -> bool {
        self.within(hold, THERE)
    }

    /// Whether it is so near to this hold that it can go on to the next one.
    pub fn about(&self, hold: Grasp) -> bool {
        self.within(hold, ABOUT)
    }

    fn within(&self, hold: Grasp, room: f32) -> bool {
        let (joints, _, deep) = hold.pose();
        self.arm.is_some_and(|arm| {
            let off = |(a, b): (&f32, f32)| (a - b).abs() < room;
            arm.at[..7].iter().zip(joints).all(off) && 1. - arm.at[8] < room
        }) && (self.deep() - deep).abs() < room
    }

    fn deep(&self) -> f32 {
        self.deep.map_or(0., |deep| deep.at[0].max(0.))
    }
}

impl Walk {
    /// Raise his left arm out of the pose that the walk gave him. Returns
    /// where the shaft in this hand is in the world. It points along Z.
    pub(crate) fn raise(&self, frame: &mut Frame, arm: &LeftArm) -> Mat4 {
        let Some(state) = arm.arm else {
            return Mat4::ZERO;
        };
        self.stoop(&mut frame.joints, arm.deep());
        let (joints, swing, share) = (&state.at[..7], state.at[7], state.at[8]);
        let share = share.clamp(0., 1.);

        let arm = limb(1);
        let moved: [usize; 18] = std::array::from_fn(|k| match k {
            0..3 => arm + ARM + k,
            _ => finger(1, 0) + k - 3,
        });
        let j = &mut frame.joints;
        let by = moved.map(|k| carrier(k).expect("an arm hangs on something"));
        let own: [Rigid; 18] = std::array::from_fn(|k| j[by[k]].undo().then(j[moved[k]]));

        // How far forward the walk alone swings this arm.
        let undo = self.arm_bind(0);
        let hang = undo.rotation.conjugate() * Vec3::NEG_Z;
        let down = mirrored(own[0]).rotation * hang;
        let mut angle: [f32; 7] = std::array::from_fn(|i| joints[i]);
        angle[0] += swing * (-down.y).atan2(-down.z);

        let chain = self.chain(mirrored(j[arm + CLAVICLE]), [0.; 2]);
        let reach = chain.pose(angle);
        let digits = digits::round(reach.hand, self.stature);
        let whole = [reach.upper, reach.fore, reach.hand].into_iter();
        let mut held = [Rigid::ID; 18];
        for (to, joint) in held.iter_mut().zip(whole.chain(digits)) {
            *to = mirrored(joint.then(undo));
        }

        // The hand closes on its way there.
        let shut = ramp(0.4, 1., share);
        let collar = j[arm + CLAVICLE];
        for k in 0..18 {
            let up = moved.iter().position(|&i| i == by[k]);
            let goal = up.map_or(collar, |i| held[i]).undo().then(held[k]);
            let share = if k < 3 { share } else { shut };
            j[moved[k]] = j[by[k]].then(own[k].between(goal, share));
        }
        let shaft = mirrored(undo.undo().then(digits::shaft(self.stature)));
        frame.placement(false) * frame.joints[arm + HAND].then(shaft).matrix()
    }

    /// Between his head and his shoulders in the world.
    pub(crate) fn throat(&self, frame: &Frame) -> Vec3 {
        let at = Vec3::new(0., -0.01, 1.52 + self.stature);
        (frame.placement(false)).transform_point3(frame.joints[NECK].point(at))
    }

    /// Where a torch stands at his belt so that his trunk hides it from this
    /// place.
    pub(crate) fn out_of_sight(&self, frame: &Frame, from: Vec3) -> Mat4 {
        let turn = frame.facing.unwrap_or(Quat::IDENTITY);
        let way = turn.conjugate() * (from - frame.root);
        let far = way.truncate();
        let away = -far.normalize_or(glam::Vec2::Y) * BESIDE;
        // The steeper somebody looks down, the lower it has to be.
        let over = (way.z - 1.45 - self.stature) / far.length().max(0.3);
        let up = BELT + 0.6 * self.stature - UNDER * over.clamp(0., 2.4);
        Mat4::from_rotation_translation(turn, frame.root + turn * away.extend(up))
    }

    /// He bends down, with both feet where they are. His head stays up.
    fn stoop(&self, j: &mut [Rigid; JOINTS], deep: f32) {
        if deep <= 1e-4 {
            return;
        }
        let h = self.stature;
        let mut own: [Rigid; JOINTS] =
            std::array::from_fn(|i| carrier(i).map_or(j[i], |by| j[by].undo().then(j[i])));
        let bend =
            |z: f32, i: usize| Rigid::about(Vec3::Z * z, Quat::from_rotation_x(BENDS[i] * deep));
        let mut pelvis = bend(j[PELVIS].point(Vec3::Z * (0.876 + 0.696 * h)).z, 0);
        pelvis.offset += HIPS * deep;
        j[PELVIS] = pelvis.then(j[PELVIS]);
        for (i, z) in [
            (WAIST, 0.965 + 0.69 * h),
            (CHEST, 1.175 + 0.79 * h),
            (NECK, 1.443 + 0.956 * h),
            (HEAD, 1.524 + h),
        ] {
            own[i] = bend(z, i).then(own[i]);
        }
        let leg = |i: usize| {
            let of = |k: usize| (k + THIGH..=k + TOE).contains(&i);
            of(limb(0)) || of(limb(1))
        };
        for i in WAIST..JOINTS {
            if let Some(by) = carrier(i).filter(|_| !leg(i)) {
                j[i] = j[by].then(own[i]);
            }
        }
        for i in [0, 1] {
            Leg::new(side(i), h).solve(j[PELVIS], &mut j[limb(i)..]);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::people::{sword, tests::level};

    const ALL: [Grasp; 16] = [
        Grasp::Up(0.),
        Grasp::Up(0.7),
        Grasp::Up(1.85),
        Grasp::Up(4.),
        Grasp::Through(1.85),
        Grasp::Through(4.),
        Grasp::Beside,
        Grasp::Guard(0.),
        Grasp::Guard(3.),
        Grasp::Before,
        Grasp::Behind,
        Grasp::Round,
        Grasp::Lit,
        Grasp::Out,
        Grasp::Down,
        Grasp::Low,
    ];
    /// Both angles of a straight wrist, see `sword`.
    const STRAIGHT: [f32; 2] = [sword::STRAIGHT, -0.15];

    fn settled(hold: Grasp) -> LeftArm {
        let arm = LeftArm::settled(Some(hold));
        assert!(arm.near(hold), "{hold:?}");
        arm
    }

    /// A place in the world as he sees it: to his left, ahead and up.
    fn seen(frame: &Frame, at: Vec3) -> Vec3 {
        let home = frame.placement(false).inverse().transform_point3(at);
        Vec3::new(home.x, -home.y, home.z)
    }

    #[test]
    fn the_wrist_is_nearly_straight_in_every_hold() {
        for hold in ALL {
            let joints = hold.pose().0;
            let off = [5, 6].map(|i| (joints[i] - STRAIGHT[i - 5]).to_degrees());
            println!("{hold:?}: {:.0} and {:.0} degrees", off[0], off[1]);
            assert!(off.iter().all(|off| off.abs() < 15.), "{hold:?} {off:?}");
            assert!(joints[4].abs() < 1.35 && (0.04..2.).contains(&joints[3]));
        }
    }

    #[test]
    fn the_shaft_lies_in_his_palm_and_his_thumb_lies_over_two_fingers() {
        for h in [-0.09, 0., 0.105] {
            let bones = digits::round(Rigid::ID, h);
            let shaft = digits::shaft(h);
            let lift = Vec3::Z * (0.478 * h);
            let line = [-0.05, 0.05].map(|z| shaft.point(Vec3::Z * z));
            // The middle line of each bone, from knuckle to knuckle.
            let bone = |d: usize, k: usize| {
                let p = digits::PIVOTS[d].map(Vec3::from_array);
                let ends = if k < 2 {
                    [p[k], p[k + 1]]
                } else {
                    [p[2], p[2] + (p[2] - p[1]) * 0.7]
                };
                ends.map(|p| bones[3 * d + k].point(p * Vec3::new(-1., 1., 1.) * 0.001 + lift))
            };
            let apart = |a: [Vec3; 2], b: [Vec3; 2]| {
                let [p, q] = sword::nearest(a, b);
                1000. * p.distance(q)
            };
            for d in 0..4 {
                for k in [1, 2] {
                    let far = apart(bone(d, k), line);
                    println!("{h:+.3} finger {d} bone {k}: {far:.1} mm from the axis");
                    assert!((15.0..26.).contains(&far), "{far}");
                }
            }
            for d in [2, 3] {
                let near = (1..3).map(|k| apart(bone(4, 2), bone(d, k)));
                let near = near.fold(f32::MAX, f32::min);
                println!("{h:+.3} thumb: {near:.1} mm from finger {d}");
                assert!(near < 23., "{near}");
            }
            // It goes slanted through the hand, from the heel of the palm to
            // the first joint of the index finger.
            let across = digits::ACROSS.normalize();
            let slant = shaft.rotation.mul_vec3(Vec3::Z).angle_between(across);
            assert!((12.0..22.).contains(&slant.to_degrees()), "{slant}");
        }
    }

    #[test]
    fn he_holds_it_where_it_lights_his_way_and_does_not_blind_him() {
        for h in [-0.09, 0., 0.105] {
            let walk = level(h);
            let eye = 1.60 + h;
            for (name, speed, side) in [
                ("stands", 0., 0.36..0.54),
                ("walks", 1.85, 0.40..0.62),
                ("runs", 4., 0.58..0.85),
            ] {
                let arm = settled(Grasp::Up(speed));
                let mut all = [Vec3::INFINITY, Vec3::NEG_INFINITY];
                for i in 0..40 {
                    let mut frame = walk.sample(i as f32 * 0.05);
                    let before = frame.clone();
                    let torch = walk.raise(&mut frame, &arm);
                    let fire = torch.transform_point3(Vec3::Z * 0.55);
                    let at = seen(&frame, fire) - Vec3::Z * eye;
                    all = [all[0].min(at), all[1].max(at)];
                    assert!(side.contains(&at.x) && at.y > 0.25, "{name} {at}");
                    assert!((0.06..0.45).contains(&at.z), "{name} {at}");
                    assert!(torch.z_axis.z > 0.93, "{name} {torch}");
                    let j = &frame.joints[limb(1)..];
                    let elbow = Vec3::new(0.220, 0.016, 1.111 + 0.674 * h);
                    let elbow = j[ARM].point(elbow);
                    if speed == 0. {
                        // From his side to the inside of his elbow.
                        assert!((0.24..0.30).contains(&elbow.x), "{elbow}");
                        assert!((-0.12..0.06).contains(&elbow.y), "{elbow}");
                    }
                    // Nothing else moves, and no joint comes apart.
                    for k in 0..JOINTS {
                        let moved = (limb(1) + ARM..=limb(1) + HAND).contains(&k)
                            || (finger(1, 0)..finger(1, 0) + 15).contains(&k);
                        assert!(moved || frame.joints[k] == before.joints[k]);
                    }
                    let shoulder = Vec3::new(0.204, 0.019, 1.409 + 0.956 * h);
                    let apart = j[CLAVICLE].point(shoulder).distance(j[ARM].point(shoulder));
                    assert!(apart < 1e-4, "the shoulder is {apart} apart");
                }
                println!("{h:+.3} {name}: fire {:.2} to {:.2}", all[0], all[1]);
            }
        }
    }

    #[test]
    fn the_grip_of_a_lantern_lies_level_beside_his_leg() {
        for h in [-0.09, 0., 0.105] {
            let walk = level(h);
            let mut frame = walk.sample(0.);
            let grip = walk.raise(&mut frame, &settled(Grasp::Low));
            let at = seen(&frame, grip.w_axis.truncate()) + Vec3::Z * frame.root.z;
            println!("{h:+.3} hand {at:.2}, grip {:.2}", grip.z_axis.truncate());
            assert!((0.27..0.36).contains(&at.x) && (0.05..0.30).contains(&at.y));
            assert!((0.68..0.90).contains(&at.z) && grip.z_axis.z.abs() < 0.15);
        }
    }

    #[test]
    fn he_reaches_the_fire_and_the_ground_with_both_feet_still() {
        for h in [-0.09, 0., 0.105] {
            let walk = level(h);
            for (hold, along, ahead, up) in [
                (Grasp::Lit, 0.48, 0.70..0.86, 0.40..0.64),
                (Grasp::Out, 0.557, 0.45..0.70, -0.06..0.12),
                (Grasp::Down, 0., 0.28..0.44, 0.0..0.12),
            ] {
                let mut frame = walk.sample(0.);
                let before = frame.clone();
                let torch = walk.raise(&mut frame, &settled(hold));
                let at = seen(&frame, torch.transform_point3(Vec3::Z * along));
                let at = at + Vec3::Z * frame.root.z;
                println!("{h:+.3} {hold:?}: {at:.2}");
                assert!(ahead.contains(&at.y) && up.contains(&at.z), "{hold:?} {at}");
                for i in [0, 1] {
                    let k = limb(i);
                    assert_eq!(frame.joints[k + FOOT], before.joints[k + FOOT]);
                    let leg = Leg::new(side(i), h);
                    let apart = [
                        (PELVIS, k + THIGH, leg.hip),
                        (k + THIGH, k + SHIN, leg.knee),
                    ];
                    for (a, b, at) in apart {
                        let [a, b] = [a, b].map(|i| frame.joints[i].point(at));
                        assert!(a.distance(b) < 1e-4, "{hold:?} comes apart");
                    }
                }
            }
        }
    }

    #[test]
    fn the_arm_goes_from_one_hold_to_the_next_without_a_jump() {
        let walk = level(0.03);
        let start = walk.sample(0.);
        let holds = [
            Some(Grasp::Before),
            Some(Grasp::Up(0.)),
            Some(Grasp::Up(4.)),
            Some(Grasp::Out),
            // He changes his mind on the way down.
            Some(Grasp::Up(1.85)),
            Some(Grasp::Lit),
            Some(Grasp::Through(1.85)),
            Some(Grasp::Beside),
            Some(Grasp::Guard(0.)),
            Some(Grasp::Up(0.)),
            Some(Grasp::Round),
            Some(Grasp::Behind),
            Some(Grasp::Round),
            None,
            Some(Grasp::Down),
            Some(Grasp::Up(0.)),
            Some(Grasp::Before),
            None,
        ];
        let mut arm = LeftArm::default();
        let (mut last, mut hand) = (start.clone(), None::<Vec3>);
        for (i, hold) in holds.into_iter().enumerate() {
            let steps = if i == 3 { 25 } else { 150 };
            for _ in 0..steps {
                arm.aim(hold, 1. / 120.);
                let mut frame = start.clone();
                let torch = walk.raise(&mut frame, &arm);
                for (k, (a, b)) in last.joints.iter().zip(&frame.joints).enumerate() {
                    let turn = a.rotation.angle_between(b.rotation);
                    // A hand opens faster than an arm moves.
                    let most = if k < finger(0, 0) { 0.10 } else { 0.20 };
                    assert!(turn < most, "joint {k} jumps {turn} towards {hold:?}");
                }
                if arm.arm.is_some() {
                    let at = torch.w_axis.truncate();
                    let far = hand.replace(at).map_or(0., |was| was.distance(at));
                    assert!(far < 0.04, "the hand jumps {far} towards {hold:?}");
                } else {
                    hand = None;
                }
                last = frame;
            }
            assert_eq!(arm.arm.is_some(), hold.is_some() || steps < 100, "{hold:?}");
        }
        for (a, b) in last.joints.iter().zip(&start.joints) {
            assert!(a.offset.distance(b.offset) < 1e-3);
        }
    }

    #[test]
    fn the_arm_goes_the_same_way_at_any_frame_rate() {
        let after = |hz: usize| {
            let mut arm = LeftArm::default();
            let mut all = vec![];
            for hold in [Grasp::Before, Grasp::Up(1.85), Grasp::Out, Grasp::Up(0.)] {
                for i in 1..=hz / 2 {
                    arm.aim(Some(hold), 1. / hz as f32);
                    if i % (hz / 6) == 0 {
                        all.push((arm.arm.unwrap().at, arm.deep()));
                    }
                }
            }
            all
        };
        let best = after(600);
        for hz in [30, 60, 144] {
            for ((a, deep), (b, down)) in after(hz).iter().zip(&best) {
                // The first picture of all only takes up the arm.
                let late = 1.3 * PACE[0] / hz as f32;
                let off = a.iter().zip(b).map(|(a, b)| (a - b).abs());
                assert!(off.fold(0., f32::max) < late && (deep - down).abs() < 0.01);
            }
        }
    }
}
