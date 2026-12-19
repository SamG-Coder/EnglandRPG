//! Guided inspection of the opening. All values are in metres and radians
//! at runtime. Evaluating the curve at the display time avoids frame steps.
use crate::{footing::Footing, scene::Camera};
use glam::Vec3;
use std::sync::OnceLock;

pub const PERIOD: f64 = 12.;
pub const WIND_START: f64 = 5.69;
type Key = [f64; 5];
fn evaluate(phase: f64) -> Key {
    static TRACK: OnceLock<[Key; 16]> = OnceLock::new();
    let keys = TRACK.get_or_init(|| {
        serde_json::from_str(include_str!("../fixtures/aperture/walk.json"))
            .expect("packaged aperture controls")
    });
    let t = phase.rem_euclid(1.) * keys.len() as f64;
    let u = t.fract();
    let start = t as usize + keys.len() - 1;
    let weights = [
        (1. - u).powi(3),
        4. - 6. * u * u + 3. * u * u * u,
        1. + 3. * u + 3. * u * u - 3. * u * u * u,
        u * u * u,
    ];
    std::array::from_fn(|i| {
        weights
            .iter()
            .enumerate()
            .map(|(j, w)| w * keys[(start + j) % keys.len()][i])
            .sum::<f64>()
            / 6.
    })
}

pub fn camera(phase: f64, floor: &Footing) -> Camera {
    let [x, y, yaw, pitch, _] = evaluate(phase);
    let (sy, cy) = yaw.to_radians().sin_cos();
    let (sp, cp) = pitch.to_radians().sin_cos();
    Camera {
        eye: floor.step(Vec3::new(x as f32, y as f32, 1.6), Vec3::ZERO),
        forward: Vec3::new((sy * cp) as f32, (cy * cp) as f32, sp as f32),
        fov: 62.,
    }
}

pub fn hinge(t: f64) -> f32 {
    evaluate(t)[4] as f32
}
pub fn panel(t: f64) -> f32 {
    (0.5 + 0.47 * (std::f64::consts::TAU * t + 0.5).sin()) as f32
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn loop_closes_with_matching_velocity_and_no_floor_correction() {
        let s = crate::scene::Scene::load(std::path::Path::new("fixtures/aperture/aperture.json"))
            .unwrap();
        let floor = Footing::new(&s).unwrap();
        assert_eq!(camera(0., &floor), camera(1., &floor));
        for i in 0..720 {
            let t = f64::from(i) / 720.;
            let view = camera(t, &floor);
            let [x, y, _, _, _] = evaluate(t);
            assert_eq!(view.eye.truncate().to_array(), [x as f32, y as f32]);
            assert!(view.forward.is_normalized());
            assert!((0.0..=1.).contains(&hinge(t)) && (0.0..=1.).contains(&panel(t)));
            let b = camera(t + 1. / 720., &floor);
            assert!(view.eye.distance(b.eye) * 60. < 0.61);
            assert!(view.forward.distance(b.forward) * 60. < 0.41);
        }
        let eps = 1e-5;
        for i in 0..5 {
            let a = evaluate(-eps)[i];
            let b = evaluate(0.)[i];
            let c = evaluate(eps)[i];
            assert!(((a - 2. * b + c) / eps).abs() < 0.02);
        }
    }
}
