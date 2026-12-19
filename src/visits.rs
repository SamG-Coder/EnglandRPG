//! Optional inspection starts in the continuous walking scene. A start
//! requires its building and clearance by the same floor as manual travel.
use crate::{
    footing::Footing,
    scene::{Camera, Scene},
};
use glam::{Vec2, Vec3};
use winit::keyboard::KeyCode as K;

#[derive(Default)]
pub struct Visits([Option<Camera>; 11]);

const KEYS: [K; 11] = [
    K::Digit1,
    K::Digit2,
    K::Digit3,
    K::Digit4,
    K::Digit5,
    K::Digit6,
    K::Digit7,
    K::Digit8,
    K::Digit9,
    K::Digit0,
    K::F7,
];
type Place = (&'static str, [f32; 2], [f32; 3], f32);
const PLACES: [Place; 11] = [
    ("Yard gate", [6.88, 6.42], [-5.70, 11.42, 1.37], 78.),
    ("South cart", [-5.39, -10.092], [-8.02, -13.56, 0.317], 71.),
    (
        "H01 bread work",
        [-5.372, 15.806],
        [-4.798, 15.806, 0.86],
        84.,
    ),
    ("Common oven", [7., -55.], [14.4, -55., -5.35], 76.),
    ("Churchyard", [-65., -245.], [-48., -224.2, -8.70], 83.),
    (
        "St Martin's",
        [-50.33, -223.20],
        [-39.94, -226.3, -10.21],
        85.,
    ),
    ("Pond", [-65.5, -302.], [-58., -298.0, -16.25], 75.),
    ("Garth hurdles", [-22.09, 9.61], [-28.95, 7.74, 1.32], 75.),
    ("North spinning", [-7.75, 34.46], [-11.8, 35.58, 1.7], 83.),
    ("E1 House", [34.233, -25.104], [45.253, -23.572, -8.08], 76.),
    (
        "North Manor barn",
        [-64.2645, 106.3913],
        [-49.1441, 127.004, 7.086],
        73.,
    ),
];

impl Visits {
    pub fn new(scene: &Scene, floor: Option<&Footing>) -> Self {
        let (Some(_), Some(floor)) = (&scene.site, floor) else {
            return Self::default();
        };
        Self(PLACES.map(|(prefix, p, aim, fov)| {
            if !scene.parts.iter().any(|b| b.name.starts_with(prefix)) {
                return None;
            }
            let xy = Vec2::from(p);
            let eye = floor.step(xy.extend(0.), Vec3::ZERO);
            // Footing returns home when a free-flight landing is blocked.
            if eye.truncate() != xy {
                return None;
            }
            let target = Vec3::from(aim);
            if (target.z - eye.z).abs() > 6. {
                return None;
            }
            Camera::new(eye, target, fov).ok()
        }))
    }

    pub fn at(&self, k: K) -> Option<Camera> {
        self.0[KEYS.iter().position(|&key| key == k)?]
    }

    #[cfg(test)]
    pub fn verify(&self, scene: &Scene, floor: &Footing) {
        for ((key, (prefix, xy, _, _)), camera) in KEYS.into_iter().zip(PLACES).zip(self.0) {
            if scene.parts.iter().any(|p| p.name.starts_with(prefix)) {
                let c = camera.unwrap_or_else(|| panic!("missing {key:?} at {prefix}"));
                assert_eq!(c.eye.truncate(), Vec2::from(xy));
                assert_eq!(floor.step(c.eye, Vec3::ZERO), c.eye);
                assert_eq!(self.at(key), Some(c));
            }
        }
    }
}
