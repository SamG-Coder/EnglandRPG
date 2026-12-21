//! Camera-relative movement. The support point, skeleton and orbit lens
//! each have their own frame of reference. Only the first steers the player.
use super::{Footing, Renderer, chase, input::CameraKeys};
use crate::{
    footing::EYE,
    people::{Frame, Locomotion, Walk},
    scene::{Camera, Scene},
};
use anyhow::{Context, Result, ensure};
use glam::Vec3;
use std::sync::Arc;

pub(super) struct Player {
    walk: Arc<Walk>,
    gait: Locomotion,
    camera: chase::Chase,
    velocity: Vec3,
    eye: Vec3,
}

pub(super) struct View {
    pub camera: Camera,
    pub frame: Frame,
    pub landing: Option<usize>,
}

fn feet(eye: Vec3) -> Vec3 {
    eye - Vec3::Z * EYE
}

/// Presets aim the first-person eye at objects as close as the workbench.
/// Moving the lens back along that steep ray would push it into the roof.
/// Preserve the position and bearing, then frame the whole person again.
pub(super) fn cut(renderer: &mut Renderer, player: &mut Option<Player>, mut view: Camera) {
    if let Some(player) = player {
        view = chase::control(view.eye, view.forward);
        player.relocate(view);
    }
    renderer.camera = view;
    renderer.cut();
}

impl Player {
    pub fn prepare(scene: &Scene, floor: &mut Footing) -> Result<(Self, Camera)> {
        let actor = scene
            .actors
            .first()
            .context("fit an animated resident with --walk first")?;
        // Use the authored player start. The resident placement belongs to
        // the stand-alone animation preview, which can be on another path.
        let origin = scene.camera.eye;
        ensure!(
            floor.clear(origin.truncate()),
            "resident spawn is obstructed"
        );
        floor.prepare_camera(scene);
        let eye = floor.step(origin, Vec3::ZERO);
        let facing = scene.camera.forward;
        let control = chase::control(eye, facing);
        Ok((
            Self {
                walk: actor.walk.clone(),
                gait: Locomotion::new(feet(eye), facing.x.atan2(-facing.y)),
                camera: chase::Chase::default(),
                velocity: Vec3::ZERO,
                eye,
            },
            control,
        ))
    }

    pub fn zoom(&mut self, steps: f32) {
        self.camera.zoom(steps);
    }

    pub fn face(&mut self, forward: Vec3, proximity: f32, dt: f32) {
        self.camera.frame_pair(proximity, dt);
        self.gait.face(forward.truncate());
    }

    pub fn stop(&mut self) {
        self.velocity = Vec3::ZERO;
    }

    /// A viewpoint change is a cut, not a stride between the two places.
    fn relocate(&mut self, control: Camera) {
        self.stop();
        self.eye = control.eye;
        let f = control.forward;
        self.gait.reset(feet(self.eye), f.x.atan2(-f.y));
        self.camera.cut();
    }

    pub fn walk(
        &mut self,
        keys: &CameraKeys,
        floor: &Footing,
        control: Camera,
        dt: f32,
    ) -> (Vec3, bool) {
        if dt == 0. || self.eye.distance_squared(control.eye) > 0.64 {
            self.stop();
        }
        keys.walk_from(floor, control, dt, Some(&mut self.velocity))
    }

    pub fn view(
        &mut self,
        control: Camera,
        grounded: bool,
        floor: &Footing,
        dt: f32,
        aspect: f32,
    ) -> View {
        let camera = if grounded {
            self.eye = control.eye;
            self.camera
                .follow(control, dt, aspect, |pivot, end, radius| {
                    floor.camera_distance(pivot, end, radius)
                })
        } else {
            // A free-flight inspection leaves the man on the ground.
            self.stop();
            control
        };
        let motion = self
            .gait
            .step(&self.walk, feet(self.eye), dt, |p| floor.ground_height(p));
        View {
            camera,
            frame: motion.frame,
            landing: motion.landing,
        }
    }
}
