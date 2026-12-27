use super::super::{
    Attachment, DRY, Fabric, Garment, Pattern, Quat, Sample, Simulation, Vec2,
    asset::{Budget, Node, Order, Place, Thread, Tie},
};
use super::*;
use crate::people::JOINTS;
use std::{f32::consts::PI, sync::Arc};

const ROWS: usize = 9;
const COLUMNS: usize = 10;

/// A sewn tube of two pieces round an upright axis, with a body inside it.
struct Tube {
    centre: Vec3,
    axis: Vec3,
    radius: f32,
    body: f32,
    height: f32,
    travel: f32,
    kind: f32,
    sleeve: bool,
}

impl Tube {
    fn at(&self, angle: f32, up: f32, radius: f32) -> (Vec3, Vec3) {
        let turn = Quat::from_rotation_arc(Vec3::Z, self.axis);
        let out = turn * Vec3::new(angle.cos(), angle.sin(), 0.);
        (self.centre + self.axis * up + out * radius, out)
    }

    fn pattern(&self) -> Pattern {
        let node = |piece: usize, r: usize, c: usize| piece * ROWS * COLUMNS + r * COLUMNS + c;
        let up = |r: usize| self.height * r as f32 / (ROWS - 1) as f32;
        let (mut nodes, mut threads, mut cells, mut seams) = (vec![], vec![], vec![], vec![]);
        let mut places = vec![];
        let (rings, sectors) = (12, 20);
        for r in 0..rings {
            for s in 0..sectors {
                let a = s as f32 / sectors as f32 * 2. * PI;
                let z = self.height * (r as f32 / (rings - 1) as f32 * 1.4 - 0.2);
                let (point, normal) = self.at(a, z, self.body);
                let ring = |k: usize| (k % sectors) as u16;
                let row = |k: usize| (k.min(rings - 1) * sectors) as u16;
                let below = row(r.saturating_sub(1));
                let near = [
                    row(r) + ring(s + 1),
                    row(r) + ring(s + sectors - 1),
                    row(r + 1) + ring(s),
                    below + ring(s),
                    row(r + 1) + ring(s + 1),
                    below + ring(s + 1),
                    row(r + 1) + ring(s + sectors - 1),
                    below + ring(s + sectors - 1),
                ];
                places.push(Place {
                    point,
                    kind: u32::from(!self.sleeve),
                    normal,
                    limb: u32::from(self.sleeve),
                    near,
                });
            }
        }
        for piece in 0..2 {
            // The first piece runs over the front from right to left.
            let first = if piece == 0 { PI } else { 0. };
            for r in 0..ROWS {
                for c in 0..COLUMNS {
                    let a = first + PI * c as f32 / (COLUMNS - 1) as f32;
                    let (point, outward) = self.at(a, up(r), self.radius);
                    let top = r + 1 == ROWS;
                    nodes.push(Node {
                        point,
                        travel: if top { 0. } else { self.travel },
                        outward,
                        clearance: 0.003,
                    });
                    let distance = |p: &Place| p.point.distance_squared(point);
                    let order = |a: &usize, b: &usize| {
                        distance(&places[*a]).total_cmp(&distance(&places[*b]))
                    };
                    let near = (0..places.len()).min_by(order).unwrap() as u32;
                    let left = if c > 0 {
                        node(piece, r, c - 1)
                    } else {
                        node(1 - piece, r, COLUMNS - 2)
                    };
                    let right = if c + 1 < COLUMNS {
                        node(piece, r, c + 1)
                    } else {
                        node(1 - piece, r, 1)
                    };
                    let below = node(piece, r.saturating_sub(1), c);
                    let above = node(piece, (r + 1).min(ROWS - 1), c);
                    let girth = PI * self.radius / (COLUMNS - 1) as f32;
                    threads.push(Thread {
                        place: point,
                        kind: self.kind,
                        taut: [
                            if c + 1 < COLUMNS { girth } else { 0. },
                            if top {
                                0.
                            } else {
                                self.height / (ROWS - 1) as f32
                            },
                        ],
                        near,
                        sleeve: u32::from(self.sleeve),
                        next: [left, right, below, above].map(|k| k as u16),
                    });
                    if c + 1 < COLUMNS && !top {
                        let corner = [(r, c), (r, c + 1), (r + 1, c + 1), (r + 1, c)];
                        cells.push(corner.map(|(r, c)| node(piece, r, c) as u16));
                    }
                }
            }
        }
        for r in 0..ROWS {
            for (side, last) in [(0, 0), (1, 1)] {
                let group = (2 * r + side) as u16;
                seams.push([node(last, r, 0) as u16, group]);
                seams.push([node(1 - last, r, COLUMNS - 1) as u16, group]);
            }
        }
        let attachments = cells
            .iter()
            .map(|c| Attachment {
                corner: [c[0], c[1], c[3], c[2]],
                uv: [32768; 2],
            })
            .collect();
        Pattern {
            fabric: Fabric::Linen,
            sleeves: vec![255 * u8::from(self.sleeve); nodes.len()],
            nodes,
            cells,
            attachments,
            hang: Some(Box::new(Hang {
                pieces: vec![[ROWS as u16, COLUMNS as u16]; 2],
                seams,
                ties: vec![],
                threads,
                places,
                mass: 0.19,
                bend: 30e-6,
                covers: [false; 2],
            })),
            rides: false,
            opened: 0.,
        }
    }
}

