//! Water in the air, for whoever moves in the pond: single drops, and what
//! flies up round a hand that strikes it. Each is a ball of glass with the light
//! of water in it. A scene can hold only so many parts, so all balls of one
//! splash are one of them, and it grows as they fly apart.
use super::{Capacity, Kind, Part, Scene, Vertex, arms::ball, objects::Object};
use crate::nvidia::layers::Layer;
use glam::{Vec3, Vec4};
use std::f32::consts::TAU;

/// A drop with a radius of one millimetre, and a splash that has flown for a
/// second at one metre a second without falling. So many of each can be seen at
/// once.
pub(crate) const DROP: (&str, usize) = ("drop", 3);
pub(crate) const SPLASH: (&str, usize) = ("splash", 3);
const BALLS: usize = 18;
/// How much water bends light.
const BENDS: f32 = 1.333;

/// Whether that is what flies in the air here, and no thing of anybody's.
pub(crate) fn flies(name: &str) -> bool {
    [DROP.0, SPLASH.0].contains(&name)
}

/// Which way each ball of a splash flies, and its radius.
pub(crate) fn splash() -> impl Iterator<Item = (Vec3, f32)> {
    (0..BALLS).map(|i| {
        // Golden shares spread them evenly without a pattern.
        let share = |step: f32| (step * (i as f32 + 0.5)).fract();
        let [turn, up, size] = [0.618_034, 0.754_878, 0.569_84].map(share);
        let (sin, cos) = (TAU * turn).sin_cos();
        let out = 0.22 + 0.34 * share(0.381_966);
        let way = Vec3::new(out * cos, out * sin, 0.35 + 0.65 * up * up);
        (way, 0.0032 + 0.0068 * size.powi(3))
    })
}

pub(super) fn reserve(capacity: &mut Capacity) {
    let [vertices, indices] = super::arms::BALL;
    capacity.vertices += (1 + BALLS) * vertices;
    capacity.indices += (DROP.1 + SPLASH.1 * BALLS) * indices;
}

pub(super) fn append(scene: &mut Scene) {
    let drop = vec![(Vec3::ZERO, 0.001)];
    for ((name, copies), balls) in [(DROP, drop), (SPLASH, splash().collect())] {
        let first = scene.indices.len() / 3;
        for (at, r) in balls {
            ball(scene, |n| Vertex {
                position: (at + r * n).extend(0.),
                normal: n.extend(0.),
                color: Vec4::ZERO,
                uv: Vec4::new(0., 0., -2., BENDS),
            });
        }
        let count = scene.indices.len() / 3 - first;
        let own = scene.indices[3 * first..].to_vec();
        for copy in 0..copies {
            if copy > 0 {
                scene.indices.extend_from_slice(&own);
            }
            let title = format!("Object | {name} | {copy}");
            let mut part = Part::new(&title, first + copy * count, count, Kind::Object);
            part.layer = Some(Layer::Other);
            let number = scene.parts.len();
            scene.parts.push(part);
            scene.objects.push(Object {
                name: name.into(),
                parts: number..number + 1,
            });
        }
    }
    if !scene.wind.is_empty() {
        scene.wind.resize(scene.vertices.len(), 0);
    }
}
