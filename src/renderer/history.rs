//! History decisions shared by the viewer and recorded cameras.
//! Motion of a rigid surface is measured on the mesh, independently of
//! where the artist placed its pivot or the map origin.
use crate::{
    motion::Kind,
    scene::{Camera, Scene},
};
use glam::{Mat4, Vec3, Vec4};

pub(super) struct Receiver {
    index: usize,
    corners: [Vec3; 8],
    opening: Option<Opening>,
}

/// A narrow source can be eclipsed by a few centimetres of movement
/// across an opening. Only an object near the opening accelerates the
/// room-wide response. Tabletop props keep their local motion history.
#[derive(Clone, Copy)]
struct Opening {
    center: Vec3,
    normal: Vec3,
    thickness: f32,
    radius: f32,
    sensitivity: f32,
}

impl Opening {
    fn from_scene(scene: &Scene) -> Option<Self> {
        let p = scene.portal?;
        let u = scene.light[1].truncate();
        let v = scene.light[2].truncate();
        Some(Self {
            center: p.center.into(),
            normal: u.cross(v).normalize(),
            thickness: 0.5 * p.thickness + 0.08,
            radius: p.half_size[0].hypot(p.half_size[1]),
            sensitivity: (0.12 / u.length().min(v.length())).clamp(1., 12.),
        })
    }
}

impl Receiver {
    fn new(index: usize, lo: Vec3, hi: Vec3) -> Self {
        let corners = std::array::from_fn(|i| {
            Vec3::new(
                if i & 1 == 0 { lo.x } else { hi.x },
                if i & 2 == 0 { lo.y } else { hi.y },
                if i & 4 == 0 { lo.z } else { hi.z },
            )
        });
        Self {
            index,
            corners,
            opening: None,
        }
    }

    pub(super) fn moving_parts(scene: &Scene) -> Vec<Self> {
        scene
            .parts
            .iter()
            .enumerate()
            .filter(|(_, p)| matches!(p.kind, Kind::Interactive | Kind::Rigid))
            // A mill's wheel never stops by day, and the whole picture would
            // forget its light for it. Its own shadow may lag a little.
            .filter(|(_, p)| !p.motion.is_some_and(|m| m.is_wheel()))
            .map(|(i, part)| {
                let mut lo = Vec3::splat(f32::INFINITY);
                let mut hi = -lo;
                let first = part.first as usize * 3;
                for &vertex in &scene.indices[first..first + part.count as usize * 3] {
                    let p = scene.vertices[vertex as usize].position.truncate();
                    lo = lo.min(p);
                    hi = hi.max(p);
                }
                Self {
                    opening: Opening::from_scene(scene),
                    ..Self::new(i, lo, hi)
                }
            })
            .collect()
    }

    fn weighted_travel_squared(&self, a: Mat4, b: Mat4) -> f32 {
        if a == b {
            return 0.;
        }
        // The norm of an affine difference is convex. Its maximum over
        // the box occurs at a corner, including on a rotating door.
        let delta = a - b;
        let travel = self
            .corners
            .iter()
            .map(|p| (delta * p.extend(1.)).truncate().length_squared())
            .fold(0., f32::max);
        if let Some(p) = self.opening
            && p.sensitivity > 1.
        {
            let mut lo = f32::INFINITY;
            let mut hi = -lo;
            let mid = (self.corners[0] + self.corners[7]) * 0.5;
            let radius = mid.distance(self.corners[0]);
            for transform in [a, b] {
                if transform.transform_point3(mid).distance(p.center) > p.radius + radius {
                    continue;
                }
                for point in self.corners {
                    let h = p.normal.dot(transform.transform_point3(point) - p.center);
                    lo = lo.min(h);
                    hi = hi.max(h);
                }
            }
            if lo <= p.thickness && hi >= -p.thickness {
                return travel * p.sensitivity.powi(2);
            }
        }
        travel
    }
}

pub(super) fn travel(parts: &[Receiver], current: &[Mat4], previous: &[Mat4]) -> f32 {
    parts
        .iter()
        .map(|p| p.weighted_travel_squared(current[p.index], previous[p.index]))
        .fold(0., f32::max)
        .sqrt()
}

pub(super) struct LightTravel {
    pub diffuse: f32,
    pub direct: f32,
}

