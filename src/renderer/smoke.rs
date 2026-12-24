//! Smoke from the louvres of a town. Only the nearest plumes are drawn, and
//! one that comes near or goes away does so little by little. See smoke.glsl.
use glam::{Vec3, Vec4};

/// Plumes of one picture. See frame.glsl.
pub(super) const PLUMES: usize = 8;
/// Metres from the eye at which a plume is lost in the air, and within which
/// the next one behind the last takes its place.
const REACH: f32 = 240.;
const SHARE: f32 = 12.;

/// How many of them are seen from here, and which.
pub(super) fn near(all: &[Vec4], eye: Vec3) -> (u32, [Vec4; PLUMES]) {
    let mut out = [Vec4::ZERO; PLUMES];
    let far = |it: &Vec4| it.truncate().distance(eye);
    let mut some: Vec<_> = (all.iter())
        .map(|it| (far(it), *it))
        .filter(|(far, it)| *far < REACH && it.w > 0.)
        .collect();
    some.sort_by(|a, b| a.0.total_cmp(&b.0));
    let end = some.get(PLUMES).map_or(REACH, |(far, _)| *far);
    some.truncate(PLUMES);
    for (place, (far, it)) in out.iter_mut().zip(&some) {
        let left = ((end - far) / SHARE).min((REACH - far) / (4. * SHARE));
        *place = it.truncate().extend(it.w * left.clamp(0., 1.));
    }
    (some.len() as u32, out)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_plume_never_appears_or_goes_at_once() {
        let all: Vec<_> = (0..40)
            .map(|i| Vec3::new(9. * (i % 8) as f32, 11. * (i / 8) as f32, 8.).extend(1.))
            .collect();
        let look = |x: f32| {
            let (n, seen) = near(&all, Vec3::new(x, 20., 2.));
            let mut strong = vec![0.; all.len()];
            for it in &seen[..n as usize] {
                let i = all.iter().position(|a| a.truncate() == it.truncate());
                strong[i.unwrap()] = it.w;
            }
            strong
        };
        let mut last = look(-300.);
        assert!(last.iter().all(|&w| w == 0.));
        for step in 1..12000 {
            let now = look(-300. + 0.05 * step as f32);
            let most = now.iter().zip(&last).map(|(a, b)| (a - b).abs());
            assert!(most.fold(0., f32::max) < 0.02, "at step {step}");
            last = now;
        }
    }
}
