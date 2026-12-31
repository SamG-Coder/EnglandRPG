//! The doors of the houses that he can enter (`site.doors`, made by
//! tools/city/doors.py). In the scene a leaf hangs shut as a copy among
//! thousands. While somebody goes through, one of the same shape that can turn
//! takes its place. It falls to when nobody is near. By night the doors are
//! barred from within, and here and there one is locked by day, because those
//! who live there are out.
use super::*;
use crate::{
    footing::{
        Obstacle, Shut,
        lofts::{Loft, On},
    },
    motion::{AWAY, Kind},
    site::Door,
    sound::Blow,
};
use glam::{IVec2, Mat4, Quat};
use std::{collections::HashMap, sync::Arc};

/// Metres along one side of a square of the map that says which doors are near.
const SQUARE: f32 = 8.;
/// No house reaches farther from where its measures begin, in metres.
const HOUSE: f32 = 11.;
/// So near to him a shut leaf is in the way of him, of his lens and of a look.
const SOLID: f32 = 9.;
/// He pushes a door that lies so near before him as he walks, in metres, and so
/// straight before him, as a cosine. Others open theirs so near to it.
const PUSHES: f32 = 1.05;
const STRAIGHT: f32 = 0.80;
const OTHERS: f32 = 0.62;
/// How fast he has to walk for that, in metres a second.
const WALKS: f32 = 0.25;
/// It stays open while anybody is so near.
const STAYS: f32 = 1.45;
/// How far it swings in radians, how fast it opens and how fast it falls to, in
/// radians a second.
const OPEN: f32 = 1.72;
const OPENS: f32 = 3.4;
const FALLS_TO: f32 = 1.5;
/// Half the thickness of a leaf.
const THICK: f32 = 0.03;
/// Hours from which and until which every door is barred. C
const BARRED: [f64; 2] = [21., 5.];
/// One house in so many has nobody at home on a day, and is locked. C
const EMPTY: u64 = 9;
/// How far it gives when he pushes against the bar, how fast it shakes, for how
/// long, in radians, times a second and seconds, and until it is tried again.
const GIVES: f32 = 0.0085;
const SHAKES: f32 = 11.;
const STILLS: f32 = 0.16;
const AGAIN: f32 = 1.4;
/// How fast a sound grows less with the metres, and what is heard of a door.
const FADES: f32 = 1.3;

const PUSH: &str = "Push the door open";
const NIGHT: &str = "The door is barred for the night";
const OUT: &str = "It is locked. Nobody is at home";
const NEVER: &str = "It is barred from within";

struct Leaf {
    door: Door,
    /// The number of its copy among all copies of the scene.
    copy: usize,
    /// From the hinge along the shut leaf, and into the house.
    along: Vec2,
    inward: Vec2,
}

impl Leaf {
    fn hinge(&self) -> Vec2 {
        Vec3::from(self.door.at).truncate()
    }

    fn middle(&self) -> Vec2 {
        self.hinge() + 0.5 * self.door.wide * self.along
    }

    /// Where it is when it has swung so far into the house.
    fn turned(&self, angle: f32) -> Mat4 {
        Mat4::from_scale_rotation_translation(
            Vec3::splat(self.door.size),
            Quat::from_rotation_z(self.door.yaw + angle),
            self.door.at.into(),
        )
    }

    fn solid(&self) -> Shut {
        let low = self.door.at[2];
        Shut {
            solid: Obstacle {
                centre: self.middle(),
                along: self.along,
                half: Vec2::new(0.5 * self.door.wide, THICK),
            },
            heights: [low - 0.2, low + self.door.high],
        }
    }

    /// Why he cannot open it from this side now. From within he takes the bar
    /// off.
    fn holds(&self, at: Vec2, parish: &Parish) -> Option<&'static str> {
        if self.door.barred {
            return Some(NEVER);
        }
        if (at - self.middle()).dot(self.inward) > 0. {
            return None;
        }
        let (day, hour) = (parish.now.day_number(), parish.now.hour());
        if !(BARRED[1]..BARRED[0]).contains(&hour) {
            return Some(NIGHT);
        }
        if self.door.tended {
            return None;
        }
        let mixed =
            (u64::from(self.door.house) << 20 ^ day as u64).wrapping_mul(0x9e37_79b9_7f4a_7c15);
        (mixed >> 40).is_multiple_of(EMPTY).then_some(OUT)
    }
}

