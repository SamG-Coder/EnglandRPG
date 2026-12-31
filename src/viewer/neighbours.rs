//! People who only live there. Each has a place and a side that he faces on
//! his own, or is on his way to another one. Whoever comes near gets a look,
//! and he turns round to somebody who stays, unless he is told whom he minds.
//! While nobody can see him move he keeps still, or goes on without moving a
//! limb, and a pose that has not changed costs the card nothing.
use super::*;
use crate::{
    combat::Stand,
    footing::{EYE, Obstacle},
    people::{Frame, Locomotion, Walk},
    ways::{Body, Course},
};
use glam::{Quat, Vec2};
use std::sync::Arc;

/// Whoever goes faster than this, in m/s, is on his way.
const SETS_OFF: f32 = 0.8;
/// Metres within which he notices somebody, and within which he turns to him.
const NOTICE: f32 = 6.5;
const NEAR: f32 = 3.;
/// How far to one side somebody can stand before he turns, in radians, and
/// for how many seconds. He turns back when he has been alone for a while.
const ASIDE: f32 = 0.85;
const SOON: f32 = 0.4;
const ALONE: f32 = 3.;
/// Beyond this distance his breath is finer than the picture, and beyond the
/// second one his steps. Somebody who walks throws a shadow into the view
/// from behind it.
const FAR: f32 = 28.;
const AFAR: f32 = 220.;
const BEHIND: f32 = 14.;
/// Seconds of walking that go before the first step that is seen, and
/// seconds after the last one until he stands still.
const STRIDE: f32 = 0.8;
const REST: f32 = 3.;
/// When many are seen again at once, only so many of those beyond this
/// distance get into their step in one picture. The clothes of each of them
/// take long to settle.
const FRESH: usize = 4;
const LATER: f32 = 25.;
/// Half the depth and the width that he takes up on the ground.
const HALF: Vec2 = Vec2::new(0.15, 0.24);
/// The solid of somebody without a place.
pub(super) const NOWHERE: Obstacle = Obstacle {
    centre: Vec2::splat(1e6),
    along: Vec2::X,
    half: Vec2::ZERO,
};

struct Neighbour {
    walk: Arc<Walk>,
    gait: Locomotion,
    /// Under his feet, and the side he faces on his own.
    place: Vec3,
    side: Vec2,
    frame: Option<Frame>,
    /// The way that he goes, the side that he will have at its end, and how
    /// fast he goes where.
    course: Option<(Course, Vec2)>,
    velocity: Vec2,
    /// The side that his solid faces.
    along: Vec2,
    /// Where he stood in his last pose, and whether he has gone on without a
    /// new one since then.
    drawn: Vec3,
    stale: bool,
    /// He was put here or gets into his step anew.
    again: bool,
    /// Seconds until he has come to rest after a walk.
    restless: f32,
    /// He has no time to lose and is on his way.
    swift: bool,
    /// Seconds that somebody near has been too far aside, or away.
    aside: f32,
    alone: f32,
    turned: bool,
    /// Somebody else decides whose eyes he looks into, if anybody's, and when
    /// he turns round.
    told: Option<Option<Vec3>>,
    /// He was struck down and lies there.
    down: bool,
    /// He is there no more until he is put somewhere again.
    buried: bool,
    /// He sits on something that goes about, which gives him a pose of its own.
    carried: bool,
}

/// They stand for solids of the footing, after the leaves of the gate.
pub(super) struct Neighbours {
    player: Arc<Walk>,
    all: Vec<Neighbour>,
    first: usize,
}

/// The cosine of how far he can be from the side that he is told to have
/// before him.
const TURNED: f32 = 0.999;

fn yaw(side: Vec2) -> f32 {
    side.x.atan2(-side.y)
}

/// Whether anybody can see somebody at this point breathe, or walk.
pub(super) fn seen(feet: Vec3, walks: bool, camera: &scene::Camera) -> bool {
    let way = feet + Vec3::Z - camera.eye;
    let far = way.length();
    let (behind, most) = if walks { (BEHIND, AFAR) } else { (4., FAR) };
    far < behind || far < most && way.dot(camera.forward) > 0.55 * far
}

