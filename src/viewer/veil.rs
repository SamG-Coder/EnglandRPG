//! The lens follows him a few metres behind, and in a narrow street somebody
//! soon walks between the two. Then the lens looks past whoever it is. The
//! picture shows what lies behind, and his shadow and his place in a puddle
//! stay.
use crate::people::{
    Frame,
    joint::{HEAD, PELVIS},
};
use glam::{Vec2, Vec3};

/// Nearer to the lens than this many metres somebody is only a dark edge of
/// the picture.
const TOUCHES: f32 = 0.85;
/// Nearer than this he covers the man whom the lens follows, if the line
/// between the two passes him by less than the second number. Farther away he
/// is as large as others in the picture and just walks by. C
const COVERS: f32 = 1.8;
const ASIDE: f32 = 0.4;
/// Whoever stands so near to the man himself has to do with him.
const HIS: f32 = 0.7;
/// Once he is not shown, he has to be so much farther away for it to end, or
/// he would come and go at every step.
const AGAIN: f32 = 0.2;

/// The middle of his head and of his hips.
fn axis(frame: &Frame) -> [Vec3; 2] {
    let at = |joint, height| frame.joint(joint).point(Vec3::Z * height);
    [at(HEAD, 1.62), at(PELVIS, 0.95)]
}

/// How far a place is from the line between two others, and how far along the
/// line that is.
fn off(place: Vec2, from: Vec2, to: Vec2) -> [f32; 2] {
    let long = from.distance(to).max(1e-3);
    let on = (to - from) / long;
    let along = (place - from).dot(on).clamp(0., long);
    [place.distance(from + along * on), along]
}

/// Those past whom it looks, by their numbers.
#[derive(Default)]
pub(super) struct Veil(Vec<usize>);

impl Veil {
    /// The first of the people is the one whom the lens follows. `free` says
    /// that he goes about and does not fight, for then those around him belong
    /// into the picture.
    pub fn looks_past(&mut self, lens: Vec3, people: &[Frame], free: bool) -> Vec<usize> {
        let Some((him, others)) = people.split_first() else {
            return vec![];
        };
        let [his, _] = axis(him);
        let far = lens.distance(his);
        let was = std::mem::take(&mut self.0);
        let hidden = others.iter().zip(1..).filter(|(other, i)| {
            let more = if was.contains(i) { AGAIN } else { 0. };
            let [head, hips] = axis(other);
            let part = ((lens - hips).dot(head - hips) / head.distance_squared(hips).max(1e-3))
                .clamp(0., 1.);
            if lens.distance(hips.lerp(head, part)) < TOUCHES + more {
                return true;
            }
            let [aside, along] = off(head.truncate(), lens.truncate(), his.truncate());
            // The line can pass over him as well.
            let high = lens.z + (his.z - lens.z) * along / far.max(1e-3);
            free && along > 0.
                && along < COVERS.min(far - HIS) + more
                && aside < ASIDE + more
                && high < head.z + 0.3
        });
        self.0 = hidden.map(|(_, i)| i).collect();
        self.0.clone()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::people::{JOINTS, Rigid};
    use glam::Quat;

    fn at(x: f32, y: f32) -> Frame {
        Frame {
            time: 0.,
            root: Vec3::new(x, y, 0.),
            facing: None,
            joints: [Rigid {
                rotation: Quat::IDENTITY,
                offset: Vec3::ZERO,
            }; JOINTS],
            press: None,
            bath: None,
            again: false,
        }
    }

    /// He stands at the middle, and the lens three metres south of him.
    fn past(others: &[Frame], free: bool) -> Vec<usize> {
        let people: Vec<_> = std::iter::once(at(0., 0.)).chain(others.to_vec()).collect();
        Veil::default().looks_past(Vec3::new(0.35, -3., 1.9), &people, free)
    }

    #[test]
    fn the_lens_looks_past_whoever_is_between_them_and_past_nobody_else() {
        // Right before the lens, behind it, on the way to him, aside, near to
        // him, and beyond him.
        let all = [
            at(0.3, -2.4),
            at(0.5, -3.5),
            at(0.2, -1.5),
            at(1.3, -1.8),
            at(0.1, -0.6),
            at(0., 1.5),
        ];
        assert_eq!(past(&all, true), [1, 2, 3]);
        assert_eq!(past(&all, false), [1, 2]);
        assert!(past(&[], true).is_empty());
    }

    #[test]
    fn nobody_comes_and_goes_at_every_step() {
        let mut veil = Veil::default();
        let mut turns = 0;
        let mut last = false;
        for i in 0..200 {
            // He walks across behind him and sways a little.
            let x = -1.5 + 0.015 * i as f32 + 0.05 * (i as f32 * 0.9).sin();
            let people = [at(0., 0.), at(x, -1.6)];
            let now = !veil
                .looks_past(Vec3::new(0., -3., 1.9), &people, true)
                .is_empty();
            turns += u32::from(now != last);
            last = now;
        }
        assert_eq!(turns, 2);
    }
}