/// One that is not shut, or shakes behind its bar.
struct Turns {
    leaf: usize,
    /// The part of the scene that shows it.
    part: usize,
    angle: f32,
    wanted: bool,
    shakes: Option<f32>,
}

#[derive(Default)]
pub(in crate::viewer) struct Doors {
    all: Vec<Leaf>,
    near: HashMap<IVec2, Vec<usize>>,
    /// The parts that can turn, by the name of their leaf, and which of them do.
    spare: HashMap<String, Vec<usize>>,
    turns: Vec<Turns>,
    /// Where he was in the last picture.
    last: Option<Vec2>,
    /// Seconds until he tries a barred door again by walking against it.
    rests: f32,
    struck: Option<(Blow, Vec3)>,
    /// The stairs, and those near each square.
    lofts: Vec<Arc<Loft>>,
    stairs: HashMap<IVec2, Vec<usize>>,
}

fn square(p: Vec2) -> IVec2 {
    (p / SQUARE).floor().as_ivec2()
}

impl Doors {
    pub fn settle(&mut self, scene: &Scene) {
        *self = Self::default();
        let Some(site) = &scene.site else {
            return;
        };
        let mut first = HashMap::new();
        let mut before = 0;
        for (name, rows) in &site.patches {
            first.insert(name.as_str(), before);
            before += rows.len();
        }
        for (i, part) in scene.parts.iter().enumerate() {
            if part.kind == Kind::Object
                && let Some((name, _)) = part.name.split_once(" turns ")
            {
                self.spare.entry(name.into()).or_default().push(i);
            }
        }
        for loft in &site.lofts {
            let at = Vec2::from(loft.at);
            let here = self.stairs.entry(square(at)).or_default();
            here.push(self.lofts.len());
            self.lofts.push(Arc::new(loft.clone()));
        }
        for door in &site.doors {
            let Some(first) = first.get(door.leaf.as_str()) else {
                continue;
            };
            let along = Vec2::from_angle(door.yaw);
            let leaf = Leaf {
                copy: first + door.copy,
                along,
                inward: along.perp(),
                door: door.clone(),
            };
            let here = self.near.entry(square(leaf.middle())).or_default();
            here.push(self.all.len());
            self.all.push(leaf);
        }
    }

