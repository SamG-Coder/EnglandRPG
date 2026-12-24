//! He draws the sword from his side while the picture runs at any rate.
use super::*;
use crate::{
    combat::{Make, Truce},
    people::joint::{HAND, limb},
};

/// Nobody is near him, and he may draw when he likes.
fn alone() -> Rig {
    let mut rig = Rig::at_peace(mannequins());
    rig.bout.duel.agree(Some(Truce {
        eye: Vec3::new(-6., -6., crate::footing::EYE),
        look: Vec2::Y,
        armed: [false; 2],
        free: true,
    }));
    rig
}

/// No time passes while he looks through his clothes. If he puts on a thick
/// coat there, his arms have to be out before it goes on.
#[test]
fn combat_his_arms_make_room_while_the_clock_stands_still() {
    let mut rig = alone();
    rig.restart();
    let make = Make::one_handed().first();
    let gap = |shown: &Shown| {
        let wrist = |i: usize| {
            let own = Vec3::new([-0.246, 0.246][i], -0.041, 0.861);
            shown.frames[0].joints[limb(i) + HAND].point(own)
        };
        wrist(0).distance(wrist(1))
    };
    let mut narrow = 0.;
    for time in steady(60, 1) {
        rig.bout.duel.gird(make, false);
        narrow = gap(&rig.draw(time, &mut [].iter()));
    }
    let now = rig.time;
    rig.bout.duel.walk(0).make_room(0.15);
    assert_eq!(gap(&rig.draw(now, &mut [].iter())), narrow);
    rig.bout.anew();
    let wide = gap(&rig.draw(now, &mut [].iter()));
    assert!(wide > narrow + 0.12, "{narrow} to {wide}");
    // He is not caught between the two as time goes on.
    let next = gap(&rig.draw(now + 0.002, &mut [].iter()));
    assert!((next - wide).abs() < 0.003, "{wide} to {next}");
}

/// Z counts from the next picture on, so the way there may begin a little
/// earlier or later. Where it ends does not depend on that.
#[test]
fn combat_drawing_ends_in_the_same_pose_on_every_display() {
    let mut rig = alone();
    for make in Make::one_handed() {
        for (drawn, until) in [(true, 9.), (false, 4.)] {
            let ends = [30, 60, 144].map(|hz| {
                rig.restart();
                for time in steady(hz, 8) {
                    rig.draw(time, &mut [].iter());
                    let out = time > 0.5 && time < until;
                    rig.bout.duel.sling(true);
                    rig.bout.duel.gird(Some(make), out);
                }
                assert_eq!(rig.bout.duel.bare(), !drawn);
                rig.bout.duel.moment()
            });
            let [first, others @ ..] = &ends;
            for other in others {
                let [a, b] = [first, other].map(|m| m.beside(0, Vec3::ZERO)[0]);
                assert!(a.distance(b) < 1e-3, "{} ends elsewhere", make.id);
                let [a, b] = [first, other].map(|m| m.sheath);
                assert!(a.offset.distance(b.offset) < 1e-3);
                assert!(a.rotation.angle_between(b.rotation) < 5e-3);
                for (a, b) in first.frames[0].joints.iter().zip(other.frames[0].joints) {
                    assert!(a.offset.distance(b.offset) < 2e-3);
                    assert!(a.rotation.angle_between(b.rotation) < 5e-3);
                }
            }
        }
    }
}
