use super::*;

fn face(at: [f32; 2], up: f32, to: [f32; 2]) -> Face {
    let eyes = Vec2::from(at).extend(up);
    let looks = (Vec2::from(to) - Vec2::from(at)).extend(0.).normalize();
    Face {
        eyes,
        looks,
        hands: eyes + 0.3 * looks - Vec3::Z * 0.55,
        light: false,
    }
}

fn ground() -> Footing {
    Footing::level([Vec2::splat(-12.), Vec2::splat(12.)], Vec2::ZERO).unwrap()
}

/// Where a point lies in the picture, from the middle to the right and up.
fn on_film(seen: &Seen, at: Vec3) -> Vec2 {
    let [eye, forward, right, up] = seen.camera.vectors(1920, 1080);
    let way = at.extend(1.) - eye;
    let far = way.dot(forward);
    assert!(far > 0., "it lies behind the lens");
    Vec2::new(
        way.dot(right) / right.length_squared(),
        way.dot(up) / up.length_squared(),
    ) / far
}

fn wants() -> impl Iterator<Item = Want> {
    let shots = [Shot::Over, Shot::Close, Shot::Both, Shot::Wide, Shot::Heard];
    let pairs = [(0, 1), (1, 0)];
    shots
        .into_iter()
        .flat_map(move |shot| pairs.map(|(of, with)| Want { shot, of, with }))
}

/// A tall man, a child, somebody who sits, and somebody on a horse.
const HEIGHTS: [f32; 5] = [1.62, 1.78, 1.18, 1.05, 2.45];

#[test]
fn a_face_has_its_place_and_room_before_it_whoever_speaks() {
    let floor = ground();
    for up in HEIGHTS {
        let all = [
            face([0., 0.], 1.62, [0.3, 1.3]),
            face([0.3, 1.3], up, [0., 0.]),
        ];
        for room in [Vec2::Y, Vec2::NEG_Y] {
            let set = Set {
                floor: &floor,
                others: &[],
                all: &all,
                room,
            };
            for want in wants() {
                let (take, seen) = set.find(want, None).expect("there is room everywhere");
                let at = on_film(&seen, all[want.of].eyes);
                let both = matches!(take.want.shot, Shot::Both | Shot::Wide);
                let (most, least) = if both { (0.8, -0.6) } else { (0.62, 0.) };
                let high = (least..0.8).contains(&at.y);
                assert!(at.x.abs() < most && high, "{want:?}: {at}");
                if both {
                    // Neither of the two is cut off.
                    let other = on_film(&seen, all[want.with].eyes);
                    assert!(
                        other.x.abs() < 0.8 && other.y.abs() < 0.8,
                        "{want:?}: {other}"
                    );
                }
                if matches!(take.want.shot, Shot::Over | Shot::Close | Shot::Heard) {
                    // The other one is on the side to which he looks.
                    let looks = all[want.with].eyes - all[want.of].eyes;
                    let right = seen.camera.forward.cross(Vec3::Z);
                    assert!(
                        looks.dot(right) * at.x <= 0.,
                        "{want:?} has no room before him"
                    );
                }
                assert!((seen.focus - all[want.of].eyes.distance(seen.camera.eye)).abs() < 0.01);
            }
        }
    }
}

#[test]
fn the_lens_never_crosses_the_line_between_them() {
    let floor = ground();
    for turn in [0.3f32, 1.9, 4.] {
        let to = Vec2::from_angle(turn) * 1.35;
        let all = [
            face([0., 0.], 1.62, to.to_array()),
            face(to.to_array(), 1.7, [0., 0.]),
        ];
        for room in [Vec2::Y, Vec2::NEG_Y] {
            let set = Set {
                floor: &floor,
                others: &[],
                all: &all,
                room,
            };
            for want in wants() {
                let (_, seen) = set.find(want, None).unwrap();
                let from = (seen.camera.eye - all[0].eyes).truncate();
                assert!(
                    to.perp_dot(from) * room.y > 0.,
                    "{want:?} from the other side"
                );
            }
        }
    }
}

