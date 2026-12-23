//! Somebody is sent somewhere, or to somebody who does not stand still.
use super::*;

fn send(stage: &mut Stage, who: &str, to: Vec2) {
    let errand = Errand {
        to: to.to_array(),
        near: 1.5,
        pace: 1.8,
        post: None,
    };
    stage.living.parish.errands.insert(who.into(), errand);
}

#[test]
fn who_is_sent_to_somebody_keeps_after_him_and_goes_back_to_his_work() {
    for hz in [30f32, 60., 144.] {
        let mut stage = Stage::small(FAR_AWAY);
        stage.living.go_on_to(12.);
        stage.put(["stand", "stack"]);
        // One of them can fight, the other one cannot.
        for (i, who, place) in [(1, "nicholas", "stand"), (2, "alan", "stack")] {
            let begin = Vec2::new(0., 0.);
            stage.moves(begin);
            stage.nearest = f32::MAX;
            for _ in 0..(12. * hz) as usize {
                send(&mut stage, who, begin);
                stage.draw(1. / hz);
            }
            let far = stage.at(i).distance(begin);
            assert!(
                (1.0..1.9).contains(&far),
                "{hz} Hz: {who} stops {far} m away"
            );
            let front = (stage.frames[i].facing.unwrap() * Vec3::NEG_Y).truncate();
            let to = (begin - stage.at(i)).normalize();
            assert!(front.dot(to) > 0.95, "{hz} Hz: {who} looks {front}");
            // On an errand he does not work.
            assert_eq!(stage.living.parish.folk[who].does, None);
            // The other one turns away from him, walks round the corner of the
            // house and stays there.
            let corner = if i == 1 { 12.2 } else { -13.4 };
            let walks = |t: f32| {
                let on = 1.4 * t;
                let past = (on - f32::abs(corner)).clamp(0., 9.);
                Vec2::new(-past, corner.signum() * on.min(f32::abs(corner)))
            };
            let (mut last, mut slow) = (stage.at(i), 0f32);
            for k in 0..(22. * hz) as usize {
                let t = k as f32 / hz;
                let at = walks(t);
                stage.moves(at);
                send(&mut stage, who, at);
                stage.draw(1. / hz);
                let there = stage.at(i);
                assert!(there.distance(last) < 2.6 / hz, "{hz} Hz: {who} jumps");
                // He does not stop and start again on the way.
                let runs = (4.0..8.).contains(&t) && there.distance(last) * hz < 0.7;
                slow = if runs { slow + 1. / hz } else { 0. };
                assert!(slow < 0.4, "{hz} Hz: {who} stops at {t} s");
                last = there;
            }
            let far = stage.at(i).distance(walks(22.));
            assert!(
                (1.0..2.4).contains(&far),
                "{hz} Hz: {who} is {far} m behind"
            );
            assert!(stage.nearest > 0.6, "{hz} Hz: {} m", stage.nearest);
            stage.living.parish.errands.clear();
            stage.moves(FAR_AWAY);
            stage.run(hz, 32.);
            assert_eq!(stage.state(i), (place, Some(Act::Work), true), "{hz} Hz");
        }
    }
}

#[test]
fn who_has_no_body_goes_too_and_a_wall_is_not_near_enough() {
    let mut stage = Stage::small(FAR_AWAY);
    stage.living.go_on_to(12.);
    stage.run(30., 1.);
    // Inside the house, on the other side of the wall.
    let inside = Vec2::new(-7., 8.);
    send(&mut stage, "john-carter", inside);
    stage.run(30., 40.);
    let john = &stage.living.parish.folk["john-carter"];
    let at = Vec2::from(john.at);
    assert!(at.distance(inside) < 1.7 && at.x < -6., "{at}");
    assert_eq!(john.does, None);
    stage.living.parish.errands.clear();
    stage.run(30., 45.);
    let john = &stage.living.parish.folk["john-carter"];
    assert_eq!((john.at, john.does), ([25., 5.], Some(Act::Work)));
}
