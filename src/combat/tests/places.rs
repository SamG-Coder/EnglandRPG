//! The place against the player changes hands, and everybody keeps what is
//! his.
use super::*;

fn stands(duel: &Duel, floor: &Footing, man: usize, at: Vec2) -> Stand {
    let walk = duel.walk(man);
    let eye = at.extend(EYE);
    let mut gait = Locomotion::new(eye - Vec3::Z * EYE, 0.);
    let ground = |p: Vec2| floor.ground_height(p);
    let frame = gait.step(&walk, eye - Vec3::Z * EYE, 0., ground).frame;
    Stand {
        walk,
        gait,
        eye,
        side: Vec2::NEG_Y,
        course: None,
        velocity: Vec2::ZERO,
        frame,
        down: false,
    }
}

/// What can be told apart of a man: blows, blood, wounds, sword and limbs.
fn of(man: &Fighter) -> impl PartialEq + std::fmt::Debug + use<> {
    let response = &man.response;
    (
        (response.wounds, man.wounds.len(), man.contacts, man.swings),
        (response.lost, response.flow, response.shock),
        (man.sword.make.index(), man.sword.held(), man.bare),
        man.walk.stature,
    )
}

/// The second man is cut. Somebody else takes his place, is cut as well, and
/// goes again. Each has his own wounds in his own room, and goes on bleeding
/// while the other one stands there.
#[test]
fn combat_wounds_stay_with_the_man_who_has_them() {
    let (mut duel, floor) = shells(&[0.015, -0.035, 0.105]);
    let blow = strokes_that_cut(&mut duel, &floor);
    println!("{blow}");
    let truce = Truce {
        eye: Vec3::new(0., -2., EYE),
        look: Vec2::Y,
        armed: [false; 2],
        free: true,
    };
    duel.agree(Some(truce));
    assert!(duel.fighters[1].response.wounds > 0 && duel.marked[1]);
    let whole = of(duel.man(2).unwrap());
    assert_eq!(duel.rooms[..3], [Some(0), Some(1), None]);

    // The third is the next one. He gets the empty room before he comes.
    let far = |far, hidden| Whereabouts { far, hidden };
    let all = [far(0., false), far(2., false), far(5., false)];
    duel.house(Some(2), &all);
    assert_eq!(duel.rooms[..3], [Some(0), Some(1), Some(2)]);
    let before = of(&duel.fighters[1]);
    let stand = stands(&duel, &floor, 2, Vec2::new(1., -3.));
    let at = duel.other().0;
    let last = duel.face(2, stand).unwrap();
    assert!(last.eye == at && !last.down);
    assert_eq!((duel.second(), duel.who), (2, [0, 2]));
    assert_eq!(of(&duel.fighters[1]), whole);
    assert_eq!(of(duel.man(1).unwrap()), before);
    assert!(duel.other().0.truncate().distance(Vec2::new(1., -3.)) < 1e-3);

    // He bleeds on where he is, and dies nowhere on his feet.
    let lost = duel.man(1).unwrap().response.lost;
    let mut gait = Locomotion::new(Vec3::ZERO, 0.);
    let mut go = |duel: &mut Duel, steps: usize| {
        for _ in 0..steps {
            let frame = gait.step(&duel.walk(0), Vec3::ZERO, STEP, |_| 0.).frame;
            duel.step(&floor, frame, Vec3::Z * EYE, STEP);
        }
    };
    go(&mut duel, 240);
    let hurt = duel.man_mut(1).unwrap();
    assert!(hurt.response.lost > lost, "he no longer bleeds");
    (hurt.response.lost, hurt.response.flow) = (0.89, 0.2);
    go(&mut duel, 240);
    let hurt = duel.man(1).unwrap();
    assert!(!hurt.response.down() && hurt.response.lost < 0.91);
    assert_eq!(duel.fighters[1].response.lost, 0.);

    // And back again. The one who goes has nothing to show, so somebody who
    // needs a room can have his.
    let place = duel.other().0;
    let last = duel.face(1, last).unwrap();
    assert!(last.eye == place && duel.second() == 1);
    assert!(duel.fighters[1].response.wounds > 0);
    duel.house(None, &all);
    assert_eq!(duel.rooms[1], Some(1));
}

/// Everybody whom he strikes has a room. With fewer rooms than men who need
/// one the farthest gives his, out of sight before anybody else, and nobody is
/// spared for want of one.
#[test]
fn combat_whoever_is_struck_has_a_room() {
    let (mut duel, _) = shells(&[0.; 5]);
    let far = |far, hidden| Whereabouts { far, hidden };
    let mut all = [0., 2., 3., 4., 5.].map(|metres| far(metres, false));
    let others = |duel: &Duel| {
        let mut others: Vec<_> = duel.rooms[1..].iter().flatten().copied().collect();
        others.sort();
        others
    };
    assert_eq!(duel.spaces, 5);
    duel.marked[1..].fill(true);
    duel.house(None, &all);
    assert_eq!(others(&duel), [1, 2, 3, 4]);

    duel.spaces = 3;
    duel.rooms[3..].fill(None);
    duel.marked[1..].fill(false);
    duel.rooms[2] = None;
    duel.house(None, &all);
    assert_eq!(others(&duel), [1]);
    duel.marked[1] = true;
    duel.house(Some(3), &all);
    assert_eq!(others(&duel), [1, 3]);
    // The third was never touched. Whoever is next has his room.
    duel.house(Some(4), &all);
    assert_eq!(others(&duel), [1, 4]);
    // Now both have something to show, and the next one still gets a room.
    duel.marked[4] = true;
    duel.who[1] = 4;
    duel.house(Some(2), &all);
    assert_eq!(others(&duel), [2, 4]);
    (duel.marked[2], duel.marked[3]) = (true, true);
    all[2] = far(30., true);
    duel.house(None, &all);
    assert_eq!(others(&duel), [3, 4]);
}

/// Cuts from all sides until one of them has drawn blood.
fn strokes_that_cut(duel: &mut Duel, floor: &Footing) -> String {
    for degrees in (0..360).step_by(45) {
        let it = blows::swing(duel, floor, blows::Try::quick(degrees as f32, 1.1));
        if duel.fighters[1].response.wounds > 0 && !duel.fighters[1].response.down() {
            return format!("a cut from {} degrees, {:.3} m deep", it.degrees, it.buried);
        }
    }
    panic!("no cut has drawn blood");
}