fn skirt() -> Tube {
    Tube {
        centre: Vec3::new(0., 0., 0.62),
        axis: Vec3::Z,
        radius: 0.20,
        body: 0.16,
        height: 0.40,
        travel: 0.10,
        kind: 1.,
        sleeve: false,
    }
}

fn dress(tube: &Tube) -> (Simulation, Pattern) {
    let walk = crate::people::tests::level(0.);
    let mut sim = Simulation::new(Arc::new(walk), Quat::IDENTITY);
    let pattern = tube.pattern();
    sim.add(&pattern, Region::Lower, &mut vec![]);
    (sim, pattern)
}

fn standing(time: f32, root: Vec3) -> Frame {
    Frame {
        time,
        root,
        facing: Some(Quat::IDENTITY),
        joints: [Rigid::ID; JOINTS],
        press: None,
        bath: None,
        again: false,
    }
}

fn point(c: &Correction) -> Vec3 {
    c.displacement.truncate()
}

fn furthest(moved: &[Correction], p: &Pattern) -> f32 {
    let off = moved
        .iter()
        .zip(&p.nodes)
        .map(|(c, n)| point(c).distance(n.point));
    off.fold(0., f32::max)
}

#[test]
fn a_standing_wearer_keeps_the_fitted_drape() {
    let (mut sim, p) = dress(&skirt());
    for i in 0..120 {
        let moved = sim.pose(&standing(i as f32 / 60., Vec3::ZERO), Sample::default());
        assert!(
            furthest(moved, &p) < 0.003,
            "{} at {i}",
            furthest(moved, &p)
        );
        for c in moved {
            assert!(c.rotation.dot(Vec4::W).abs() > 0.995);
        }
    }
}

/// He comes back into view in another place and turned round.
#[test]
fn whoever_is_seen_again_has_his_clothes_on_as_they_hang() {
    let turn = Quat::from_rotation_z(2.);
    let there = |time: f32, again: bool| Frame {
        facing: Some(turn),
        again,
        ..standing(time, Vec3::new(40., -3., 1.))
    };
    let far = |a: &[Correction], b: &[Correction]| {
        let off = a.iter().zip(b).map(|(a, b)| point(a).distance(point(b)));
        off.fold(0., f32::max)
    };
    for later in [-3., 0.9, 200.] {
        let (mut sim, _) = dress(&skirt());
        let (mut anew, _) = dress(&skirt());
        for i in 0..90 {
            // He walks about, and his skirt swings.
            let t = i as f32 / 60.;
            let root = Vec3::new(0.2 * (6. * t).sin(), 0., 0.);
            sim.pose(&standing(t, root), Sample::default());
        }
        let rest = anew.pose(&there(later, false), Sample::default()).to_vec();
        let first = sim.pose(&there(later, true), Sample::default()).to_vec();
        assert!(far(&first, &rest) < 0.12, "{}", far(&first, &rest));
        // From there he goes on like everybody else.
        let mut last = first;
        for i in 1..90 {
            let now = sim.pose(&there(later + i as f32 / 60., false), Sample::default());
            assert!(far(now, &last) < 0.03, "{later} {i}: {}", far(now, &last));
            last = now.to_vec();
        }
        assert!(far(&last, &rest) < 0.01, "{later}: {}", far(&last, &rest));
    }
}

#[test]
fn seams_stay_sewn_and_threads_do_not_stretch_on_a_running_wearer() {
    let (mut sim, p) = dress(&skirt());
    let hang = p.hang.as_ref().unwrap();
    for i in 0..150 {
        let t = i as f32 / 60.;
        let root = Vec3::new(0.3 * (5. * t).sin(), -2.8 * t, 0.05 * (12. * t).cos());
        let moved = sim.pose(&standing(t, root), Sample::default());
        for pair in hang.seams.chunks_exact(2) {
            let [a, b] = [pair[0][0], pair[1][0]].map(|k| point(&moved[usize::from(k)]));
            assert!(a.distance(b) < 1e-6);
        }
        for (k, thread) in hang.threads.iter().enumerate() {
            if thread.taut[1] > 0. {
                let long = point(&moved[k]).distance(point(&moved[k + COLUMNS]));
                assert!(long < 1.12 * thread.taut[1], "{long} at {i}");
            }
        }
    }
}

