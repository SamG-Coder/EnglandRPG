//! What lies about: things that he has put down, and things of others. X
//! takes up what is before him. A thing without a model of its own is seen as
//! a folded cloth of its colour or as a bundle, never as nothing.
use super::*;
use crate::{
    footing::EYE,
    parish::{Kind, Lying, Sort, Thing},
};
use glam::Vec2;
use legend::kept;
use objects::Spot;
use pack::{owner, whose};
use std::f32::consts::FRAC_PI_4;

/// Metres before his feet at which he puts something down. If there is
/// something already it goes farther away by this much, or to the side.
const BEFORE: f32 = 0.5;
const FARTHER: f32 = 0.15;
/// So much room his own feet need, and so far apart things lie.
const FEET: f32 = 0.25;
const APART: f32 = 0.03;
/// How near he has to be to take something up.
const REACH: f32 = 1.2;
/// With food in his hand he takes only what he looks straight at. This is
/// the cosine of how far beside it he may look.
const STRAIGHT: f32 = 0.985;
/// From farther away nobody sees what lies there.
const SIGHT: f32 = 40.;
/// Things without a model of their own look like this.
const BUNDLE: &str = "bundle";
/// So deep it lies in the grass or in the dust.
const DEEP: f32 = 0.004;

struct Seen {
    model: &'static str,
    id: u64,
    spot: Spot,
    upright: bool,
}

#[derive(Default)]
pub(super) struct Things(Vec<Seen>);

/// What something covers as seen from above: everything so near to a line.
#[derive(Clone, Copy, Debug)]
struct Cover {
    ends: [Vec2; 2],
    near: f32,
}

impl Cover {
    /// Half its width and half its length, with the long side across the way
    /// that `turn` looks.
    fn new(at: Vec2, turn: f32, half: Vec2) -> Self {
        let along = (half.y - half.x) * Vec2::from_angle(turn).perp();
        Self {
            ends: [at - along, at + along],
            near: half.x,
        }
    }

    /// Metres between two of them. Less than nothing if they overlap.
    fn from(self, other: Self) -> f32 {
        let ([a, b], [c, d]) = (self.ends, other.ends);
        let side = |a: Vec2, b: Vec2, p: Vec2| (b - a).perp_dot(p - a);
        let cross = side(a, b, c) * side(a, b, d) < 0. && side(c, d, a) * side(c, d, b) < 0.;
        let to = |p: Vec2, a: Vec2, b: Vec2| {
            let along = (p - a).dot(b - a) / (b - a).length_squared().max(1e-9);
            p.distance(a.lerp(b, along.clamp(0., 1.)))
        };
        let far = [to(a, c, d), to(b, c, d), to(c, a, b), to(d, a, b)];
        let far = far.into_iter().fold(f32::MAX, f32::min);
        let far = if cross { 0. } else { far };
        far - self.near - other.near
    }
}

/// The model that is seen where it lies: its own, a folded cloth, a bundle.
fn model(objects: &Objects, kind: &Kind) -> Option<&'static str> {
    let like = kind.lies.as_deref().unwrap_or_default();
    let mut all = [kind.id.as_str(), like, BUNDLE].into_iter();
    (all.find(|name| objects.count(name) > 0)).map(|name| kept(name.into()))
}

/// A cup stands, and everything else lies.
fn upright(kind: &Kind) -> bool {
    kind.sort == Sort::Drink
}

/// The place nearest to the one before his feet where nothing else is
/// covered, and how it lies there.
fn spot(lying: &[Cover], half: Vec2, floor: &Footing, eye: Vec3, front: f32) -> (Vec3, f32) {
    let feet = eye.truncate();
    let him = Cover::new(feet, 0., Vec2::splat(FEET));
    // He cannot reach through a wall or down from a bank.
    let reaches = |p: Vec2| {
        let way = (p - feet).extend(0.);
        floor.step(eye, way).distance(eye + way) < 0.2
    };
    let mut ways: Vec<_> = (0..6)
        .flat_map(|far| (-3..=4_i32).map(move |turn| (far, turn)))
        .collect();
    ways.sort_by_key(|(far, turn)| far + turn.abs());
    let mut best = (f32::MIN, eye, front);
    for (far, turn) in ways {
        let turn = front + turn as f32 * FRAC_PI_4;
        let way = (BEFORE + FARTHER * far as f32) * Vec2::from_angle(turn);
        let it = Cover::new(feet + way, turn, half);
        let [a, b] = it.ends;
        if ![feet + way, a, b].into_iter().all(reaches) {
            continue;
        }
        let free = lying.iter().chain([&him]).map(|other| it.from(*other));
        let free = free.fold(APART, f32::min);
        if free > best.0 {
            best = (free, floor.step(eye, way.extend(0.)), turn);
        }
        if free >= APART {
            break;
        }
    }
    (best.1 - EYE * Vec3::Z, best.2)
}

