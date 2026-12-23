//! The ale in a cup that is tilted. Its surface stays level, and under it is
//! as much as he has left.
use glam::{Mat4, Vec2, Vec2Swizzles, Vec3};
use std::f32::consts::PI;

/// The inside of the cup from the floor to the rim: heights over the middle of
/// the hand that holds it, and radii. tools/blender/food.py turns it like that.
const INSIDE: [[f32; 2]; 11] = [
    [-0.0360, 0.0042],
    [-0.0345, 0.0049],
    [-0.0320, 0.0121],
    [-0.0280, 0.0229],
    [-0.0230, 0.0323],
    [-0.0180, 0.0352],
    [-0.0100, 0.0366],
    [0.0000, 0.0377],
    [0.0200, 0.0390],
    [0.0400, 0.0405],
    [0.0565, 0.0419],
];
const FLOOR: f32 = INSIDE[0][0];
const RIM: [f32; 2] = INSIDE[10];
/// The height of the ale in the model, which is full, and the radius of its
/// surface there. That goes a little into the wood.
const FULL: f32 = 0.046;
const WIDE: f32 = 0.0422;
const INTO: f32 = 0.0012;
/// Nobody tilts it further than this for the last drop, in radians.
const DRAINED: f32 = 1.48;
const SLICES: usize = 32;

fn radius(z: f32) -> f32 {
    let k = INSIDE.partition_point(|p| p[0] < z).clamp(1, 10);
    let [a, b] = [INSIDE[k - 1], INSIDE[k]];
    a[1] + (b[1] - a[1]) * ((z - a[0]) / (b[0] - a[0])).clamp(0., 1.)
}

/// Cubic metres under a level in a cup that leans. Heights go straight up
/// from the middle of the hand. A cup that stands upright is taken to lean a
/// little, or the ale would come and go slice by slice.
fn under(level: f32, lean: Vec2) -> f32 {
    let step = (RIM[0] - FLOOR) / SLICES as f32;
    let slice = |k: usize| {
        let z = FLOOR + step * (k as f32 + 0.5);
        let r = radius(z);
        let d = ((level - z * lean.y) / lean.x.max(0.04)).clamp(-r, r);
        r * r * (0.5 * PI + (d / r).asin()) + d * (r * r - d * d).max(0.).sqrt()
    };
    (0..SLICES).map(slice).sum::<f32>() * step
}

/// The level at the lowest place of the rim.
fn brim(lean: Vec2) -> f32 {
    RIM[0] * lean.y - RIM[1] * lean.x
}

/// Where a value that only grows gets to `goal`.
fn when([mut low, mut high]: [f32; 2], goal: f32, value: impl Fn(f32) -> f32) -> f32 {
    for _ in 0..22 {
        let middle = 0.5 * (low + high);
        if value(middle) < goal {
            low = middle;
        } else {
            high = middle;
        }
    }
    0.5 * (low + high)
}

fn whole() -> f32 {
    under(FULL, Vec2::Y)
}

/// How far the cup leans when what is left of the ale comes to the rim, in
/// radians.
pub(super) fn reaches(left: f32) -> f32 {
    let room = |angle: f32| {
        let lean = Vec2::from_angle(angle).yx();
        -under(brim(lean), lean)
    };
    when([0., DRAINED], -left * whole(), room)
}

