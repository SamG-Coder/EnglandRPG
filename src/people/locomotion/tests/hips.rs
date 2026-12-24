//! His hips rise and sink with every step. They fall no faster than anything
//! falls, his legs push them up only so hard, and a boot that has come down
//! hardly moves for that.
use super::*;

/// What his hips and boots did on some way.
#[derive(Default)]
struct Ride {
    /// Down and up, in m/s and in m/s2.
    speed: [f32; 2],
    push: [f32; 2],
    /// The farthest that a boot was drawn along the ground, in metres.
    drawn: f32,
    /// How long both boots were off the ground, in seconds.
    aloft: f32,
}

/// He goes on for so long. `goes` tells for each tick how fast he is and where
/// he wants to go.
fn ride(seconds: f32, mut goes: impl FnMut(f32) -> (Vec2, Option<Vec2>)) -> Ride {
    let rig = level();
    let mut man = Locomotion::new(Vec3::ZERO, 0.);
    let (mut at, mut ride) = (Vec3::ZERO, Ride::default());
    let (mut last, mut speed, mut drawn) = (None, 0., [0.; 2]);
    let mut stood: [Option<Vec2>; 2] = [None; 2];
    for tick in 0..(seconds * RATE) as usize {
        let (velocity, head) = goes(tick as f32 * TICK);
        at += (velocity * TICK).extend(0.);
        man.head(head);
        let frame = man.step(&rig, at, TICK, |_| 0.).frame;
        let up = last.map_or(0., |z| (frame.root.z - z) * RATE);
        last = Some(frame.root.z);
        // The first pictures only find out how he stands.
        if tick > 4 {
            let push = (up - speed) * RATE;
            for (i, way) in [-1., 1.].into_iter().enumerate() {
                ride.speed[i] = ride.speed[i].max(way * up);
                ride.push[i] = ride.push[i].max(way * push);
            }
        }
        speed = up;
        let feet = man.body.feet.as_ref().unwrap();
        for (i, foot) in feet.iter().enumerate() {
            let now = foot.stands();
            if let (Some(a), Some(b)) = (stood[i], now) {
                drawn[i] += a.distance(b);
                ride.drawn = ride.drawn.max(drawn[i]);
            } else {
                drawn[i] = 0.;
            }
            stood[i] = now;
        }
        if feet.iter().all(|foot| foot.is_up()) {
            ride.aloft += TICK;
        }
    }
    ride
}

#[test]
fn his_hips_go_up_and_down_without_a_jolt() {
    for speed in [0.8, 1.2, 1.6, 1.85, 3., 4., 5.] {
        let it = ride(5., |t| {
            let grows = (4. * t).min(speed);
            (Vec2::NEG_Y * grows, Some(Vec2::NEG_Y))
        });
        let said = format!(
            "at {speed} m/s they sink with {:.2} and rise with {:.2} m/s, fall with {:.1} and are \
             pushed with {:.1} m/s2, a boot is drawn {:.4} m",
            it.speed[0], it.speed[1], it.push[0], it.push[1], it.drawn
        );
        println!("{said}");
        assert!(it.push[0] < G + 0.5 && it.push[1] < 13., "{said}");
        assert!(it.speed.into_iter().all(|v| v < 0.8), "{said}");
        assert!(it.drawn < 0.02, "{said}");
        assert!(speed > 2. || it.aloft == 0., "{said}");
    }
}

#[test]
fn his_hips_stay_calm_whatever_he_changes_his_mind_to() {
    // Somebody presses one key after the other. He gathers speed and brakes as
    // in the game.
    for (most, gain, brake) in [(1.6, 4.5, 5.), (1.85, 4.5, 5.), (4., 4., 8.)] {
        for trial in 0..8u32 {
            let mut seed = trial.wrapping_mul(2654435761).wrapping_add(97);
            let mut chance = move || {
                seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
                (seed >> 8) as f32 / 16777216.
            };
            let (mut velocity, mut goal, mut until) = (Vec2::ZERO, Vec2::ZERO, 0.);
            let it = ride(20., |t| {
                if t >= until {
                    until = t + 0.15 + 1.2 * chance();
                    let stops = chance() < 0.3;
                    let way = Vec2::from_angle(TAU * (8. * chance()).floor() / 8.);
                    goal = if stops { Vec2::ZERO } else { way * most };
                }
                let brakes = goal.length() < velocity.length() || goal.dot(velocity) < 0.;
                let rate = if brakes { brake } else { gain };
                velocity += (goal - velocity).clamp_length_max(rate * TICK);
                let head = (goal != Vec2::ZERO).then(|| goal.normalize());
                (velocity, head)
            });
            let said = format!(
                "trial {trial} at {most} m/s: sink {:.2}, rise {:.2} m/s, fall {:.1}, pushed \
                 {:.1} m/s2, a boot drawn {:.3} m",
                it.speed[0], it.speed[1], it.push[0], it.push[1], it.drawn
            );
            println!("{said}");
            assert!(it.push[0] < G + 0.5 && it.push[1] < LIFTS + 0.5, "{said}");
            assert!(it.speed.into_iter().all(|v| v < 2.), "{said}");
            assert!(it.drawn < 0.15, "{said}");
        }
    }
}