#[test]
fn uneven_frames_settle_like_even_ones() {
    let path = |t: f32| {
        let s = (t / 0.8).min(1.);
        Vec3::new(0.7 * s * s * (3. - 2. * s), 0., 0.)
    };
    let run = |mut next: Box<dyn FnMut() -> f32>| {
        let (mut sim, _) = dress(&skirt());
        let mut t = 0.;
        let mut widest = 0f32;
        while t < 2.4 {
            let moved = sim.pose(&standing(t, path(t)), Sample::default());
            for c in moved {
                assert!(c.displacement.is_finite() && c.rotation.is_finite());
                widest = widest.max(point(c).length());
            }
            t += next();
        }
        let end = sim.pose(&standing(2.45, path(2.45)), Sample::default());
        (end.iter().map(point).collect::<Vec<_>>(), widest)
    };
    let (even, wide) = run(Box::new(|| 1. / 60.));
    for pattern in [&[0.004, 0.031, 0.009, 0.047][..], &[0.0069], &[0.033]] {
        let mut k = 0;
        let steps = pattern.to_vec();
        let (rough, far) = run(Box::new(move || {
            k += 1;
            steps[k % steps.len()]
        }));
        let gap = even
            .iter()
            .zip(&rough)
            .map(|(a, b)| a.distance(*b))
            .fold(0., f32::max);
        assert!(gap < 0.02, "{gap} after {pattern:?}");
        assert!((far - wide).abs() < 0.12);
    }
}

#[test]
fn cloth_of_a_fallen_man_lies_on_the_ground() {
    let (mut sim, p) = dress(&skirt());
    let slope = |p: Vec2| 0.12 * p.x;
    sim.stand_on(slope);
    // On his back, with the skirt over his thighs.
    let down = Rigid {
        rotation: Quat::from_rotation_x(-0.5 * PI),
        offset: Vec3::new(0., 0., 0.19),
    };
    let mut frame = standing(0., Vec3::ZERO);
    frame.joints = [down; JOINTS];
    let mut moved = vec![];
    for i in 0..150 {
        frame.time = i as f32 / 60.;
        moved = sim.pose(&frame, Sample::default()).to_vec();
    }
    let (mut resting, mut spread) = (0, 0f32);
    for (c, n) in moved.iter().zip(&p.nodes) {
        let q = point(c);
        let height = q.z - slope(q.truncate());
        if n.travel > 0. {
            assert!(height > 0.001, "{height} below the turf");
            resting += usize::from(height < 0.012);
        }
        // Loose folds left the round shape that he wore standing.
        spread = spread.max(down.point(n.point).z - q.z);
    }
    assert!(
        resting >= 8 && spread > 0.02,
        "{resting} nodes down, {spread} sunk"
    );
}

#[test]
fn fine_folds_turn_with_cloth_that_folds_over() {
    let walk = crate::people::tests::level(0.);
    let p = skirt().pattern();
    let mut cloth = Hung::new(&p, p.hang.as_ref().unwrap(), &walk);
    let mut out = vec![Correction::ID; cloth.len()];
    let tilted = Vec3::new(1., -2., 0.5).normalize();
    for (axis, angle) in [
        (Vec3::X, 0.7),
        (Vec3::X, 2.2),
        (Vec3::Y, 3.1),
        (Vec3::Z, 2.5),
        (tilted, 1.9),
    ] {
        // The wearer stands still and only his cloth has turned.
        cloth.follow(&standing(0., Vec3::ZERO), None);
        let turn = Quat::from_axis_angle(axis, angle);
        for &i in &cloth.grid.slot {
            let i = i as usize;
            cloth.x.set(i, turn * cloth.rest.get(i));
        }
        cloth.facing();
        cloth.surface(&mut out, Vec3::ZERO);
        for c in &out {
            let q = Quat::from_vec4(c.rotation);
            assert!(q.dot(turn).abs() > 0.9999, "{q} for {angle} about {axis}");
        }
    }
}

#[test]
fn cloth_pushed_up_over_itself_comes_down_again() {
    let walk = crate::people::tests::level(0.);
    let p = skirt().pattern();
    let mut cloth = Hung::new(&p, p.hang.as_ref().unwrap(), &walk);
    let still = Air {
        velocity: Vec3::ZERO,
        moisture: 0.,
        water: DRY,
        ticks: 1.,
    };
    let frame = standing(0., Vec3::ZERO);
    cloth.integrate(&frame, SETTLE, true, still, None, None);
    // Three rows in the middle change places with those above them.
    for (node, &i) in cloth.grid.slot.iter().enumerate() {
        let row = node % (ROWS * COLUMNS) / COLUMNS;
        let up = if (2..5).contains(&row) { 0.14 } else { 0. };
        let i = i as usize;
        cloth.x.set(i, cloth.x.get(i) + Vec3::new(0., 0., up));
    }
    for _ in 0..60 {
        cloth.integrate(&frame, 1, false, still, None, None);
    }
    for (node, thread) in p.hang.as_ref().unwrap().threads.iter().enumerate() {
        if thread.taut[1] > 0. {
            let at = |k: usize| cloth.x.get(cloth.grid.slot[k] as usize);
            let rise = at(node + COLUMNS).z - at(node).z;
            assert!(rise > 0., "{rise} m at node {node}");
        }
    }
}

