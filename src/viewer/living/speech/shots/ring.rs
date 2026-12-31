//! One picture with everybody in it, when more than two speak with each other.
//!
//! The line between two of them says nothing about the third. So the lens is
//! tried all round them. Whoever speaks shows his face, no head is behind
//! another one, and nobody stands before the others with his back to it.
use super::*;

/// So many places round them are tried, with each of these lenses.
const ROUND: usize = 48;
const LENSES: [f32; 2] = [40., 48.];
/// Heads and shoulders fill this share of the width, near and in a wide one.
const FILLS: [f32; 2] = [0.74, 0.56];
/// Half of the width of somebody's shoulders, and the height of a head above
/// the eyes, in metres.
const SHOULDER: f32 = 0.26;
const BROW: f32 = 0.2;
/// Between the way from the lens to a face and everybody else there is at
/// least so much room, in metres, and nobody is nearer to the lens than that.
const ROOM: f32 = 0.3;
const NEAREST: f32 = 1.3;
/// Whoever speaks is seen from the side at least, and from the front if there
/// is a place for it. All others do not turn their backs to it. Their bodies are
/// turned to the middle between them, and none of them stands with his back
/// right before it if there is another place. Cosines, where 0 is from the side.
pub(super) const SPEAKS: f32 = 0.04;
const HEARS: f32 = -0.6;
const BACK: f32 = -0.8;
/// He does not come nearer to the other ones than this, in metres.
const BESIDE: f32 = 0.95;
/// Somebody who only passes by and is so near to a face in the picture looks as
/// if he grew out of it. Radians.
const GROWN: f32 = 0.09;

/// Whether it is the picture of all of them that is wanted.
pub(super) fn wants(want: Want, all: &[Face]) -> bool {
    all.len() > 2 && matches!(want.shot, Shot::Both | Shot::Wide)
}

/// Where somebody looks while one of them speaks: he at the one to whom he
/// says it, and everybody else at him.
pub(super) fn looks(all: &[Face], want: Want, k: usize) -> Vec2 {
    let to = if k == want.of { want.with } else { want.of };
    flat(all[to].eyes - all[k].eyes)
}

fn mean(all: &[Face]) -> Vec3 {
    all.iter().map(|it| it.eyes).sum::<Vec3>() / all.len() as f32
}

/// The point between the outermost of them, as one sees them from there.
pub(super) fn middle(all: &[Face], eye: Vec3) -> Vec3 {
    let to = mean(all) - eye;
    let way = flat(to);
    let turns = all.iter().map(|it| way.angle_to(flat(it.eyes - eye)));
    let (least, most) = turns.fold((f32::MAX, f32::MIN), |(a, b), it| (a.min(it), b.max(it)));
    let level = Vec2::from_angle(0.5 * (least + most)).rotate(way) * to.truncate().length();
    eye + level.extend(to.z)
}

/// How good a place is, or nothing if somebody is hidden from there, turns his
/// back to it or is too near.
fn worth(all: &[Face], want: Want, eye: Vec3) -> Option<f32> {
    let mut free = f32::MAX;
    for (k, it) in all.iter().enumerate() {
        let body = [it.eyes, it.eyes - Vec3::Z * 0.7];
        let rest = all.iter().enumerate().filter(|(j, _)| *j != k);
        free = rest.fold(free, |free, (_, it)| free.min(passes(eye, it.eyes, body)));
        let least = if it.light { FEW } else { NEAREST };
        if it.eyes.distance(eye) < least {
            return None;
        }
    }
    let front = |k: usize| looks(all, want, k).dot(flat(eye - all[k].eyes));
    let speaks = front(want.of);
    let others = (0..all.len()).filter(|k| *k != want.of).map(front);
    let (least, sum) = others.fold((1f32, 0.), |(a, b), it| (a.min(it), b + it.min(0.6)));
    let mid = mean(all);
    let bodies = all
        .iter()
        .map(|it| flat(mid - it.eyes).dot(flat(eye - it.eyes)));
    let (back, open) = bodies.fold((1f32, 0.), |(a, b), it| (a.min(it), b + it.min(0.3)));
    (free >= ROOM && speaks >= SPEAKS && least >= HEARS).then(|| {
        1.2 * speaks.min(0.8) + 0.5 * sum + 0.4 * open - (8. * (BACK - back)).clamp(0., 1.)
            + 0.5 * free.min(0.7)
    })
}

/// The picture of everybody from there.
fn take(all: &[Face], want: Want, eye: Vec3, fov: f32) -> Take {
    let of = all[want.of].eyes;
    let way = flat(all[want.with].eyes - of);
    let left = way.perp_dot((eye - of).truncate()) >= 0.;
    let side = if left { 1. } else { -1. };
    Take {
        want,
        side,
        from: axes(all, want, side).map(|it| it.dot(eye - of)).into(),
        at: Vec2::new(0., 0.24),
        fov,
        hands: false,
        opening: 0.004,
    }
}

