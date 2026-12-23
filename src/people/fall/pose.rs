//! Between the drawn skeleton and the solid segments. The fitter's arm
//! splay, the eyes and the fingers are not part of the solid body.
use super::super::{Frame, Rigid, Walk, digits, lids, skeleton::*, stride::side};
use super::{body::PARTS, tone::Show};
use glam::{Quat, Vec3};

const DIGITS: usize = 15;

#[derive(Clone)]
pub(super) struct Skin {
    start: Frame,
    splay: [Rigid; 2],
    /// Bend of each finger joint in the first pose, slack and spread.
    held: [[Quat; DIGITS]; 2],
    slack: [[Quat; DIGITS]; 2],
    spread: [[Quat; DIGITS]; 2],
    knuckle: [[Vec3; DIGITS]; 2],
    eye: [Vec3; 2],
    gaze: [Quat; 2],
    /// Belly and lower ribs against the chest.
    breath: Rigid,
}

fn inverse(r: Rigid) -> Rigid {
    let q = r.rotation.conjugate();
    Rigid {
        rotation: q,
        offset: q * -r.offset,
    }
}

/// Finger joint rotations, each relative to the joint before it.
fn bends(j: &[Rigid; JOINTS], n: usize, undo: Rigid) -> [Quat; DIGITS] {
    let hand = j[limb(n) + HAND].then(undo).rotation;
    std::array::from_fn(|k| {
        let own = j[finger(n, 0) + k].then(undo).rotation;
        let parent = if k % 3 == 0 {
            hand
        } else {
            j[finger(n, 0) + k - 1].then(undo).rotation
        };
        (parent.conjugate() * own).normalize()
    })
}

impl Skin {
    pub fn new(walk: &Walk, start: &Frame) -> Self {
        let splay = [walk.arm_bind(0), walk.arm_bind(1)];
        let sample = |strength: f32| -> [[Quat; DIGITS]; 2] {
            let mut j = [Rigid::ID; JOINTS];
            for n in 0..2 {
                digits::close(&mut j, n, walk.stature, [strength; 5]);
            }
            std::array::from_fn(|n| bends(&j, n, Rigid::ID))
        };
        let head = start.joints[HEAD].rotation.conjugate();
        Self {
            start: start.clone(),
            splay,
            held: std::array::from_fn(|n| bends(&start.joints, n, inverse(splay[n]))),
            slack: sample(1.05),
            spread: sample(-0.86),
            knuckle: std::array::from_fn(|n| {
                std::array::from_fn(|k| {
                    Vec3::from_array(digits::PIVOTS[k / 3][k % 3])
                        * Vec3::new(0.001 * side(n), 0.001, 0.001)
                        + Vec3::Z * (0.478 * walk.stature)
                })
            }),
            eye: [0, 1].map(|n| walk.eye(n)),
            gaze: [0, 1].map(|n| (head * start.joints[EYE + n].rotation).normalize()),
            breath: inverse(start.joints[CHEST]).then(start.joints[BREATH]),
        }
    }

    pub fn start(&self) -> &Frame {
        &self.start
    }

    pub fn root(&self) -> Vec3 {
        self.start.root
    }

    pub fn yaw(&self) -> Quat {
        self.start.facing.unwrap_or(Quat::IDENTITY)
    }

    /// The same man, with his clock this much further on.
    pub fn later(&self, time: f32) -> Self {
        let mut skin = self.clone();
        skin.start.time += time;
        skin
    }

    /// Solid segments of a drawn frame, about the root of the first.
    pub fn solids(&self, frame: &Frame) -> [Rigid; PARTS] {
        let facing = frame.facing.unwrap_or(Quat::IDENTITY);
        std::array::from_fn(|i| {
            let mut j = frame.joints[i];
            for n in 0..2 {
                if (limb(n) + ARM..=limb(n) + HAND).contains(&i) {
                    j = j.then(inverse(self.splay[n]));
                }
            }
            Rigid {
                rotation: (facing * j.rotation).normalize(),
                offset: facing * j.offset + frame.root - self.start.root,
            }
        })
    }

    /// Hand the solid segments back to the drawn skeleton. `base` is the
    /// actor's own origin and heading, about the root of the first pose.
    pub fn frame(&self, place: &[Rigid; PARTS], time: f32, base: Rigid, show: Show) -> Frame {
        let mut frame = self.start.clone();
        frame.time += time;
        frame.root += base.offset;
        if frame.facing.is_some() {
            frame.facing = Some(base.rotation);
        }
        let back = inverse(base);
        let j = &mut frame.joints;
        for i in 0..PARTS {
            let at = back.then(place[i]);
            j[i] = Rigid {
                rotation: at.rotation.normalize(),
                offset: at.offset,
            };
        }
        j[BREATH] = j[CHEST].then(self.breath);
        for n in 0..2 {
            // The eyes lose their mark with the senses.
            let gaze = Quat::IDENTITY.slerp(self.gaze[n], show.awake);
            j[EYE + n] = j[HEAD].child(self.eye[n], gaze);
            let k = limb(n);
            let hand = j[k + HAND];
            let mut parent = hand;
            for i in 0..DIGITS {
                if i % 3 == 0 {
                    parent = hand;
                }
                let slack = self.slack[n][i].slerp(self.spread[n][i], show.open[n]);
                let bend = slack.slerp(self.held[n][i], show.grasp[n]);
                parent = parent.child(self.knuckle[n][i], bend);
                j[finger(n, 0) + i] = parent.then(self.splay[n]);
            }
            for joint in &mut j[k + ARM..=k + HAND] {
                *joint = joint.then(self.splay[n]);
            }
        }
        // With the senses the lids sink most of the way over the eyes.
        lids::settle(j, self.eye, 0.62 * (1. - show.awake));
        frame
    }
}