/// Contact shadows move across the projected source width. The incident
/// field after another bounce varies on the scale of the lit room. A
/// narrow moving strip should not cause a full SR cut on every frame.
pub(super) fn light_travel(eye: Vec3, panel: &[Vec4; 4], previous: Vec4) -> LightTravel {
    let displacement = panel[0].distance(previous);
    let size = (panel[1].length() + panel[2].length()).max(1e-4);
    let room = (0.5 * eye.distance(panel[0].truncate())).min(3.);
    LightTravel {
        diffuse: displacement / size.max(room),
        direct: displacement / size,
    }
}

/// The same for a lamp that goes over the sky with the hour. A shadow may lag
/// behind it by a quarter of the disc, which nobody sees, and light from
/// everywhere by a few degrees. Where hardly any of the light comes from the
/// lamp, the moon can take the place of the sun without a cut. `sky` is the
/// light of the sky, now and before. It fades beside a fire that does not.
pub(super) fn sun_travel(lamp: &[Vec4; 4], before: &[Vec4; 4], sky: [f32; 2]) -> LightTravel {
    let way = |lamp: &[Vec4; 4]| lamp[0].truncate().normalize_or_zero();
    let angle = way(lamp).distance(way(before));
    let share = lamp[3].max(before[3]).x / (18000. * sky[1]);
    let felt = angle * (20. * share).min(1.);
    let faded = (sky[0] / sky[1]).ln().abs();
    LightTravel {
        diffuse: 0.5 * felt + 0.25 * faded,
        direct: 4. * felt + 0.07 * faded,
    }
}

/// The larger change in either of two lamps, as a share of the brighter
/// one. A common gain is already carried by the history scale. A change in
/// their balance is not, so it shortens the history like a moving lamp.
/// The slow fade of an inspection light shares nearly all of its past.
pub(super) fn dimming(now: [Vec4; 2], before: [Vec4; 2]) -> f32 {
    let peak = |lamps: [Vec4; 2]| lamps[0].max(lamps[1]).truncate().max_element();
    let step = |i: usize| (now[i] - before[i]).abs().truncate().max_element();
    step(0).max(step(1)) / peak(now).max(peak(before)).max(1e-6)
}

