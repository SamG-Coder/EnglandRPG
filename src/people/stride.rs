//! Contact intervals include a double-support phase. Roll about the
//! planted heel or forefoot and only interpolate an ankle while airborne.
use super::{Rigid, ramp};
use anyhow::{Result, ensure};
use glam::{Mat3, Quat, Vec3};
use serde::Deserialize;
use std::{
    f32::consts::PI,
    sync::atomic::{AtomicU32, Ordering::Relaxed},
};

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Contact {
    leg: usize,
    time: f32,
    translation: [f32; 3],
    basis: [[f32; 3]; 3],
    /// Radians the toes point to his left, about the middle of the sole.
    #[serde(default)]
    turn: f32,
    #[serde(default)]
    heel: [f32; 4],
    #[serde(default)]
    push: [f32; 4],
}

impl Contact {
    fn pose(&self) -> Rigid {
        let middle = Vec3::new(0.087 * side(self.leg), 0.010, 0.);
        Rigid {
            offset: self.translation.into(),
            rotation: Quat::from_mat3(&Mat3::from_cols_array_2d(&self.basis)).normalize(),
        }
        .child(middle, Quat::from_rotation_z(self.turn))
    }

    /// A plane that can carry a foot, and a foot that points ahead.
    fn is_sound(&self) -> bool {
        let mat = Mat3::from_cols_array_2d(&self.basis);
        let metric = mat.transpose() * mat;
        mat.is_finite()
            && mat.determinant() > 0.999
            && mat.z_axis.z > 0.90
            && metric.abs_diff_eq(Mat3::IDENTITY, 1e-4)
            && self.turn.abs() <= 0.35
    }
}

