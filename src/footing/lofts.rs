//! The rooms over the ground floors of houses. The map of heights has one level
//! at every point, and that is the street and the hall. So whoever climbs the
//! stairs takes another floor with him: for as long as he is on them or above,
//! the ground round him is that of the steps or of the boards, and what stops
//! him are the rail, the walls and what stands up there. Everybody else stays on
//! the ground.
use super::{EYE, Footing, Obstacle, RADIUS};
use glam::{Vec2, Vec3};
use serde::Deserialize;
use std::sync::Arc;

/// Stairs and the room to which they lead. Rectangles are in metres in the axes
/// of the house, from the lower to the upper corner.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Loft {
    /// Where those axes have their zero, and how far they are turned.
    pub at: [f32; 2],
    pub yaw: f32,
    /// How high the floor below and the boards above lie.
    pub foot: f32,
    pub level: f32,
    /// Where one can stand above, and the opening over the stairs.
    pub room: [f32; 4],
    pub stairs: [f32; 4],
    /// They rise towards positive x, or else towards negative x.
    pub east: bool,
    pub steps: u32,
    /// The last stretch of the opening lies level with the boards.
    pub landing: f32,
    /// What stands above.
    pub solids: Vec<[f32; 4]>,
}

/// He is before the first step, on the stairs, or in the room above.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum On {
    /// He is still on the ground and is stopped by what stops everybody. Only
    /// his boots know already where the steps are.
    Foot,
    Stairs,
    Boards,
}

/// The floor that somebody takes with him.
#[derive(Clone, Debug)]
pub struct Aloft {
    loft: Arc<Loft>,
    on: On,
    /// Where he is. Farther away than `NEAR` the ground is the usual one.
    at: Vec2,
    solids: Arc<[Vec<Obstacle>; 2]>,
}

const NEAR: f32 = 1.7;
/// So far before the first step he is on the stairs already, and so far away
/// from it he is off them again, in metres.
const COMES: f32 = 0.50;
const GOES: f32 = 0.56;
/// So far away from the first step his boots begin to mind it.
const MINDS: f32 = 1.4;
/// So far beside the opening he is in the room, and so near to it on the stairs.
const LEAVES: f32 = 0.30;
const ENTERS: f32 = 0.18;
/// How thick the floor between the hall and the room is with its joists.
const FLOOR: f32 = 0.30;
/// So far the lens stays from the walls of the room above.
const POSTS: f32 = 0.05;
/// So high over the boards the beams of the next floor or of the roof begin.
const BEAMS: f32 = 1.90;
/// Half the thickness of a rail or a wall.
const THIN: f32 = 0.03;

impl Loft {
    fn local(&self, p: Vec2) -> Vec2 {
        Vec2::from_angle(-self.yaw).rotate(p - Vec2::from(self.at))
    }

    /// How far up the stairs a point lies, from the first step on, and how far
    /// beside their middle, towards the back of the house.
    pub(crate) fn along(&self, p: Vec2) -> Vec2 {
        let q = self.local(p);
        let [x0, y0, x1, y1] = self.stairs;
        let s = if self.east { q.x - x0 } else { x1 - q.x };
        Vec2::new(s, q.y - 0.5 * (y0 + y1))
    }

    fn long(&self) -> f32 {
        self.stairs[2] - self.stairs[0]
    }

    fn half(&self) -> f32 {
        0.5 * (self.stairs[3] - self.stairs[1])
    }

    /// The length of the flight without the landing.
    fn flight(&self) -> f32 {
        self.long() - self.landing
    }

    fn is_good(&self) -> bool {
        let whole = |r: &[f32; 4]| r.iter().all(|v| v.is_finite()) && r[0] < r[2] && r[1] < r[3];
        self.at.iter().all(|v| v.is_finite())
            && self.yaw.is_finite()
            && [&self.room, &self.stairs].into_iter().all(whole)
            && self.solids.iter().all(whole)
            && (1.5..5.).contains(&(self.level - self.foot))
            && (4..40).contains(&self.steps)
            && self.landing > 0.3
            && self.flight() > 1.
    }