#[test]
fn a_hem_lets_him_squat_and_comes_down_again() {
    let walk = crate::people::tests::level(0.);
    let (mut sim, p) = dress(&skirt());
    // In front it lies on his lap, high above the place between his thighs that
    // it has while he stands. That is no climbing, so it has a limit of its own.
    let (lap, hips): (Vec<usize>, Vec<usize>) = (0..p.nodes.len())
        .filter(|node| node % (ROWS * COLUMNS) < COLUMNS)
        .partition(|&node| p.nodes[node].point.y < -0.07);
    let mut climbs = vec![];
    for frame in super::super::audit::stoops(&walk) {
        sim.pose(&frame, Sample::default());
        let nodes = &sim.inspect(frame.root)[0];
        let up = frame.facing.unwrap() * (frame.joints[PELVIS].rotation * Vec3::Z);
        let climb = |&k: &usize| {
            let [at, goal] = [0, 5].map(|i| Vec3::from_slice(&nodes[k][i..]));
            (at - goal).dot(up)
        };
        climbs.push([&lap, &hips].map(|own| own.iter().map(climb).sum::<f32>() / own.len() as f32));
    }
    let [deep, stands] = [105, 210].map(|n| climbs[n]);
    assert!(deep[0] < 0.30, "it lies {} m up on his lap", deep[0]);
    assert!(
        deep[1] < 0.09,
        "it has crept up {} m over his hips",
        deep[1]
    );
    assert!(
        stands.iter().all(|it| *it < 0.01),
        "it stays {stands:?} m too high"
    );
}

const WRIST: Vec3 = Vec3::new(0.246, -0.041, 0.854);
const ELBOW: Vec3 = Vec3::new(0.220, 0.016, 1.111);
const SHOULDER: Vec3 = Vec3::new(0.204, 0.019, 1.409);

/// One place with eight others round it on even skin.
fn square() -> Hang {
    let point = |k: usize| match k {
        0 => Vec3::ZERO,
        _ => Quat::from_rotation_z((k - 1) as f32 * PI / 4.) * Vec3::X * 0.02,
    };
    let places = (0..9).map(|k| Place {
        point: point(k),
        kind: 0,
        normal: Vec3::Z,
        limb: 0,
        near: std::array::from_fn(|i| if k == 0 { i as u16 + 1 } else { 0 }),
    });
    Hang {
        pieces: vec![],
        seams: vec![],
        ties: vec![],
        threads: vec![],
        places: places.collect(),
        mass: 0.2,
        bend: 0.,
        covers: [false; 2],
    }
}

#[test]
fn skin_that_becomes_hollow_keeps_the_cloth_over_its_rim() {
    let mut body = Body::new(&square(), &crate::people::tests::level(0.));
    let rise = |body: &Body, x: f32, layer: usize| {
        body.rise(Vec3::new(x, 0., 0.004), 0, &body.around(0, layer))
    };
    assert_eq!(rise(&body, 0.01, 0), 0.);
    // The pose lifts the skin on one side by 6 mm.
    body.at[1][2] = 0.006;
    assert!((rise(&body, 0.01, 0) - 0.003).abs() < 2e-4);
    assert_eq!(rise(&body, -0.01, 0), 0.);
    // A sleeve does not rest on the trunk while the arm hangs.
    assert_eq!(rise(&body, 0.01, 1), 0.);
    // Skin that faces another way is the other side of a bent limb.
    body.at[1][4..7].copy_from_slice(&[1., 0., 0.]);
    assert_eq!(rise(&body, 0.01, 0), 0.);
    let start = Vec3::new(0.018, 0., 0.004);
    assert_eq!(body.nearer(start, Vec3::Z, 0, 0, 0).0, 1);
}

#[test]
fn a_plane_goes_back_with_the_skin_beside_it() {
    let mut body = Body::new(&square(), &crate::people::tests::level(0.));
    let back = |body: &Body, x: f32| body.back(Vec3::new(x, 0., 0.004), 0, &body.around(0, 0));
    assert_eq!(back(&body, 0.065), 0.);
    // The skin turns away on one side, as his ribs do into a raised arm.
    for k in [1, 2, 8] {
        body.at[k][2] = -0.02;
    }
    assert!((back(&body, 0.065) - 0.04).abs() < 2e-3);
    // Close by the place itself says enough, and the other side is even.
    assert_eq!(back(&body, 0.02), 0.);
    assert_eq!(back(&body, -0.065), 0.);
}

/// The lower part of a sleeve on the left forearm.
fn sleeve() -> Tube {
    let axis = (ELBOW - WRIST).normalize();
    Tube {
        centre: WRIST + 0.004 * axis,
        axis,
        radius: 0.040,
        body: 0.031,
        height: 0.17,
        travel: 0.02,
        kind: 0.,
        sleeve: true,
    }
}

/// He swings the whole arm and bends the elbow.
fn swung(time: f32, turn: Quat, bend: f32) -> Frame {
    let mut frame = standing(time, Vec3::ZERO);
    let arm = Rigid::about(SHOULDER, turn);
    let fore = arm.child(ELBOW, Quat::from_rotation_x(-bend));
    for (joint, pose) in [(ARM, arm), (FOREARM, fore), (HAND, fore)] {
        frame.joints[limb(1) + joint] = pose;
    }
    frame
}