impl Living {
    /// He puts something down before his feet.
    pub(super) fn put_down(&mut self, thing: Thing, floor: &Footing, eye: Vec3, front: f32) {
        let half = |thing: &Thing| {
            let kind = self.kinds.of(thing)?;
            let model = model(&self.objects, kind)?;
            self.objects.covers(model, upright(kind))
        };
        let half = |thing: &Thing| half(thing).unwrap_or(Vec2::splat(0.1));
        let lying: Vec<_> = (self.parish.lying.iter())
            .map(|it| Cover::new(Vec3::from(it.at).truncate(), it.turn, half(&it.thing)))
            .collect();
        let (at, turn) = spot(&lying, half(&thing), floor, eye, front);
        self.parish.lay(thing, at.to_array(), turn);
    }
}

impl System for Things {
    fn offers(&self, now: &Now) -> Vec<Offer> {
        if now.loaded() || now.fights() {
            return vec![];
        }
        let line = |(id, it): (usize, &Lying)| {
            let kind = now.kinds.of(&it.thing)?;
            // His left hand takes up a torch from the ground, if it is free.
            // See torch.rs.
            let low = || it.low(now.floor.ground_height(Vec3::from(it.at).truncate()));
            if kind.is_torch() && (it.thing.lit || now.parish.man.torch.is_none() && low()) {
                return None;
            }
            Some(Offer {
                at: it.at.into(),
                reach: REACH,
                line: kept(format!("Take {}", whose(&it.thing, kind))),
                id,
            })
        };
        let all = now.parish.lying.iter().enumerate();
        let (eye, ahead) = (now.view.eye, now.view.forward);
        let held = now.parish.man.held.as_ref();
        let eats = (held.and_then(|it| now.kinds.of(it))).is_some_and(|kind| kind.meal.is_some());
        let near = |at: Vec3| {
            let straight = (at - eye).normalize_or_zero().dot(ahead);
            at.distance(eye - EYE * Vec3::Z) < 2. * REACH && (!eats || straight > STRAIGHT)
        };
        all.filter(|(_, it)| near(it.at.into()))
            .filter_map(line)
            .collect()
    }

    fn take(&mut self, id: usize, now: &mut Now) -> Result<()> {
        // The law asks what was taken, from whom and where.
        let taken = now.parish.take(id);
        // A sword goes to his side if none is there.
        let man = &mut now.parish.man;
        if man.sword.is_none() {
            let sword = |it: &Thing| {
                now.kinds
                    .of(it)
                    .is_some_and(|kind| kind.sort == Sort::Sword)
            };
            man.sword = man.held.take_if(|it| sword(it));
        }
        if let Some(id) = taken.and_then(|it| it.thing.whose) {
            now.say(format!("It belongs to {}", owner(&id)));
        }
        Ok(())
    }

    fn advance(&mut self, now: &mut Now, _frames: &mut Vec<Frame>) -> Result<()> {
        let far = |it: &Lying| now.lens.eye.distance(it.at.into());
        let mut all: Vec<_> = (now.parish.lying.iter())
            .map(|it| (far(it), it))
            .filter(|(far, _)| *far < SIGHT)
            .collect();
        all.sort_by(|a, b| a.0.total_cmp(&b.0));
        let before = std::mem::take(&mut self.0);
        for (_, it) in all {
            let kind = now.kinds.of(&it.thing);
            // A torch is still seen by its own light.
            let Some(kind) = kind.filter(|kind| !kind.is_torch()) else {
                continue;
            };
            let Some(model) = model(now.objects, kind) else {
                continue;
            };
            // The same place is the same thing in the next picture.
            let [x, y, z] = it.at.map(|v| u64::from(v.to_bits()));
            let id = x ^ y.rotate_left(21) ^ z.rotate_left(42);
            let at = Vec3::from(it.at);
            // It does not move, so its slope is looked up once.
            let known = before.iter().find(|seen| seen.id == id);
            self.0.push(Seen {
                model,
                id,
                spot: Spot {
                    at: at - DEEP * Vec3::Z,
                    turn: it.turn,
                    up: known.map_or_else(|| slope(now.floor, at), |seen| seen.spot.up),
                },
                upright: upright(kind),
            });
        }
        Ok(())
    }

    fn show(&self, _parish: &Parish, objects: &mut Objects, _pose: &mut Pose) {
        // The nearest come first, and nobody misses the others.
        let mut left = std::collections::BTreeMap::new();
        for it in &self.0 {
            let left = (left.entry(it.model)).or_insert_with(|| objects.count(it.model));
            if *left > 0 {
                *left -= 1;
                objects.lay(it.model, ("lying", it.id), it.spot, it.upright);
            }
        }
    }
}

