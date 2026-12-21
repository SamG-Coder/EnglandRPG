//! Swept contact between the two tapered blades. The same geometrical
//! test applies to an intentional cover and a coincidental crossing.
use super::Blade;
use glam::Vec3;

#[derive(Clone, Copy)]
pub(super) struct Clash {
    pub point: Vec3,
    pub normal: Vec3,
    pub fraction: f32,
}

impl Blade {
    fn at_time(self, b: Self, t: f32) -> Self {
        Self {
            base: self.base.lerp(b.base, t),
            tip: self.tip.lerp(b.tip, t),
            edge: self.edge.lerp(b.edge, t).normalize_or(self.edge),
        }
    }

    fn support(self, along: f32, n: Vec3) -> f32 {
        let width = 0.020 * (1. - along.powi(3)) * (1. - along * 0.36);
        let thickness = 0.0036 - 0.002 * along;
        thickness + (width - thickness).max(0.) * n.dot(self.edge).abs()
    }

    /// Closest pair on the finite segments. Recompute after clamping
    /// endpoints to cover nearly parallel edges and point-to-point hits.
    fn closest(self, b: Self) -> (f32, f32) {
        let u = self.tip - self.base;
        let v = b.tip - b.base;
        let w = self.base - b.base;
        let aa = u.dot(u).max(1e-8);
        let ab = u.dot(v);
        let bb = v.dot(v).max(1e-8);
        let ac = u.dot(w);
        let bc = v.dot(w);
        let det = aa * bb - ab * ab;
        let mut s = if det > 1e-7 {
            ((ab * bc - bb * ac) / det).clamp(0., 1.)
        } else {
            0.
        };
        let t = ((bc + ab * s) / bb).clamp(0., 1.);
        s = ((ab * t - ac) / aa).clamp(0., 1.);
        (s, t)
    }
}
pub(super) fn sweep(old: [Blade; 2], new: [Blade; 2]) -> Option<Clash> {
    let mut travel = 0.;
    let bounds: [(Vec3, Vec3); 2] = std::array::from_fn(|i| {
        let a = old[i];
        let b = new[i];
        travel += a.base.distance(b.base).max(a.tip.distance(b.tip));
        (
            a.base.min(a.tip).min(b.base).min(b.tip),
            a.base.max(a.tip).max(b.base).max(b.tip),
        )
    });
    if (bounds[0].0.max(bounds[1].0) - bounds[0].1.min(bounds[1].1)).max_element() > 0.041 {
        return None;
    }
    let steps = (travel / 0.003).ceil().clamp(1., 256.) as u32;
    for i in 0..=steps {
        let t = i as f32 / steps as f32;
        let a = old[0].at_time(new[0], t);
        let b = old[1].at_time(new[1], t);
        let (s, u) = a.closest(b);
        let p = a.base.lerp(a.tip, s);
        let q = b.base.lerp(b.tip, u);
        if p.distance_squared(q) > 0.041 * 0.041 {
            continue;
        }
        let relative =
            |k: usize, v: f32| new[k].base.lerp(new[k].tip, v) - old[k].base.lerp(old[k].tip, v);
        let speed = relative(0, s) - relative(1, u);
        let n = (p - q).normalize_or(-speed.normalize_or_zero());
        if speed.dot(n) >= -1e-6 {
            continue;
        }
        if (p - q).length() <= a.support(s, n) + b.support(u, n) {
            return Some(Clash {
                point: (p + q) * 0.5,
                normal: n,
                fraction: t,
            });
        }
    }
    None
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn swept_thin_edges_hit_and_miss_on_different_planes() {
        let a = |z: f32| Blade {
            base: Vec3::Z * z,
            tip: Vec3::X * 0.7 + Vec3::Z * z,
            edge: Vec3::Y,
        };
        let b = Blade {
            base: Vec3::new(0.267, -0.31, 0.),
            tip: Vec3::new(0.267, 0.39, 0.),
            edge: Vec3::X,
        };
        let c = sweep([a(-0.08), b], [a(0.08), b]).unwrap();
        assert!((0.43..0.51).contains(&c.fraction));
        assert!(c.point.distance(Vec3::X * 0.267) < 0.004);
        assert!(sweep([a(-0.08), b], [a(-0.011), b]).is_none());
        assert!(sweep([a(0.001), b], [a(0.1), b]).is_none());
    }
}