#[test]
fn an_arm_stays_in_its_sleeve_from_one_slow_picture_to_the_next() {
    let (mut sim, p) = dress(&sleeve());
    let mut furthest = 0f32;
    for i in 0..60 {
        // Ten pictures a second of a man who strikes as fast as he can.
        let t = i as f32 / 10.;
        let turn = Quat::from_rotation_x(1.3 * (11. * t).sin())
            * Quat::from_rotation_y(-0.6 * (7. * t).cos());
        let frame = swung(t, turn, 0.9 + 0.9 * (13. * t).sin());
        let fore = frame.joints[limb(1) + FOREARM];
        let axis = (fore.rotation * (WRIST - ELBOW)).normalize();
        let moved = sim.pose(&frame, Sample::default());
        for (ring, nodes) in moved
            .chunks_exact(COLUMNS)
            .zip(p.nodes.chunks_exact(COLUMNS))
        {
            let middle = ring.iter().map(point).sum::<Vec3>() / COLUMNS as f32;
            let fitted = nodes.iter().map(|n| n.point).sum::<Vec3>() / COLUMNS as f32;
            let off = middle - fore.point(fitted);
            furthest = furthest.max(off.reject_from_normalized(axis).length());
        }
    }
    assert!(furthest < 0.045, "{furthest} m beside the arm");
}

/// How far a collar slips when he throws himself down and to one side.
fn slips(held: bool) -> f32 {
    let walk = crate::people::tests::level(0.);
    let collar = Tube {
        centre: crate::people::under::neck(&walk) - 0.09 * Vec3::Z,
        axis: Vec3::Z,
        radius: 0.10,
        body: 0.06,
        height: 0.10,
        travel: 0.03,
        kind: 0.,
        sleeve: false,
    };
    let mut p = collar.pattern();
    for n in &mut p.nodes {
        // Its upper edge is as free as the rest.
        n.travel = collar.travel;
    }
    let mut sim = Simulation::new(Arc::new(walk), Quat::IDENTITY);
    sim.add(&p, Region::Lower, &mut vec![]);
    if held {
        sim.hold_necks();
    }
    let mut most = 0f32;
    for i in 0..90 {
        let t = i as f32 / 60.;
        let side = Quat::from_rotation_y(0.5 * (9. * t).sin());
        let down = Quat::from_rotation_x(1.4 * (6. * t).sin().abs());
        let bent = Rigid::about(Vec3::new(0., 0., 0.95), side * down);
        let mut frame = standing(t, Vec3::ZERO);
        frame.joints = [bent; JOINTS];
        let moved = sim.pose(&frame, Sample::default());
        for (c, n) in moved.iter().zip(&p.nodes) {
            most = most.max(point(c).distance(bent.point(n.point)));
        }
    }
    most
}

#[test]
fn a_neckline_stays_round_his_neck() {
    let [free, held] = [false, true].map(slips);
    println!("{free:.3} m, held {held:.3} m");
    assert!(free > 0.08, "nothing pulls at it, {free} m");
    assert!(held < NECK[1] + 0.012, "slipped {held} m");
}

/// How far the wrist comes out of a mantle when he lifts his arm to the side.
fn pierces(covers: bool) -> f32 {
    let walk = crate::people::tests::level(0.);
    let mantle = Tube {
        centre: Vec3::new(0., 0., 0.70),
        axis: Vec3::Z,
        radius: 0.34,
        body: 0.16,
        height: 0.80,
        travel: 0.5,
        kind: 1.,
        sleeve: false,
    };
    let mut p = mantle.pattern();
    p.hang.as_mut().unwrap().covers = [false, covers];
    let mut sim = Simulation::new(Arc::new(walk), Quat::IDENTITY);
    sim.add(&p, Region::Lower, &mut vec![]);
    let mut worst = f32::MIN;
    for i in 0..120 {
        let t = i as f32 / 60.;
        let out = 0.45 * (t / 0.8).min(1.);
        let frame = swung(t, Quat::from_rotation_y(-out), 0.);
        let wrist = frame.joints[limb(1) + FOREARM].point(WRIST);
        let moved = sim.pose(&frame, Sample::default());
        if i < 60 {
            continue;
        }
        // The cloth beside his wrist lies farther out than the wrist.
        let beside = moved
            .iter()
            .map(point)
            .filter(|x| (x.z - wrist.z).abs() < 0.06 && (x.y - wrist.y).abs() < 0.08 && x.x > 0.);
        let cloth = beside.map(|x| x.x).fold(0., f32::max);
        worst = worst.max(wrist.x - cloth);
    }
    worst
}

#[test]
fn an_arm_lifts_the_mantle_that_covers_it() {
    let [through, under] = [false, true].map(pierces);
    println!("{through:.3} m without, {under:.3} m under a mantle");
    assert!(under < 0., "his wrist comes {under} m out of the cloth");
    assert!(through > under);
}