    /// Those whose middle is so near.
    fn around(&self, at: Vec2, far: f32) -> impl Iterator<Item = usize> + '_ {
        let [from, to] = [square(at - far), square(at + far)];
        (from.y..=to.y)
            .flat_map(move |y| (from.x..=to.x).map(move |x| IVec2::new(x, y)))
            .filter_map(|it| self.near.get(&it))
            .flatten()
            .copied()
            .filter(move |&i| self.all[i].middle().distance(at) < far)
    }

    /// It begins to turn, or to shake. Without a part to show it nothing happens.
    fn moves(&mut self, leaf: usize) -> Option<&mut Turns> {
        if let Some(i) = self.turns.iter().position(|it| it.leaf == leaf) {
            return self.turns.get_mut(i);
        }
        let parts = self.spare.get(&self.all[leaf].door.leaf)?;
        let busy = |part: &&usize| self.turns.iter().all(|it| it.part != **part);
        let part = *parts.iter().find(busy)?;
        self.turns.push(Turns {
            leaf,
            part,
            angle: 0.,
            wanted: false,
            shakes: None,
        });
        self.turns.last_mut()
    }

    /// He goes against it, or lays his hand on it.
    fn pushed(&mut self, leaf: usize, now: &mut Now) {
        let at = now.view.eye.truncate();
        let it = &self.all[leaf];
        let (place, holds) = (
            it.middle().extend(it.door.at[2] + 1.),
            it.holds(at, now.parish),
        );
        let Some(turns) = self.moves(leaf) else {
            return;
        };
        if let Some(why) = holds {
            turns.shakes = Some(0.);
            self.rests = AGAIN;
            self.struck = Some((Blow::Door, place));
            now.say(why);
        } else {
            turns.wanted = true;
        }
    }

    /// The one before him that he could open.
    fn before(&self, now: &Now) -> Option<usize> {
        let (at, ahead) = (
            now.view.eye.truncate(),
            now.view.forward.truncate().normalize_or_zero(),
        );
        let faces = |i: &usize| {
            let way = self.all[*i].middle() - at;
            way.normalize_or_zero().dot(ahead) > 0.6
        };
        let shut = |i: &usize| self.turns.iter().all(|it| it.leaf != *i || !it.wanted);
        let far = |i: &usize| self.all[*i].middle().distance(at);
        let all = self.around(at, STAYS).filter(faces).filter(shut);
        all.min_by(|a, b| far(a).total_cmp(&far(b)))
    }

    /// He has gone on to there, on the floor that he has under him then. Gives
    /// back how far he went.
    pub fn climbs(&mut self, floor: &mut Footing, eye: Vec3) -> Vec2 {
        let at = eye.truncate();
        let went = self.last.replace(at).map_or(Vec2::ZERO, |last| at - last);
        self.rises(floor, eye, went);
        went
    }

    #[cfg(test)]
    pub fn lofts(&self) -> &[Arc<Loft>] {
        &self.lofts
    }

    /// He is somewhere else at once.
    #[cfg(test)]
    pub fn leaves(&mut self) {
        self.last = None;
    }

    /// Only these stairs, without a door.
    #[cfg(test)]
    pub fn with(lofts: Vec<Loft>) -> Self {
        let mut it = Self::default();
        for loft in lofts {
            let here = it.stairs.entry(square(loft.at.into())).or_default();
            here.push(it.lofts.len());
            it.lofts.push(Arc::new(loft));
        }
        it
    }

    /// He goes up and down the stairs of a house. From the first step on the
    /// floor under him is that of the stairs or of the room above.
    fn rises(&self, floor: &mut Footing, eye: Vec3, went: Vec2) {
        let at = eye.truncate();
        if let Some(aloft) = floor.aloft.take() {
            floor.aloft = aloft.goes_on(at);
            if floor.aloft.is_some() {
                return;
            }
        }
        let [from, to] = [square(at - HOUSE), square(at + HOUSE)];
        let near = (from.y..=to.y)
            .flat_map(|y| (from.x..=to.x).map(move |x| IVec2::new(x, y)))
            .filter_map(|it| self.stairs.get(&it))
            .flatten()
            .map(|&i| &self.lofts[i]);
        for loft in near {
            if loft.comes(at, went) {
                floor.aloft = Some(loft.takes(at, On::Stairs));
            } else if loft.holds(eye) {
                floor.aloft = Some(loft.takes(at, On::Boards));
            } else if loft.minds(eye) {
                floor.aloft = Some(loft.takes(at, On::Foot));
            } else {
                continue;
            }
            return;
        }
    }

    pub fn heard(&mut self, ears: scene::Camera) -> Option<Strike> {
        let (blow, at) = self.struck.take()?;
        let (way, right) = (at - ears.eye, ears.forward.cross(Vec3::Z));
        let side = way.normalize_or_zero().dot(right.normalize_or_zero());
        let near = way.length().max(1.).powf(-FADES);
        Some(Strike { blow, near, side })
    }
}

impl System for Doors {
    fn offers(&self, now: &Now) -> Vec<Offer> {
        let free = !now.fights() && !now.floor.is_aloft();
        let door = free.then(|| self.before(now)).flatten();
        let offer = |i: usize| {
            let it = &self.all[i];
            Offer {
                at: it.middle().extend(it.door.at[2] + 1.),
                reach: STAYS,
                line: PUSH,
                id: i,
            }
        };
        door.map(offer).into_iter().collect()
    }

    fn waits(&self, bound: Bound) -> bool {
        matches!(bound, Bound::Law | Bound::Saddle)
    }

