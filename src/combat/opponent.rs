//! A readable sparring partner. The same gesture, animation constraints
//! and blade sweep apply to both actors. No hit is awarded by the AI.
use super::Fighter;
use crate::{
    footing::{EYE, Footing},
    people::{Frame, Locomotion},
};
use anyhow::{Context, Result};
use glam::{Vec2, Vec3};

pub(super) struct Opponent {
    pub eye: Vec3,
    gait: Locomotion,
    engaged: bool,
    wait: f32,
    action: u32,
    winding: bool,
}

impl Opponent {
    pub fn new(eye: Vec3, forward: Vec3, floor: &Footing) -> Result<Self> {
        let axis = forward.truncate().normalize_or(Vec2::Y);
        let position = [0., 0.26, -0.26, 0.58, -0.58, 1., -1.]
            .into_iter()
            .find_map(|angle| {
                let dir = Vec2::from_angle(angle).rotate(axis);
                let dest = floor.step(eye, (dir * 2.02).extend(0.));
                (dest.truncate().distance(eye.truncate()) > 1.48
                    && floor.camera_distance(eye, dest, 0.12) + 0.01 >= dest.distance(eye))
                .then_some(dest)
            })
            .context("a duel needs a clear stretch of ground")?;
        let delta = eye - position;
        let gait = Locomotion::new(position - Vec3::Z * EYE, delta.x.atan2(-delta.y));
        Ok(Self {
            eye: position,
            gait,
            engaged: false,
            wait: 1.65,
            action: 0,
            winding: false,
        })
    }

    pub fn advance(
        &mut self,
        fighters: &mut [Fighter; 2],
        eye: Vec3,
        floor: &Footing,
        dt: f32,
    ) -> Frame {
        let [player, rival] = fighters;
        player.watch(rival);
        rival.watch(player);
        let relative = (eye - self.eye).truncate();
        let distance = relative.length();
        let dir = relative.normalize_or(Vec2::Y);
        self.gait.face(dir);
        let mut velocity = Vec2::ZERO;
        self.engaged |= player.stroke.attacking() || rival.response.wounds > 0;
        if self.engaged && !player.response.down() && !rival.response.down() && dt > 0. {
            let staggered = rival.response.stagger > 0.;
            let approach = ((distance - 1.08) * 2.8).clamp(-0.84, 1.21) * rival.response.capacity();
            let speed = if staggered {
                -0.38
            } else if rival.stroke.aiming() {
                0.
            } else {
                approach
            };
            if distance < 6. || speed < 0. {
                velocity = dir * speed;
            }
            if staggered {
                self.winding = false;
                self.wait = self.wait.max(0.60);
            }
            self.wait -= dt;
            if self.winding && self.wait <= 0. {
                rival.stroke.release();
                self.winding = false;
                self.wait = 1.74;
                self.action += 1;
            } else if self.wait <= 0.
                && distance < 1.30
                && !rival.stroke.busy()
                && rival.sword.held()
            {
                let choices = [
                    Vec2::new(-104., -53.),
                    Vec2::new(37., -128.),
                    Vec2::new(109., 15.),
                    Vec2::new(-61., 83.),
                ];
                rival.stroke.cover(false);
                if rival.stroke.begin() {
                    rival
                        .stroke
                        .drag(choices[self.action as usize % choices.len()]);
                    self.winding = true;
                    self.wait = 0.49;
                }
            } else if !self.winding {
                rival
                    .stroke
                    .cover(player.stroke.aiming() && self.action % 3 == 1);
            }
        }
        self.eye = rival.travel(floor, self.eye, velocity, dt);
        self.gait
            .step(&rival.walk, self.eye - Vec3::Z * EYE, dt, |p| {
                floor.ground_height(p)
            })
            .frame
    }
}