    pub fn check(all: &[Self]) -> bool {
        all.iter().all(Self::is_good)
    }

    /// The height of the step there, or of the slope over them that his eye
    /// follows.
    fn step(&self, s: f32, even: bool) -> f32 {
        let share = (s / self.flight()).clamp(0., 1.);
        let steps = self.steps as f32;
        let up = if even {
            share
        } else if s < 0. {
            0.
        } else {
            ((share * (steps - 1.)).floor() + 1.).min(steps) / steps
        };
        self.foot + (self.level - self.foot) * up
    }

    fn wall(&self, [a, b]: [Vec2; 2]) -> Obstacle {
        let turn = Vec2::from_angle(self.yaw);
        let way = b - a;
        Obstacle {
            centre: Vec2::from(self.at) + turn.rotate(0.5 * (a + b)),
            along: turn.rotate(way.normalize_or(Vec2::X)),
            half: Vec2::new(0.5 * way.length() + THIN, THIN),
        }
    }

    /// What stops him on the stairs, and in the room.
    fn stops(&self) -> [Vec<Obstacle>; 2] {
        let [x0, y0, x1, y1] = self.stairs;
        let (foot, head) = if self.east { (x0, x1) } else { (x1, x0) };
        let up = if self.east { 1. } else { -1. };
        let top = head - up * self.landing;
        let [a, b, c, d] = self.room;
        let before = foot - up * (GOES + 0.25);
        let p = Vec2::new;
        let stairs = vec![
            [p(before, y0), p(top, y0)],
            [p(before, y1), p(head, y1)],
            [p(head, y0 - 1.5), p(head, y1)],
        ];
        let mut boards = vec![
            [p(a, b), p(c, b)],
            [p(c, b), p(c, d)],
            [p(c, d), p(a, d)],
            [p(a, d), p(a, b)],
            [p(foot, y0), p(top, y0)],
            [p(foot, y0), p(foot, y1)],
            // Whoever steps back onto the landing is on the stairs by then.
            [p(top, y1), p(head, y1)],
        ];
        boards.retain(|[a, b]| a.distance(*b) > 0.01);
        let turn = Vec2::from_angle(self.yaw);
        let things = self.solids.iter().map(|&[a, b, c, d]| Obstacle {
            centre: Vec2::from(self.at) + turn.rotate(0.5 * p(a + c, b + d)),
            along: turn,
            half: 0.5 * p(c - a, d - b),
        });
        let walls = |all: Vec<[Vec2; 2]>| all.into_iter().map(|it| self.wall(it));
        [
            walls(stairs).collect(),
            walls(boards).chain(things).collect(),
        ]
    }

    /// He walks onto the first step from the hall.
    pub fn comes(&self, at: Vec2, way: Vec2) -> bool {
        let q = self.along(at);
        let up = Vec2::from_angle(self.yaw) * if self.east { 1. } else { -1. };
        let straight = way.normalize_or_zero().dot(up) > 0.5;
        straight && (-COMES..0.1).contains(&q.x) && q.y.abs() < self.half() - 0.1
    }

    /// He is before the first step, so near that his boots have to know of it.
    pub fn minds(&self, eye: Vec3) -> bool {
        let q = self.along(eye.truncate());
        let level = (eye.z - EYE - self.foot).abs() < 0.4;
        level && (-MINDS..0.).contains(&q.x) && q.y.abs() < self.half() + 0.4
    }

    /// Whether somebody whose eyes are so high stands in the room above.
    pub fn holds(&self, eye: Vec3) -> bool {
        let q = self.local(eye.truncate());
        let [a, b, c, d] = self.room;
        let inside = (a..c).contains(&q.x) && (b..d).contains(&q.y);
        inside && (eye.z - EYE - self.level).abs() < 0.4
    }

