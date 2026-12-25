use super::*;
use crate::people::{Fall, gaze, tests::level};

const RADIUS: f32 = 0.016;
const ROWS: usize = 40;
const SPAN: usize = 45;

/// Skin round both eyes with an almond opening, and the hole's two edges.
struct Face {
    points: Vec<Vec3>,
    triangles: Vec<u32>,
    margins: Vec<[usize; 2]>,
}

fn place(i: usize, x: f32, a: f32, h: f32) -> Vec3 {
    level(h).eye(i) + Vec3::new(x, -RADIUS * a.cos(), RADIUS * a.sin())
}

/// The front of both eyeballs, so far before the usual middle of the eyes.
fn balls(front: f32) -> impl Iterator<Item = Vec3> {
    let walk = level(0.);
    let round = move |k: usize| Vec3::new(0., 0.012 * (1. - (0.05 * k as f32).cos()) - front, 0.);
    (0..40).map(move |k| walk.eye(k % 2) + round(k / 2))
}

fn face(h: f32, open: f32) -> Face {
    let mut f = Face {
        points: vec![],
        triangles: vec![],
        margins: vec![],
    };
    for i in 0..2 {
        for upper in [true, false] {
            let first = f.points.len() as u32;
            for k in 0..SPAN {
                let x = (k as f32 / (SPAN - 1) as f32 - 0.5) * 0.044;
                let gap = open * (1. - (x / 0.0145).powi(2)).max(0.);
                let middle = -0.05 + 3. * x * side(i);
                let edge = middle + if upper { 0.6 } else { -0.4 } * gap;
                if upper {
                    f.margins.push([f.points.len(), 0]);
                } else {
                    let at = f.margins.len() + k - SPAN;
                    f.margins[at][1] = f.points.len();
                }
                for row in 0..ROWS {
                    let far = if upper { 1.5 } else { -1.5 };
                    let a = edge + (far - edge) * row as f32 / (ROWS - 1) as f32;
                    f.points.push(place(i, x, a, h));
                }
            }
            for k in 0..SPAN as u32 - 1 {
                for row in 0..ROWS as u32 - 1 {
                    let a = first + k * ROWS as u32 + row;
                    let b = a + ROWS as u32;
                    f.triangles.extend([a, b, a + 1, b, b + 1, a + 1]);
                }
            }
        }
    }
    f
}

fn read(f: &Face, walk: &Walk) -> Option<Lids> {
    Lids::read(walk, |k| f.points[k as usize], &f.triangles)
}

#[test]
fn a_blink_closes_every_opening_and_leaves_the_face_alone() {
    for (h, open) in [(0.0146, 0.52), (-0.0354, 0.64)] {
        let walk = level(h);
        let f = face(h, open);
        let lids = read(&f, &walk).expect("opening not found");
        let mut own: Vec<Option<Weights>> = vec![None; f.points.len()];
        for (k, w) in lids.surface(0..f.points.len() as u32, |k| f.points[k as usize]) {
            own[k as usize] = Some(w);
        }
        let mut joints = [Rigid::ID; JOINTS];
        let ahead = Vec3::new(0., -7., 1.6 + h);
        gaze::fix(&walk, &mut joints, ahead, 1.);
        let shut = joints.map(Rigid::dual);
        let moved = |k: usize| own[k].map_or(f.points[k], |w| w.resolve(&shut).point(f.points[k]));
        let mut widest = 0_f32;
        for (at, &[a, b]) in f.margins.iter().enumerate() {
            let centre = walk.eye(at / SPAN);
            let gap = |p: Vec3, q: Vec3| (angle(p - centre) - angle(q - centre)) * RADIUS;
            let before = gap(f.points[a], f.points[b]);
            let after = gap(moved(a), moved(b));
            widest = widest.max(before);
            // They meet to a third of a millimetre and hardly overlap.
            assert!(after < 0.0003, "{before} still open by {after}");
            assert!(after > -0.0006, "{before} overlaps by {after}");
        }
        assert!(widest > 0.008);
        // The brows of the fitted men begin 0.45 radians above the opening.
        for (column, &[a, b]) in f.margins.iter().enumerate() {
            let turn = |k: usize| angle(f.points[k] - walk.eye(column / SPAN));
            for row in 0..ROWS {
                if turn(a + row) - turn(a) > 0.46 {
                    assert!(own[a + row].is_none(), "the lid drags the brow");
                }
                if turn(b) - turn(b + row) > 0.52 {
                    assert!(own[b + row].is_none(), "the lid drags the cheek");
                }
            }
        }
    }
}

/// How far the eyeballs reach before the usual middle of the eyes in the
/// fittings of 161 men: the most, those of the player and the least.
const MEN: [f32; 3] = [0.0145, 0.0108, 0.0096];

#[test]
fn the_eyes_of_the_fitted_men_stay_exactly_where_they_were() {
    let usual = level(0.);
    for front in MEN {
        let mut walk = level(0.);
        walk.find_eyes(balls(front));
        for i in 0..2 {
            assert_eq!(walk.eye(i), usual.eye(i), "eyeballs {front} m before it");
        }
    }
    let mut walk = level(0.);
    walk.find_eyes(std::iter::empty());
    assert_eq!(walk.eye(0), usual.eye(0), "a head without eyes");
}

