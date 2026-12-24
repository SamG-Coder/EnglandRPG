//! Wounds between two fights.
use super::*;
use crate::parish::{Hurt, Limb};

/// Everything that a fight can leave him with.
fn wounded() -> Hurt {
    let mut hurt = Hurt {
        blood: 0.4,
        flow: 0.002,
        cuts: 2.6,
        ..Hurt::default()
    };
    hurt.limbs[7].muscle = 0.3;
    hurt.limbs[1] = Limb {
        muscle: 0.2,
        bone: 0.7,
        broken: true,
        off: false,
    };
    hurt
}

fn left(duel: &Duel, man: usize) -> (f32, f32, u32, [Limb; crate::parish::LIMBS]) {
    let it = &duel.man(man).unwrap().response;
    (it.lost, it.flow, it.wounds, it.limbs)
}

/// The state gives him back what he had before the duel began anew, and what
/// has healed meanwhile is gone. The duel gives the state every new wound once.
#[test]
fn a_restart_neither_heals_him_nor_hurts_him_more() {
    let (mut duel, floor) = mannequins();
    let eye = Vec3::Z * EYE;
    for man in [0, 1] {
        let mut hurt = wounded();
        duel.tend(man, &mut hurt);
        assert_eq!(hurt, wounded());
        let before = left(&duel, man);
        assert_eq!((before.0, before.2), (0.4, 3));
        for _ in 0..200 {
            duel.tend(man, &mut hurt);
        }
        assert_eq!(hurt, wounded());
        duel.reset(eye, Vec3::X, &floor).unwrap();
        assert_eq!(left(&duel, man).0, 0.);
        duel.tend(man, &mut hurt);
        assert_eq!((left(&duel, man), hurt), (before, wounded()));
        // Another cut, while he has healed a little.
        let response = &mut duel.man_mut(man).unwrap().response;
        (response.lost, response.wounds) = (0.5, 4);
        (hurt.blood, hurt.cuts) = (0.3, 1.9);
        duel.tend(man, &mut hurt);
        assert!((hurt.blood - 0.4).abs() < 1e-6 && (hurt.cuts - 2.9).abs() < 1e-6);
        assert_eq!(left(&duel, man).2, 3);
        hurt = Hurt::default();
        duel.tend(man, &mut hurt);
        assert!(hurt.is_well() && duel.man(man).unwrap().response.capacity() == 1.);
    }
}

/// Wounds that he has already are no reason to go at anybody.
#[test]
fn old_wounds_do_not_rouse_him() {
    let (mut duel, floor) = mannequins();
    let eye = Vec3::new(0., 2.4, EYE);
    duel.agree(Some(Truce {
        eye: Vec3::Z * EYE,
        look: Vec2::Y,
        armed: [false; 2],
        free: true,
    }));
    duel.reset(eye, Vec3::NEG_Y, &floor).unwrap();
    let mut hurt = Hurt {
        flow: 0.,
        ..wounded()
    };
    let feet = eye - Vec3::Z * EYE;
    let mut gait = Locomotion::new(feet, 0.);
    for i in 0..240 {
        let dt = if i == 0 { 0. } else { STEP };
        duel.tend(1, &mut hurt);
        let frame = gait.step(&duel.walk(0), feet, dt, |_| 0.).frame;
        duel.step(&floor, frame, eye, dt);
    }
    assert!(!duel.hostile());
}