    /// Whether the lens could be there, with so much room around it: not under
    /// the steps, in the floor between the hall and the room above, in the
    /// walls of that room or among the beams over it.
    pub(crate) fn lets(&self, p: Vec3, room: f32) -> bool {
        let (at, q) = (self.local(p.truncate()), self.along(p.truncate()));
        let [a, b, c, d] = self.room;
        let within = (a - 0.3..c + 0.3).contains(&at.x) && (b - 0.3..d + 0.3).contains(&at.y);
        if !within {
            return true;
        }
        if p.z + room > self.level + BEAMS {
            return false;
        }
        // Posts stand out from the walls of the room.
        let off = POSTS + room;
        let [a, b, c, d] = [a + off, b + off, c - off, d - off];
        if p.z > self.level && !((a..c).contains(&at.x) && (b..d).contains(&at.y)) {
            return false;
        }
        let beside = q.y.abs();
        let over = (-room..self.long() + 0.1).contains(&q.x) && beside < self.half() + 0.05;
        if over && p.z < self.step(q.x, true) + room + 0.05 {
            return false;
        }
        let open = (0.5 * room..self.long()).contains(&q.x) && beside < self.half() - 0.5 * room;
        open || !(self.level - FLOOR - room..self.level + room).contains(&p.z)
    }

    /// How far the lens gets on this way, in metres.
    fn reach(&self, from: Vec3, to: Vec3, room: f32) -> f32 {
        const APART: f32 = 0.04;
        let far = from.distance(to);
        let parts = (far / APART).ceil().max(1.) as usize;
        let mut free = false;
        for i in 0..=parts {
            let share = i as f32 / parts as f32;
            let lets = self.lets(from.lerp(to, share), room);
            if free && !lets {
                return far * (i - 1) as f32 / parts as f32;
            }
            free |= lets;
        }
        far
    }

    /// Whether this lies within the walls round the stairs and the room, or in
    /// the hall before the first step.
    #[cfg(test)]
    pub fn shelters(&self, p: Vec2) -> bool {
        let q = self.local(p);
        let [a, b, c, d] = self.room;
        (a - 0.1..c + 0.1).contains(&q.x) && (b - 0.1..d + 0.1).contains(&q.y)
    }

    /// Before the first step, on the landing, and beside it in the room.
    #[cfg(test)]
    pub fn way(&self) -> [Vec2; 3] {
        let [x0, y0, x1, y1] = self.stairs;
        let (foot, up) = if self.east { (x0, 1.) } else { (x1, -1.) };
        let there = |s: f32, y: f32| {
            Vec2::from(self.at) + Vec2::from_angle(self.yaw).rotate(Vec2::new(foot + up * s, y))
        };
        let (middle, top) = (0.5 * (y0 + y1), self.long() - 0.5 * self.landing);
        [
            there(-0.5, middle),
            there(top, middle),
            there(top, y0 - 0.45),
        ]
    }

    pub fn takes(self: &Arc<Self>, at: Vec2, on: On) -> Aloft {
        Aloft {
            solids: Arc::new(self.stops()),
            loft: self.clone(),
            on,
            at,
        }
    }
}

impl Aloft {
    #[cfg(test)]
    pub fn on(&self) -> On {
        self.on
    }

    /// He has gone on to there. None when he is back on the ground.
    pub fn goes_on(mut self, at: Vec2) -> Option<Self> {
        let it = &self.loft;
        if at.distance(self.at) > NEAR {
            return None;
        }
        let q = it.along(at);
        let beside = -it.half() - q.y;
        let top = q.x > it.flight() - 0.1;
        match self.on {
            On::Stairs if q.x < -GOES => return None,
            On::Stairs if top && beside > LEAVES => self.on = On::Boards,
            On::Boards if top && q.x < it.long() + 0.1 && beside < ENTERS => self.on = On::Stairs,
            _ => {}
        }
        self.at = at;
        (self.on != On::Foot).then_some(self)
    }