    fn take(&mut self, id: usize, now: &mut Now) -> Result<()> {
        self.pushed(id, now);
        Ok(())
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        if self.all.is_empty() {
            (now.floor.aloft, now.floor.doors) = (None, vec![]);
            return Ok(());
        }
        let at = now.view.eye.truncate();
        let went = self.climbs(now.floor, now.view.eye);
        self.rests = (self.rests - now.dt).max(0.);
        // Whoever walks straight at a door pushes it open.
        let walks = now.dt > 0. && went.length() < 1. && went.length() > WALKS * now.dt;
        if walks && self.rests == 0. && !now.floor.is_aloft() {
            let way = went.normalize_or_zero();
            let before = self.around(at, PUSHES).find(|&i| {
                let to = self.all[i].middle() - at;
                let straight = to.normalize_or_zero().dot(way) > STRAIGHT;
                let across = self.all[i].inward.dot(way).abs() > 0.55;
                let opens = self.turns.iter().any(|it| it.leaf == i && it.wanted);
                straight && across && !opens
            });
            if let Some(i) = before {
                self.pushed(i, now);
            }
        }
        // The others come home and go out.
        let mut comes = vec![];
        for it in frames.iter().skip(1) {
            let man = it.root.truncate();
            comes.extend(
                self.around(man, OTHERS)
                    .filter(|&i| !self.all[i].door.barred),
            );
        }
        for i in comes {
            if let Some(it) = self.moves(i) {
                it.wanted = true;
            }
        }
        let people =
            || std::iter::once(at).chain(frames.iter().skip(1).map(|it| it.root.truncate()));
        let mut struck = None;
        for it in &mut self.turns {
            let leaf = &self.all[it.leaf];
            let middle = leaf.middle();
            it.wanted &= people().any(|p| p.distance(middle) < STAYS);
            let before = it.angle;
            it.angle = if it.wanted {
                (it.angle + OPENS * now.dt).min(OPEN)
            } else {
                (it.angle - FALLS_TO * now.dt).max(0.)
            };
            if before > 0. && it.angle == 0. {
                struck = Some((Blow::Staff, middle.extend(leaf.door.at[2] + 1.)));
            }
            it.shakes = it.shakes.map(|age| age + now.dt).filter(|age| *age < 1.);
        }
        self.struck = self.struck.take().or(struck);
        self.turns
            .retain(|it| it.wanted || it.angle > 0. || it.shakes.is_some());
        // Those that are shut keep him, his lens and every look out.
        let open = |i: &usize| self.turns.iter().any(|it| it.leaf == *i && it.angle > 0.12);
        now.floor.doors = (self.around(at, SOLID).filter(|i| !open(i)))
            .map(|i| self.all[i].solid())
            .collect();
        Ok(())
    }

