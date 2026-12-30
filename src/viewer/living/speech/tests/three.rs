use super::*;
use std::f32::consts::{FRAC_PI_2, TAU};

const FIRST_CART: &str = include_str!("../../../../../assets/story/talks/first-cart.json");
const WAX: &str = include_str!("../../../../../assets/story/talks/wax.json");

fn turned(way: Vec2) -> Option<glam::Quat> {
    Some(glam::Quat::from_rotation_z(way.to_angle() + FRAC_PI_2))
}

/// He comes up to two others who stand beside each other, from that side.
fn stage_of_three(talk: &Talk, him: &str, others: [Vec2; 2], from: f32) -> Stage {
    let who = [talk.with.clone(), talk.others[0].clone()];
    let floor = Footing::level([Vec2::splat(-20.), Vec2::splat(20.)], Vec2::ZERO).unwrap();
    let cast = vec![him.to_owned(), who[0].clone(), who[1].clone()];
    let mut living = Living::new(cast, &["linen-shirt".into()], None).unwrap();
    let walks: Vec<_> = [0., 0.05, 0.02].map(|it| Arc::new(level(it))).into();
    living.systems = Systems::default();
    living.systems.speech.settle(walks.clone());
    living.parish.story.who = him.into();
    let mut frames: Vec<Frame> = walks.iter().map(|walk| walk.sample(0.)).collect();
    let at = others[0] + Vec2::from_angle(from) * 1.4;
    let middle = (others[0] + others[1] + at) / 3.;
    for (k, place) in others.into_iter().enumerate() {
        let person = parish::Person {
            at: place.to_array(),
            faces: (middle - place).normalize().to_array(),
            place: "green".into(),
            does: Some(parish::Act::Rest),
            called: None,
        };
        living.parish.folk.insert(who[k].clone(), person);
        frames[k + 1].root = place.extend(0.);
        frames[k + 1].facing = turned(middle - place);
    }
    let to = (others[0] - at).normalize().extend(0.);
    frames[0].root = at.extend(0.);
    frames[0].facing = turned(others[0] - at);
    let view = chase::control(floor.step(at.extend(0.), Vec3::ZERO), to);
    Stage {
        living,
        floor,
        frames,
        view,
    }
}

/// Where a point lies in the picture, from the middle to the right and up, and
/// how far it is.
fn on_film(lens: scene::Camera, at: Vec3) -> Option<Vec3> {
    let [eye, forward, right, up] = lens.vectors(1920, 1080);
    let way = at.extend(1.) - eye;
    let far = way.dot(forward);
    let [x, y] = [right, up].map(|it| way.dot(it) / it.length_squared() / far);
    (far > 0. && x.abs() < 1. && y.abs() < 1.).then_some(Vec3::new(x, y, far))
}

/// Metres between the way from the lens to a face and the body of another one.
fn between(lens: Vec3, face: Vec3, other: Vec3) -> f32 {
    let way = face - lens;
    let near = |k: usize| {
        let at = other - Vec3::Z * (0.7 * k as f32 / 6.);
        let along = ((at - lens).dot(way) / way.length_squared()).clamp(0., 1.);
        at.distance(lens + way * along)
    };
    (0..=6).map(near).fold(f32::MAX, f32::min)
}

#[test]
fn of_three_one_sees_who_speaks_and_of_whom_and_nobody_stands_before_them() {
    let cart = [Vec2::new(-3.4, -10.6), Vec2::new(-2.7, -12.4)];
    let bench = [Vec2::new(0., 1.), Vec2::new(1.1, 1.5)];
    let (mut together, mut pictures) = (0, 0);
    for (text, him, others) in [(FIRST_CART, "william", cart), (WAX, "martin", bench)] {
        let talk: Talk = serde_json::from_str(text).unwrap();
        for (from, choice) in (0..12).flat_map(|k| (0..3).map(move |c| (k, c))) {
            let from = TAU * from as f32 / 12.;
            let mut it = stage_of_three(&talk, him, others, from);
            it.opens(talk.clone(), false);
            let mut last = None;
            for i in 0..90 * 30 {
                let (lens, frames) = it.step(1. / 30.);
                if !it.living.speaks() {
                    assert!(i > 0, "nobody begins");
                    break;
                }
                assert!(i < 90 * 30 - 1, "it never ends");
                if let Some(way) = it.living.systems.speech.way() {
                    let him = it.frames[0].root.truncate();
                    let step = (way.to - him).clamp_length_max(1.2 / 30.);
                    it.frames[0].root = (him + step).extend(0.);
                    it.view = chase::control(it.frames[0].root, way.front.unwrap().extend(0.));
                    it.frames[0].facing = turned(way.front.unwrap());
                }
                let on = it.living.systems.speech.on.as_ref().unwrap();
                let walks = &it.living.systems.speech.walks;
                let (_, faces) = on.faces(walks, &frames);
                let place = format!("{} from {from:.1}, {choice}", talk.id);
                let Some((take, _)) = on.take.as_ref() else {
                    // He is still on the way to his place.
                    assert!(i < 45, "{place}: he never gets there");
                    continue;
                };
                let want = take.want;
                if last != Some(on.count) {
                    pictures += 1;
                    last = Some(on.count);
                }
                match &on.doing {
                    Doing::Says(says) if says.at > 0. && on.since > 0.1 => {
                        let seen = |k: usize| {
                            let face = faces[k].eyes;
                            let free = (0..3).filter(|j| *j != k);
                            on_film(lens, face).is_some()
                                && free
                                    .into_iter()
                                    .all(|j| between(lens.eye, face, faces[j].eyes) > 0.18)
                        };
                        // For a moment one sees how the other takes it.
                        let reacts = says.heard == 1 && want.of == says.to;
                        let shown = if reacts { says.to } else { says.who };
                        let line = says.text;
                        assert!(seen(shown), "{place}: {want:?} hides who says {line}");
                        let way = (faces[says.to].eyes - faces[says.who].eyes).normalize();
                        let to = (lens.eye - faces[says.who].eyes).normalize();
                        assert!(
                            reacts || way.dot(to) > 0.,
                            "{place}: one sees the back of who says {line}"
                        );
                        if let Some(about) = says.about {
                            together += 1;
                            assert!(seen(about), "{place}: he is not to be seen in {line}");
                        }
                        // Whoever is not in it does not stand before them. Beside
                        // them he may.
                        let near = on_film(lens, faces[want.of].eyes).unwrap().z;
                        let both = matches!(want.shot, Shot::Both | Shot::Wide);
                        for k in (0..3).filter(|k| ![want.of, want.with].contains(k) && !both) {
                            let before = on_film(lens, faces[k].eyes);
                            assert!(
                                before.is_none_or(|it| it.z > near - 0.1),
                                "{place}: somebody stands before the lens in {line}"
                            );
                        }
                    }
                    Doing::Asks { .. } if on.since > 1. => {
                        it.press([K::Digit1, K::Digit2, K::Digit3][choice]);
                    }
                    _ => {}
                }
            }
        }
    }
    assert!(together > 500, "nobody was spoken about");
    println!("{pictures} pictures");
}
