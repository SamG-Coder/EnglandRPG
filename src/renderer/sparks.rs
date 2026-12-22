//! Crumbs of fire that fly off a torch. Each is thinner than a pixel, so its
//! place in the picture and the light it leaves there are worked out here
//! and the display shaders only draw a short line.
use crate::scene::Camera;
use bytemuck::{Pod, Zeroable};
use glam::{Vec2, Vec3, Vec4};

/// The most in one picture. See frame.glsl.
const MOST: usize = 24;
/// Metres across, and how bright a fresh one is against the light that a
/// flame of full strength has in its middle.
const SIZE: f32 = 0.0014;
const BRIGHT: f32 = 9.;
/// Half the width of the line, in pixels, when the spark itself is thinner.
const FINE: f32 = 0.8;

/// One of them: where it was at the beginning of a look and at its end, and
/// how hot it is, up to one.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Spark {
    pub ends: [Vec3; 2],
    pub heat: f32,
}

/// The same for the shaders, in pixels.
#[repr(C)]
#[derive(Clone, Copy, Debug, Default, PartialEq, Pod, Zeroable)]
pub(super) struct Line {
    ends: Vec4,
    /// How far it is from the eye, its light, its half width and its heat.
    look: Vec4,
}

/// All sparks in one picture and the rectangle round them.
#[repr(C)]
#[derive(Clone, Copy, Debug, PartialEq, Pod, Zeroable)]
pub(super) struct Sparks {
    around: Vec4,
    lines: [Line; MOST],
}

impl Sparks {
    /// Returns how many there are to draw as well.
    pub fn seen(all: &[Spark], camera: Camera, [w, h]: [u32; 2], scale: f32) -> (u32, Self) {
        let [eye, forward, right, up] = camera.vectors(w, h);
        let half = 0.5 * Vec2::new(w as f32, h as f32);
        let place = |p: Vec3| {
            let ray = p.extend(1.) - eye;
            let depth = ray.dot(forward);
            let across = |axis: Vec4| ray.dot(axis) / (depth * axis.length_squared());
            let at = half + half * Vec2::new(across(right), -across(up)) - 0.5;
            (at, depth, ray.length())
        };
        let mut lines = [Line::default(); MOST];
        let (mut low, mut high, mut count) = (Vec2::MAX, Vec2::MIN, 0);
        for spark in all {
            let [(a, near, _), (b, depth, far)] = spark.ends.map(place);
            if near < 0.1 || depth < 0.1 || count == MOST {
                continue;
            }
            let wide = SIZE * half.x / (depth * right.length());
            let half_width = FINE.max(0.5 * wide);
            let across = half_width * std::f32::consts::PI.sqrt();
            let area = across * (across + a.distance(b));
            let share = 0.785 * wide * wide / area;
            let light = BRIGHT * scale * spark.heat.powi(4) * share;
            lines[count] = Line {
                ends: Vec4::new(a.x, a.y, b.x, b.y),
                look: Vec4::new(far, light, half_width, spark.heat),
            };
            low = low.min(a.min(b) - 3. * half_width);
            high = high.max(a.max(b) + 3. * half_width);
            count += 1;
        }
        let around = Vec4::new(low.x, low.y, high.x, high.y);
        (count as u32, Self { around, lines })
    }
}

impl Default for Sparks {
    fn default() -> Self {
        Self::zeroed()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use glam::Vec4Swizzles;

    #[test]
    fn a_spark_is_drawn_where_it_is_and_gives_as_much_light_from_afar() {
        let camera = Camera::new(Vec3::ZERO, -Vec3::Y, 90.).unwrap();
        let spark = |at: Vec3, heat: f32| Spark {
            ends: [at, at + Vec3::Z * 0.02],
            heat,
        };
        let all = [
            spark(Vec3::new(0., -2., 0.), 1.),
            // Behind him.
            spark(Vec3::new(0., 2., 0.), 1.),
            // To his left, which is on the right of the picture from before.
            spark(Vec3::new(-2., -4., 0.), 0.5),
        ];
        let (count, seen) = Sparks::seen(&all, camera, [1600, 900], 1.);
        assert_eq!(count, 2);
        let [ahead, aside, none, ..] = seen.lines;
        assert!((ahead.ends.xy() - Vec2::new(799.5, 449.5)).length() < 0.01);
        assert!((ahead.ends.w - 441.5).abs() < 0.01 && (ahead.look.x - 2.).abs() < 0.01);
        assert!((aside.ends.x - 1199.5).abs() < 0.01, "{aside:?}");
        assert!(aside.look.y > 0. && aside.look.y < 0.08 * ahead.look.y);
        assert_eq!(none, Line::default());
        assert!(seen.around.x < 799. && seen.around.z > 1200. && seen.around.w < 455.);
        let (count, _) = Sparks::seen(&[all[0]; 40], camera, [1600, 900], 1.);
        assert_eq!(count as usize, MOST);
    }
}