/// The surface of the ale for a cup in this place, out of the one in the
/// model. Nothing when he has drunk it.
pub(crate) fn surface(cup: Mat4, left: f32) -> Option<Mat4> {
    if left <= 1e-3 {
        return None;
    }
    let up = (cup.transpose().transform_vector3(Vec3::Z)).normalize();
    let aside = up.truncate();
    let lean = Vec2::new(aside.length(), up.z);
    let across = aside.try_normalize().unwrap_or(Vec2::X).extend(0.);
    let level = when([-0.08, 0.08], left * whole(), |level| under(level, lean));
    let level = level.min(brim(lean));
    // From one side of the cup to the other, the way it leans.
    let way = across * lean.y - Vec3::Z * lean.x;
    let at = |s: f32| up * level + way * s;
    let inside = |s: f32| {
        let p = at(s);
        (FLOOR..=RIM[0]).contains(&p.z) && p.dot(across).abs() <= radius(p.z)
    };
    let steps = (-120..=120).map(|k| k as f32 * 0.00075);
    let (low, high) = steps
        .filter(|&s| inside(s))
        .fold((f32::MAX, f32::MIN), |(a, b), s| (a.min(s), b.max(s)));
    if low > high {
        return None;
    }
    let middle = at(0.5 * (low + high));
    let [r, off] = [radius(middle.z), middle.dot(across)];
    let half = [0.5 * (high - low), (r * r - off * off).max(0.).sqrt()];
    let [long, wide] = half.map(|half| (half + INTO) / WIDE);
    let turned = Mat4::from_cols(
        (way * long).extend(0.),
        (Vec3::Z.cross(across) * wide).extend(0.),
        up.extend(0.),
        middle.extend(1.),
    );
    Some(cup * turned * Mat4::from_translation(Vec3::NEG_Z * FULL))
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::f32::consts::TAU;

    #[test]
    fn the_ale_in_a_cup_is_level_and_as_much_as_he_left() {
        let whole = volume(Mat4::IDENTITY, Vec3::Z * FULL);
        assert!((3.1e-4..3.6e-4).contains(&whole), "{whole} cubic metres");
        for left in [1., 0.76, 0.5, 0.31, 0.1, 0.03] {
            for lean in [0., 0.02, 0.2, 0.6, 1., 1.4] {
                // Any further and it would run out.
                let lean = f32::min(lean, reaches(left));
                let cup = Mat4::from_translation(Vec3::new(3., -2., 1.4))
                    * Mat4::from_rotation_z(0.7)
                    * Mat4::from_rotation_x(-lean);
                let surface = surface(cup, left).expect("he has not drunk all of it");
                let up = surface.transform_vector3(Vec3::Z).normalize();
                assert!(
                    up.distance(Vec3::Z) < 1e-4,
                    "{left} {lean} is not level: {up}"
                );
                let middle = surface.transform_point3(Vec3::Z * FULL);
                let within = volume(cup, cup.inverse().transform_point3(middle));
                let off = within - left * whole;
                assert!(
                    off.abs() < 0.015 * whole,
                    "{left} {lean}: {off} of {whole} too much"
                );
                // Its edge is in the wood, which is 4.2 mm thick.
                for k in 0..24 {
                    let (sin, cos) = (TAU * k as f32 / 24.).sin_cos();
                    let edge = Vec3::new(WIDE * cos, WIDE * sin, FULL);
                    let edge = surface.transform_point3(edge);
                    let edge = cup.inverse().transform_point3(edge);
                    let deep = depth(edge);
                    assert!(deep < 0.004, "{left} {lean}: {deep} m into the wood");
                    assert!(edge.z < RIM[0] + 0.0015, "{left} {lean}: over the rim");
                }
            }
        }
        assert!(surface(Mat4::IDENTITY, 0.).is_none());
    }

    /// How far a place is from the inside of the cup, in metres.
    fn depth(place: Vec3) -> f32 {
        let p = Vec2::new(place.truncate().length(), place.z);
        if p.y >= FLOOR && p.x <= radius(p.y) {
            return 0.;
        }
        let mut near = f32::MAX;
        let mut from = Vec2::new(0., FLOOR);
        for to in INSIDE.map(|[z, r]| Vec2::new(r, z)) {
            let way = to - from;
            let t = (p - from).dot(way) / way.length_squared();
            near = near.min(p.distance(from + way * t.clamp(0., 1.)));
            from = to;
        }
        near
    }

    /// Cubic metres of the inside of a cup under a level through this place of it.
    fn volume(cup: Mat4, place: Vec3) -> f32 {
        let up = cup.transpose().transform_vector3(Vec3::Z).normalize();
        let step = 0.001;
        let mut sum = 0.;
        for k in 0..93 {
            let z = FLOOR + (k as f32 + 0.5) * step;
            let r = radius(z);
            for i in -42..42 {
                for j in -42..42 {
                    let p = Vec3::new(i as f32 + 0.5, j as f32 + 0.5, 0.) * step + Vec3::Z * z;
                    if p.truncate().length() < r && (p - place).dot(up) < 0. {
                        sum += step * step * step;
                    }
                }
            }
        }
        sum
    }
}