#[test]
fn whoever_speaks_is_seen_past_a_wall_a_neighbour_and_in_a_corner() {
    // Two walls close behind the player and to his right.
    let floor = ground().with_solids(&[[-3., -1.1, 3., -0.9], [0.8, -3., 1., 4.]]);
    let all = [
        face([0., 0.], 1.62, [0., 1.3]),
        face([0., 1.3], 1.65, [0., 0.]),
    ];
    let neighbour = [[Vec3::new(-0.75, -0.2, 1.65), Vec3::new(-0.75, -0.2, 1.)]];
    for others in [&[][..], &neighbour[..]] {
        let room = side(&floor, others, &all, Vec3::new(0., -3., 1.6));
        let set = Set {
            floor: &floor,
            others,
            all: &all,
            room,
        };
        for want in wants() {
            let (_, seen) = set
                .find(want, None)
                .expect("a corner is no reason to be blind");
            let eye = seen.camera.eye;
            assert!(
                floor.in_sight(eye, all[want.of].eyes),
                "{want:?} shows a wall"
            );
            assert!((-0.9..=0.8).contains(&eye.x) || eye.x < 0., "{eye}");
            for it in others {
                assert!(passes(eye, all[want.of].eyes, *it) >= HIDES);
            }
        }
    }
}

#[test]
fn two_pictures_of_the_same_man_differ() {
    let floor = ground();
    let all = [
        face([0., 0.], 1.62, [0., 1.3]),
        face([0., 1.3], 1.65, [0., 0.]),
    ];
    let set = Set {
        floor: &floor,
        others: &[],
        all: &all,
        room: Vec2::Y,
    };
    let want = |shot| Want {
        shot,
        of: 1,
        with: 0,
    };
    for [first, then] in [
        [Shot::Over, Shot::Over],
        [Shot::Over, Shot::Close],
        [Shot::Close, Shot::Close],
        [Shot::Close, Shot::Both],
        [Shot::Both, Shot::Over],
    ] {
        let (take, seen) = set.find(want(first), None).unwrap();
        let next = set.find(want(then), Some((&take, &seen))).unwrap();
        assert!(
            !leaps((&take, &seen), (&next.0, &next.1), &all),
            "{first:?} and {then:?} are nearly the same"
        );
    }
}

#[test]
fn the_lens_goes_along_on_a_cart_and_does_not_shake_with_a_head() {
    for hz in [30., 60., 144.] {
        let mut follows = Follows::default();
        let start = [
            face([0., 0.], 2.3, [0.9, 0.]),
            face([0.9, 0.], 2.35, [0., 0.]),
        ];
        let (mut last, mut most) = (None::<Vec3>, 0f32);
        for i in 0..(6. * hz) as usize {
            let t = i as f32 / hz;
            // Five kilometres an hour, and both of them are shaken.
            let goes = Vec3::Y * 1.4 * t;
            let shakes = Vec3::new(0., 0., 0.02 * (9. * t).sin());
            let roots = [goes, goes + Vec3::X * 0.9];
            let all = start.map(|it| Face {
                eyes: it.eyes + goes + shakes,
                ..it
            });
            let seen = follows.step(&roots, &all, 1. / hz)[0].eyes - goes;
            most = most.max(last.map_or(0., |last| last.distance(seen) * hz));
            assert!(seen.distance(start[0].eyes) < 0.03, "it stays behind");
            last = Some(seen);
        }
        assert!(most < 0.05, "it shakes at {most} m/s");
    }
}

