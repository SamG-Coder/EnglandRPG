//! Reproduce upscale.glsl's unjittered projection. GLSL's screen Y is
//! inverted when forming a ray. Clip space itself has positive Y up.
use glam::{Mat4, Vec4};

const NEAR: f32 = 0.015;
const FAR: f32 = 10_000.; // trace() range, sky is at infinite projection depth

#[repr(C)]
pub(super) struct Camera {
    projection: [f32; 16],
    inverse: [f32; 16],
    current_to_last: [f32; 16],
    last_to_current: [f32; 16],
    eye: [f32; 3],
    up: [f32; 3],
    right: [f32; 3],
    forward: [f32; 3],
    jitter: [f32; 2],
    near: f32,
    far: f32,
    vertical_fov: f32,
    aspect: f32,
    reset: u32,
}

fn basis([_, forward, right, up]: [Vec4; 4]) -> Mat4 {
    Mat4::from_cols(
        right.normalize(),
        up.normalize(),
        forward.normalize(),
        Vec4::W,
    )
}

fn perspective([_, _, right, up]: [Vec4; 4]) -> (Mat4, f32, f32) {
    let vertical = 2. * up.length().atan();
    let aspect = right.length() / up.length();
    (
        Mat4::perspective_infinite_reverse_lh(vertical, aspect, NEAR),
        vertical,
        aspect,
    )
}

impl Camera {
    pub(super) fn new(now: [Vec4; 4], last: [Vec4; 4], sample: Vec4, reset: bool) -> Self {
        // Compose relative to today's eye. Avoid subtracting two large
        // translations after projection at the edge of the terrain.
        let (projection, vertical_fov, aspect) = perspective(now);
        let inverse = projection.inverse();
        let axes = basis(now);
        let delta = Mat4::from_translation((now[0] - last[0]).truncate());
        let previous = perspective(last).0;
        let transform = if reset {
            Mat4::IDENTITY
        } else {
            previous * basis(last).transpose() * delta * axes * inverse
        };
        let xyz = |v: Vec4| v.truncate().to_array();
        Self {
            // Glam stores columns for M*v. SL reads rows for v*transpose(M).
            projection: projection.to_cols_array(),
            inverse: inverse.to_cols_array(),
            current_to_last: transform.to_cols_array(),
            last_to_current: transform.inverse().to_cols_array(),
            eye: xyz(now[0]),
            up: xyz(axes.y_axis),
            right: xyz(axes.x_axis),
            forward: xyz(axes.z_axis),
            jitter: [0.5 - sample.x, 0.5 - sample.y],
            near: NEAR,
            far: FAR,
            vertical_fov,
            aspect,
            reset: u32::from(reset),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::scene;
    use glam::Vec3;

    #[test]
    fn project_and_reproject_match_shader_depth_and_previous_pixel() {
        let origin = Vec3::new(2700., -1830., 42.);
        let camera = scene::Camera::new(origin, origin + Vec3::Y, 78.).unwrap();
        let before = scene::Camera::new(origin - Vec3::X, origin + Vec3::Y * 8., 66.).unwrap();
        let current = camera.vectors(1707, 960);
        let last = before.vectors(1707, 960);
        let c = Camera::new(current, last, Vec4::new(0.125, 0.75, 0., 0.), false);
        assert_eq!(c.jitter, [0.375, -0.25]);
        let position = Vec4::new(1., -0.5, 9., 1.);
        let clip = Mat4::from_cols_array(&c.projection) * position;
        assert!((clip.z / clip.w - NEAR / 9.).abs() < 1e-7);
        let offset = position.x * Vec3::X + position.y * Vec3::Z + position.z * Vec3::Y;
        let world = origin - before.eye + offset;
        let expected = |axis: Vec4| {
            world.dot(axis.truncate()) / axis.length_squared() / world.dot(before.forward)
        };
        let prior = Mat4::from_cols_array(&c.current_to_last) * clip;
        assert!((prior.x / prior.w - expected(last[2])).abs() < 1e-5);
        assert!((prior.y / prior.w - expected(last[3])).abs() < 1e-5);
        let recovered = Mat4::from_cols_array(&c.last_to_current) * prior;
        assert!((recovered - clip).length() < 1e-4);
        let cut = Camera::new(current, last, Vec4::ZERO, true);
        assert_eq!(cut.current_to_last, Mat4::IDENTITY.to_cols_array());
    }
}
