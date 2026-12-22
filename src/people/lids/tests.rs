use super::*;
use crate::people::{Fall, tests::level};

/// Every pose that moves the head has to bring these along.
#[test]
fn a_falling_man_keeps_his_face_and_his_breath() {
    let walk = level(0.);
    let start = walk.sample(0.);
    let mut fall = Fall::new(&walk, &start, Vec3::new(0.3, 0.9, 0.));
    let mut frame = start;
    for _ in 0..300 {
        frame = fall.advance(1. / 120., &|_| 0.);
    }
    let j = &frame.joints;
    let head = frame
        .placement(false)
        .transform_point3(j[HEAD].point(walk.eye(0)));
    assert!(head.z < 0.7, "still standing");
    for i in 0..2 {
        for id in [EYE + i, LID + i, LID + 2 + i] {
            let gap = j[id]
                .point(walk.eye(i))
                .distance(j[HEAD].point(walk.eye(i)));
            assert!(gap < 1e-4, "joint {id} is {gap} m off the head");
        }
    }
    let ribs = Vec3::new(0., -0.1, 1.15);
    let gap = j[BREATH].point(ribs).distance(j[CHEST].point(ribs));
    assert!(gap < 0.06, "the breath is {gap} m off the chest");
}
