//! A man who went down gets on his feet again.
use super::*;
use crate::people::joint;

/// Both men in the village, `apart` metres from each other, with swords in
/// their hands.
fn meet(apart: f32) -> (Duel, Footing) {
    let (mut duel, floor) = mannequins();
    duel.agree(Some(Truce {
        eye: Vec3::new(0., -apart, EYE),
        look: Vec2::Y,
        armed: [false; 2],
        free: true,
    }));
    duel.reset(Vec3::Z * EYE, Vec3::NEG_Y, &floor).unwrap();
    duel.gird(Some(Default::default()), true);
    duel.arm(1, Some(Default::default()));
    duel.skill(0.);
    duel.begin(true);
    (duel, floor)
}

/// The player stands still for so long, or until half a second after this man
/// has got up. The gait takes over where he did.
struct Watched {
    /// Seconds until he stood again.
    up: Option<f32>,
    /// The greatest way of his head and of his sword in one step, in metres,
    /// and when that was.
    head: (f32, f32),
    sword: (f32, f32),
    held: bool,
}

fn lie(duel: &mut Duel, floor: &Footing, who: usize, seconds: f32) -> Watched {
    let mut gait = Locomotion::new(Vec3::ZERO, 0.);
    let mut eye = Vec3::Z * EYE;
    let mut seen = Watched {
        up: None,
        head: (0., 0.),
        sword: (0., 0.),
        held: false,
    };
    let mut last: Option<[Vec3; 2]> = None;
    for i in 0..(seconds / STEP) as usize {
        if let Some((at, yaw)) = duel.risen() {
            eye = at;
            gait.rises(&duel.fighters[0].walk, eye - Vec3::Z * EYE, yaw, |_| 0.);
        }
        let walk = duel.fighters[0].walk.clone();
        let feet = eye - Vec3::Z * EYE;
        let frame = gait.step(&walk, feet, STEP, |_| 0.).frame;
        duel.look(Vec3::NEG_Y);
        duel.step(floor, frame, eye, STEP);
        let man = &duel.fighters[who];
        let head = man.last.as_ref().unwrap().joint(joint::HEAD);
        let head = head.point(Vec3::Z * 1.62);
        let now = [head, man.shown().offset];
        if let Some(last) = last.replace(now) {
            let t = i as f32 * STEP;
            for (most, k) in [(&mut seen.head, 0), (&mut seen.sword, 1)] {
                let way = now[k].distance(last[k]);
                if way > most.0 {
                    *most = (way, t);
                }
            }
        }
        if !man.response.down() && seen.up.is_none() {
            seen.up = Some(i as f32 * STEP);
        }
        seen.held = man.sword.held();
        if seen
            .up
            .is_some_and(|up| up > 0. && i as f32 * STEP > up + 0.5)
        {
            break;
        }
    }
    seen
}

fn knock(duel: &mut Duel, who: usize, way: Vec3, daze: f32) {
    let man = &mut duel.fighters[who];
    man.response.fells(way, daze);
}

#[test]
fn combat_whoever_goes_down_gets_up_with_his_sword() {
    let falls = [0, 1]
        .into_iter()
        .flat_map(|who| [(who, 0., 4.5), (who, 0.9, 7.)])
        .flat_map(|(who, daze, limit)| (0..6).map(move |turn| (who, daze, limit, turn)));
    let faults: usize = std::thread::scope(|s| {
        let threads: Vec<_> = falls
            .map(|(who, daze, limit, turn)| {
                s.spawn(move || {
                    let (mut duel, floor) = meet(3.);
                    stand_still(&mut duel, &floor, 1.5);
                    assert!(duel.fighters[who].sword.held(), "man {who} has no sword");
                    let way = Vec2::from_angle(turn as f32 * std::f32::consts::TAU / 6.);
                    knock(&mut duel, who, way.extend(0.), daze);
                    let seen = lie(&mut duel, &floor, who, 9.);
                    let up = seen.up.unwrap_or(f32::INFINITY);
                    println!(
                        "man {who} way {turn} daze {daze}: up after {up:.2} s, \
                         head {:.3?} m, sword {:.3?} m, held {}",
                        seen.head, seen.sword, seen.held
                    );
                    // Only a senseless man lets go of it.
                    let lost = !seen.held && daze == 0.;
                    let jumps = seen.head.0 > 0.06 || seen.sword.0 > 0.09;
                    up > limit || jumps || lost
                })
            })
            .collect();
        let ends = threads.into_iter().map(|t| usize::from(t.join().unwrap()));
        ends.sum()
    });
    assert_eq!(faults, 0);
}

/// Stand there with the swords drawn until everything has come to rest.
fn stand_still(duel: &mut Duel, floor: &Footing, seconds: f32) {
    lie(duel, floor, 0, seconds);
}