    fn height(&self, p: Vec2, even: bool) -> Option<f32> {
        if p.distance(self.at) > NEAR {
            return None;
        }
        let it = &self.loft;
        let q = it.along(p);
        match self.on {
            On::Foot => {
                let on = (0.0..it.flight()).contains(&q.x) && q.y.abs() < it.half();
                on.then(|| it.step(q.x, even))
            }
            On::Boards => Some(it.level),
            On::Stairs if q.y.abs() < it.half() + 0.12 => Some(it.step(q.x, even)),
            On::Stairs => (q.x > it.flight() - 0.2).then_some(it.level),
        }
    }

    fn solids(&self) -> &[Obstacle] {
        &self.solids[usize::from(self.on == On::Boards)]
    }

    fn is_clear(&self, p: Vec2) -> bool {
        self.solids().iter().all(|it| it.distance(p) >= RADIUS)
    }
}

impl Footing {
    /// The height of the floor that he has taken with him, if this is near him.
    pub(super) fn aloft(&self, p: Vec2, even: bool) -> Option<f32> {
        self.aloft.as_ref().and_then(|it| it.height(p, even))
    }

    /// He is on the stairs of a house or above them, and what is below is out of
    /// his reach.
    pub(crate) fn is_aloft(&self) -> bool {
        self.aloft.as_ref().is_some_and(|it| it.on != On::Foot)
    }

    /// How far the lens gets on this way before the stairs that are near him or
    /// the floor over the hall.
    pub(super) fn lens_reach(&self, from: Vec3, to: Vec3, room: f32) -> f32 {
        let far = from.distance(to);
        (self.aloft.as_ref()).map_or(far, |it| it.loft.reach(from, to, room))
    }

    /// He is on the stairs of a house and has the rail and the wall beside him.
    pub(crate) fn railed(&self) -> bool {
        self.aloft.as_ref().is_some_and(|it| it.on == On::Stairs)
    }

    /// What stops him there, if he is not on the ground.
    pub(super) fn above(&self, p: Vec2) -> Option<&[Obstacle]> {
        let it = self.aloft.as_ref().filter(|it| it.on != On::Foot)?;
        (p.distance(it.at) < NEAR).then(|| it.solids())
    }

