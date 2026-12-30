use super::*;

fn face([x, y]: [f32; 2], up: f32) -> Face {
    Face {
        eyes: Vec3::new(x, y, up),
        looks: Vec3::Y,
        hands: Vec3::new(x, y, up - 0.5),
        light: false,
    }
}

/// Rings of three, wide and narrow, of a tall man and a child, with each of
/// them speaking to each other one.
fn rings() -> impl Iterator<Item = ([Face; 3], Want)> {
    let places = [50f32, 80., 110., 140.].map(|turn| {
        let to = Vec2::from_angle(turn.to_radians()) * 1.5;
        [[1.3, 0.], [0., 0.], to.to_array()]
    });
    let ups = [[1.62, 1.6, 1.7], [1.2, 1.75, 1.6]];
    let pairs = [(0, 1), (1, 0), (0, 2), (2, 0), (1, 2), (2, 1)];
    let shots = [Shot::Both, Shot::Wide];
    places.into_iter().flat_map(move |at| {
        ups.into_iter().flat_map(move |up| {
            let all = [0, 1, 2].map(|k| face(at[k], up[k]));
            pairs
                .into_iter()
                .flat_map(move |(of, with)| shots.map(|shot| (all, Want { shot, of, with })))
        })
    })
}

#[test]
fn all_three_are_seen_and_he_who_speaks_shows_his_face() {
    let floor = Footing::level([Vec2::splat(-12.), Vec2::splat(12.)], Vec2::ZERO).unwrap();
    for (all, want) in rings() {
        let set = Set {
            floor: &floor,
            others: &[],
            all: &all,
            room: Vec2::Y,
        };
        let (take, seen) = set.ring(want, None).expect("there is room everywhere");
        assert!(shows(&seen, &all), "{want:?}");
        let eye = seen.camera.eye;
        let front = looks(&all, want, want.of).dot(flat(eye - all[want.of].eyes));
        assert!(front >= SPEAKS, "{want:?}: {front}");
        for (a, b) in [(0, 1), (1, 2), (2, 0)] {
            let body = |it: &Face| [it.eyes, it.eyes - Vec3::Z * 0.7];
            assert!(passes(eye, all[a].eyes, body(&all[b])) >= ROOM);
            assert!(passes(eye, all[b].eyes, body(&all[a])) >= ROOM);
        }
        // It is the same place when it is worked out again, and stays there
        // while he goes on.
        let again = take.seen(&all).unwrap();
        assert!(again.camera.eye.distance(eye) < 1e-4);
        let kept = set.keeps(want, (&take, &seen)).unwrap().1;
        assert!(kept.camera.eye.distance(eye) < 1e-4);
        assert!(kept.camera.forward.distance(seen.camera.forward) < 1e-4);
    }
}

#[test]
fn he_does_not_stand_in_a_row_with_the_others() {
    let [at, other] = [Vec2::ZERO, Vec2::new(0., 1.9)];
    for k in 0..36 {
        let him = Vec2::from_angle(k as f32 * 10f32.to_radians()) * 1.3;
        let there = stands(him, at, &[other], |_| true);
        assert!((there.distance(at) - 1.3).abs() < 1e-4);
        assert!(there.distance(other) > 0.62, "{there}");
        // Off the line of the two by more than the width of a man.
        assert!(there.x.abs() > 0.6, "{there}");
        let goes = him.distance(there);
        assert!(goes < 1.2, "he goes {goes} m");
    }
    // Two people need no ring.
    assert_eq!(stands(Vec2::X, at, &[], |_| true), Vec2::X);
}
