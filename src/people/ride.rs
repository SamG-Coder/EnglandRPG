//! A man on a horse: how he gets on from the left, sits, goes with him, and
//! gets down the same way back. The saddle says where his hips, his hands and
//! his feet belong. What sways and comes late in him has a clock of its own
//! in even steps, so he does the same at every frame rate.
use super::{
    Frame, Press, Rigid, Walk,
    carry::seen,
    cloth::Saddle,
    skeleton::*,
    stride::side,
    work::{Grip, Hand, Trunk, facing, part},
};
use crate::beasts::{Build, TRUNK};
use glam::{Quat, Vec2, Vec3};

mod mount;
mod sway;
use mount::Stage;
use sway::Sway;

/// Seconds to get up, and to get down again.
pub(crate) const UP: f32 = 2.6;
pub(crate) const DOWN: f32 = 2.4;

/// How high the horse is on whom all this was measured. On another one it goes
/// by his size.
const MEASURED: f32 = 1.28;
/// Where his feet are before he gets up, as the horse sees it, and where he
/// looks: half way between the saddle and the head.
const STANDS: Vec3 = Vec3::new(0.66, 0.04, 0.);
const LOOKS: Vec3 = Vec3::new(-0.766, -0.643, 0.);

/// From the seat up to the middle between his hip joints.
const SEATED: f32 = 0.10;
/// How far pelvis, waist and chest lean forward in the saddle, in radians.
const SITS: [f32; 3] = [-0.08, 0.07, 0.13];
/// His shoulders come forward by so much with the reins in his hands.
const COMES: f32 = 0.19;
/// From a hip joint to the ankle: the way out, back and up, and how much of
/// the straight leg that is.
const LEG: Vec3 = Vec3::new(0.317, -0.150, -0.946);
const LONG: f32 = 0.945;
/// How far out a knee and the toes look, in radians.
const KNEES: f32 = 1.0;
const TOES: f32 = 0.40;
/// Where the reins go through his fists, from the middle between them, and
/// the way that they run up there.
const REIN: Vec3 = Vec3::new(0.033, 0.006, -0.012);
const RUNS: Vec3 = Vec3::new(0., -0.96, -0.20);
/// Where an elbow would like to be, as the right shoulder sees it.
const ELBOW: Vec3 = Vec3::new(-0.30, 0.90, -0.3);

pub(crate) struct Rider {
    sway: Sway,
    /// Where each foot wants its stirrup and how it is turned there, and how
    /// much of that holds.
    irons: [(Rigid, f32); 2],
}

impl Rider {
    /// They go on in a place whose measures lie so far from these.
    pub(crate) fn shift(&mut self, by: Vec3) {
        self.sway.shift(by);
    }
}

/// Which way a horse looks, without his ups and downs.
fn heading(facing: Quat) -> Quat {
    let ahead = facing * Vec3::NEG_Y;
    Quat::from_rotation_z(ahead.x.atan2(-ahead.y))
}

/// Which way somebody is turned.
fn yaw(turn: Quat) -> f32 {
    let ahead = turn * Vec3::NEG_Y;
    ahead.x.atan2(-ahead.y)
}

fn tilt(z: f32, bend: f32, lean: f32) -> Rigid {
    let turn = Quat::from_rotation_x(bend) * Quat::from_rotation_y(lean);
    Rigid::about(Vec3::Z * z, turn)
}

impl Rider {
    pub(crate) fn new() -> Self {
        Self {
            sway: Sway::default(),
            irons: [(Rigid::ID, 0.); 2],
        }
    }

    /// Beside a horse who stands there with this bearing: where a man's feet
    /// are before he gets up, and the way that he looks.
    pub(crate) fn place(build: &Build, at: Vec2, bearing: f32) -> [Vec2; 2] {
        let turn = Quat::from_rotation_z(bearing);
        let size = build.withers / MEASURED;
        [
            at + (turn * (STANDS * size)).truncate(),
            (turn * LOOKS).truncate().normalize(),
        ]
    }

    /// The frame comes in as he stands beside the horse, and goes out with
    /// him on the way up, or on the horse when `up` is one.
    pub(crate) fn pose(
        &mut self,
        walk: &Walk,
        frame: &mut Frame,
        build: &Build,
        horse: &Frame,
        up: f32,
        dt: f32,
    ) {
        let up = up.clamp(0., 1.);
        let trunk = Build::carries(horse, TRUNK);
        let turn = heading(horse.facing.unwrap_or(Quat::IDENTITY));
        let [seat, reins] = ["seat", "hands"].map(|name| build.rest(name).unwrap_or_default());
        let size = build.withers / MEASURED;
        // Under him on the ground, as far as the horse is level.
        let home = Rigid {
            rotation: turn,
            offset: horse.root + turn * seat.with_z(0.),
        };
        let saddle = home.undo().then(trunk);
        let hips = trunk.point(seat + Vec3::Z * SEATED);
        self.sway.follow(hips, turn, dt);
        self.irons = [(Rigid::ID, 0.); 2];
        if up <= 0. {
            return;
        }

        let h = walk.stature;
        let stood = Rigid {
            rotation: frame.facing.unwrap_or(Quat::IDENTITY),
            offset: frame.root,
        };
        let own: [Rigid; JOINTS] = std::array::from_fn(|i| {
            let j = &frame.joints;
            carrier(i).map_or(j[i], |by| j[by].undo().then(j[i]))
        });
        // From here on everything is as his place on the horse sees it.
        let into = home.undo().then(stood);
        let stands = frame.joints.map(|joint| into.then(joint));
        let mut stage = Stage {
            walk,
            legs: [0, 1].map(|i| Leg::new(side(i), h)),
            stands: &stands,
            own,
            saddle,
            size,
            seat,
            reins,
            turned: yaw(into.rotation),
            up,
        };
        let sways = self.sway.now();
        let mut j = stands;
        stage.collars();
        stage.trunk(&mut j, sways);
        stage.head(&mut j);
        let own = stage.own;
        let legs = [0, 1].map(|i| limb(i) + THIGH..=limb(i) + TOE);
        for i in NECK..JOINTS {
            if let Some(by) = carrier(i).filter(|_| !legs.iter().any(|leg| leg.contains(&i))) {
                j[i] = j[by].then(own[i]);
            }
        }
        self.irons = stage.feet(&mut j);

        // He is put where he is now, and every joint stays where it is.
        let glide = part(0.15, 0.95, up);
        let base = Rigid {
            rotation: Quat::from_rotation_z(stage.turned * (1. - glide)),
            offset: into.offset * (1. - glide),
        };
        let back = base.undo();
        frame.joints = j.map(|joint| back.then(joint));
        let base = home.then(base);
        frame.root = base.offset;
        frame.facing = Some(base.rotation);
        frame.press = Some(Press::Saddle(Saddle {
            place: back.then(saddle),
            size,
        }));
        stage.hands(frame, home);
    }

    /// Take the stirrups of the frame of the horse to his feet. They hang
    /// still again when he is off.
    pub(crate) fn irons(&self, build: &Build, horse: &mut Frame) {
        for (i, (foot, share)) in self.irons.iter().enumerate() {
            if *share > 0. {
                build.stirrup(horse, i == 1, *foot, *share);
            }
        }
    }
}

#[cfg(test)]
mod tests;