impl Neighbour {
    fn solid(&self) -> Obstacle {
        if self.down || self.buried || self.carried {
            return NOWHERE;
        }
        Obstacle {
            centre: self.place.truncate(),
            along: self.along,
            half: HALF,
        }
    }

    /// Where his body faces.
    fn front(&self) -> Vec2 {
        (self.frame.as_ref().and_then(|f| f.facing))
            .map_or(self.side, |q| (q * Vec3::NEG_Y).truncate())
    }

    /// Where he turns to on his way.
    fn ahead(&self) -> Option<Vec2> {
        let (course, _) = self.course.as_ref()?;
        Some(course.front(self.velocity))
    }

    /// He goes on by one step. `bodies` are people without a solid.
    fn walk(&mut self, bodies: &[Body], others: &[Body], floor: &Footing, dt: f32) {
        let (at, front) = (self.place.truncate(), self.front());
        let Some((course, side)) = &mut self.course else {
            return;
        };
        let free = |p: Vec2| floor.clear(p);
        let Some(velocity) = course.go(at, front, others, free, dt) else {
            self.side = *side;
            self.gait.front(Some(*side));
            (self.course, self.velocity) = (None, Vec2::ZERO);
            self.restless = REST;
            return;
        };
        let gap = |it: &Self| {
            let solid = it.solid();
            (bodies.iter().map(|b| solid.distance(b.at))).fold(f32::MAX, f32::min)
        };
        let (old, before) = ((self.place, self.along), gap(self));
        let eye = self.place + Vec3::Z * EYE;
        self.place = floor.step(eye, (velocity * dt).extend(0.)) - Vec3::Z * EYE;
        self.velocity = velocity;
        self.along = velocity.try_normalize().unwrap_or(self.along);
        // Nobody else may find himself inside of him.
        if gap(self) < before.min(0.3) {
            (self.place, self.along) = old;
            self.velocity = Vec2::ZERO;
        }
    }

    /// Nobody saw him for a while. Where he is seen again he is in the middle
    /// of a step.
    fn catch_up(&mut self, floor: &Footing, dt: f32) {
        (self.stale, self.again) = (false, true);
        let ground = |p: Vec2| floor.ground_height(p);
        let end = self.place.truncate() - self.velocity * dt;
        let base = self.place.z - ground(self.place.truncate());
        let feet = |ago: f32| {
            let p = end - self.velocity * ago;
            p.extend(ground(p) + base)
        };
        self.gait.reset(feet(STRIDE), yaw(self.front()));
        self.gait.front(Some(self.ahead().unwrap_or(self.side)));
        for i in (0..4).rev() {
            let ago = 0.25 * STRIDE * i as f32;
            (self.gait).step(&self.walk, feet(ago), 0.25 * STRIDE, ground);
        }
    }

    fn advance(&mut self, eyes: Vec3, floor: &Footing, dt: f32) -> Frame {
        let way = (eyes - self.place).truncate();
        let far = way.length();
        let front = self.front();
        self.restless -= dt;
        let near = (far < NOTICE).then_some(eyes);
        self.gait.heed(self.told.unwrap_or(near));
        let hurries = (self.course.as_ref()).is_some_and(|(course, _)| course.hurries());
        // He looks round before he sets off. Once he has run he turns quickly.
        self.swift = hurries && (self.swift || self.velocity.length() > SETS_OFF);
        self.gait.calm(!self.swift);
        if let Some(ahead) = self.ahead() {
            self.gait.front(Some(ahead));
            [self.aside, self.alone] = [0.; 2];
            self.turned = false;
        } else if self.told.is_some() {
            self.gait.front(Some(self.side));
        } else if far < NEAR {
            self.alone = 0.;
            let off = front.angle_to(way).abs();
            self.aside = if off > ASIDE { self.aside + dt } else { 0. };
            if self.aside > SOON {
                self.gait.front(Some(way));
                self.turned = true;
                self.aside = 0.;
            }
        } else {
            self.aside = 0.;
            self.alone += dt;
            if self.turned && self.alone > ALONE {
                self.gait.front(Some(self.side));
                self.turned = false;
            }
        }
        let ground = |p: Vec2| floor.ground_height(p);
        self.gait.step(&self.walk, self.place, dt, ground).frame
    }
}