/// The way the ground looks there. What lies on a table lies level.
fn slope(floor: &Footing, at: Vec3) -> Vec3 {
    let eye = at + EYE * Vec3::Z;
    let on_the_ground =
        floor.clear(at.truncate()) && (floor.step(eye, Vec3::ZERO).z - eye.z).abs() < 0.05;
    if on_the_ground {
        (-floor.rise(at.truncate())).extend(1.).normalize()
    } else {
        Vec3::Z
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn level() -> Footing {
        Footing::level([Vec2::splat(-4.), Vec2::splat(4.)], Vec2::ZERO).unwrap()
    }

    #[test]
    fn he_puts_things_down_before_his_feet_and_beside_each_other() {
        let floor = level();
        let eye = floor.step(Vec3::ZERO, Vec3::ZERO);
        // Folded cloths, a loaf and swords, as they come.
        let sizes = [
            [0.14, 0.18],
            [0.13, 0.13],
            [0.07, 0.45],
            [0.14, 0.18],
            [0.12, 0.16],
        ];
        let mut lying: Vec<Cover> = vec![];
        for (i, half) in sizes.into_iter().cycle().take(14).enumerate() {
            let half = Vec2::from(half);
            let (at, turn) = spot(&lying, half, &floor, eye, 0.3);
            let way = (at - eye).truncate();
            if i == 0 {
                assert!(way.normalize().dot(Vec2::from_angle(0.3)) > 0.999, "{way}");
            }
            assert!((at.z - eye.z + EYE).abs() < 0.05, "{at}");
            // It lies across his way, not on his feet and not on the others.
            let it = Cover::new(at.truncate(), turn, half);
            assert!(way.normalize().dot(Vec2::from_angle(turn)) > 0.999);
            assert!((0.4..1.3).contains(&way.length()), "{i} {way}");
            assert!(it.from(Cover::new(eye.truncate(), 0., Vec2::splat(FEET))) >= APART);
            for other in &lying {
                assert!(i > 9 || it.from(*other) >= APART, "{i} {}", it.from(*other));
            }
            lying.push(it);
        }
    }

    #[test]
    fn nothing_goes_through_a_wall_or_is_out_of_reach() {
        let floor = level().with_solids(&[[1., -4., 1.2, 4.]]);
        let half = Vec2::new(0.07, 0.45);
        // His face to the wall it lies beside him, along the wall.
        let close = floor.step(floor.step(Vec3::ZERO, Vec3::ZERO), 3. * Vec3::X);
        assert!((0.7..0.8).contains(&close.x), "{close}");
        let (at, turn) = spot(&[], half, &floor, close, 0.);
        let [a, b] = Cover::new(at.truncate(), turn, half).ends;
        assert!(
            a.x.max(b.x) < 1. && at.distance(close) > BEFORE,
            "{at} {turn}"
        );
        // Where nobody can stand it lies at his feet.
        let lost = 500. * Vec3::X;
        assert_eq!(
            spot(&[], half, &floor, lost, 0.4),
            (lost - EYE * Vec3::Z, 0.4)
        );
    }

    fn around(floor: &mut Footing, view: scene::Camera) -> Around<'_> {
        Around {
            floor,
            bout: None,
            errand: None,
            gate: None,
            view,
            lens: view,
            weather: Default::default(),
        }
    }

    #[test]
    fn a_sword_from_the_ground_goes_to_his_side_if_none_is_there() {
        for has in [None, Some("castile")] {
            let mut living = Living::new(vec!["william".into()], &[], None).unwrap();
            living.parish.lying.clear();
            living.parish.man.sword = has.map(Thing::new);
            living.parish.lay(Thing::new("forfeit"), [0.6, 0., 0.], 0.);
            let mut floor = level();
            let view = scene::Camera::new(EYE * Vec3::Z, 0.6 * Vec3::X, 60.).unwrap();
            living
                .advance(0.1, around(&mut floor, view), &mut vec![])
                .unwrap();
            assert_eq!(living.hint(), "X   Take the forfeited sword");
            assert!(living.press(K::KeyX, around(&mut floor, view)));
            let man = &living.parish.man;
            let [side, hand] = [&man.sword, &man.held].map(|it| Some(it.as_ref()?.kind.as_str()));
            let there = Some("forfeit");
            assert_eq!(
                (side, hand),
                has.map_or((there, None), |has| (Some(has), there))
            );
        }
    }

    #[test]
    fn things_lie_as_the_ground_does_and_level_on_a_table() {
        let floor = level().rising(Vec2::new(0.1, 0.));
        let p = Vec2::new(1., 1.);
        let at = floor.step(p.extend(EYE), Vec3::ZERO) - EYE * Vec3::Z;
        let up = slope(&floor, at);
        assert!(
            up.abs_diff_eq(Vec3::new(-0.1, 0., 1.).normalize(), 0.01),
            "{up}"
        );
        assert_eq!(slope(&floor, at + 0.8 * Vec3::Z), Vec3::Z);
    }

    #[test]
    fn two_lines_are_as_far_apart_as_their_nearest_points() {
        let line = |a: [f32; 2], b: [f32; 2]| Cover {
            ends: [a.into(), b.into()],
            near: 0.1,
        };
        let one = line([0., 0.], [2., 0.]);
        for (other, far) in [
            (line([1., -1.], [1., 1.]), -0.2),
            (line([1., 0.5], [1., 1.]), 0.3),
            (line([3., 0.], [4., 0.]), 0.8),
            (line([5., 4.], [5., 4.]), 4.8),
        ] {
            assert!((one.from(other) - far).abs() < 1e-5);
            assert!((other.from(one) - far).abs() < 1e-5);
        }
    }
}