#[test]
fn a_sleeve_bends_with_a_broken_arm() {
    let (mut sim, p) = dress(&sleeve());
    let stand = |sim: &mut Simulation, from: u32| {
        let mut moved = vec![];
        for i in from..from + 180 {
            let frame = standing(i as f32 / 60., Vec3::ZERO);
            moved = sim.pose(&frame, Sample::default()).to_vec();
        }
        moved
    };
    let bend = Bend {
        joint: limb(1) + FOREARM,
        beyond: vec![limb(1) + HAND],
        point: WRIST.lerp(ELBOW, 0.4),
        axis: (WRIST - ELBOW).normalize(),
        turn: Quat::from_rotation_x(0.5),
        slip: Vec3::ZERO,
        soft: 0.03,
        since: 3.,
    };
    stand(&mut sim, 0);
    sim.bend(&bend);
    let moved = stand(&mut sim, 180);
    let mut cuff = f32::INFINITY;
    for (c, n) in moved.iter().zip(&p.nodes) {
        let off = point(c).distance(bend.carry(n.point));
        assert!(off < 0.025, "{off} m from the broken arm");
        if n.point.distance(WRIST) < 0.045 {
            cuff = cuff.min(point(c).distance(n.point));
        }
    }
    assert!((0.02..0.1).contains(&cuff), "the cuff moved {cuff} m");
    sim.mend();
    let moved = stand(&mut sim, 360);
    assert!(furthest(&moved, &p) < 0.006, "{}", furthest(&moved, &p));
}

/// Bring what was fitted on open arms to the rest pose of his body.
fn close(p: &mut Pattern, walk: &Walk, out: f32) {
    let bones = walk.opened(out).map(Rigid::dual);
    let back = |p: Vec3, region: Region| {
        let mut turn = Rigid::ID;
        for _ in 0..20 {
            let there = weights(turn.point(p), walk, region, None);
            turn = there.resolve(&bones).undo();
        }
        turn
    };
    let hang = p.hang.as_mut().unwrap();
    for (n, thread) in p.nodes.iter_mut().zip(&mut hang.threads) {
        let turn = back(thread.place, Region::Body);
        thread.place = turn.point(thread.place);
        n.point = turn.point(n.point);
        n.outward = turn.rotation * n.outward;
    }
    for q in &mut hang.places {
        let region = [Region::Body, Region::Lower][usize::from(q.kind != 0)];
        let turn = back(q.point, region);
        q.point = turn.point(q.point);
        q.normal = turn.rotation * q.normal;
    }
    p.opened = out;
}

fn open_sleeve(arm: Rigid) -> Tube {
    let tube = sleeve();
    Tube {
        centre: arm.point(tube.centre),
        axis: arm.rotation * tube.axis,
        ..tube
    }
}

#[test]
fn cloth_fitted_on_open_arms_lies_there_as_it_was_fitted() {
    let out = 9_f32.to_radians();
    let walk = crate::people::tests::level(0.);
    // On the forearm, and round the chest up into the armpits.
    let chest = Tube {
        centre: Vec3::new(0., 0., 1.02),
        radius: 0.17,
        body: 0.16,
        height: 0.26,
        travel: 0.05,
        kind: 0.,
        ..skirt()
    };
    for tube in [open_sleeve(walk.arm_out(1, out)), chest] {
        let (fitted, mut p) = (tube.pattern(), tube.pattern());
        close(&mut p, &walk, out);
        let moved = (p.nodes.iter().zip(&fitted.nodes)).map(|(a, b)| a.point.distance(b.point));
        assert!(moved.fold(0., f32::max) > 0.007);
        let mut sim = Simulation::new(Arc::new(crate::people::tests::level(0.)), Quat::IDENTITY);
        sim.add(&p, Region::Body, &mut vec![]);
        for i in 0..120 {
            let mut frame = standing(i as f32 / 60., Vec3::ZERO);
            frame.joints = walk.opened(out);
            let off = furthest(sim.pose(&frame, Sample::default()), &fitted);
            assert!(off < 0.003, "{off} at {i}");
        }
    }
}

#[test]
fn a_sleeve_from_open_arms_moves_like_one_of_a_man_fitted_so() {
    let out = 9_f32.to_radians();
    let [own, mut wide] = [0.; 2].map(crate::people::tests::level);
    wide.spread = out;
    let arm = own.arm_out(1, out);
    let mut p = open_sleeve(arm).pattern();
    let mut fitted = Simulation::new(Arc::new(wide), Quat::IDENTITY);
    fitted.add(&p, Region::Body, &mut vec![]);
    close(&mut p, &own, out);
    let mut opened = Simulation::new(Arc::new(own), Quat::IDENTITY);
    opened.add(&p, Region::Body, &mut vec![]);
    for i in 0..180 {
        let t = i as f32 / 60.;
        let turn =
            Quat::from_rotation_x(1.1 * (5. * t).sin()) * Quat::from_rotation_y(-0.6 * t.sin());
        let mut frame = swung(t, turn, 0.);
        let there = fitted.pose(&frame, Sample::default()).to_vec();
        for joint in &mut frame.joints[limb(1) + ARM..=limb(1) + HAND] {
            *joint = joint.then(arm);
        }
        let here = opened.pose(&frame, Sample::default());
        let off = here
            .iter()
            .zip(&there)
            .map(|(a, b)| point(a).distance(point(b)));
        let off = off.fold(0., f32::max);
        assert!(off < 0.001, "{off} at {i}");
    }
}