    pub(super) fn clear_above(&self, p: Vec2) -> Option<bool> {
        let it = self.aloft.as_ref().filter(|it| it.on != On::Foot)?;
        (p.distance(it.at) < NEAR).then(|| it.is_clear(p))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A house of six metres by five that is turned, with stairs along its back.
    fn loft(east: bool) -> Arc<Loft> {
        let stairs = if east {
            [2.76, 3.9, 5.76, 4.76]
        } else {
            [0.24, 3.9, 3.24, 4.76]
        };
        Arc::new(Loft {
            at: [4., -3.],
            yaw: 0.7,
            foot: 1.,
            level: 3.6,
            room: [0.24, -0.2, 5.76, 4.76],
            stairs,
            east,
            steps: 13,
            landing: 0.6,
            solids: vec![[2.5, 0.5, 3.5, 1.5]],
        })
    }

    fn there(it: &Loft, x: f32, y: f32) -> Vec2 {
        Vec2::from(it.at) + Vec2::from_angle(it.yaw).rotate(Vec2::new(x, y))
    }

    /// He walks to a point and says how high his eyes are on the way.
    fn walks(
        floor: &mut Footing,
        loft: &Arc<Loft>,
        eye: Vec3,
        to: Vec2,
        seconds: f32,
    ) -> (Vec3, Vec<f32>) {
        let (mut eye, mut highs) = (eye, vec![]);
        for _ in 0..(60. * seconds) as usize {
            let way = to - eye.truncate();
            let step = way.clamp_length_max(1. / 60.);
            let next = floor.step(eye, step.extend(0.));
            let went = next.truncate() - eye.truncate();
            eye = next;
            let at = eye.truncate();
            floor.aloft = match floor.aloft.take() {
                Some(it) => it.goes_on(at),
                None if loft.comes(at, went) => Some(loft.takes(at, On::Stairs)),
                None => None,
            };
            highs.push(eye.z);
        }
        (eye, highs)
    }

    #[test]
    fn he_climbs_the_stairs_walks_about_above_and_comes_down_again() {
        for east in [true, false] {
            let it = loft(east);
            assert!(Loft::check(std::slice::from_ref(&*it)));
            let ends = [Vec2::splat(-20.), Vec2::splat(20.)];
            let x = |s: f32| if east { 2.76 + s } else { 3.24 - s };
            let foot = there(&it, x(-0.9), 4.33);
            let mut floor = Footing::level(ends, foot).unwrap();
            let start = floor.step(foot.extend(0.), Vec3::ZERO);
            let (top, highs) = walks(&mut floor, &it, start, there(&it, x(2.7), 4.33), 6.);
            assert!((top.z - EYE - 3.6).abs() < 1e-3, "{top}");
            // His eyes go up without a leap once he is on the first step.
            let rises = highs.windows(2).map(|w| w[1] - w[0]);
            let first = highs.iter().position(|z| *z > 2.).unwrap();
            assert!(rises.skip(first).all(|by| (0.0..0.05).contains(&by)));
            // From the landing into the room, but not through the rail.
            let (room, _) = walks(&mut floor, &it, top, there(&it, x(2.7), 2.4), 4.);
            assert!(floor.aloft.as_ref().is_some_and(|it| it.on == On::Boards));
            let (rail, _) = walks(&mut floor, &it, room, there(&it, x(1.), 4.3), 5.);
            assert!(it.local(rail.truncate()).y < 3.9 - RADIUS + 0.01, "{rail}");
            assert!((rail.z - EYE - 3.6).abs() < 1e-3);
            // What stands there is in his way, and so is the wall over the street.
            let middle = there(&it, 3., 1.);
            assert!(!floor.clear(middle) || rail.truncate().distance(middle) > NEAR);
            let (wall, _) = walks(&mut floor, &it, rail, there(&it, x(0.4), -4.), 9.);
            assert!(it.local(wall.truncate()).y > -0.2 + RADIUS - 0.01);
            // Down again, and off the stairs he is on the ground.
            let (back, _) = walks(&mut floor, &it, wall, there(&it, x(2.7), 3.2), 9.);
            let (back, _) = walks(&mut floor, &it, back, there(&it, x(2.7), 4.33), 3.);
            assert!(floor.aloft.as_ref().is_some_and(|it| it.on == On::Stairs));
            let (down, _) = walks(&mut floor, &it, back, foot, 6.);
            assert!(floor.aloft.is_none() && down.z < 2.7, "{down}");
        }
    }

    #[test]
    fn everybody_else_stays_on_the_ground_and_feet_find_the_steps() {
        let it = loft(true);
        let ends = [Vec2::splat(-20.), Vec2::splat(20.)];
        let mut floor = Footing::level(ends, Vec2::ZERO).unwrap();
        let at = there(&it, 4., 4.33);
        assert_eq!(floor.ground_height(at), 0.);
        floor.aloft = Some(it.takes(at, On::Stairs));
        let mut last = 1.;
        let mut steps = 0;
        for i in 0..=140 {
            let high = floor.ground_height(there(&it, 2.76 + 0.02 * i as f32, 4.33));
            if high > last + 1e-4 {
                assert!((high - last - 0.2).abs() < 1e-3, "{high} after {last}");
                steps += 1;
            }
            last = last.max(high);
        }
        assert!(steps > 8 && last <= 3.6 + 1e-4);
        // Two metres away nothing has changed.
        assert_eq!(floor.ground_height(there(&it, 1.8, 2.)), 0.);
        // And whoever loads the game up there is up there again.
        assert!(it.holds(there(&it, 1., 1.).extend(3.6 + EYE)));
        assert!(!it.holds(there(&it, 1., 1.).extend(1. + EYE)));
    }
}