pub(super) fn continuous(a: Camera, b: Camera) -> bool {
    // Keep a full 4 m/s, 125 ms running step on a slope. Floor height is
    // independent of travel along the ground. Explicit landings still cut.
    let d = a.eye - b.eye;
    d.truncate().length_squared() <= 0.501_f32.powi(2)
        && d.z.abs() <= 0.5
        && a.forward.dot(b.forward) > 0.86
        && (a.fov - b.fov).abs() < 16.
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_head_that_never_moves_starts_without_motion() {
        let mut head = crate::motion::Part::new("scalp", 0, 1, Kind::Head);
        head.placement = Mat4::from_translation(Vec3::X);
        let posed = head.placement * Mat4::from_rotation_z(0.07);
        let start = crate::renderer::placed(&[head], &[0], &[posed])[0];
        assert_eq!([start.current, start.previous], [posed; 2]);
    }

    #[test]
    fn aperture_response_follows_the_occluder_not_the_room_origin() {
        let center = Vec3::new(132., -149., 7.);
        let offset = Vec3::new(0.3, 0.025, 0.4);
        let mut part = Receiver::new(0, center - offset, center + offset);
        part.opening = Some(Opening {
            center,
            normal: Vec3::Y,
            thickness: 0.09,
            radius: 0.63,
            sensitivity: 5.,
        });
        for (location, weight) in [(Vec3::ZERO, 5.), (Vec3::Y * 0.3, 1.), (Vec3::X * 2., 1.)] {
            let a = Mat4::from_translation(location);
            let b = Mat4::from_translation(location + Vec3::X * 0.03);
            let cost = part.weighted_travel_squared(a, b).sqrt();
            assert!((cost - 0.03 * weight).abs() < 1e-5);
            assert_eq!(part.weighted_travel_squared(a, a), 0.);
            assert_eq!(
                part.weighted_travel_squared(a, b),
                part.weighted_travel_squared(b, a)
            );
        }
    }

    #[test]
    fn small_light_sweep_refreshes_shadows_but_a_jump_cuts_both_histories() {
        let lamp = [Vec4::Y * 4., Vec4::X * 0.018, Vec4::Z * 0.155, Vec4::ONE];
        let step = light_travel(Vec3::ZERO, &lamp, lamp[0] - Vec4::X * 0.013);
        assert!(step.direct * 110. >= 1. && step.diffuse * 32. < 0.25);
        let jump = light_travel(Vec3::ZERO, &lamp, lamp[0] - Vec4::X * 0.72);
        assert!(jump.diffuse * 32. >= 1. && jump.direct * 110. >= 1.);
        let hold = light_travel(Vec3::ZERO, &lamp, lamp[0]);
        assert_eq!((hold.diffuse, hold.direct), (0., 0.));
    }

    #[test]
    fn a_sun_that_creeps_costs_no_history_and_a_jump_of_the_hour_does() {
        let sun = [Vec4::new(1536., -2048., 2048., 0.), Vec4::ZERO, Vec4::ZERO];
        let at = |angle: f32, power: f32| {
            let turn = glam::Quat::from_rotation_y(angle);
            let place = (turn * sun[0].truncate()).extend(0.);
            [place, sun[1], sun[2], Vec4::splat(power)]
        };
        // An hour takes four minutes, at 60 pictures a second.
        let creeps = sun_travel(&at(1.8e-5, 18000.), &at(0., 18000.), [1.; 2]);
        assert!(creeps.direct * 110. < 0.05 && creeps.diffuse * 32. < 0.01);
        let jump = sun_travel(&at(0.1, 18000.), &at(0., 18000.), [1.; 2]);
        assert!(jump.direct * 110. >= 1. && jump.diffuse * 32. >= 1.);
        // The moon follows the sun when neither gives much.
        let change = sun_travel(&at(2., 0.4), &at(0., 0.), [0.01; 2]);
        assert!(change.diffuse * 32. < 1., "{}", change.diffuse);
        // He walks out of a room with a fire into the night.
        let out = sun_travel(&at(0., 0.4), &at(0., 0.4), [0.0104, 0.01]);
        assert!((0.1..0.9).contains(&(out.diffuse * 32.)) && out.direct * 110. < 0.9);
    }

    #[test]
    fn a_fading_lamp_keeps_its_history_but_a_switch_cuts_it() {
        let lamps = [
            Vec4::new(12.1, 11.44, 10.3, 0.),
            Vec4::new(5.2, 5.6, 6.2, 0.),
        ];
        assert_eq!(dimming(lamps, lamps), 0.);
        // The fastest step of the eight second inspection fade at 60 Hz.
        let fade = dimming([lamps[0] * 0.9991, lamps[1]], lamps);
        assert!(fade > 0. && 32. * fade < 0.05, "{fade}");
        for next in [
            [Vec4::ZERO, lamps[1]],
            [lamps[0], Vec4::ZERO],
            [lamps[0], lamps[1] * 1.2],
        ] {
            assert!(32. * dimming(next, lamps) >= 1.);
            assert!(32. * dimming(lamps, next) >= 1.);
        }
        assert_eq!(dimming([Vec4::ZERO; 2], [Vec4::ZERO; 2]), 0.);
    }

    #[test]
    fn jump_and_rapid_turn_cut_but_an_uphill_run_survives() {
        let a = Camera::new(Vec3::ZERO, Vec3::Y, 82.).unwrap();
        let mut b = a;
        b.eye = Vec3::new(0.3, 0.4, 0.22);
        assert!(continuous(a, b));
        b.eye.x += 0.1;
        assert!(!continuous(a, b));
        b.eye = Vec3::Z;
        assert!(!continuous(a, b));
        b.eye = Vec3::ZERO;
        b.forward = Vec3::X;
        assert!(!continuous(a, b));
    }

    #[test]
    fn rotation_cost_does_not_depend_on_distance_from_map_origin() {
        let half = Vec3::new(0.43, 0.21, 0.16);
        let angle = 2.65 / 60.;
        let expected = 2. * half.truncate().length() * f32::sin(angle * 0.5);
        for origin in [
            Vec3::ZERO,
            Vec3::new(-4.798, 15.806, 1.24),
            Vec3::new(111., -208., -3.),
        ] {
            let part = Receiver::new(1, origin - half, origin + half);
            let spin = Mat4::from_rotation_z(angle);
            let current = Mat4::from_translation(origin) * spin * Mat4::from_translation(-origin);
            let frames = [Mat4::IDENTITY; 2];
            let turn = travel(&[part], &[spin, current], &frames);
            assert!(
                (turn - expected).abs() < 0.00004,
                "motion {turn} at {origin}"
            );
        }
    }
}