/// Older plans start with both feet where the fitting left them.
fn fitted() -> [Contact; 2] {
    [0, 1].map(|leg| Contact {
        leg,
        time: 0.,
        translation: [0.; 3],
        basis: Mat3::IDENTITY.to_cols_array_2d(),
        turn: 0.,
        heel: [0.; 4],
        push: [0.; 4],
    })
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Walk {
    pub stature: f32,
    /// Additional abduction of the fitted arm in radians.
    #[serde(default)]
    pub(super) spread: f32,
    /// How much nearer to the middle a woman has her shoulders and elbows, in
    /// metres.
    #[serde(default)]
    pub(super) inset: [f32; 2],
    /// Where each foot rests until its first step.
    #[serde(default = "fitted")]
    stance: [Contact; 2],
    steps: Vec<Contact>,
    #[serde(default = "bare_foot")]
    pub(super) sole_z: f32,
    #[serde(default)]
    initial_push: [[f32; 4]; 2],
    /// Sets apart people of the same height.
    #[serde(skip)]
    pub(crate) manner: u32,
    #[serde(skip)]
    pub(super) support: std::sync::OnceLock<super::skeleton::Height>,
    /// How much farther his arms stand off in what he wears now. Everybody
    /// who poses him shares it.
    #[serde(skip)]
    more: AtomicU32,
    /// He has the light form of somebody in a crowd, which bears no look from
    /// very near.
    #[serde(skip)]
    pub(crate) light: bool,
    /// Only where people eat. Elsewhere the chin stays as it was.
    #[serde(skip)]
    pub(crate) mouth: Option<super::mouth::Mouth>,
    /// How much deeper than those of the men the eyes lie, in metres.
    #[serde(skip)]
    pub(super) deep: f32,
    /// How much further out than those of the men, on each side.
    #[serde(skip)]
    pub(super) wide: f32,
}

pub(super) struct Sole {
    pub foot: Rigid,
    pub toe: Rigid,
}

pub(super) fn side(leg: usize) -> f32 {
    if leg == 0 { -1. } else { 1. }
}

/// So much taller or shorter than the first resident, 1.73 m, a person may be.
const STATURE: f32 = 0.20;
const SWING: f32 = 0.436;
const PUSH: f32 = 0.128;
const LAND: f32 = 0.108;

fn rock(base: Rigid, pivot: Vec3, angle: f32, curve: &[f32; 4], t: f32) -> Rigid {
    let mut foot = base.child(pivot, Quat::from_rotation_x(angle * t));
    let x = t * 4.;
    let i = (x as usize).min(3);
    let a = if i == 0 { 0. } else { curve[i - 1] };
    foot.offset.z += a + (curve[i] - a) * (x - i as f32);
    foot
}

fn bare_foot() -> f32 {
    -0.011
}

impl Walk {
    pub(crate) fn spread(&self) -> f32 {
        self.spread
    }

    /// His arms stand off by this angle more from now on, because he wears
    /// something thick.
    pub(crate) fn make_room(&self, more: f32) {
        self.more.store(more.to_bits(), Relaxed);
    }

    /// How far his arms stand off for the sake of his clothes, in radians.
    pub(super) fn room(&self) -> f32 {
        self.spread + f32::from_bits(self.more.load(Relaxed))
    }

    pub fn validate(&self) -> Result<()> {
        ensure!(
            self.stature.is_finite()
                && self.stature.abs() <= STATURE
                && (0.0..=0.21).contains(&self.spread)
                && self.inset.iter().all(|k| (0.0..=0.05).contains(k))
                && (-0.05..=0.).contains(&self.sole_z)
                && self.initial_push.iter().flatten().all(|v| v.abs() <= 0.04)
                && (2..=80).contains(&self.steps.len()),
            "invalid walking plan"
        );
        let mut previous = self.stance.each_ref().map(|c| Vec3::from(c.translation));
        for (i, c) in self.stance.iter().enumerate() {
            ensure!(
                c.leg == i && c.is_sound() && previous[i].length() < 0.12,
                "invalid resting stance"
            );
        }
        let mut last = 0.;
        for (i, c) in self.steps.iter().enumerate() {
            let p = Vec3::from(c.translation);
            let cadence = c.time - last;
            ensure!(
                c.heel.iter().chain(&c.push).all(|v| v.abs() <= 0.04),
                "invalid rocker profile"
            );
            ensure!(
                c.leg == i % 2
                    && (if i == 0 {
                        (0.7..=60.).contains(&cadence)
                    } else {
                        (0.49..=0.85).contains(&cadence)
                    }),
                "expected alternating foot contacts"
            );
            ensure!(c.is_sound(), "invalid foot support frame");
            ensure!(
                p.is_finite()
                    && p.distance(previous[c.leg]) < 1.46
                    && (p - previous[1 - c.leg]).length() < 0.71,
                "foot contact beyond reach"
            );
            previous[c.leg] = p;
            last = c.time;
        }
        Ok(())
    }

    pub(super) fn contact(&self, leg: usize, now: f32) -> Sole {
        let heel = Vec3::new(0.087 * side(leg), 0.055, self.sole_z);
        let ball = Vec3::new(0.087 * side(leg), -0.135, self.sole_z);
        let mut floor = self.stance[leg].pose();
        let mut last = f32::NEG_INFINITY;
        let mut support = None;
        let mut next = None;
        for step in self.steps.iter().filter(|s| s.leg == leg) {
            if step.time > now {
                next = Some(step);
                break;
            }
            support = Some(step);
            floor = step.pose();
            last = step.time;
        }
        let lift = next.map_or(f32::INFINITY, |s| s.time - SWING);
        let lead = if next.is_some_and(|s| s.time == self.steps[0].time) {
            0.15
        } else {
            0.37
        };
        let touchdown = if last == self.end() { 0.093 } else { 0.18 };
        let push = support.map_or(&self.initial_push[leg], |s| &s.push);
        if let Some(target) = next
            && now > lift
        {
            let u = ((now - lift) / SWING).clamp(0., 1.);
            let transfer = ramp(0., 1., u);
            let from = rock(floor, ball, lead, push, 1.);
            let end = if target.time == self.end() {
                0.093
            } else {
                0.18
            };
            let to = rock(target.pose(), heel, -end, &target.heel, 1.);
            let arch = (PI * u).sin().powi(2);
            let mut p = from.offset.lerp(to.offset, transfer);
            p.z += 0.065 * arch;
            p.x += 0.015 * side(leg) * arch;
            let rot = from.rotation.slerp(to.rotation, transfer);
            // Dorsiflex in the second half so the tip clears before the heel lands.
            let foot = Rigid {
                rotation: rot,
                offset: p,
            }
            .child(
                ball,
                Quat::from_rotation_x(0.085 * (2. * PI * u).sin() * arch),
            );
            let toe = foot.child(
                ball,
                Quat::from_rotation_x(-lead * (1. - ramp(0., 0.48, u))),
            );
            return Sole { foot, toe };
        }
        if now < last + LAND {
            let foot = rock(
                floor,
                heel,
                -touchdown,
                &support.unwrap().heel,
                1. - ramp(last, last + LAND, now),
            );
            return Sole { foot, toe: foot };
        }
        let t = if next.is_some() {
            ramp(lift - PUSH, lift, now)
        } else {
            0.
        };
        let foot = rock(floor, ball, lead, push, t);
        let toe = Rigid {
            offset: floor.offset
                + Vec3::Z
                    * (foot.offset.z - floor.child(ball, Quat::from_rotation_x(lead * t)).offset.z),
            ..floor
        };
        Sole { foot, toe }
    }

    pub(super) fn end(&self) -> f32 {
        self.steps.last().unwrap().time
    }

    /// The body starts to move here, ahead of the first landing.
    pub(super) fn departure(&self) -> f32 {
        self.steps[0].time - 0.635
    }

    pub(super) fn travel(&self, now: f32) -> (Vec3, f32, f32) {
        // Interpolate the centre of support through each pair of planted
        // feet. Zero the first and last tangent for a start and stop.
        let n = self.steps.len();
        let time = |i: usize| {
            if i == 0 {
                self.departure()
            } else {
                self.steps[i - 1].time
            }
        };
        let placed = |i: usize| {
            let contact = self.stance.iter().chain(&self.steps).nth(i).unwrap();
            Vec3::from(contact.translation)
        };
        let position = |i: usize| (placed(i) + placed(i + 1)) * 0.5;
        let velocity = |i: usize| {
            if i == 0 || i == n {
                Vec3::ZERO
            } else {
                (position(i + 1) - position(i - 1)) / (time(i + 1) - time(i - 1))
            }
        };
        let i = self.steps.partition_point(|s| s.time <= now).min(n - 1);
        let dt = time(i + 1) - time(i);
        let u = ((now - time(i)) / dt).clamp(0., 1.);
        let mut root = position(i).lerp(position(i + 1), u * u * (3. - 2. * u))
            + dt * u * (1. - u) * ((1. - u) * velocity(i) - u * velocity(i + 1));
        let phase = PI * (i as f32 + u);
        let amount =
            ramp(time(0) - 0.10, time(1), now) * (1. - ramp(time(n - 1), time(n) + 0.11, now));
        root.x += 0.031 * phase.sin() * amount;
        (root, phase, amount)
    }
}
