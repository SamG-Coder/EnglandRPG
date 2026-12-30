use super::*;
use crate::people::tests::level;
use glam::Quat;

const HANGS: Vec3 = Vec3::NEG_Z;
/// Steps of a shape for each metre between two ways of the arm.
const OUT: i16 = 1000;

/// One shape that grows as either arm leaves the way in which it hangs. The first place
/// has that of the right arm and the right biceps, the second one that of the left arm.
fn file(walk: &Walk, seal: &[u8; 32]) -> Vec<u8> {
    let mut side = Side::zeroed();
    side.ways = [HANGS; WAYS];
    side.mix[0][0] = 1.;
    let mut place = Place {
        corner: 1,
        joint: [CHEST as u8, 0, 0, 1],
        weight: [65535, 0],
        sinks: 32768,
        far: [2000, 0],
        way: [0, -32767, 0],
        ..Place::zeroed()
    };
    place.shapes[0] = [OUT, 0, -OUT];
    let left = Place {
        corner: 2,
        joint: [0; 4],
        side: 1,
        far: [0; 2],
        ..place
    };
    let head = Head {
        form: *FORM,
        seal: *seal,
        stature: walk.stature,
        spread: walk.spread(),
        corners: 3,
        places: 2,
        hangs: HANGS,
    };
    [
        bytemuck::bytes_of(&head),
        bytemuck::cast_slice(&[side, side]),
        bytemuck::cast_slice(&[place, left]),
    ]
    .concat()
}

/// The numbers with both upper arms turned like this from how they hang.
fn numbers(walk: &Walk, rule: &Rule, right: Quat, left: Quat) -> [f32; NUMBERS] {
    let mut joints = walk.sample(0.).joints;
    for (i, turn) in [(0, right), (1, left)] {
        for j in [ARM, FOREARM] {
            joints[limb(i) + j].rotation = joints[CHEST].rotation * turn;
        }
    }
    rule.numbers(&joints)
}

#[test]
fn only_the_file_of_this_man_is_taken() {
    let [walk, other] = [0.02, 0.05].map(level);
    let raw = file(&walk, &[7; 32]);
    let own = Shoulders::parse(&raw, &walk, &[7; 32]).unwrap();
    assert!(own.fits(3) && !own.fits(4));
    let held: Vec<_> = own.held().collect();
    assert_eq!([held[0].corner, held[0].row, held[1].row], [1, 1, 2]);
    assert!((held[0].own.unwrap().1 - 0.5).abs() < 1e-3 && held[1].own.is_none());
    assert!(Shoulders::parse(&raw, &walk, &[8; 32]).is_err());
    assert!(Shoulders::parse(&raw, &other, &[7; 32]).is_err());
    assert!(Shoulders::parse(&raw[..raw.len() - 1], &walk, &[7; 32]).is_err());
    assert!(Shoulders::parse(&raw[..40], &walk, &[7; 32]).is_err());
}

#[test]
fn skin_goes_out_on_the_side_whose_arm_goes_up() {
    let walk = level(0.);
    let own = Shoulders::parse(&file(&walk, &[0; 32]), &walk, &[0; 32]).unwrap();
    let up = Quat::from_rotation_y(1.2);
    let still = numbers(&walk, &own.rule, Quat::IDENTITY, Quat::IDENTITY);
    assert!(own.beyond(1, &still).length() < 1e-5);
    let far = OUT as f32 * STEP * 2f32.sqrt() * (HANGS.distance(up * HANGS));
    let right = numbers(&walk, &own.rule, up, Quat::IDENTITY);
    assert!((own.beyond(1, &right).length() - far).abs() < 1e-5);
    assert!(own.beyond(2, &right).length() < 1e-6);
    let left = numbers(&walk, &own.rule, Quat::IDENTITY, up.inverse());
    assert!((own.beyond(2, &left).length() - far).abs() < 1e-5);
    assert_eq!(own.beyond(0, &left), Vec3::ZERO);
}