impl Neighbour {
    /// How he would stand where he sits. He still looks at whom he minds.
    fn sits(&mut self, eyes: Vec3, floor: &Footing, dt: f32) -> Frame {
        let ground = |p: Vec2| floor.ground_height(p);
        let near = (eyes.distance(self.place) < NOTICE).then_some(eyes);
        self.gait.heed(self.told.unwrap_or(near));
        (self.gait).carried(&self.walk, self.place, yaw(self.side), ground);
        self.gait.step(&self.walk, self.place, dt, ground).frame
    }
}

impl Neighbours {
    /// Each stands at his point, and the side beside it is his front.
    pub fn new(
        player: Arc<Walk>,
        people: Vec<(Arc<Walk>, [Vec2; 2])>,
        floor: &mut Footing,
    ) -> Result<Self> {
        let mut it = Self {
            player,
            all: vec![],
            first: floor.moving.len(),
        };
        for (who, (walk, place)) in people.into_iter().enumerate() {
            it.all.push(Neighbour {
                walk,
                gait: Locomotion::idle(Vec3::ZERO, 0.),
                place: Vec3::ZERO,
                side: Vec2::NEG_Y,
                frame: None,
                course: None,
                velocity: Vec2::ZERO,
                along: Vec2::NEG_Y,
                drawn: Vec3::ZERO,
                stale: false,
                again: false,
                restless: 0.,
                swift: false,
                aside: 0.,
                alone: 0.,
                turned: false,
                told: None,
                down: false,
                buried: false,
                carried: false,
            });
            floor.moving.push(NOWHERE);
            it.put(who, place, floor)?;
        }
        Ok(it)
    }

    /// He stands at the first point from now on, and that side is his front.
    pub fn put(&mut self, who: usize, [at, side]: [Vec2; 2], floor: &mut Footing) -> Result<()> {
        let Some(it) = self.all.get_mut(who) else {
            return Ok(());
        };
        // He may stand where he already is, but not in anything else.
        let slot = self.first + who;
        floor.moving[slot] = NOWHERE;
        ensure!(floor.clear(at), "no neighbour can stand at {at}");
        it.side = side.normalize_or(Vec2::NEG_Y);
        it.place = floor.step(at.extend(0.), Vec3::ZERO) - Vec3::Z * EYE;
        it.gait.reset(it.place, yaw(it.side));
        [it.aside, it.alone] = [0.; 2];
        it.turned = false;
        (it.frame, it.again) = (None, true);
        (it.course, it.velocity, it.along) = (None, Vec2::ZERO, it.side);
        (it.drawn, it.stale, it.restless) = (it.place, false, 0.);
        (it.down, it.buried) = (false, false);
        floor.moving[slot] = it.solid();
        Ok(())
    }

    /// Something takes him along, and he is here now with this side before him.
    pub fn carries(&mut self, who: usize, [at, side]: [Vec2; 2], floor: &mut Footing) {
        let it = &mut self.all[who];
        let place = at.extend(floor.ground_height(at));
        it.again |= !it.carried;
        (it.carried, it.buried, it.course) = (true, false, None);
        (it.place, it.side, it.along) = (place, side, side);
        (it.velocity, it.stale, it.turned) = (Vec2::ZERO, false, false);
        floor.moving[self.first + who] = it.solid();
    }

    /// He stands beside it again.
    pub fn gets_down(&mut self, who: usize, floor: &mut Footing) -> Result<()> {
        let it = &mut self.all[who];
        it.carried = false;
        let place = [it.place.truncate(), it.side];
        if floor.clear(place[0]) {
            return self.put(who, place, floor);
        }
        it.gait.reset(it.place, yaw(it.side));
        Ok(())
    }

    /// Nobody meets him any more, or somebody else leads him.
    pub fn bury(&mut self, who: usize, floor: &mut Footing) {
        let it = &mut self.all[who];
        it.buried = true;
        (it.course, it.velocity) = (None, Vec2::ZERO);
        floor.moving[self.first + who] = it.solid();
    }

