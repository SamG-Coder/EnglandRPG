//! People who only live there. Each has a place and a side that he faces on
//! his own. Whoever comes near gets a look, and he turns round to somebody
//! who stays. While nobody can see him move he keeps still, and a pose that
//! has not changed costs the card nothing.
use super::*;
use crate::{
    footing::{EYE, Obstacle},
    people::{Frame, Locomotion, Walk},
};
use glam::Vec2;
use std::sync::Arc;

/// Metres within which he notices somebody, and within which he turns to him.
const NOTICE: f32 = 6.5;
const NEAR: f32 = 3.;
/// How far to one side somebody can stand before he turns, in radians, and
/// for how many seconds. He turns back when he has been alone for a while.
const ASIDE: f32 = 0.85;
const SOON: f32 = 0.4;
const ALONE: f32 = 3.;
/// Beyond this distance his breath is finer than the picture.
const FAR: f32 = 28.;
/// Half the depth and the width that he takes up on the ground.
const HALF: Vec2 = Vec2::new(0.15, 0.24);
/// The solid of somebody without a place.
const NOWHERE: Obstacle = Obstacle {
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
    /// Seconds that somebody near has been too far aside, or away.
    aside: f32,
    alone: f32,
    turned: bool,
}

/// They stand for solids of the footing, after the leaves of the gate.
pub(super) struct Neighbours {
    player: Arc<Walk>,
    all: Vec<Neighbour>,
    first: usize,
}

impl Neighbour {
    fn solid(&self) -> Obstacle {
        Obstacle {
            centre: self.place.truncate(),
            along: self.side,
            half: HALF,
        }
    }

    /// Whether anybody can see him breathe.
    fn seen(&self, camera: &scene::Camera) -> bool {
        let way = self.place + Vec3::Z - camera.eye;
        let far = way.length();
        far < 4. || far < FAR && way.dot(camera.forward) > 0.55 * far
    }

    fn advance(&mut self, eyes: Vec3, floor: &Footing, dt: f32) -> Frame {
        let way = (eyes - self.place).truncate();
        let far = way.length();
        let front = (self.frame.as_ref().and_then(|f| f.facing))
            .map_or(self.side, |q| (q * Vec3::NEG_Y).truncate());
        self.gait.heed((far < NOTICE).then_some(eyes));
        if far < NEAR {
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
                aside: 0.,
                alone: 0.,
                turned: false,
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
        it.gait.reset(it.place, it.side.x.atan2(-it.side.y));
        [it.aside, it.alone] = [0.; 2];
        it.turned = false;
        it.frame = None;
        floor.moving[slot] = it.solid();
        Ok(())
    }

    /// Their poses for this picture, beside the player in his.
    pub fn advance(
        &mut self,
        player: &Frame,
        camera: &scene::Camera,
        floor: &Footing,
        dt: f32,
    ) -> Vec<Frame> {
        let eyes = self.player.marks(player)[0];
        let go_on = |it: &mut Neighbour| {
            if let Some(frame) = it.frame.as_ref().filter(|_| !it.seen(camera)) {
                return frame.clone();
            }
            let frame = it.advance(eyes, floor, dt);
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
