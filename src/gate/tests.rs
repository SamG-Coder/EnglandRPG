use super::*;
use crate::motion::Time;
use std::{env, path::PathBuf};

fn sample(i: usize) -> Leaf {
    let s = if i == 0 { -1. } else { 1. };
    let mut leaf = Leaf {
        part: "Test".into(),
        pivot: [-0.161, 9.7 + 1.75 * s, -0.51],
        horn: [0.; 3],
        turn: s * (std::f32::consts::FRAC_PI_2 + if i == 0 { 0.046 } else { 0.069 }),
        index: i,
        centre: Vec2::new(0.861, 0.055),
        half: Vec2::new(0.90, 0.12),
    };
    let (u, v) = leaf.basis(0.);
    leaf.horn = (leaf.origin() + 1.69 * u - 0.023 * v)
        .extend(0.27)
        .to_array();
    leaf
}

impl Gate {
    /// The same gate so much higher.
    pub(crate) fn raised(mut self, by: f32) -> Self {
        for leaf in &mut self.leaves {
            leaf.pivot[2] += by;
            leaf.horn[2] += by;
        }
        self
    }
}

/// Both leaves between a lane in the east and a yard in the west.
pub(crate) fn pair() -> Gate {
    Gate {
        leaves: [0, 1].map(sample),
        shut: [0.; 2],
        reopen: [false; 2],
        action: None,
        held: None,
    }
}

#[test]
fn a_leaf_follows_whoever_has_hold_of_it() {
    let edge = Vec2::splat(20.);
    let mut floor = Footing::level([-edge, edge], Vec2::splat(9.)).unwrap();
    let mut gate = pair();
    floor.moving = gate.obstacles().to_vec();
    for i in 0..2 {
        for side in [-1., 1.] {
            for shut in [0.1, 0.4, 0.8, 1.] {
                let at = gate.stance(i, shut, side);
                assert!((gate.turned(i, side, at) - shut).abs() < 1e-3);
                gate.turn(&mut floor, i, shut);
                // He does not touch it, and nobody is on the other side.
                assert!(floor.clear(at), "{i} {side} {shut}");
                let [end, yard] = gate.end(i, shut);
                assert!((at - end).dot(yard) * side > 0.4);
                assert!(!gate.admitted(i, shut, &[end + yard * 0.3]));
                assert!(gate.admitted(i, shut, &[end + yard * 0.6]));
            }
        }
        // On the side of the lane he stands east of it when it is shut.
        assert!(gate.stance(i, 1., -1.).x > 0.2 && gate.stance(i, 1., 1.).x < -0.6);
    }
    assert!(gate.closed());
}

#[test]
fn hinge_motion_and_the_collision_envelope_share_a_single_rotation() {
    for i in 0..2 {
        let leaf = sample(i);
        for j in 0..=128 {
            let t = j as f32 / 128.;
            let m = leaf.matrix(t);
            let pivot = Vec3::from(leaf.pivot);
            assert!(m.transform_point3(pivot).abs_diff_eq(pivot, 2e-6));
            let ob = leaf.solid(t);
            let center = m.transform_point3(leaf.solid(0.).centre.extend(0.));
            assert!(ob.centre.abs_diff_eq(center.truncate(), 3e-6));
            assert!(ob.distance(leaf.handle(t).truncate()) < 1e-6);
        }
    }
    assert!((sample(0).handle(1.).distance(sample(1).handle(1.)) - 0.12).abs() < 2e-6);
}

