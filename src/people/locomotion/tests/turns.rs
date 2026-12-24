//! How a man who stands turns round. The figures of people who do so are in
//! docs/engineering/movement.md.
use super::*;

/// One turn, in degrees and in seconds since he was asked for it.
struct Turn {
    /// When head, hips and each foot set off, right foot first.
    head: f32,
    hips: f32,
    feet: [f32; 2],
    /// When both feet stand and the hips face it but for five degrees.
    over: f32,
    /// How far the head is ahead of the hips at most.
    ahead: f32,
    /// How far each step turned the foot, in the order of the steps.
    steps: Vec<f32>,
    /// How far his feet are from where he stands at last.
    left: f32,
}

fn turn(degrees: f32, calm: bool) -> Turn {
    const HZ: usize = 120;
    let rig = level();
    let mut man = Locomotion::new(Vec3::ZERO, 0.);
    man.calm(calm);
    let mut frame = man.step(&rig, Vec3::ZERO, 0., |_| 0.).frame;
    for _ in 0..HZ {
        frame = man.step(&rig, Vec3::ZERO, 1. / HZ as f32, |_| 0.).frame;
    }
    let front = Vec2::from_angle(degrees.to_radians()).rotate(Vec2::NEG_Y);
    man.front(Some(front));
    let feet = [0, 1].map(|i| limb(i) + FOOT);
    let yaw = |f: &Frame, joint: usize| {
        let ahead = f.joint(joint).rotation * Vec3::NEG_Y;
        ahead.x.atan2(-ahead.y).to_degrees()
    };
    let low = |f: &Frame, i: usize| f.joint(feet[i]).point(Vec3::new(0., -0.135, 0.)).z;
    let ground = [0, 1].map(|i| low(&frame, i));
    let start = [HEAD, PELVIS].map(|joint| yaw(&frame, joint));
    let mut turn = Turn {
        head: 9.,
        hips: 9.,
        feet: [9.; 2],
        over: 0.,
        ahead: 0.,
        steps: vec![],
        left: 0.,
    };
    // Half a turn goes round to his left, whichever way it was meant.
    let half = degrees.abs() > 170.;
    let sign = if half { 1. } else { degrees.signum() };
    let (mut last, mut gone) = (start, [0.; 2]);
    let mut up: [Option<f32>; 2] = [None; 2];
    for k in 1..=4 * HZ {
        frame = man.step(&rig, Vec3::ZERO, 1. / HZ as f32, |_| 0.).frame;
        let time = k as f32 / HZ as f32;
        for (i, joint) in [HEAD, PELVIS].into_iter().enumerate() {
            let now = yaw(&frame, joint);
            gone[i] += (now - last[i] + 540.).rem_euclid(360.) - 180.;
            last[i] = now;
        }
        let [head, hips] = gone.map(|g| g * sign);
        for (first, now) in [(&mut turn.head, head), (&mut turn.hips, hips)] {
            if now > 1. {
                *first = first.min(time);
            }
        }
        turn.ahead = turn.ahead.max(head - hips);
        if (hips - degrees.abs()).abs() > 5. {
            turn.over = time;
        }
        for i in 0..2 {
            let flies = low(&frame, i) > ground[i] + 0.004;
            match up[i] {
                None if flies => {
                    turn.feet[i] = turn.feet[i].min(time);
                    up[i] = Some(yaw(&frame, feet[i]));
                }
                Some(from) if !flies => {
                    let by = (yaw(&frame, feet[i]) - from + 540.).rem_euclid(360.) - 180.;
                    turn.steps.push(by * sign);
                    up[i] = None;
                    turn.over = time;
                }
                _ => {}
            }
        }
    }
    let [left, right] = frame.foot_centres();
    let across = (Quat::from_rotation_z(-degrees.to_radians()) * (left - right)).truncate();
    turn.left = across.distance(Vec2::X * 0.174);
    turn
}

#[test]
fn he_turns_round_with_a_few_steps_and_looks_there_first() {
    // Young adults took 3.0 to 4.3 steps for half a turn, of 73 to 79
    // degrees, and 1.7 to 3.1 seconds. Head, hips and feet set off in this
    // order, and the head was 16 to 22 degrees ahead at most.
    for (degrees, calm, steps, time) in [
        (180., true, 4..=4, 1.7..2.7),
        (-180., true, 4..=4, 1.7..2.7),
        (90., true, 2..=2, 1.0..1.9),
        (-90., true, 2..=2, 1.0..1.9),
        (45., true, 2..=2, 0.7..1.9),
        (180., false, 3..=3, 0.6..1.2),
        (-90., false, 2..=2, 0.5..1.1),
    ] {
        let t = turn(degrees, calm);
        let said = format!(
            "{degrees} calm {calm}: head {:.2} hips {:.2} feet {:.2?} over {:.2} s, \
             head ahead {:.0}, steps {:.0?}, stands {:.3} m off",
            t.head, t.hips, t.feet, t.over, t.ahead, t.steps, t.left
        );
        println!("{said}");
        assert!(t.head < t.hips, "{said}");
        assert!(t.hips < t.feet[0].min(t.feet[1]), "{said}");
        assert!((12. ..26.).contains(&t.ahead), "{said}");
        assert!(steps.contains(&t.steps.len()), "{said}");
        assert!(time.contains(&t.over), "{said}");
        assert!(t.left < 0.09, "{said}");
        let opens = usize::from(!(-170. ..=0.).contains(&degrees));
        assert!(t.feet[opens] < t.feet[1 - opens], "{said}");
    }
}

#[test]
fn he_hardly_moves_his_feet_for_a_look_aside() {
    // Below about a handbreadth his boots stay where they are.
    let t = turn(10., true);
    assert!(t.steps.len() <= 2 && t.over < 1.5, "{:?}", t.steps);
}