#[test]
fn the_lids_of_a_woman_close_though_her_eyes_lie_deeper() {
    // Measured on three fittings: her eyeballs reach 5.2 to 6 mm before the
    // usual middle, and her lids are 0.69 to 0.71 radians apart.
    for front in [0.0052, 0.0060] {
        let mut walk = level(0.);
        walk.find_eyes(balls(front));
        let deep = Vec3::Y * (0.012 - front);
        assert!(walk.eye(0).distance(level(0.).eye(0) + deep) < 1e-5);
        let mut f = face(0., 0.70);
        f.points.iter_mut().for_each(|p| *p += deep);
        // About the usual middle nothing of this fits.
        let lids = read(&f, &walk).expect("opening not found");
        let mut joints = [Rigid::ID; JOINTS];
        gaze::fix(&walk, &mut joints, Vec3::new(0., -7., 1.6), 1.);
        let shut = joints.map(Rigid::dual);
        let own = lids.surface(0..f.points.len() as u32, |k| f.points[k as usize]);
        let own: HashMap<u32, Weights> = own.into_iter().collect();
        for (at, margin) in f.margins.iter().enumerate() {
            let [upper, lower] = margin.map(|k| {
                let p = f.points[k];
                let w = own.get(&(k as u32));
                angle(w.map_or(p, |w| w.resolve(&shut).point(p)) - walk.eye(at / SPAN))
            });
            let open = (upper - lower) * RADIUS;
            assert!((-0.0006..0.0004).contains(&open), "still open by {open}");
        }
    }
}

#[test]
fn eyes_that_lie_closer_together_turn_about_their_own_middle() {
    // Measured on two women: 1.5 mm nearer to the nose and 0.5 mm further out.
    for aside in [-0.0015, 0.0005] {
        let moved = |p: Vec3| p + Vec3::X * (aside * p.x.signum());
        let mut walk = level(0.);
        walk.find_eyes(balls(0.0055).map(moved));
        for i in 0..2 {
            let own = moved(level(0.).eye(i)) + Vec3::Y * 0.0065;
            assert!(walk.eye(i).distance(own) < 1e-5, "eye {i} by {aside}");
        }
        // The eyes of a man stay, wherever his balls lie.
        walk.find_eyes(balls(MEN[1]).map(moved));
        assert_eq!(walk.eye(0), level(0.).eye(0));
    }
}

#[test]
fn his_eyes_open_in_the_middle_of_a_blink() {
    let walk = level(0.02);
    let look = |shut| {
        let mut frame = walk.sample(0.);
        gaze::fix(&walk, &mut frame.joints, Vec3::new(0.3, -2., 1.2), shut);
        frame
    };
    let mut frame = look(1.);
    assert_ne!(frame.joints, look(0.).joints);
    walk.open_eyes(&mut frame);
    assert_eq!(frame.joints, look(0.).joints);
}

#[test]
fn a_lash_stays_whole_and_a_brow_stays_put() {
    let walk = level(0.);
    let f = face(0., 0.55);
    let lids = read(&f, &walk).unwrap();
    let root = f.margins[SPAN / 2][0];
    let brow = angle(f.points[root] - walk.eye(0)) + 0.47;
    // Three points to a ring. One lash on the margin, one hair of the brow.
    let mut points = vec![];
    let mut triangles: Vec<u32> = vec![];
    for from in [f.points[root], place(0, 0., brow, 0.)] {
        let first = points.len() as u32;
        for ring in 0..4 {
            let out = Vec3::new(0., -0.0025, 0.0008) * ring as f32;
            points.extend([Vec3::ZERO, Vec3::X * 3e-5, Vec3::Z * 3e-5].map(|v| from + out + v));
        }
        for ring in 0..3 {
            let a = first + 3 * ring;
            for k in 0..3 {
                let b = (k + 1) % 3;
                triangles.extend([a + k, a + b, a + 3 + k, a + b, a + 3 + b, a + 3 + k]);
            }
        }
    }
    let own = lids.strands(0..24, &triangles, |k| points[k as usize]);
    assert_eq!(own.len(), 12, "only the lash moves");
    for (n, (k, w)) in own.iter().enumerate() {
        assert_eq!(*k as usize, n);
        assert_eq!((w.joint, w.weight), (own[0].1.joint, own[0].1.weight));
    }
}

#[test]
fn skin_without_eyes_keeps_its_usual_weights() {
    let walk = level(0.);
    assert!(read(&face(0., 0.), &walk).is_none());
    assert!(Lids::read(&walk, |_| Vec3::ZERO, &[]).is_none());
}

/// Every pose that moves the head has to bring these along.
#[test]
fn a_falling_man_keeps_his_face_and_his_breath() {
    let walk = level(0.);
    let start = walk.sample(0.);
    let mut fall = Fall::new(&walk, &start, Vec3::new(0.3, 0.9, 0.));
    let mut frame = start;
    for _ in 0..300 {
        frame = fall.advance(1. / 120., &|_| 0.);
    }
    let j = &frame.joints;
    let head = frame
        .placement(false)
        .transform_point3(j[HEAD].point(walk.eye(0)));
    assert!(head.z < 0.7, "still standing");
    for i in 0..2 {
        for id in [EYE + i, LID + i, LID + 2 + i] {
            let gap = j[id]
                .point(walk.eye(i))
                .distance(j[HEAD].point(walk.eye(i)));
            assert!(gap < 1e-4, "joint {id} is {gap} m off the head");
        }
    }
    let ribs = Vec3::new(0., -0.1, 1.15);
    let gap = j[BREATH].point(ribs).distance(j[CHEST].point(ribs));
    assert!(gap < 0.06, "the breath is {gap} m off the chest");
}