#[test]
fn a_cuff_stops_at_the_wrist() {
    let (wrist, shoulder) = (WRIST, SHOULDER);
    let axis = (ELBOW - WRIST).normalize();
    let (mut sim, p) = dress(&sleeve());
    let mut most = f32::NEG_INFINITY;
    for i in 0..180 {
        let t = i as f32 / 60.;
        // Shake the whole arm out, down and round.
        let turn = Quat::from_rotation_y(-0.9 * (7. * t).sin())
            * Quat::from_rotation_x(1.1 * (5. * t).sin());
        let arm = Rigid::about(shoulder, turn);
        let frame = swung(t, turn, 0.);
        for (c, n) in sim.pose(&frame, Sample::default()).iter().zip(&p.nodes) {
            let reach = |p: Vec3, wrist: Vec3, axis: Vec3| (wrist - p).dot(axis);
            let now = reach(point(c), arm.point(wrist), arm.rotation * axis);
            most = most.max(now - reach(n.point, wrist, axis));
        }
    }
    assert!(most < 0.006, "slid {most} m over the hand");
}

#[test]
fn a_second_layer_moves_on_the_nodes_of_the_first() {
    let (mut sim, first) = dress(&skirt());
    let count = sim.len();
    let mut second = skirt().pattern();
    second.hang = None;
    second.rides = true;
    let mut links = vec![];
    sim.add(&second, Region::Lower, &mut links);
    assert_eq!(sim.len(), count);
    assert_eq!(sim.garments.len(), 1);
    assert_eq!(links[3].corner, first.attachments[3].corner);
    let mut order = Order::default();
    let begin = [&first, &second, &first, &second].map(|p| order.first(p));
    assert_eq!(begin, [0, 0, count, count]);
    assert!(matches!(sim.garments[0], Garment::Hung(_)));
}

#[test]
fn mail_goes_on_a_little_when_the_coat_stops_and_comes_back() {
    let mut mail = skirt().pattern();
    (mail.hang, mail.rides, mail.fabric) = (None, true, Fabric::Mail);
    // He walks for two seconds, stops within a quarter and stands. His skirt
    // swings for a while after such a sudden start.
    let farthest = |rate: usize| {
        let (mut sim, coat) = dress(&skirt());
        let size = sim.len();
        let mut links = vec![];
        sim.add(&mail, Region::Lower, &mut links);
        assert_eq!(sim.len(), 2 * size);
        let own = coat.attachments[3].corner.map(|k| k + size as u16);
        assert_eq!(links[3].corner, own);
        let mut y = 0.;
        let mut ahead = [0f32; 3];
        for i in 0..4 * rate {
            let t = i as f32 / rate as f32;
            y -= 1.5 * (1. - ((t - 2.) / 0.25).clamp(0., 1.)) / rate as f32;
            let now = sim.pose(&standing(t, y * Vec3::Y), Sample::default());
            let (coat, mail) = now.split_at(size);
            let off = coat.iter().zip(mail).map(|(a, b)| point(b) - point(a));
            // At a steady walk, while he stops, and when he has stood a while.
            let part = usize::from(t > 2.) + usize::from(t > 3.5);
            if t > 1.8 {
                ahead[part] = off.fold(ahead[part], |most, p| most.max(-p.y));
            }
        }
        ahead
    };
    let [steady, stops, rests] = farthest(60);
    assert!(steady < 0.001 && rests < 0.001, "{steady} {rests}");
    assert!((0.004..0.012).contains(&stops), "{stops}");
    for rate in [30, 144] {
        let other = farthest(rate)[1];
        assert!(
            (other / stops - 1.).abs() < 0.2,
            "{other} at {rate}, {stops} at 60"
        );
    }
}

#[test]
fn only_mail_directly_over_a_coat_has_places_of_its_own() {
    let coat = skirt().pattern();
    let [mut mail, mut strap] = [skirt().pattern(), skirt().pattern()];
    (mail.hang, mail.rides, mail.fabric) = (None, true, Fabric::Mail);
    (strap.hang, strap.rides, strap.fabric) = (None, true, Fabric::Leather);
    let size = coat.nodes.len();
    let mut order = Order::default();
    let begin = [&coat, &mail, &strap, &mail, &coat, &strap, &mail].map(|p| order.first(p));
    let next = 2 * size;
    assert_eq!(begin, [0, size, 0, 0, next, next, next + size]);
}

