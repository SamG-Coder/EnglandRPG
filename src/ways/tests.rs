use super::*;

/// Forty metres square, with a house in the middle that has one door in its
/// south wall, a little over a metre wide.
const HOUSE: [[f32; 4]; 5] = [
    [-4.3, 3., 4.3, 3.3],
    [-4.3, -3.3, -4., 3.],
    [4., -3.3, 4.3, 3.],
    [-4.3, -3.3, -0.5, -3.],
    [0.56, -3.3, 4.3, -3.],
];

fn ground(solids: &[[f32; 4]]) -> Footing {
    let edge = Vec2::splat(20.);
    let floor = Footing::level([-edge, edge], Vec2::splat(-19.)).unwrap();
    floor.with_solids(solids)
}

fn found(floor: &Footing, lanes: &[Vec<Vec2>], ends: [[f32; 2]; 2]) -> Way {
    let [from, to] = ends.map(Vec2::from);
    let way = Ways::new(floor, lanes).find(from, to).unwrap();
    assert_eq!([way.at(0.), way.at(1e6)], [from, to]);
    let mut last = Vec2::ZERO;
    for i in 0..(way.length() / 0.1) as usize {
        let at = way.at(i as f32 * 0.1);
        assert!(floor.clear(at), "nobody can be at {at}");
        // Ten centimetres never turn anybody by thirty degrees.
        let on = (way.at(i as f32 * 0.1 + 0.3) - at).normalize_or_zero();
        assert!(last.angle_to(on).abs() < 0.5 || i == 0, "a corner at {at}");
        last = on;
    }
    way
}

#[test]
fn a_way_leads_through_the_middle_of_the_door() {
    let floor = ground(&HOUSE);
    let way = found(&floor, &[], [[-3., 2.], [9., 9.]]);
    let door = (0..).map(|i| way.at(i as f32 * 0.02));
    let at = door.into_iter().find(|p| p.y < -3.15).unwrap();
    assert!(
        (at.x - 0.03).abs() < 0.08,
        "he goes through the door at {at}"
    );
    // Out of the door, round two corners and up again.
    assert!((23.8..26.).contains(&way.length()), "{} m", way.length());
}

#[test]
fn there_is_no_way_into_a_house_without_a_door() {
    let floor = ground(&[&HOUSE[..], &[[-0.6, -3.3, 0.6, -3.]]].concat());
    let ways = Ways::new(&floor, &[]);
    assert!(ways.find(Vec2::new(-3., 2.), Vec2::splat(9.)).is_none());
    // Nor onto a table, but up to it.
    let floor = ground(&[[-2., -2., 2., 2.]]);
    let ways = Ways::new(&floor, &[]);
    assert!(ways.find(Vec2::splat(9.), Vec2::ZERO).is_none());
    assert!(ways.find(Vec2::splat(9.), Vec2::new(0., 2.23)).is_some());
}

#[test]
fn people_keep_to_the_lane_unless_it_leads_far_round() {
    let floor = ground(&[]);
    let lane = |y: f32| vec![Vec2::new(-19., y), Vec2::new(19., y)];
    let ends = [[-17., 0.], [17., 0.]];
    let half = |lanes: &[Vec<Vec2>]| {
        let way = found(&floor, lanes, ends);
        way.at(0.5 * way.length()).y
    };
    assert!(half(&[]).abs() < 0.05);
    let at = half(&[lane(6.)]);
    assert!((4.7..7.3).contains(&at), "{at}");
    assert!(half(&[lane(18.)]).abs() < 0.05);
}