    /// He is there again, where he was before, if there is room for him.
    pub fn rise(&mut self, who: usize, floor: &mut Footing) -> bool {
        let it = &mut self.all[who];
        let free = floor.clear(it.place.truncate());
        if it.buried && free {
            (it.buried, it.stale) = (false, true);
            floor.moving[self.first + who] = it.solid();
        }
        free
    }

    /// How he stands now, for whoever leads him from here on. Not as long as
    /// nobody has seen him walk.
    pub fn leave(&mut self, who: usize) -> Option<Stand> {
        let it = &mut self.all[who];
        let frame = it.frame.clone().filter(|_| !it.stale)?;
        let course = it.course.take();
        let side = course.as_ref().map_or(it.side, |(_, side)| *side);
        Some(Stand {
            walk: it.walk.clone(),
            gait: std::mem::replace(&mut it.gait, Locomotion::idle(it.place, 0.)),
            eye: it.place + Vec3::Z * EYE,
            side,
            course: course.map(|(course, _)| course),
            velocity: it.velocity,
            frame,
            down: it.down,
        })
    }

    /// This man is here instead of the one who has left, and goes on just as
    /// he stood.
    pub fn come(&mut self, who: usize, stand: Stand, floor: &mut Footing) {
        let it = &mut self.all[who];
        it.walk = stand.walk;
        it.gait = stand.gait;
        it.gait.calm(true);
        it.place = stand.eye - Vec3::Z * EYE;
        (it.side, it.velocity) = (stand.side, stand.velocity);
        it.along = (stand.frame.facing).map_or(it.side, |q| (q * Vec3::NEG_Y).truncate());
        it.course = stand.course.map(|course| (course, stand.side));
        (it.down, it.buried, it.carried) = (stand.down, false, false);
        it.frame = it.down.then_some(stand.frame);
        (it.drawn, it.stale, it.restless) = (it.place, false, REST);
        [it.aside, it.alone] = [0.; 2];
        (it.turned, it.told) = (false, None);
        floor.moving[self.first + who] = it.solid();
    }

    /// Whether he still lies there. If not he stands in the same place.
    pub fn lies(&mut self, who: usize, down: bool) {
        let it = &mut self.all[who];
        if it.down && !down {
            (it.down, it.frame) = (false, None);
            it.gait.reset(it.place, yaw(it.side));
        }
    }

    /// He goes this way from where he stands, and has that side before him at
    /// its end. If he walks already he keeps his step.
    pub fn send(&mut self, who: usize, course: Course, side: Vec2) {
        let it = &mut self.all[who];
        it.stale |= it.course.is_none() && course.velocity() != Vec2::ZERO;
        (it.velocity, it.course) = (course.velocity(), Some((course, side)));
    }

    /// What he has before him where he stands, and whose eyes he looks into.
    pub fn turn(&mut self, who: usize, side: Vec2, eyes: Option<Vec3>) {
        let it = &mut self.all[who];
        (it.side, it.told) = (side.normalize_or(it.side), Some(eyes));
    }

    /// Where he is, what his body faces, and the way that he goes.
    pub fn whereabouts(&self, who: usize) -> (Vec2, Vec2, Option<&Course>) {
        let it = &self.all[who];
        let course = it.course.as_ref().map(|(course, _)| course);
        (it.place.truncate(), it.front(), course)
    }

    pub fn course(&mut self, who: usize) -> Option<&mut Course> {
        (self.all[who].course.as_mut()).map(|(course, _)| course)
    }

    /// All of them, and how fast they go.
    pub fn bodies(&self) -> impl Iterator<Item = Body> {
        self.all.iter().map(|it| Body {
            at: if it.buried {
                NOWHERE.centre
            } else {
                it.place.truncate()
            },
            velocity: it.velocity,
        })
    }

    /// They take up room on the ground, or none while they are moved about.
    pub fn take_room(&self, floor: &mut Footing, take: bool) {
        for (it, solid) in self.all.iter().zip(&mut floor.moving[self.first..]) {
            *solid = if take { it.solid() } else { NOWHERE };
        }
    }