#[test]
fn nobody_from_a_crowd_is_looked_at_from_very_near() {
    let floor = ground();
    let mut all = [
        face([0., 0.], 1.62, [0.3, 1.3]),
        face([0.3, 1.3], 1.7, [0., 0.]),
    ];
    let want = Want {
        shot: Shot::Close,
        of: 0,
        with: 1,
    };
    let near = [false, true].map(|light| {
        all[0].light = light;
        let set = Set {
            floor: &floor,
            others: &[],
            all: &all,
            room: Vec2::Y,
        };
        let (take, seen) = set.find(want, None).unwrap();
        assert_eq!(take.want.shot, Shot::Close);
        (seen.camera.eye.distance(all[0].eyes), take.fov)
    });
    assert!(near[0].0 < 1.5 && near[1].0 > 1.55, "{near:?}");
    assert!(near[1].1 > near[0].1, "{near:?}");
}

/// Over a hearth in a narrow house there is no place that shows both.
#[test]
fn a_picture_of_two_has_two_in_it() {
    let floor = ground();
    let all = [
        face([0., 0.], 1.5, [2.7, 0.]),
        face([2.7, 0.], 1.66, [0., 0.]),
    ];
    let want = Want {
        shot: Shot::Both,
        of: 0,
        with: 1,
    };
    let set = Set {
        floor: &floor,
        others: &[],
        all: &all,
        room: Vec2::Y,
    };
    let (take, seen) = set.find(want, None).unwrap();
    assert_eq!(take.want.shot, Shot::Both);
    assert!(shows(&seen, &all));
    // From so near only what lies between them would be in it.
    let near = Take {
        from: Vec3::new(1.35, 1.1, 0.),
        ..take
    };
    let seen = near.seen(&all).unwrap();
    assert!(!shows(&seen, &all) && !set.admits(&near, &seen, false));
}

#[test]
fn the_lens_does_not_stay_behind_a_wall_when_they_step_aside() {
    // A house stands beside the lane, and they go along to its corner.
    let floor = ground().with_solids(&[[2., -8., 8., 8.]]);
    let pair = |x: f32| [face([x, 0.], 1.62, [x, 1.3]), face([x, 1.3], 1.65, [x, 0.])];
    for (want, room) in wants().flat_map(|want| [(want, Vec2::Y), (want, Vec2::NEG_Y)]) {
        let find = |all: &[Face; 2]| {
            let set = Set {
                floor: &floor,
                others: &[],
                all,
                room,
            };
            set.find(want, None).expect("there is room in the lane")
        };
        let (take, seen) = find(&pair(-4.));
        assert!(
            free(&floor, &seen, pair(-4.)[take.want.of].eyes),
            "{want:?}"
        );
        let there = pair(1.4);
        let goes = take.seen(&there).unwrap();
        let inside = goes.camera.eye.x > 1.9;
        let free_there = free(&floor, &goes, there[take.want.of].eyes);
        assert!(!(inside && free_there), "{want:?}: {}", goes.camera.eye);
        // Where they stand now there is another place for it.
        let (take, seen) = find(&there);
        assert!(free(&floor, &seen, there[take.want.of].eyes), "{want:?}");
        assert!(seen.camera.eye.x < 1.9, "{want:?}: {}", seen.camera.eye);
    }
}

#[test]
fn the_lens_does_not_stand_in_a_house_that_is_shut() {
    // Shut rows of houses are written down as thin strips beside each other.
    let strips = (0..40).map(|i| [2., -2.5 + 0.125 * i as f32, 9., -2.375 + 0.125 * i as f32]);
    let floor = ground().with_solids(&strips.collect::<Vec<_>>());
    assert!(floor.shut_in(Vec2::new(4., 0.)) && floor.shut_in(Vec2::new(2.7, 0.)));
    assert!(!floor.shut_in(Vec2::new(1.9, 0.)) && !floor.shut_in(Vec2::new(4., 4.)));
    // Over a table there is room for it.
    let table = ground().with_solids(&[[-0.4, -1., 0.4, 1.]]);
    assert!(!table.shut_in(Vec2::ZERO));
}