/// They all walk at once and mind each other. A way of no length is somebody
/// who stands there. Returns where they are in the end, and how near any two
/// of them came to each other.
fn together(floor: &Footing, ends: &[[[f32; 2]; 2]], hz: f32, seconds: f32) -> (Vec<Vec2>, f32) {
    let ways = Ways::new(floor, &[]);
    let mut men: Vec<(Body, Vec2, Option<Course>)> = (ends.iter())
        .map(|ends| {
            let [at, to] = ends.map(Vec2::from);
            let way = (at != to).then(|| Arc::new(ways.find(at, to).unwrap()));
            let course = way.map(|way| Course::new(way, 0., 1.3));
            let front = course.as_ref().map_or(Vec2::X, |c| c.place()[1]);
            let velocity = Vec2::ZERO;
            (Body { at, velocity }, front, course)
        })
        .collect();
    let mut nearest = f32::MAX;
    for _ in 0..(seconds * hz) as usize {
        let all: Vec<Body> = men.iter().map(|m| m.0).collect();
        for (i, (body, front, course)) in men.iter_mut().enumerate() {
            let others: Vec<Body> = (all.iter().enumerate())
                .filter(|(k, _)| *k != i)
                .map(|(_, body)| *body)
                .collect();
            let Some(on) = course else { continue };
            let free = |p| floor.clear(p);
            let velocity = on.go(body.at, *front, &others, free, 1. / hz);
            if velocity.is_none() {
                *course = None;
            }
            body.velocity = velocity.unwrap_or(Vec2::ZERO);
            let eye = floor.step(body.at.extend(0.), (body.velocity / hz).extend(0.));
            body.at = eye.truncate();
            *front = body.velocity.normalize_or(*front);
        }
        for (i, a) in men.iter().enumerate() {
            for b in &men[..i] {
                nearest = nearest.min(a.0.at.distance(b.0.at));
            }
        }
    }
    (men.iter().map(|m| m.0.at).collect(), nearest)
}

const RATES: [f32; 3] = [30., 60., 144.];

#[test]
fn he_goes_round_whoever_stands_in_his_way() {
    let floor = ground(&[]);
    let way = [[-6., 0.], [6., 0.]];
    for hz in RATES {
        for off in [-0.4, 0., 0.3] {
            let (at, near) = together(&floor, &[way, [[0., off]; 2]], hz, 12.);
            assert!(
                at[0].distance(Vec2::X * 6.) < 0.1,
                "{hz} Hz: he is at {}",
                at[0]
            );
            assert!((0.6..0.95).contains(&near), "{hz} Hz: {near} m from him");
        }
        // Three in a row across his way.
        let row = [-0.9, 0., 0.9].map(|y| [[0., y]; 2]);
        let (at, near) = together(&floor, &[&[way][..], &row].concat(), hz, 14.);
        assert!(
            at[0].distance(Vec2::X * 6.) < 0.1 && near > 0.55,
            "{hz} Hz: {near}"
        );
    }
}

#[test]
fn two_who_meet_pass_each_other_on_the_left() {
    let floor = ground(&[]);
    for hz in RATES {
        for off in [0., 0.2] {
            let two = [[[-6., 0.], [6., 0.]], [[6., off], [-6., off]]];
            let (at, near) = together(&floor, &two, hz, 5.6);
            // They have just met. Each has the other on his right.
            assert!(at[0].x > at[1].x && at[0].y > at[1].y, "{hz} Hz: {at:?}");
            assert!((0.6..1.2).contains(&near), "{hz} Hz: {near} m");
            let (at, _) = together(&floor, &two, hz, 12.);
            assert!(at[0].distance(Vec2::X * 6.) < 0.1, "{hz} Hz: {at:?}");
        }
    }
}

#[test]
fn he_waits_before_a_door_in_which_somebody_stands() {
    let floor = ground(&HOUSE);
    let way = [[0., 2.], [0., -8.]];
    for hz in RATES {
        let (at, near) = together(&floor, &[way, [[0.03, -3.15]; 2]], hz, 20.);
        assert!(
            (-2.75..-1.).contains(&at[0].y),
            "{hz} Hz: he is at {}",
            at[0]
        );
        assert!(near > 0.55, "{hz} Hz: {near} m");
        let (at, _) = together(&floor, &[way], hz, 12.);
        assert!(
            at[0].distance(Vec2::Y * -8.) < 0.1,
            "{hz} Hz: he is at {}",
            at[0]
        );
    }
}

#[test]
fn he_stops_beside_whoever_has_taken_his_place() {
    let floor = ground(&[]);
    let way = [[-6., 0.], [0., 0.]];
    for off in [0.1, 0.5, -0.1, -0.5] {
        let (at, near) = together(&floor, &[way, [[off, 0.]; 2]], 60., 12.);
        assert!((0.8..1.6).contains(&near), "{near} m from the one at {off}");
        assert!(at[0].length() < 1.6, "he is at {}", at[0]);
    }
    // Somebody who only comes past does not keep him from it.
    let (at, near) = together(&floor, &[way, [[0.3, -6.], [0.3, 7.]]], 60., 12.);
    assert!(at[0].length() < 0.1 && near > 0.55, "{near} m, {}", at[0]);
}

