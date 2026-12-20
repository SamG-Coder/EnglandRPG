//! Optional, scene-independent inputs for repeatable motion and light tests.
//! The camera offset lives for a single render. It never becomes the next
//! frame's input, even when the operator walks, turns or pauses mid-jolt.
use super::K;
use crate::{motion::Pose, scene::Camera};
use anyhow::Result;
use glam::Vec3;

#[derive(Default)]
pub(super) struct Experiment {
    panel_off: [bool; 2],
    fire_off: bool,
    prop_time: Option<f64>,
    shake_time: Option<f64>,
}

impl Experiment {
    pub(super) fn lights(&self) -> [bool; 3] {
        [!self.panel_off[0], !self.panel_off[1], !self.fire_off]
    }

    pub(super) fn moving(&self) -> bool {
        self.prop_time.is_some()
    }

    pub(super) fn press(&mut self, key: K) {
        match key {
            K::KeyU => self.panel_off[0] ^= true,
            K::KeyI => self.panel_off[1] ^= true,
            K::KeyN => self.fire_off ^= true,
            K::KeyM => self.prop_time = self.prop_time.is_none().then_some(0.),
            K::F6 => self.shake_time = Some(0.),
            _ => {}
        }
    }

    pub(super) fn advance(&mut self, dt: f32) {
        let dt = f64::from(dt);
        if let Some(t) = &mut self.prop_time {
            *t = (*t + dt).rem_euclid(2.);
        }
        if let Some(t) = self.shake_time {
            self.shake_time = (t + dt < 1.5).then_some(t + dt);
        }
    }

    pub(super) fn prop(&self) -> f32 {
        self.prop_time.map_or(0., |t| {
            (0.5 - 0.5 * (t * std::f64::consts::PI).cos()) as f32
        })
    }

    pub(super) fn apply(&self, pose: &mut Pose) -> Result<()> {
        if pose.fill.is_some() {
            let [a, b] = self.panel_off.map(|off| f32::from(!off));
            pose.scale_lamps(a, b)?;
        }
        if self.fire_off {
            pose.fire_power = 0.;
        }
        if let Some(t) = self.shake_time {
            pose.camera = shake(pose.camera, t as f32);
        }
        Ok(())
    }
}

/// World-space translation in metres and angular offsets in degrees.
/// Drive the four axes at different rates, then make a discontinuous
/// step with a damped recovery. The clock measures seconds, independent
/// of presentation rate and camera field of view.
fn shake(mut view: Camera, t: f32) -> Camera {
    let (x, z, yaw, pitch) = if t < 1. {
        let a = std::f32::consts::TAU * t;
        (
            0.012 * (3. * a).sin(),
            0.006 * (5. * a).sin(),
            0.62 * (7. * a).sin(),
            0.39 * (11. * a).sin(),
        )
    } else {
        let d = t - 1.;
        let r = (-7. * d).exp();
        (
            0.09 * r * (36. * d).cos(),
            -0.035 * r * (52. * d).cos(),
            -7. * r * (46. * d).cos(),
            2.6 * r * (61. * d).cos(),
        )
    };
    let right = view.forward.cross(Vec3::Z).normalize();
    let up = right.cross(view.forward);
    view.eye += x * right + z * up;
    let ray = view.forward + right * yaw.to_radians().tan() + up * pitch.to_radians().tan();
    // Camera::vectors needs a stable horizontal basis at near-vertical pitch.
    if ray.cross(Vec3::Z).length_squared() > 1e-8 {
        view.forward = ray.normalize();
    }
    view
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn sources_are_independent_and_do_not_modify_the_reference_pose() {
        let scene = crate::scene::Scene::load("fixtures/room/room.json".as_ref()).unwrap();
        let mut base = scene.pose(Default::default()).unwrap();
        base.fill = Some(base.light);
        base.fire_power = 1.;
        let mut x = Experiment::default();
        for (key, expected) in [
            (K::KeyU, [false, true, true]),
            (K::KeyN, [false, true, false]),
            (K::KeyI, [false, false, false]),
            (K::KeyU, [true, false, false]),
            (K::KeyN, [true, false, true]),
            (K::KeyI, [true, true, true]),
        ] {
            x.press(key);
            let mut pose = base.clone();
            x.apply(&mut pose).unwrap();
            assert_eq!(
                [
                    pose.light[3].length() > 0.,
                    pose.fill.unwrap()[3].length() > 0.,
                    pose.fire_power > 0.
                ],
                expected
            );
            assert_eq!(pose.camera, base.camera);
            assert_eq!(pose.transforms, base.transforms);
        }
    }

    #[test]
    fn shake_and_prop_have_independent_clocks_and_restore_the_input_view() {
        let view = Camera::new(Vec3::ZERO, Vec3::Y, 85.).unwrap();
        let mut x = Experiment::default();
        x.press(K::F6);
        x.advance(0.5);
        x.press(K::KeyM);
        x.advance(0.5);
        let start = shake(view, x.shake_time.unwrap() as f32);
        assert_eq!(start.eye, Vec3::new(0.09, 0., -0.035));
        assert_eq!(start.fov, view.fov);
        assert!((start.forward.x.atan2(start.forward.y).to_degrees() + 7.).abs() < 1e-5);
        assert_eq!(x.prop(), 0.5);
        x.advance(0.);
        assert_eq!(start, shake(view, x.shake_time.unwrap() as f32));
        x.advance(0.5);
        assert!(x.shake_time.is_none());
        assert_eq!(x.prop(), 1.);
        x.press(K::KeyM);
        assert_eq!(x.prop(), 0.);
    }

    #[test]
    fn changing_view_and_frame_rate_does_not_change_local_travel() {
        for dir in [Vec3::X, -Vec3::Y, Vec3::new(-1., 1., 1.)] {
            let eye = Vec3::new(103., 26., 14.);
            let a = Camera::new(eye, eye + dir, 51.).unwrap();
            for hz in [32, 64, 128] {
                let mut x = Experiment::default();
                x.press(K::F6);
                for _ in 0..hz {
                    x.advance(1. / hz as f32);
                }
                let b = shake(a, x.shake_time.unwrap() as f32);
                assert!((a.eye.distance(b.eye) - 0.09_f32.hypot(0.035)).abs() < 1e-5);
                assert!((b.forward.length() - 1.).abs() < 1e-6);
                assert!((b.eye - a.eye).dot(a.forward).abs() < 1e-5);
            }
        }
    }
}