    /// Those who are on their way go on. `bodies` are people without a solid.
    pub fn travel(&mut self, bodies: &[Body], floor: &mut Footing, dt: f32) {
        let steps = (dt * 120.).ceil();
        for who in 0..self.all.len() {
            if self.all[who].course.is_none() {
                continue;
            }
            let others = (self.bodies().enumerate()).filter(|(i, _)| *i != who);
            let others = others.map(|(_, body)| body);
            let others: Vec<Body> = bodies.iter().copied().chain(others).collect();
            let slot = self.first + who;
            floor.moving[slot] = NOWHERE;
            for _ in 0..steps as usize {
                self.all[who].walk(bodies, &others, floor, dt / steps);
            }
            floor.moving[slot] = self.all[who].solid();
        }
    }

    /// The eyes of the player in this pose.
    pub fn eyes(&self, player: &Frame) -> Vec3 {
        self.player.marks(player)[0]
    }

    /// Their poses for this picture, beside the player in his.
    pub fn advance(
        &mut self,
        player: &Frame,
        camera: &scene::Camera,
        floor: &Footing,
        dt: f32,
    ) -> Vec<Frame> {
        let eyes = self.eyes(player);
        let mut fresh = 0;
        let go_on = |it: &mut Neighbour| {
            if let Some(frame) = it.frame.as_ref().filter(|_| it.down) {
                return frame.clone();
            }
            if it.carried {
                let mut frame = it.sits(eyes, floor, dt);
                frame.again = std::mem::take(&mut it.again);
                it.frame = Some(frame.clone());
                it.drawn = it.place;
                return frame;
            }
            let walks = it.course.is_some() || it.restless > 0.;
            let (seen, side) = (seen(it.place, walks, camera), it.ahead().unwrap_or(it.side));
            let gone = it.place - it.drawn;
            it.drawn = it.place;
            // Where he is told to turn round, he has done it when nobody sees
            // him.
            let turns = it.told.is_some() && it.front().dot(side) < TURNED;
            let late = it.stale && it.place.distance(camera.eye) > LATER;
            let waits = late && fresh == FRESH;
            if let Some(frame) = it.frame.as_mut().filter(|_| !seen || waits) {
                it.stale |= gone != Vec3::ZERO || turns;
                if it.stale {
                    frame.root += gone;
                    frame.facing = Some(Quat::from_rotation_z(yaw(side)));
                }
                return frame.clone();
            }
            fresh += usize::from(late);
            if it.stale {
                it.catch_up(floor, dt);
            }
            let mut frame = it.advance(eyes, floor, dt);
            frame.again = std::mem::take(&mut it.again);
            it.frame = Some(frame.clone());
            frame
        };
        self.all.iter_mut().map(go_on).collect()
    }

    /// Who stands nearest to him, and how many metres away.
    pub fn nearest(&self, eye: Vec3) -> Option<(usize, f32)> {
        let far = |it: &Neighbour| it.place.truncate().distance(eye.truncate());
        (self.all.iter().map(far).enumerate()).min_by(|a, b| a.1.total_cmp(&b.1))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        people::tests::{level, sight},
        scene::Camera,
        ways::Ways,
    };

    /// He stands in the middle and looks south.
    fn stage() -> (Footing, Arc<Walk>, Neighbours) {
        let edge = Vec2::splat(20.);
        let mut floor = Footing::level([-edge, edge], Vec2::splat(9.)).unwrap();
        let walk = Arc::new(level(0.02));
        let man = vec![(walk.clone(), [Vec2::ZERO, Vec2::NEG_Y])];
        let others = Neighbours::new(walk.clone(), man, &mut floor).unwrap();
        (floor, walk, others)
    }

    /// Somebody else is where `at` says at each moment. What comes back is
    /// where the neighbour looks in the end and what his body faces, as
    /// bearings from the south.
    fn watch(hz: f32, seconds: f32, at: impl Fn(f32) -> Vec2) -> [f32; 2] {
        let (floor, walk, mut others) = stage();
        let mut gait = Locomotion::new(Vec3::ZERO, 0.);
        let mut last = [0.; 2];
        for k in 0..=(seconds * hz) as usize {
            let feet = at(k as f32 / hz).extend(0.);
            let own = gait.step(&walk, feet, 1. / hz, |_| 0.).frame;
            let camera = Camera::new(feet + Vec3::new(0., -2., 1.7), Vec3::Z, 60.).unwrap();
            let his = &others.advance(&own, &camera, &floor, 1. / hz)[0];
            let from_south = |v: Vec3| v.x.atan2(-v.y);
            last = [sight(his), his.facing.unwrap() * Vec3::NEG_Y].map(from_south);
        }
        last
    }

