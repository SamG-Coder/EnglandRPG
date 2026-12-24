//! A saddle with the back of the horse below it, as the clothes of the man in
//! it meet them: a long round, and two bows that stand up from it. Measured on
//! the fitted saddle, in metres of the horse who stands square.
use super::{Lane, Points, Rigid, Vec3};

/// The round as it is seen from behind: how high its middle is, half of its
/// breadth, and how far it goes up and down from there.
const MIDDLE: f32 = 0.87;
const BROAD: f32 = 0.275;
const UP: f32 = 0.441;
const DOWN: f32 = 0.33;
/// The front bow and the rear one: where along the horse, half of how much it
/// spreads at its foot, half of its breadth, and how far it goes up from the
/// middle of the round.
const BOWS: [[f32; 4]; 2] = [[-0.300, 0.09, 0.17, 0.550], [0.155, 0.11, 0.235, 0.540]];
/// Away from them it has gone down into the round, and it ends in there.
const FOOT: f32 = 0.36;
const INSIDE: f32 = 0.2;
/// Cloth has some thickness and keeps this far away.
const KEEPS: f32 = 0.005;

#[derive(Clone, Copy, Debug)]
pub(crate) struct Saddle {
    /// Takes a place of the horse who stands square to where it is now.
    pub place: Rigid,
    /// How big he is against the one that was measured.
    pub size: f32,
}

impl Saddle {
    pub(super) fn between(self, end: Self, t: f32) -> Self {
        Self {
            place: self.place.between(end.place, t),
            ..end
        }
    }

    /// The same one as it is seen from somewhere else.
    pub(super) fn seen(self, from: Rigid) -> Self {
        Self {
            place: from.then(self.place),
            ..self
        }
    }

    /// How far eight points are from touching it, less than nothing inside of
    /// it, and the shortest way out for each.
    #[inline(always)]
    pub(super) fn off(&self, p: Points) -> (Points, Lane) {
        let all = Lane::all;
        let axes = [Vec3::X, Vec3::Y, Vec3::Z].map(|v| Points::all(self.place.rotation * v));
        let from = p - Points::all(self.place.offset);
        let [x, y, z] = axes.map(|axis| from.dot(axis) * all(1. / self.size));
        let z = z - all(MIDDLE);
        let (zero, one, tiny) = (all(0.), all(1.), all(1e-6));

        let tall = z.below(zero, all(DOWN), all(UP));
        let (u, v) = (x / all(BROAD), z / tall);
        let (a, c) = (u / all(BROAD), v / tall);
        let far = (u * u + v * v + tiny).sqrt();
        let steep = (a * a + c * c + tiny).sqrt();
        let round = (far - one) * far / steep;
        let out = Points {
            x: a,
            y: zero,
            z: c,
        } * (one / steep);

        // Rounder than round, so that its shoulders are square.
        let pick = |k: usize| y.below(all(-0.1), all(BOWS[0][k]), all(BOWS[1][k]));
        let [at, spread, broad, top] = [0, 1, 2, 3].map(pick);
        let t = (y - at) / spread;
        let near = (one - t * t).max(zero);
        let stands = top - all(FOOT);
        let tall = all(FOOT) + stands * near * near;
        let slope = all(-4.) * stands * t * near / spread;
        let (u, v) = (x / broad, z.max(zero) / tall);
        let (u2, v2) = (u * u, v * v);
        let far = (u2 * u2 + v2 * v2 + tiny).sqrt().sqrt();
        let (a, c) = (u2 * u / broad, v2 * v / tall);
        let b = zero - c * v * slope;
        let steep = (a * a + b * b + c * c + tiny).sqrt();
        let bow = (far - one) * far * far * far / steep;
        let bow = z.below(all(INSIDE), all(1.), bow);
        let over = Points { x: a, y: b, z: c } * (one / steep);

        let which = |bow_way: Lane, round_way: Lane| (bow - round).below(zero, bow_way, round_way);
        let way = Points {
            x: which(over.x, out.x),
            y: which(over.y, out.y),
            z: which(over.z, out.z),
        };
        let way = axes[0] * way.x + axes[1] * way.y + axes[2] * way.z;
        (way, bow.min(round) * all(self.size) - all(KEEPS))
    }

    /// The same for one point.
    #[cfg(test)]
    pub(crate) fn clear(&self, p: Vec3) -> (Vec3, f32) {
        let (way, off) = self.off(Points::all(p));
        (Vec3::new(way.x.0[0], way.y.0[0], way.z.0[0]), off.0[0])
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use glam::Quat;

    fn saddle() -> Saddle {
        Saddle {
            place: Rigid {
                rotation: Quat::from_rotation_z(0.7) * Quat::from_rotation_x(0.1),
                offset: Vec3::new(0.3, -2., 0.04),
            },
            size: 1.,
        }
    }

    #[test]
    fn it_lies_where_the_fitted_saddle_does() {
        let it = saddle();
        // Seat, both bows at the top and at the shoulder, and the flank.
        for (x, y, z) in [
            (0., -0.08, 1.313),
            (0., 0., 1.314),
            (0.171, -0.18, 1.20),
            (0.238, -0.18, 1.08),
            (0., -0.30, 1.42),
            (0.12, -0.30, 1.365),
            (0., 0.155, 1.41),
            (0.161, 0.155, 1.36),
            (0.275, 0., 0.86),
        ] {
            for s in [-1., 1.] {
                let (_, off) = it.clear(it.place.point(Vec3::new(s * x, y, z)));
                assert!((off + KEEPS).abs() < 0.02, "{off} at {x} {y} {z}");
            }
        }
    }

    #[test]
    fn a_few_steps_the_way_out_lead_out() {
        let it = saddle();
        for i in 0..4000 {
            let part = |k: f32| (i as f32 * k).fract() - 0.5;
            let p = Vec3::new(0.6 * part(0.618), 0.8 * part(0.755), 1. + 0.9 * part(0.383));
            let mut at = it.place.point(p);
            for _ in 0..24 {
                let (way, off) = it.clear(at);
                assert!((way.length() - 1.).abs() < 0.02, "{way} at {p}");
                at -= way * off.clamp(-0.03, 0.);
            }
            let (_, off) = it.clear(at);
            assert!(off > -0.004, "{off} from {p}");
        }
    }
}
