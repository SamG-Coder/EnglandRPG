//! The bench beside the forge. Finished shoes hang on the board above it, one
//! more for each that he and the smith have made today.
use super::*;
use std::f32::consts::FRAC_PI_2;

/// Its middle on the ground. Whoever stands before it looks to the north. C
pub(super) const BENCH: Vec2 = Vec2::new(-11.85, 30.50);
/// The bench, and the bars that lean at its east end.
pub(super) const SOLIDS: [[Vec2; 2]; 2] = [
    [BENCH, Vec2::new(0.58, 0.20)],
    [Vec2::new(-11.12, BENCH.y), Vec2::new(0.16, 0.07)],
];
/// Where a shoe hangs on each peg, seen from the middle of the bench in
/// metres, and how far it leans, in degrees.
const PEGS: [[f32; 4]; 6] = [
    [-0.3835, 0.1417, 1.1352, 5.80],
    [-0.2140, 0.1417, 1.1334, 8.00],
    [-0.0378, 0.1417, 1.1364, 4.30],
    [0.1310, 0.1417, 1.1341, 7.09],
    [0.3053, 0.1417, 1.1357, 5.09],
    [0.4732, 0.1417, 1.1329, 8.70],
];
/// So many of the smith's own hang there every morning.
const OWN: u32 = 3;

/// Where the shoes hang when `made` have been finished today.
fn shoes(ground: f32, made: u32) -> impl Iterator<Item = Mat4> {
    let bench = Mat4::from_translation(BENCH.extend(ground));
    let hang = PEGS.into_iter().take((OWN + made) as usize);
    hang.map(move |[x, y, z, lean]| {
        let peg = Mat4::from_translation(Vec3::new(x, y, z));
        let leans = Mat4::from_rotation_y(lean.to_radians());
        bench * peg * leans * Mat4::from_rotation_z(-FRAC_PI_2)
    })
}

pub(super) fn show(objects: &mut Objects, ground: f32, made: u32) {
    let at = Mat4::from_translation(BENCH.extend(ground));
    objects.put("forge-bench", ("labour", 0), at);
    // The first two pieces of iron are the one on the anvil and the next bar.
    for (n, at) in (2..).zip(shoes(ground, made)) {
        let holder = ("labour", n);
        if objects.put("iron", holder, at) {
            for part in 0..strokes::STAGES - 1 {
                objects.part("iron", holder, part, crate::motion::AWAY);
            }
        }
    }
}

/// The board is never empty and never too small, and a shoe hangs as high as a
/// man can reach over the bench.
#[test]
fn every_piece_of_the_day_hangs_on_the_board() {
    let hang = |made| shoes(0.5, made).collect::<Vec<_>>();
    assert_eq!([0, 1, 2, 9].map(|made| hang(made).len()), [3, 4, 5, 6]);
    for at in hang(9) {
        let at = at.w_axis.truncate();
        assert!((1.5..1.8).contains(&at.z), "{at}");
        assert!((at.truncate() - BENCH).abs().cmple(SOLIDS[0][1]).all());
    }
}