    #[test]
    fn he_looks_at_who_comes_near_turns_to_who_stays_and_goes_back() {
        for hz in [30., 60., 144.] {
            // He comes past in front of him.
            let pass = |t: f32| Vec2::new(-5. + 1.4 * t, -1.9);
            let [look, body] = watch(hz, 2.6, pass);
            let him = pass(2.6);
            assert!((look - him.x.atan2(-him.y)).abs() < 0.12, "{hz}: {look}");
            assert!(body.abs() < 0.2, "{hz}: {body}");
            // He stays at his shoulder.
            let beside = Vec2::new(1.7, 0.4);
            let [look, body] = watch(hz, 7., |_| beside);
            let there = beside.x.atan2(-beside.y);
            assert!((body - there).abs() < 0.35, "{hz}: {body}");
            assert!((look - there).abs() < 0.12, "{hz}: {look}");
            // He goes away again.
            let leaves = |t: f32| beside + Vec2::X * 1.4 * (t - 6.).max(0.);
            let [_, body] = watch(hz, 17., leaves);
            assert!(body.abs() < 0.1, "{hz}: {body}");
        }
    }

    /// He goes twelve metres north, and the camera turns to him after four
    /// seconds.
    #[test]
    fn he_comes_into_view_in_the_middle_of_a_step() {
        for hz in [30., 60., 144.] {
            let (mut floor, walk, mut others) = stage();
            let mut gait = Locomotion::new(Vec3::new(18., 6., 0.), 0.);
            let own = gait.step(&walk, Vec3::new(18., 6., 0.), 0., |_| 0.).frame;
            let eye = Vec3::new(18., 6., 1.6);
            let [away, there] =
                [Vec3::X, Vec3::NEG_X].map(|way| Camera::new(eye, eye + way, 60.).unwrap());
            let way = Ways::new(&floor, &[]).find(Vec2::ZERO, Vec2::Y * 12.);
            let course = Course::new(Arc::new(way.unwrap()), 0., 1.3);
            others.send(0, course, Vec2::X);
            let mut last: Option<Frame> = None;
            let (mut apart, mut fast) = (0f32, 0f32);
            for i in 0..(14. * hz) as usize {
                others.travel(&[], &mut floor, 1. / hz);
                let t = i as f32 / hz;
                let camera = if t < 4. { &away } else { &there };
                let his = others.advance(&own, camera, &floor, 1. / hz).remove(0);
                let (at, _, course) = others.whereabouts(0);
                assert!(his.root.truncate().distance(at) < 0.06);
                let feet = his.foot_centres();
                if let Some(last) = &last {
                    assert_eq!(his.time == last.time, t < 4. && i > 0, "{hz}: {t}");
                    let far = (his.root - last.root).truncate().length();
                    if t > 4. + 0.5 / hz {
                        fast = fast.max(far * hz);
                    }
                }
                // The first second in view holds two steps.
                if (4.0..5.).contains(&t) {
                    assert!(course.is_some() && (his.facing.unwrap() * Vec3::NEG_Y).y > 0.97);
                    apart = apart.max((feet[0].y - feet[1].y).abs());
                }
                if t > 4. && t < 4. + 1.5 / hz {
                    let near = feet.map(|f| (f.y - at.y).abs());
                    assert!(near[0].max(near[1]) > 0.12, "{hz}: he stands at {near:?}");
                }
                last = Some(his);
            }
            assert!(
                (0.45..0.8).contains(&apart),
                "{hz}: his steps are {apart} m"
            );
            assert!(fast < 1.75, "{hz}: {fast} m/s");
            let front = last.unwrap().facing.unwrap() * Vec3::NEG_Y;
            assert!(front.x > 0.98, "{hz}: he faces {front}");
            let (at, _, course) = others.whereabouts(0);
            assert!(course.is_none() && at.distance(Vec2::Y * 12.) < 0.03);
            assert!(!floor.clear(Vec2::Y * 12.3) && floor.clear(Vec2::ZERO));
        }
    }