#[test]
fn ways_are_found_beside_the_pictures_and_round_a_closed_spot() {
    let floor = ground(&HOUSE);
    let mut finder = Finder::new(Ways::new(&floor, &[])).unwrap();
    let [inside, outside] = [Vec2::new(-3., 2.), Vec2::new(9., 9.)];
    let across = [Vec2::X * -8., Vec2::X * 8.].map(|p| p + Vec2::Y * 8.);
    let door = Vec2::new(0.03, -3.15);
    for (name, ends, closed) in [
        ("out", [inside, outside], None),
        ("shut", [inside, outside], Some(door)),
        ("again", [inside, outside], None),
        ("straight", across, None),
        ("round", across, Some(Vec2::Y * 8.)),
    ] {
        let closed = closed.map(Closed::person).into_iter().collect();
        finder.ask(name, ends, closed).unwrap();
    }
    assert_eq!(finder.open(), 5);
    finder.settle();
    let mut found: HashMap<_, _> = finder.found().into_iter().collect();
    assert_eq!((finder.open(), finder.found().len()), (0, 0));
    // One search leaves nothing behind for the next.
    let out = Ways::new(&floor, &[]).find(inside, outside);
    assert!(out.is_some() && found["out"] == out && found["again"] == out);
    assert!(found["shut"].is_none());
    let [straight, round] = ["straight", "round"].map(|name| found.remove(name).unwrap().unwrap());
    assert!((straight.length() - 16.).abs() < 0.1);
    assert!(
        (16.03..17.).contains(&round.length()),
        "{} m",
        round.length()
    );
    let near = (0..160).map(|i| round.at(0.1 * i as f32).distance(Vec2::Y * 8.));
    assert!(near.fold(f32::MAX, f32::min) > 0.6);
}

#[test]
fn he_stops_when_he_has_to_and_goes_backwards_with_something_in_his_hands() {
    for hz in RATES {
        let way = Arc::new(Way::through(vec![Vec2::ZERO, Vec2::X * 5.]));
        let mut course = Course::new(way.clone(), 0., 1.3);
        let (mut at, mut front) = (Vec2::ZERO, Vec2::X);
        let mut go = |course: &mut Course, seconds: f32| {
            for _ in 0..(seconds * hz) as usize {
                let Some(velocity) = course.go(at, front, &[], |_| true, 1. / hz) else {
                    break;
                };
                at += velocity / hz;
                front = course.front(velocity).normalize();
            }
            (at, front)
        };
        go(&mut course, 2.);
        course.wait(Some(Vec2::Y));
        let (there, side) = go(&mut course, 3.);
        assert!(
            (2.2..2.9).contains(&there.x),
            "{hz} Hz: he stops at {there}"
        );
        assert!(side == Vec2::Y && course.stuck() == 0.);
        course.wait(None);
        assert!(go(&mut course, 4.).0.distance(Vec2::X * 5.) < 0.02);

        (at, front) = (Vec2::ZERO, Vec2::NEG_X);
        let mut course = Course::new(way, 0., 0.7).holding(true);
        let mut metres = 0f32;
        while let Some(velocity) = course.go(at, front, &[], |_| true, 1. / hz) {
            at += velocity / hz;
            front = course.front(velocity).normalize();
            assert!(front.x < -0.99, "{hz} Hz: he turns to {front}");
            metres += velocity.length() / hz;
        }
        assert!(at.distance(Vec2::X * 5.) < 0.02 && metres < 5.05);
        // Somebody behind him holds him up.
        let mut course = Course::new(Arc::new(Way::through(vec![at, Vec2::X * 9.])), 0., 0.7);
        let there = [Body {
            at: Vec2::X * 7.,
            velocity: Vec2::ZERO,
        }];
        course = course.holding(true);
        for _ in 0..(6. * hz) as usize {
            at += course.go(at, front, &there, |_| true, 1. / hz).unwrap() / hz;
        }
        assert!((6.0..6.4).contains(&at.x) && course.stuck() > 1., "{at}");
    }
}