    fn show(&self, _parish: &Parish, _objects: &mut Objects, pose: &mut Pose) {
        for part in self.spare.values().flatten() {
            pose.transforms[*part] = AWAY;
        }
        pose.hidden.clear();
        for it in &self.turns {
            let leaf = &self.all[it.leaf];
            let shakes = it.shakes.map_or(0., |age| {
                let swings = (std::f32::consts::TAU * SHAKES * age).sin().abs();
                GIVES * (-age / STILLS).exp() * swings
            });
            pose.transforms[it.part] = leaf.turned(it.angle + shakes);
            pose.hidden.push(leaf.copy);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{Date, Kinds, Moment};

    /// A door in a front that looks to the south.
    fn leaf(house: u32) -> Leaf {
        let door = Door {
            leaf: "Door 03 1".into(),
            copy: 4,
            at: [10., 20., 1.2],
            yaw: 0.,
            size: 1.05,
            wide: 0.88,
            high: 1.9,
            house,
            barred: false,
            tended: false,
        };
        Leaf {
            copy: 7,
            along: Vec2::X,
            inward: Vec2::Y,
            door,
        }
    }

    fn at(day: i64, hour: f64) -> Parish {
        let mut parish = Parish::begin(&Kinds::read().unwrap(), &[]);
        let (year, month) = (1368, 9);
        parish.now = Moment::at(Date { year, month, day }, hour);
        parish
    }

    #[test]
    fn a_leaf_turns_about_its_hinge_into_the_house() {
        let it = leaf(3);
        let end = |angle: f32| it.turned(angle).transform_point3(Vec3::X * 0.88 / 1.05);
        assert!(end(0.).abs_diff_eq(Vec3::new(10.88, 20., 1.2), 1e-4));
        let open = end(OPEN);
        assert!(open.y > 20.85 && open.x < 10., "{open}");
        // Shut it fills the opening, and nobody comes past it.
        let shut = it.solid();
        assert!(shut.solid.distance(Vec2::new(10.1, 20.)) == 0.);
        assert!(shut.solid.distance(Vec2::new(10.8, 20.)) == 0.);
        assert!(shut.heights[0] < 1.2 && shut.heights[1] > 3.);
    }

    #[test]
    fn it_is_barred_from_within_by_night_and_locked_here_and_there_by_day() {
        let (street, hall) = (Vec2::new(10.4, 19.), Vec2::new(10.4, 21.));
        for hour in [21.5, 0., 4.9] {
            assert_eq!(leaf(3).holds(street, &at(6, hour)), Some(NIGHT));
            // Whoever is in the house takes the bar off.
            assert_eq!(leaf(3).holds(hall, &at(6, hour)), None);
        }
        let shut = |day| {
            (1..2000).filter(move |&house| leaf(house).holds(street, &at(day, 11.)).is_some())
        };
        let [one, other] = [6, 7].map(|day| shut(day).collect::<Vec<_>>());
        let share = one.len() as f32 / 2000.;
        assert!((0.07..0.16).contains(&share), "{share}");
        assert_ne!(one, other);
        let mut shop = leaf(one[0]);
        shop.door.tended = true;
        assert_eq!(shop.holds(street, &at(6, 11.)), None);
        assert_eq!(shop.holds(street, &at(6, 23.)), Some(NIGHT));
        let mut never = leaf(3);
        never.door.barred = true;
        assert_eq!(never.holds(hall, &at(6, 11.)), Some(NEVER));
    }

    /// He walks towards a point for so long, with the floor of the stairs if he
    /// comes onto them.
    fn walks(doors: &mut Doors, floor: &mut Footing, eye: Vec3, to: Vec2, seconds: f32) -> Vec3 {
        (0..(60. * seconds) as usize).fold(eye, |eye, _| {
            let way = (to - eye.truncate()).clamp_length_max(1.2 / 60.);
            let next = floor.step(eye, way.extend(0.));
            doors.rises(floor, next, next.truncate() - eye.truncate());
            next
        })
    }

    #[test]
    #[ignore = "requires a prepared York"]
    fn he_comes_through_the_doors_of_york_and_up_the_stairs() {
        let name = std::env::var_os("ENGLANDRPG_YORK").expect("name the scene of York");
        let scene = Scene::load(&std::path::PathBuf::from(name)).unwrap();
        let mut floor = Footing::new(&scene).unwrap();
        let mut doors = Doors::default();
        doors.settle(&scene);
        let (mut shut, mut away) = (vec![], 0);
        for i in 0..doors.all.len() {
            let it = &doors.all[i];
            if it.door.barred {
                continue;
            }
            let [out, within] = [-1.2, 0.95].map(|far| it.middle() + far * it.inward);
            // Behind the wall of a closed yard nobody gets to it.
            if floor.nearest(out).is_none() {
                away += 1;
                continue;
            }
            let start = floor.step(out.extend(0.), Vec3::ZERO);
            let end = walks(&mut doors, &mut floor, start, within, 4.);
            // Something may stand near the door, but he is inside.
            let it = &doors.all[i];
            if (end.truncate() - it.middle()).dot(it.inward) < 0.45 {
                shut.push((it.door.house, start, end));
            }
            floor.aloft = None;
        }
        println!(
            "{} doors, {away} where nobody gets, he does not come through {shut:?}",
            doors.all.len()
        );
        let mut below = vec![];
        away = 0;
        for loft in doors.lofts.clone() {
            let [foot, top, aside] = loft.way();
            floor.aloft = None;
            if floor.nearest(foot).is_none() {
                away += 1;
                continue;
            }
            let start = floor.step(foot.extend(0.), Vec3::ZERO);
            let up = walks(&mut doors, &mut floor, start, top, 6.);
            let on = walks(&mut doors, &mut floor, up, aside, 2.);
            let down = walks(&mut doors, &mut floor, on, top, 2.);
            let down = walks(&mut doors, &mut floor, down, foot, 6.);
            let high = |eye: Vec3| eye.z - crate::footing::EYE;
            // He may stand a little beside each of these places, but not lower or higher.
            if (high(up) - loft.level).abs() > 0.03
                || (high(on) - loft.level).abs() > 0.03
                || down.truncate().distance(foot) > 0.5
                || (high(down) - loft.foot).abs() > 0.05
            {
                below.push((loft.at, start, up, on, down));
            }
        }
        println!(
            "{} stairs, {away} where nobody gets, he does not climb {below:?}",
            doors.lofts.len()
        );
        assert!(shut.is_empty() && below.is_empty());
    }
}