    /// He is told to turn round behind the back of whoever could see it.
    #[test]
    fn he_turns_round_unseen_and_stands_there_when_he_is_looked_at() {
        for hz in [30., 144.] {
            let (floor, walk, mut others) = stage();
            let eye = Vec3::new(5., 0., 1.6);
            let mut gait = Locomotion::new(Vec3::new(5., 0., 0.), 0.);
            let own = gait.step(&walk, Vec3::new(5., 0., 0.), 0., |_| 0.).frame;
            let mut look = |way: Vec3, side: Vec2| {
                let camera = Camera::new(eye, eye + way, 60.).unwrap();
                others.turn(0, side, None);
                let his = others.advance(&own, &camera, &floor, 1. / hz).remove(0);
                (his.facing.unwrap() * Vec3::NEG_Y).truncate()
            };
            look(Vec3::NEG_X, Vec2::NEG_Y);
            assert!(look(Vec3::X, Vec2::Y).y > 0.999, "{hz}");
            for _ in 0..hz as usize {
                assert!(look(Vec3::NEG_X, Vec2::Y).y > 0.995, "{hz}");
            }
            // Before their eyes he takes his time.
            assert!(look(Vec3::NEG_X, Vec2::NEG_Y).y > 0.9, "{hz}");
        }
    }

    #[test]
    fn a_crowd_that_comes_into_view_does_not_hold_up_one_picture() {
        let edge = Vec2::splat(90.);
        let mut floor = Footing::level([-edge, edge], Vec2::splat(9.)).unwrap();
        let walk = Arc::new(level(0.02));
        let at = |i: usize, far: f32| [Vec2::new(i as f32, far), Vec2::NEG_Y];
        let mut men: Vec<_> = (0..10).map(|i| at(i, 60.)).collect();
        men.push(at(0, 8.));
        let men = men.into_iter().map(|at| (walk.clone(), at)).collect();
        let mut others = Neighbours::new(walk.clone(), men, &mut floor).unwrap();
        let own = (Locomotion::new(Vec3::ZERO, 0.)).step(&walk, Vec3::ZERO, 0., |_| 0.);
        let mut look = |way: Vec3, goes: f32| {
            let eye = Vec3::Z * 1.6;
            let camera = Camera::new(eye, eye + way, 60.).unwrap();
            for man in &mut others.all {
                man.place.x += goes;
                man.restless = 1.;
            }
            others.advance(&own.frame, &camera, &floor, 0.02)
        };
        look(Vec3::Y, 0.);
        let mut before = look(Vec3::NEG_Y, 2.);
        let mut fresh = vec![];
        for _ in 0..4 {
            let now = look(Vec3::Y, 0.);
            let moves = |(a, b): (&Frame, &Frame)| a.time != b.time;
            fresh.push(before.iter().zip(&now).filter(|it| moves(*it)).count());
            // Wherever they have gone, they are there at once.
            assert!(now.iter().take(10).all(|it| it.root.x > 1.9));
            before = now;
        }
        // Whoever stands near him never waits.
        assert_eq!(fresh, [5, 9, 11, 11]);
    }

    #[test]
    fn nobody_walks_through_him_and_unseen_he_costs_nothing() {
        let (floor, walk, mut others) = stage();
        let mut eye = floor.step(Vec3::new(0.05, -12., 0.), Vec3::ZERO);
        let own = (Locomotion::new(eye - Vec3::Z * EYE, 0.)).step(&walk, eye, 0., |_| 0.);
        let mut look = |way: Vec3| {
            let camera = Camera::new(eye, eye + way, 60.).unwrap();
            others.advance(&own.frame, &camera, &floor, 0.1)[0].time
        };
        let first = look(Vec3::NEG_Y);
        assert_eq!(look(Vec3::NEG_Y), first);
        assert!(look(Vec3::Y) > first);
        for _ in 0..1000 {
            eye = floor.step(eye, Vec3::Y * 0.02);
        }
        assert!((-0.6..-0.3).contains(&eye.y), "he got to {eye}");
    }
}
