//! Skin round the pits of his arms, as it carries what he wears. `weights`
//! asks only where a place is. An arm that goes up takes a piece of his side
//! along that way, and it hangs out under the arm like a sail. A sleeve would
//! have to go round that and stay sewn to his ribs. So the arm goes over into
//! the trunk along the skin here, as where one sees it (people/bare.rs).
use super::{Hang, Place, Region, Rigid, Vec3, Walk, Weights, weights};
use crate::people::{
    bare::{ACROSS, LESS, known, sinks},
    binding::{beside, gap},
    stride::side,
};

/// The height at which his arm meets his ribs on a man of no stature, and how
/// much higher that is for each metre of it. From the skins of two men.
const PIT: [f32; 2] = [1.206, 0.83];
/// So often each place looks at its neighbours, until all of them agree.
const STEPS: usize = 400;

/// A place that goes straight from the arm to the trunk and not on an arc.
pub(super) struct Straight {
    place: usize,
    own: Weights,
    share: f32,
}

/// What moves each place, and those that go straight.
pub(super) fn read(hang: &Hang, walk: &Walk) -> (Vec<Weights>, Vec<Straight>) {
    let h = walk.stature;
    let joint = walk.right_arm()[0].z;
    let shares = [0, 1].map(|i| spread(hang, walk, side(i)));
    let mut all = vec![];
    let mut straight = vec![];
    for (place, q) in hang.places.iter().enumerate() {
        let p = q.point;
        let [elbow, shoulder] = [p.z - 0.674 * h, p.z - 0.956 * h];
        let near = p.x.abs() > ACROSS[0] && elbow > 1.091 && shoulder < 1.40;
        let own = if q.kind == 0 && near {
            let arm = shares[usize::from(p.x > 0.)][place];
            let share = sinks(p.z - joint, elbow);
            let own = beside(p, walk, arm);
            if arm > 0. && arm < 1. && share > 0. {
                straight.push(Straight { place, own, share });
            }
            own
        } else {
            plain(q, walk)
        };
        all.push(own);
    }
    (all, straight)
}

/// The same by nothing but where the place is.
pub(super) fn plain(q: &Place, walk: &Walk) -> Weights {
    let region = match q.kind {
        0 => Region::Body,
        _ => Region::Lower,
    };
    weights(q.point, walk, region, None)
}

/// How much of every place goes with the arm of this side.
fn spread(hang: &Hang, walk: &Walk, side: f32) -> Vec<f32> {
    let h = walk.stature;
    let pit = PIT[0] + PIT[1] * h;
    let known: Vec<_> = hang
        .places
        .iter()
        .map(|q| {
            let p = q.point.with_x(q.point.x * side);
            let arm = q.kind == 0 && p.z < pit && p.x > 0. && walk.aside(p) > gap(p, h);
            match q.kind {
                0 => known(p, pit, arm, p.z - 0.956 * h),
                _ => Some(0.),
            }
        })
        .collect();
    let mut share: Vec<f32> = known.iter().map(|k| k.unwrap_or(0.5)).collect();
    let open: Vec<_> = (0..known.len()).filter(|&i| known[i].is_none()).collect();
    for _ in 0..STEPS {
        for &i in &open {
            // A place that has none in some direction has itself there.
            let near = hang.places[i].near.map(usize::from);
            let (sum, count) = near
                .into_iter()
                .filter(|&k| k != i)
                .fold((0., 0.), |(sum, count), k| (sum + share[k], count + 1.));
            if count > 0. {
                share[i] = sum / count;
            }
        }
    }
    share.into_iter().map(|s| s.powf(LESS)).collect()
}

impl Straight {
    /// Where it goes from its place on the arc.
    #[inline(always)]
    pub fn draw(&self, rest: Vec3, joints: &[Rigid], root: Vec3, at: &mut [[f32; 8]]) {
        let [a, b] = self.own.weight.map(|w| f32::from(w) / 65535.);
        let to: Vec3 = (self.own.joint.into_iter())
            .zip([a, b, (1. - a - b).max(0.)])
            .map(|(j, w)| w * joints[usize::from(j)].point(rest))
            .sum();
        let at = &mut at[self.place];
        let p = Vec3::from_slice(at).lerp(to + root, self.share);
        at[..3].copy_from_slice(&p.to_array());
    }

    pub fn place(&self) -> usize {
        self.place
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::people::{
        skeleton::{ARM, limb},
        tests::level,
    };

    const ROWS: usize = 5;
    const STEP: f32 = 0.02;

    /// Skin up his left side, through the pit and down the inner side of the
    /// arm, in rows from front to back.
    fn skin() -> Hang {
        let mut line = vec![];
        for k in 0..11 {
            line.push((
                Vec3::new(0.125 + 0.004 * k as f32, 0., 1.0 + STEP * k as f32),
                1.,
            ));
        }
        for k in 0..8 {
            line.push((Vec3::new(0.185, 0., 1.2 - STEP * k as f32), -1.));
        }
        let wide = line.len();
        let place = |i: usize| {
            let (r, k) = (i / wide, i % wide);
            let near = |down: i32, on: i32| {
                let [r, k] = [(r as i32 + down, ROWS), (k as i32 + on, wide)]
                    .map(|(at, count)| at.clamp(0, count as i32 - 1) as usize);
                (r * wide + k) as u16
            };
            let (point, out) = line[k];
            Place {
                point: point + Vec3::Y * STEP * (r as f32 - 2.),
                kind: 0,
                normal: Vec3::X * out,
                limb: u32::from(out < 0.),
                near: [
                    near(0, 1),
                    near(1, 1),
                    near(1, 0),
                    near(1, -1),
                    near(0, -1),
                    near(-1, -1),
                    near(-1, 0),
                    near(-1, 1),
                ],
            }
        };
        Hang {
            pieces: vec![],
            seams: vec![],
            ties: vec![],
            threads: vec![],
            places: (0..ROWS * wide).map(place).collect(),
            mass: 0.2,
            bend: 0.,
            covers: [false; 2],
        }
    }

    #[test]
    fn a_raised_arm_leaves_the_skin_of_his_ribs_where_it_is() {
        let walk = level(0.);
        let hang = skin();
        let wide = hang.places.len() / ROWS;
        let joints = walk.opened(1.6);
        let bones = joints.map(Rigid::dual);
        let (own, straight) = read(&hang, &walk);
        let rest = |i: usize| hang.places[i].point;
        let old = |i: usize| plain(&hang.places[i], &walk).resolve(&bones);
        let mut now: Vec<[f32; 8]> = (own.iter().enumerate())
            .map(|(i, own)| {
                let [x, y, z] = own.resolve(&bones).point(rest(i)).to_array();
                [x, y, z, 0., 0., 0., 0., 0.]
            })
            .collect();
        assert!(!straight.is_empty());
        for it in &straight {
            it.draw(rest(it.place()), &joints, Vec3::ZERO, &mut now);
        }
        let now = |i: usize| Vec3::from_slice(&now[i]);
        for r in 0..ROWS {
            // His side stays to a hand's breadth below the pit.
            for i in (0..7).map(|k| r * wide + k) {
                assert!(now(i).distance(rest(i)) < 1e-3, "{:?}", rest(i));
            }
            // And his arm goes up.
            let last = r * wide + wide - 1;
            assert!(now(last).distance(joints[limb(1) + ARM].point(rest(last))) < 1e-3);
        }
        // By their place alone some would go along.
        let along = |i: usize| old(i).point(rest(i)).distance(rest(i));
        let along = (0..7).map(along).fold(0., f32::max);
        assert!(along > 5e-3, "{along}");
    }
}