#[test]
#[ignore = "needs the two independently hinged leaves of the West Row export"]
fn operate_the_exported_gate() {
    let scene = Scene::load(
        &env::var_os("ENGLANDRPG_SITE")
            .map(PathBuf::from)
            .unwrap_or_else(|| PathBuf::from("out/holding/village.json")),
    )
    .unwrap();
    let mut floor = Footing::new(&scene).unwrap();
    let mut gate = scene.site.as_ref().unwrap().gate.clone().unwrap();
    let mut pose = scene.pose(Time::default()).unwrap();
    let start = Vec2::new(0.92, 9.7);
    let travel = Vec3::new(-2.34, 0., 0.);
    let cross = |floor: &Footing| floor.step(start.extend(0.), travel).x;
    assert!(gate.open() && cross(&floor) < -1.40);
    let board = [Vec3::splat(1000.); 2];
    let load = |floor: &Footing| {
        floor.admits(
            Vec3::new(-0.19, 9.7, 0.16),
            Vec2::NEG_X,
            Vec2::new(0.18, 0.28),
            board,
        )
    };
    assert!(load(&floor));
    assert!(gate.interact(scene.camera, &floor, false, &[]).is_none());
    let mut count = 0;
    let mut preflight = std::time::Duration::ZERO;
    for hz in [24., 60., 144.] {
        for i in [0, 1, 1, 0] {
            let mut c = gate.visit(&floor, i).unwrap();
            assert!(gate.hint(c, false).starts_with('X'));
            assert!(gate.hint(c, true).starts_with("You need"));
            assert!(
                gate.interact(c, &floor, true, &[])
                    .unwrap()
                    .starts_with("You need")
            );
            assert!(!gate.busy());
            let old = gate.shut[i];
            let opposite = gate.leaves[1 - i].solid(gate.shut[1 - i]);
            let time = std::time::Instant::now();
            assert_eq!(gate.interact(c, &floor, false, &[]), Some(""));
            preflight += time.elapsed();
            let mut steps = 0;
            while gate.busy() {
                let eye = c.eye;
                gate.advance(&mut floor, &mut c, 1. / hz);
                gate.apply(&mut pose);
                let ob = gate.obstacles();
                assert!(c.forward.is_normalized() && floor.clear(c.eye.truncate()));
                assert!(eye.distance(c.eye) < 2.1 / hz);
                assert_eq!(opposite.centre, ob[1 - i].centre);
                assert_eq!(ob[i].centre, floor.moving[i].centre);
                let leaf = &gate.leaves[i];
                let grip = pose.transforms[leaf.index].transform_point3(leaf.horn.into());
                assert!(grip.truncate().distance(c.eye.truncate()) < 0.73);
                steps += 1;
                assert!(steps < 5 * hz as usize);
            }
            count += steps;
            assert_eq!(gate.shut[i], 1. - old);
            assert_eq!(gate.open(), gate.shut == [0., 0.]);
            if gate.shut == [1., 1.] {
                assert!(cross(&floor) > 0. && !load(&floor));
            } else if gate.open() {
                assert!(cross(&floor) < -1.4 && load(&floor));
            }
        }
    }
    let mut c = gate.visit(&floor, 0).unwrap();
    assert_eq!(gate.interact(c, &floor, false, &[]), Some(""));
    gate.advance(&mut floor, &mut c, 0.09);
    assert_eq!(gate.interact(c, &floor, false, &[]), Some(""));
    assert!(gate.open() && gate.hint(c, false).contains("Close"));
    assert_eq!(gate.interact(c, &floor, false, &[]), Some(""));
    gate.advance(&mut floor, &mut c, 1.21);
    assert!(gate.shut[0] > 0. && gate.shut[0] < 1.);
    let partial = gate.shut;
    assert_eq!(gate.interact(c, &floor, false, &[]), Some(""));
    gate.advance(&mut floor, &mut c, 1.);
    assert!(!gate.busy() && partial == gate.shut);
    assert_eq!(gate.interact(c, &floor, false, &[]), Some(""));
    gate.advance(&mut floor, &mut c, 4.);
    assert!(gate.open());
    assert_eq!(gate.interact(c, &floor, false, &[]), Some(""));
    gate.advance(&mut floor, &mut c, 0.85);
    gate.reset(&mut floor);
    assert!(gate.open() && load(&floor) && cross(&floor) < -1.40);
    println!(
        "Verified {count} held frames, two leaves, both directions, interrupt, reverse and reset. Average swing check {:?}",
        preflight / 12
    );
}