#[test]
fn clothes_go_on_and_come_off_in_any_order() {
    let [mut close, mut over] = [skirt().pattern(), skirt().pattern()];
    close.hang = None;
    // This one moves with the skirt below it, on or off.
    (over.hang, over.rides) = (None, true);
    let set = [close, sleeve().pattern(), skirt().pattern(), over];
    // Enough of them that several workers share them out.
    let pieces: Vec<&Pattern> = set.iter().cycle().take(12).collect();
    let garments = [0, 1, 2, 2, 3, 4, 5, 5, 6, 7, 8, 8];
    let size = set[0].nodes.len();
    let clothed = |last: Option<&Frame>| {
        let walk = Arc::new(crate::people::tests::level(0.));
        let mut sim = Simulation::new(walk, Quat::IDENTITY);
        for p in &pieces {
            sim.add(p, Region::Lower, &mut vec![]);
        }
        assert_eq!(sim.len(), 9 * size);
        if let Some(last) = last {
            sim.wear((0..12).map(|_| false));
            sim.pose(last, Sample::default());
            sim.wear((0..12).map(|_| true));
        }
        sim
    };
    let mut dice = 1u32;
    let mut sim = clothed(None);
    // Each garment has to move as on a man who puts everything on together
    // with it, whatever the others do.
    let mut since: Vec<Option<Simulation>> = (0..9).map(|_| Some(clothed(None))).collect();
    let mut last = standing(0., Vec3::ZERO);
    for i in 0..90 {
        if i % 6 == 5 {
            dice = dice.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
            let on = |k: usize| dice >> (k + 9) & 1 == 1;
            sim.wear((0..12).map(on));
            for (g, since) in since.iter_mut().enumerate() {
                if !(0..12).any(|k| garments[k] == g && on(k)) {
                    *since = None;
                } else if since.is_none() {
                    *since = Some(clothed(Some(&last)));
                }
            }
        }
        // Now and then two pictures show the same moment.
        let t = (i - i32::from(i % 5 == 4)) as f32 / 30.;
        let root = Vec3::new(0.2 * (5. * t).sin(), -1.4 * t, 0.);
        let frame = standing(t, root);
        let was = sim.state().to_vec();
        let now = sim.pose(&frame, Sample::default());
        for (g, since) in since.iter_mut().enumerate() {
            let nodes = g * size..(g + 1) * size;
            let same = match since {
                Some(other) => &other.pose(&frame, Sample::default())[nodes.clone()],
                None => &was[nodes.clone()],
            };
            let bits = bytemuck::cast_slice::<Correction, u32>;
            assert!(bits(&now[nodes]) == bits(same), "garment {g} at {i}");
        }
        last = frame;
    }
}

fn bytes(p: &Pattern) -> Vec<u8> {
    let hang = p.hang.as_ref().unwrap();
    let mut b = b"WVE3".to_vec();
    let counts = [p.nodes.len(), p.cells.len(), p.attachments.len()].map(|n| n as u32);
    b.extend(bytemuck::cast_slice(&counts));
    b.extend(bytemuck::cast_slice(&p.nodes));
    b.extend(bytemuck::cast_slice(&p.cells));
    b.extend(bytemuck::cast_slice(&p.attachments));
    let sizes = [
        hang.pieces.len(),
        hang.seams.len(),
        hang.ties.len(),
        hang.places.len(),
    ];
    b.extend(bytemuck::cast_slice(&sizes.map(|n| n as u32)));
    b.extend(bytemuck::cast_slice(&[hang.mass, hang.bend * 1e6, 12., 0.]));
    b.extend(bytemuck::cast_slice(&hang.pieces));
    b.extend(bytemuck::cast_slice(&hang.seams));
    b.extend(bytemuck::cast_slice(&hang.ties));
    b.extend(bytemuck::cast_slice(&hang.threads));
    b.extend(bytemuck::cast_slice(&hang.places));
    b
}

#[test]
fn a_hanging_garment_is_read_whole_or_refused() {
    let mut p = skirt().pattern();
    p.hang.as_mut().unwrap().ties = vec![Tie {
        ends: [3, 4],
        most: 0.02,
    }];
    let path = std::env::temp_dir().join(format!("hung-{}.cloth", std::process::id()));
    let read = |data: &[u8], budget: &mut Budget| {
        std::fs::write(&path, data).unwrap();
        Pattern::load(&path, Fabric::Linen, p.attachments.len(), budget)
    };
    let good = bytes(&p);
    let mut budget = Budget::default();
    let back = read(&good, &mut budget).unwrap();
    let hang = back.hang.as_ref().unwrap();
    assert_eq!(hang.threads.len(), p.nodes.len());
    assert_eq!(hang.ties[0].ends, [3, 4]);
    assert!((hang.bend - 30e-6).abs() < 1e-9);

    // The next layer has only the first part and needs this one under it.
    let end = 16 + 32 * p.nodes.len() + 8 * p.cells.len() + 12 * p.attachments.len();
    let mut layer = good[..end].to_vec();
    layer[..4].copy_from_slice(b"WVE4");
    let over = read(&layer, &mut budget).unwrap();
    assert!(over.rides && over.sleeves == back.sleeves);
    assert!(read(&layer, &mut Budget::default()).is_err());
    assert!(read(&layer, &mut over.alone()).unwrap().rides);

    let mut long = good.clone();
    long.push(0);
    assert!(read(&long, &mut Budget::default()).is_err());
    assert!(read(&good[..good.len() - 4], &mut Budget::default()).is_err());
    let mut torn = good;
    let thread = torn.len() - 48 * hang.places.len() - 40 * p.nodes.len();
    torn[thread + 32..thread + 34].copy_from_slice(&u16::MAX.to_le_bytes());
    assert!(read(&torn, &mut Budget::default()).is_err());
    std::fs::remove_file(path).unwrap();
}