#[test]
fn combat_nobody_gets_up_who_cannot_stand() {
    for case in 0..3 {
        let (mut duel, floor) = meet(3.);
        stand_still(&mut duel, &floor, 2.);
        knock(&mut duel, 1, Vec3::Y, 0.);
        let man = &mut duel.fighters[1];
        match case {
            0 => man.response.state = State::Catastrophic,
            1 => man.legs[1] = 0.1,
            _ => man.response.lost = 0.9,
        }
        let seen = lie(&mut duel, &floor, 1, 8.);
        assert!(seen.up.is_none(), "case {case}: up after {:?} s", seen.up);
    }
}

#[test]
#[ignore = "shows the way of a few joints through a fall"]
fn trace_a_fall() {
    let (mut duel, floor) = meet(3.);
    stand_still(&mut duel, &floor, 3.);
    knock(&mut duel, 0, Vec3::X, 0.);
    let mut last: Option<Vec<Vec3>> = None;
    for i in 0..(2.2 / STEP) as usize {
        lie(&mut duel, &floor, 0, 1.01 * STEP);
        let frame = duel.fighters[0].last.as_ref().unwrap();
        let spots = [(0, 0.95), (joint::CHEST, 1.3), (joint::HEAD, 1.62)];
        let now: Vec<_> = spots
            .map(|(j, z)| frame.joint(j).point(Vec3::Z * z))
            .to_vec();
        if let Some(last) = last.replace(now.clone()) {
            let ways: Vec<_> = now.iter().zip(&last).map(|(a, b)| a.distance(*b)).collect();
            if ways[2] > 0.05 || i % 24 == 0 {
                println!("{:.3} s {now:.2?} {ways:.3?}", i as f32 * STEP);
            }
        }
    }
}

#[test]
#[ignore = "shows how far his sword is from him while he gets up"]
fn trace_the_reach() {
    for daze in [0., 0.9] {
        for turn in 0..10 {
            let (mut duel, floor) = meet(3.);
            stand_still(&mut duel, &floor, 3.);
            let way = Vec2::from_angle(turn as f32 * std::f32::consts::TAU / 10.);
            knock(&mut duel, 0, way.extend(0.), daze);
            let mut row = String::new();
            let mut at = [2.4, 2.1, 1.9, 1.7, 1.5, 1.3].iter().peekable();
            for _ in 0..900 {
                lie(&mut duel, &floor, 0, 1.01 * STEP);
                let man = &duel.fighters[0];
                let left = man.fall.as_ref().and_then(|fall| fall.rises());
                if at
                    .next_if(|t| left.is_some_and(|left| left < **t))
                    .is_some()
                {
                    let frame = man.last.as_ref().unwrap();
                    let shoulder = frame
                        .joint(joint::limb(0) + 1)
                        .point(Vec3::new(-0.18, 0., 1.38));
                    let hand = man.palm_of(frame);
                    let grip = man.sword.placement().offset;
                    let grip = if grip.z < -5. {
                        man.shown().offset
                    } else {
                        grip
                    };
                    row += &format!(" {:.2}/{:.2}", shoulder.distance(grip), hand.distance(grip));
                }
            }
            println!("daze {daze} way {turn}: shoulder/hand to grip{row}");
        }
    }
}

#[test]
#[ignore = "shows what jumps while somebody gets up"]
fn trace_getting_up() {
    for (who, daze, turn, from, to) in [(0, 0., 0, 2.44, 2.52), (0, 0., 1, 4.13, 4.2)] {
        let (mut duel, floor) = meet(3.);
        stand_still(&mut duel, &floor, 3.);
        println!("man {who} holds it: {}", duel.fighters[who].sword.held());
        let way = Vec2::from_angle(turn as f32 * std::f32::consts::TAU / 6.);
        knock(&mut duel, who, way.extend(0.), daze);
        lie(&mut duel, &floor, who, from);
        for i in 0..((to - from) / STEP) as usize {
            lie(&mut duel, &floor, who, 1.01 * STEP);
            let man = &duel.fighters[who];
            let frame = man.last.as_ref().unwrap();
            let spots = [(0, 0.95), (joint::CHEST, 1.3), (joint::HEAD, 1.62)];
            let now = spots.map(|(j, z)| frame.joint(j).point(Vec3::Z * z));
            println!(
                "{:.3} down {} root {:.3?} facing {:.3?} {now:.3?} sword {:.3?} {:.3?} body {}",
                from + i as f32 * STEP,
                man.response.down(),
                frame.root,
                frame.facing.map(|q| q.to_scaled_axis().z),
                man.shown().offset,
                man.sword.placement().offset,
                man.sword.held(),
            );
        }
    }
}