/// How far from the middle the lens has to be for all of them to fit in.
fn fits(all: &[Face], dir: Vec2, fov: f32, wide: bool) -> (Vec2, f32) {
    let mid = mean(all);
    let wide_ = 0.5 * fov.to_radians();
    let share = FILLS[usize::from(wide)] * wide_.tan();
    let across = |it: &Face| (it.eyes - mid).truncate().dot(dir.perp());
    let (least, most) =
        (all.iter().map(across)).fold((f32::MAX, f32::MIN), |(a, b), it| (a.min(it), b.max(it)));
    let centre = mid.truncate() + dir.perp() * 0.5 * (least + most);
    let far = |it: &Face| {
        let way = it.eyes.truncate() - centre;
        let side = (way.dot(dir.perp()).abs() + SHOULDER) / share;
        let up = ((it.eyes.z - mid.z).abs() + BROW) / (share / WIDE);
        way.dot(dir) + side.max(up)
    };
    (centre, all.iter().map(far).fold(0., f32::max))
}

impl Set<'_> {
    /// The best place round them that is free.
    pub(super) fn ring(&self, want: Want, last: Option<(&Take, &Seen)>) -> Option<(Take, Seen)> {
        let all = self.all;
        let wide = want.shot == Shot::Wide;
        let mid = mean(all);
        let before = last.filter(|(take, _)| wants(take.want, all));
        let mut places = vec![];
        for (k, fov) in (0..ROUND).flat_map(|k| LENSES.map(|fov| (k, fov))) {
            let dir = Vec2::from_angle(std::f32::consts::TAU * k as f32 / ROUND as f32);
            let (centre, far) = fits(all, dir, fov, wide);
            let up = mid.z + if wide { 0.2 } else { 0.03 };
            let eye = (centre + dir * far).extend(up);
            let Some(mut worth) = worth(all, want, eye) else {
                continue;
            };
            // From the other side of two of them they would change places in
            // the picture, and a small step looks like a fault.
            let crosses = (0..all.len()).any(|a| {
                let to = (a + 1) % all.len();
                let want = Want {
                    shot: want.shot,
                    of: a,
                    with: to,
                };
                take(all, want, eye, fov).side != self.hand(want)
            });
            let steps = before
                .is_some_and(|(_, seen)| flat(seen.camera.eye - mid).angle_to(dir).abs() < TURNS);
            worth -= 0.3 * f32::from(u8::from(crosses)) + f32::from(u8::from(steps));
            worth -= 0.1 * (far - 2.5).max(0.);
            let grows = self.others.iter().any(|[head, _]| {
                let near = |it: &Face| (it.eyes - eye).angle_between(*head - eye) < GROWN;
                all.iter().any(near)
            });
            worth -= 0.5 * f32::from(u8::from(grows));
            places.push((worth, take(all, want, eye, fov)));
        }
        places.sort_by(|a, b| b.0.total_cmp(&a.0));
        places.into_iter().find_map(|(_, take)| {
            let seen = take.seen(all)?;
            (self.admits(&take, &seen, true) && self.is_open(&take, &seen)).then_some((take, seen))
        })
    }

    /// The picture of all of them stays while somebody else speaks, if it shows
    /// his face as well.
    pub fn keeps(&self, want: Want, (last, seen): (&Take, &Seen)) -> Option<(Take, Seen)> {
        let all = self.all;
        if !wants(want, all) || !wants(last.want, all) {
            return None;
        }
        worth(all, want, seen.camera.eye)?;
        let want = Want {
            shot: last.want.shot,
            ..want
        };
        let take = take(all, want, seen.camera.eye, last.fov);
        let seen = take.seen(all)?;
        (self.admits(&take, &seen, true) && self.is_open(&take, &seen)).then_some((take, seen))
    }
}

/// Where he stands best with two others, when he has come up to one of them at
/// `at`: as near to where he is as he can, but not in a row with them.
pub(in crate::viewer::living::speech) fn stands(
    him: Vec2,
    at: Vec2,
    rest: &[Vec2],
    clear: impl Fn(Vec2) -> bool,
) -> Vec2 {
    let open = |p: Vec2| {
        rest.iter().all(|q| {
            let [a, b, c] = [p, at, *q];
            p.distance(*q) > BESIDE
                && [[a, b, c], [b, c, a], [c, a, b]].iter().all(|[p, a, b]| {
                    let way = *b - *a;
                    let along = ((*p - *a).dot(way) / way.length_squared().max(1e-6)).clamp(0., 1.);
                    p.distance(*a + way * along) > 0.62
                })
        })
    };
    let turns = (0..14).flat_map(|k| [1., -1.].map(|to| to * (k as f32 * 10.).to_radians()));
    let mut places = turns.map(|turn| at + Vec2::from_angle(turn).rotate(him - at));
    places.find(|p| open(*p) && clear(*p)).unwrap_or(him)
}

#[cfg(test)]
mod tests;