#[test]
fn a_biceps_gets_thicker_as_the_elbow_bends() {
    let walk = level(0.);
    let own = Shoulders::parse(&file(&walk, &[0; 32]), &walk, &[0; 32]).unwrap();
    let mut joints = walk.sample(0.).joints;
    let mut out = |bend: f32| {
        let arm = joints[limb(0) + ARM].rotation;
        joints[limb(0) + FOREARM].rotation = arm * Quat::from_rotation_x(bend.to_radians());
        -own.beyond(1, &own.rule.numbers(&joints)).y
    };
    let [straight, half, bent] = [0., 60., 125.].map(&mut out);
    assert!(straight.abs() < 1e-5 && half > 0.003, "{straight} {half}");
    assert!((bent - 0.55 * 2000. * STEP).abs() < 1e-4, "{bent}");
}

/// Reads a row as shoulders.glsl does.
fn on_the_card(words: &[u32], much: &[[[f32; 4]; 2]]) -> Vec3 {
    let much = |k: u32| much[k as usize / 8][k as usize % 8 / 4][k as usize % 4];
    let half = |w: u32| f32::from(w as u16 as i16);
    let [a, b] = [half(words[2]), half(words[2] >> 16)].map(|v| v / 32767.);
    let mut way = Vec3::new(a, b, 1. - a.abs() - b.abs());
    if way.z < 0. {
        (way.x, way.y) = ((1. - b.abs()).copysign(a), (1. - a.abs()).copysign(b));
    }
    let shapes = 2 * SHAPES as u32;
    let thick = much(shapes + (words[0] & 255)) * (words[1] & 65535) as f32
        + much(shapes + (words[0] >> 8 & 255)) * (words[1] >> 16) as f32;
    let mut all = way.normalize() * thick;
    let side = SHAPES as u32 * (words[0] >> 16 & 1);
    for two in 0..SHAPES as u32 / 2 {
        let own = &words[3 + 3 * two as usize..][..3];
        all += Vec3::new(half(own[0]), half(own[1]), half(own[2])) * much(side + 2 * two);
        let own = [own[0] >> 16, own[1] >> 16, own[2] >> 16].map(half);
        all += Vec3::from_array(own) * much(side + 2 * two + 1);
    }
    (STEP * all).clamp_length_max(MOST)
}

#[test]
fn the_card_reads_the_same_from_its_rows() {
    let walk = level(0.);
    let mut own = Shoulders::parse(&file(&walk, &[0; 32]), &walk, &[0; 32]).unwrap();
    let mut some = 1u32;
    let mut next = || {
        some = some.wrapping_mul(747_796_405).wrapping_add(2_891_336_453);
        (some >> 16) as i16 / 40
    };
    for place in &mut own.places {
        place.shapes = std::array::from_fn(|_| std::array::from_fn(|_| next()));
        place.muscles = [3, 26];
        place.far = [900, 120];
        let way = Vec3::new(next().into(), next().into(), next().into()).normalize();
        place.way = (way * 32767.).to_array().map(|v| v as i16);
    }
    for side in &mut own.rule.sides {
        for (k, way) in side.ways.iter_mut().enumerate() {
            *way = Quat::from_rotation_y(0.15 * k as f32) * HANGS;
        }
        for mix in side.mix.as_flattened_mut() {
            *mix = f32::from(next()) / 900.;
        }
    }
    let words: Vec<u32> = own.words().collect();
    assert_eq!(words.len(), 2 * WORDS);
    let turn = Quat::from_rotation_y(0.9) * Quat::from_rotation_x(0.4);
    let mut joints = walk.sample(0.).joints;
    joints[limb(0) + ARM].rotation = joints[CHEST].rotation * turn;
    let (numbers, rows) = (own.rule.numbers(&joints), own.rule.rows(&joints));
    for (i, words) in words.chunks(WORDS).enumerate() {
        let [a, b] = [
            own.beyond(i as u32 + 1, &numbers),
            on_the_card(words, &rows),
        ];
        assert!(a.length() > 1e-3 && a.distance(b) < 2e-6, "{a} {b}");
    }
}
