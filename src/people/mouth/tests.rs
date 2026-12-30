use super::*;
use crate::people::tests::level;

/// Steps from one corner to the other, and from the line outwards.
const SPAN: usize = 61;
const ROWS: usize = 30;

/// The lower half of a face: the skin above and below the lips, and behind
/// them the roof and the floor of the mouth.
struct Face {
    points: Vec<Vec3>,
    triangles: Vec<u32>,
    /// The four points at each place of the line.
    seam: Vec<[u32; 4]>,
}

fn face(h: f32) -> Face {
    let mut f = Face {
        points: vec![],
        triangles: vec![],
        seam: vec![[0; 4]; SPAN],
    };
    // A little to one side, as faces are.
    let line = |k: usize| {
        let u = 2. * k as f32 / (SPAN - 1) as f32 - 1.;
        let z = 1.530 - 0.004 * u.powi(4) + h;
        Vec3::new(0.0004 + 0.031 * u, -0.122 + 0.014 * u * u, z)
    };
    let sheets = [
        Vec3::new(0., 0.0001, 0.0007),
        Vec3::new(0., 0.0003, -0.0011),
        Vec3::new(0., 0.0012, 0.0004),
        Vec3::new(0., 0.0012, -0.0005),
    ];
    for (sheet, step) in sheets.into_iter().enumerate() {
        let first = f.points.len() as u32;
        for k in 0..SPAN {
            f.seam[k][sheet] = f.points.len() as u32;
            for row in 0..ROWS {
                f.points.push(line(k) + step * row as f32);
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
    f
}

fn read(f: &Face, walk: &Walk) -> Option<(Mouth, Overrides)> {
    let lining = |k: u32| k as usize >= 2 * SPAN * ROWS;
    Mouth::read(walk, &f.triangles, |k| f.points[k as usize], lining)
}

/// He has turned his head, and the neck has stayed.
fn turned() -> Rigid {
    Rigid::about(Vec3::new(0., 0., 1.5), Quat::from_rotation_z(0.4))
}

fn posed(walk: &Walk, bite: Bite, neck: Rigid) -> Vec<[[f32; 4]; 2]> {
    let mut j = [neck; JOINTS];
    j[HEAD] = turned();
    walk.bite(&mut j, bite);
    j.map(Rigid::dual).to_vec()
}

#[test]
fn closed_lips_stay_on_each_other_and_open_ones_part() {
    for h in [0.0146, -0.0114] {
        let mut walk = level(h);
        let f = face(h);
        let (mouth, own) = read(&f, &walk).expect("no lips found");
        assert!((mouth.half - 0.031).abs() < 1e-4 && (mouth.middle - 0.0004).abs() < 1e-4);
        let own: HashMap<u32, Weights> = own.into_iter().collect();
        walk.mouth = Some(mouth);
        assert!((walk.lips() - Vec3::new(0., -0.122, 1.530 + h)).length() < 1e-3);
        let gaps = |bite: Bite| -> Vec<f32> {
            let pose = posed(&walk, bite, Rigid::ID);
            let at = |k: u32| own[&k].resolve(&pose).point(f.points[k as usize]);
            let gap = |seam: &[u32; 4]| {
                let [upper, lower, roof, floor] = seam.map(at);
                // The lining stays on the edge of its own lip.
                let off = roof.distance(upper).max(floor.distance(lower));
                assert!(
                    off < 2e-5,
                    "{off} {:?}",
                    seam.map(|k| (own[&k].joint, own[&k].weight))
                );
                upper.z - lower.z
            };
            f.seam.iter().map(gap).collect()
        };
        for turn in [0., 0.05, 0.12] {
            let bite = Bite {
                jaw: turn,
                aside: 0.003,
                lips: 0.,
            };
            let most = gaps(bite).into_iter().fold(0_f32, |a, b| a.max(b.abs()));
            assert!(most < 2e-5, "closed lips are {most} m apart");
        }
        let open = gaps(Bite {
            jaw: 0.21,
            aside: 0.,
            lips: 1.,
        });
        assert!(open[SPAN / 2] > 0.016 && open[SPAN / 2] < 0.026, "{open:?}");
        assert!(open[0].abs() < 1e-5 && open[SPAN - 1].abs() < 1e-5);
        // It opens like a lens, not like a letterbox.
        for k in 1..SPAN / 2 {
            assert!(open[k] >= open[k - 1] - 1e-5, "{open:?}");
        }
    }
}

#[test]
fn without_a_bite_the_face_follows_the_head_alone() {
    let mut walk = level(0.);
    let f = face(0.);
    let (mouth, own) = read(&f, &walk).unwrap();
    walk.mouth = Some(mouth);
    let pose = posed(&walk, Bite::default(), Rigid::ID);
    let head = turned();
    for (k, w) in own {
        let p = f.points[k as usize];
        assert!(w.resolve(&pose).point(p).distance(head.point(p)) < 1e-5);
    }
    // To a blade the chin is the head.
    let chin = Vec3::new(0.01, -0.112, 1.495);
    let own = weights(chin, &walk, Region::Body, None);
    assert_eq!(own.joint[2] as usize, JAW);
    assert_eq!(own.dominant(), HEAD);
}

#[test]
fn the_weights_have_no_steps_on_cheek_chin_and_throat() {
    let mut walk = level(0.);
    walk.mouth = read(&face(0.), &walk).map(|(mouth, _)| mouth);
    let pose = posed(
        &walk,
        Bite {
            jaw: 0.2,
            aside: 0.002,
            lips: 1.,
        },
        turned(),
    );
    // Up the throat, out under the chin and up the face, a millimetre at a
    // time and from the middle to both ears. The lips themselves are left out.
    let corners = [
        [-0.087, 1.430],
        [-0.076, 1.460],
        [-0.079, 1.478],
        [-0.104, 1.479],
        [-0.122, 1.488],
        [-0.121, 1.515],
        [-0.124, 1.540],
        [-0.110, 1.600],
    ];
    let mut line = vec![];
    for pair in corners.windows(2) {
        let [a, b] = [pair[0], pair[1]].map(Vec2::from);
        let count = (a.distance(b) * 1000.).round();
        line.extend((0..count as usize).map(|k| a.lerp(b, k as f32 / count)));
    }
    let at = |a: f32, p: Vec2| Vec3::new(0.075 * a.sin(), 0.01 + (p.x - 0.01) * a.cos(), p.y);
    let moved = |p: Vec3| {
        weights(p, &walk, Region::Body, None)
            .resolve(&pose)
            .point(p)
            - p
    };
    let own = |p: Vec3| turned().point(p) - p;
    for pair in line.windows(2) {
        for k in -150..150 {
            let a = 0.01 * k as f32;
            let p = at(a, pair[0]);
            let lips = a.abs() < 0.55 && (p.z - 1.53).abs() < 0.006;
            for q in [at(a + 0.01, pair[0]), at(a, pair[1])] {
                let step = (moved(p) - own(p)).distance(moved(q) - own(q));
                assert!(lips || step < 0.0023, "{step} m between {p} and {q}");
            }
        }
    }
}

#[test]
fn a_hair_of_the_moustache_stays_whole() {
    let mut walk = level(0.);
    walk.mouth = read(&face(0.), &walk).map(|(mouth, _)| mouth);
    // Three points to a ring. One hair hangs over the lips, one grows on the
    // crown.
    let mut points = vec![];
    let mut triangles: Vec<u32> = vec![];
    for root in [Vec3::new(0.01, -0.126, 1.542), Vec3::new(0.02, -0.02, 1.70)] {
        let first = points.len() as u32;
        for ring in 0..6 {
            let out = Vec3::new(0., -0.0004, -0.004) * ring as f32;
            points.extend([Vec3::ZERO, Vec3::X * 3e-5, Vec3::Y * 3e-5].map(|v| root + out + v));
        }
        for ring in 0..5 {
            let a = first + 3 * ring;
            for k in 0..3 {
                let b = (k + 1) % 3;
                triangles.extend([a + k, a + b, a + 3 + k, a + b, a + 3 + b, a + 3 + k]);
            }
        }
    }
    let own = strands(&walk, 0..36, &triangles, |k| points[k as usize]);
    assert_eq!(own.len(), 18, "only the moustache");
    let first = own[0].1;
    for (n, (k, w)) in own.iter().enumerate() {
        assert_eq!(*k as usize, n);
        assert_eq!((w.joint, w.weight), (first.joint, first.weight));
    }
    walk.mouth = None;
    assert!(strands(&walk, 0..36, &triangles, |k| points[k as usize]).is_empty());
}

#[test]
fn a_plait_goes_past_the_jaw_and_does_not_follow_it() {
    let mut walk = level(0.);
    walk.mouth = read(&face(0.), &walk).map(|(mouth, _)| mouth);
    // From behind the ear over the jaw to the breast.
    let points: Vec<_> = (0..40)
        .map(|k| Vec3::new(0.06, 0.02 - 0.003 * k as f32, 1.56 - 0.008 * k as f32))
        .collect();
    let triangles: Vec<_> = (0..38).flat_map(|k| [k, k + 1, k + 2]).collect();
    let own = strands(&walk, 0..40, &triangles, |k| points[k as usize]);
    assert!(!own.is_empty());
    for (k, w) in own {
        assert!(!w.joint.contains(&(JAW as u8)), "{k}");
        assert!(points[k as usize].z > 1.45);
    }
    assert!(
        points
            .iter()
            .any(|p| throat(*p, &walk).joint[0] == CHEST as u8)
    );
}

#[test]
fn a_skin_without_lips_keeps_its_usual_weights() {
    let walk = level(0.);
    let mut f = face(0.);
    // One sheet from the nose to the chin cannot open.
    f.triangles.truncate(f.triangles.len() / 2);
    assert!(read(&f, &walk).is_none());
    f.triangles.clear();
    assert!(read(&f, &walk).is_none());
}

/// Passers-by have no mouth that opens. Their chins still have to stay under
/// their noses when they look aside.
#[test]
fn a_chin_without_a_mouth_goes_with_the_head_as_well() {
    use crate::people::binding::{Region, weights};
    for h in [-0.09, 0., 0.105] {
        let walk = level(h);
        assert!(walk.mouth.is_none());
        let pose = posed(&walk, Bite::default(), Rigid::ID);
        let head = turned();
        let up = Vec3::Z * h;
        let bound = |p: Vec3| weights(p + up, &walk, Region::Body, None).resolve(&pose);
        let off = |p: Vec3| bound(p).point(p + up).distance(head.point(p + up));
        for side in [-1., 1.] {
            for (x, y, z) in [
                (0., -0.121, 1.498),
                (0., -0.112, 1.489),
                (0.015, -0.115, 1.496),
                (0.030, -0.100, 1.503),
                (0.045, -0.070, 1.514),
                (0.030, -0.112, 1.530),
            ] {
                let p = Vec3::new(side * x, y, z);
                assert!(off(p) < 1.5e-3, "{p} stays behind by {}", off(p));
            }
        }
        // The throat stays, and nothing between them breaks.
        let low = Vec3::new(0., -0.070, 1.440);
        assert!(bound(low).point(low + up).distance(low + up) < 1e-4);
        for x in [0., 0.02, 0.035, 0.044, 0.055] {
            for y in [-0.115, -0.095, -0.075, -0.050, -0.030, -0.010] {
                let at = |k: i32| {
                    let p = Vec3::new(x, y, 1.42 + 0.001 * k as f32) + up;
                    bound(p).point(p)
                };
                for k in 0..140 {
                    let step = at(k + 1).distance(at(k));
                    assert!((0.0002..0.0045).contains(&step), "{step} at {x} {y} {k}");
                }
            }
        }
    }
}

/// In a form with fewer faces both lips share the points of the line.
#[test]
fn lips_that_share_their_points_let_go_of_each_other() {
    let mut f = face(0.02);
    for [upper, lower, roof, floor] in &f.seam {
        for k in &mut f.triangles {
            *k = match *k {
                k if k == *lower => *upper,
                k if k == *floor => *roof,
                k => k,
            };
        }
    }
    let count = f.points.len() as u32;
    let both = part(0.02, &mut f.triangles, |k| f.points[k as usize]);
    assert_eq!(both.len(), 2 * SPAN);
    let of = |k: u32| {
        let k = if k < count {
            k
        } else {
            both[(k - count) as usize]
        };
        f.points[k as usize]
    };
    let mut lips = [vec![], vec![]];
    for t in f.triangles.chunks_exact(3) {
        let middle = t.iter().map(|k| of(*k)).sum::<Vec3>() / 3.;
        let x = middle.x;
        let line = 1.55 - 0.004 * ((x - 0.0004) / 0.031).powi(4);
        lips[usize::from(middle.z < line)].extend_from_slice(t);
    }
    let [upper, lower] = lips;
    assert!(upper.iter().all(|k| *k < count));
    assert!(!lower.iter().any(|k| upper.contains(k)));
    // Lips that have their own points already stay as they are.
    let mut whole = face(0.02);
    let before = whole.triangles.clone();
    assert!(part(0.02, &mut whole.triangles, |k| whole.points[k as usize]).is_empty());
    assert_eq!(whole.triangles, before);
}

/// A hundredth of a millimetre between the lips is rounding and no opening.
#[test]
fn points_that_were_rounded_in_another_way_lie_on_the_line_too() {
    let mut f = face(0.02);
    for [upper, lower, roof, floor] in &f.seam {
        for k in &mut f.triangles {
            *k = match *k {
                k if k == *lower => *upper,
                k if k == *floor => *roof,
                k => k,
            };
        }
    }
    // Both lips share this point, and the lining has it a little higher.
    let [upper, _, _, _] = f.seam[20];
    f.points[upper as usize].z += 1e-5;
    let both = part(0.02, &mut f.triangles, |k| f.points[k as usize]);
    assert!(both.contains(&upper));
}
