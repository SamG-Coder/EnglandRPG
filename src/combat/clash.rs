//! Contact between the two tapered blades. The same geometrical test
//! applies to an intentional cover and a coincidental crossing. Steps are
//! divided until neither blade can pass the other between two tests.
use super::Blade;
use glam::Vec3;

#[derive(Clone, Copy)]
pub(super) struct Clash {
    pub point: Vec3,
    pub normal: Vec3,
}

impl Blade {
    fn support(self, along: f32, n: Vec3) -> f32 {
        let [width, thickness] = self.make.girth(along);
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

/// How far the blades move against each other while they pass, or nothing
/// if they stay clear during the step.
pub(super) fn reach(now: [Blade; 2], ahead: [Blade; 2]) -> f32 {
    let bounds: [(Vec3, Vec3); 2] = std::array::from_fn(|i| {
        let (a, b) = (now[i], ahead[i]);
        (
            a.base.min(a.tip).min(b.base).min(b.tip),
            a.base.max(a.tip).max(b.base).max(b.tip),
        )
    });
    if (bounds[0].0.max(bounds[1].0) - bounds[0].1.min(bounds[1].1)).max_element() > 0.05 {
        return 0.;
    }
    (0..2)
        .map(|i| {
            let (a, b) = (now[i], ahead[i]);
            a.base.distance(b.base).max(a.tip.distance(b.tip))
        })
        .sum()
}

pub(super) fn touch(a: Blade, b: Blade) -> Option<Clash> {
    let (s, u) = a.closest(b);
    let p = a.base.lerp(a.tip, s);
    let q = b.base.lerp(b.tip, u);
    if p.distance_squared(q) > 0.041 * 0.041 {
        return None;
    }
    let normal = (p - q).try_normalize()?;
    ((p - q).length() <= a.support(s, normal) + b.support(u, normal)).then_some(Clash {
        point: (p + q) * 0.5,
        normal,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn thin_blades_touch_only_where_they_cross() {
        let a = |z: f32| Blade {
            base: Vec3::Z * z,
            tip: Vec3::X * 0.7 + Vec3::Z * z,
            edge: Vec3::Y,
            make: Default::default(),
        };
        let b = Blade {
            base: Vec3::new(0.267, -0.31, 0.),
            tip: Vec3::new(0.267, 0.39, 0.),
            edge: Vec3::X,
            make: Default::default(),
        };
        let c = touch(a(-0.004), b).unwrap();
        assert!(c.point.distance(Vec3::X * 0.267) < 0.004);
        assert!(c.normal.distance(Vec3::NEG_Z) < 1e-4);
        assert!(touch(a(-0.011), b).is_none() && touch(a(0.011), b).is_none());
        // A fast pass is noticed before either blade gets there.
        assert!((reach([a(-0.08), b], [a(0.08), b]) - 0.16).abs() < 1e-5);
        assert_eq!(reach([a(0.2), b], [a(0.1), b]), 0.);
    }
}
