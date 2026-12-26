//! Somebody who walks about alone and looks out of his own eyes has no body
//! that one could see, but the water of an open place (`Site::open`) carries
//! him like anybody else (`swim`), and it answers him with the same waves, drops
//! and sounds. He has no clothes that get heavy, and nobody is there who could
//! miss him, so he gets tired but does not drown.
use super::{
    Footing,
    input::CameraKeys,
    living::{objects::Objects, swim::Surface},
    swim::{Floats, Swimmer},
};
use crate::{
    motion::Pose,
    scene::{Camera, Scene},
    sound::Strike,
};
use glam::{Vec2, Vec3};

/// He always keeps so much of his breath.
const LEFT: f32 = 0.3;
/// Metres from one step to the next, and how fast he goes with whole strides.
const PACE: f32 = 0.72;
const STRIDES: f32 = 1.2;
/// How much slower he goes for each metre up and down over a metre of ground.
/// What is less steep than a street does not count.
const CLIMBS: [f32; 2] = [1.1, 0.6];
const EVEN: f32 = 0.12;
/// Metres before him over which he feels the slope, and seconds until he does.
const AHEAD: f32 = 0.7;
const FEELS: f32 = 0.25;
/// The lens settles in about so many seconds when he begins to swim.
const SETTLES: f32 = 0.35;

const DEEP: &str = "You cannot stand here     /     W   Swim     S   Stay where you are";

/// Where he looks and how fast he goes, since he has no feet to ask.
#[derive(Default)]
struct Own {
    facing: Vec2,
    velocity: Vec3,
}

impl Floats for Own {
    fn facing(&self) -> Vec2 {
        self.facing
    }
    fn velocity(&self) -> Vec3 {
        self.velocity
    }
    fn drifts(&mut self, floor: &Footing, eye: Vec3, by: Vec3, _: Vec2, dt: f32) -> Vec3 {
        self.velocity = by;
        floor.step(eye, by * dt)
    }
}

pub(super) struct Wader {
    swim: Swimmer,
    own: Own,
    surface: Surface,
    objects: Objects,
    /// Where he is in his steps, and how much of a stride he makes.
    paces: [f32; 2],
    /// Which share of his pace the slope leaves him.
    climbs: f32,
    /// How far the lens goes along with his strokes.
    rises: f32,
    told: bool,
}

impl Wader {
    /// Where the place lets him, the ground has to know the water.
    pub fn new(scene: &Scene, floor: &mut Footing) -> Option<Self> {
        let site = scene.site.as_ref()?;
        if !site.open || site.pond.is_none() {
            return None;
        }
        floor.prepare_water(scene);
        floor.wades = true;
        Some(Self::among(Objects::new(scene)))
    }

    fn among(objects: Objects) -> Self {
        Self {
            swim: Swimmer::default(),
            own: Own::default(),
            surface: Surface::default(),
            objects,
            paces: [0.; 2],
            climbs: 1.,
            rises: 0.,
            told: false,
        }
    }

    /// He is somewhere else at once, or flies.
    pub fn anew(&mut self) {
        self.swim.anew();
        self.own.velocity = Vec3::ZERO;
    }

    /// One step on the ground or in the water. Returns where his eyes are then,
    /// and whether they have come down from somewhere.
    pub fn goes(
        &mut self,
        keys: &mut CameraKeys,
        floor: &Footing,
        mut view: Camera,
        dt: f32,
    ) -> (Vec3, bool) {
        // His way is found on the ground, and on the bed of the water.
        view.eye = self.swim.lowers(view.eye);
        self.own.facing = view.forward.truncate().normalize_or(self.own.facing);
        let from = view.eye;
        let (to, landed) = if self.swim.floats() {
            let sight = [from, view.forward];
            (self.swim.goes(&mut self.own, keys, floor, sight, dt), false)
        } else {
            let depth = floor.depth(from.truncate());
            let steep = self.steep(keys, floor, view);
            self.climbs += (steep - self.climbs) * (1. - (-dt / FEELS).exp());
            let mut share = self.climbs;
            if depth > 0. {
                let reeds = floor.reeds(from.truncate());
                share = share.min(self.swim.slows(depth, reeds, keys.pace()));
            }
            keys.wades(share);
            let (to, landed) = keys.walk(floor, view, dt);
            if dt > 0. {
                self.own.velocity = (to - from).with_z(0.) / dt;
            }
            (to, landed)
        };
        let to = self.swim.stays_dry(floor, [from, to]);
        self.swim.step(floor, &self.own, to, dt);
        self.swim.breath = self.swim.breath.max(LEFT);
        let went = (to - from).truncate().length();
        self.paces[0] = (self.paces[0] + went / PACE).rem_euclid(2.);
        if dt > 0. {
            let goal = (went / dt / STRIDES).min(1.);
            self.paces[1] += (goal - self.paces[1]) * (1. - (-6. * dt).exp());
        }
        (self.swim.lifts(to), landed)
    }

    /// Which share of his pace he keeps the way he wants to go.
    fn steep(&self, keys: &CameraKeys, floor: &Footing, view: Camera) -> f32 {
        let at = view.eye.truncate();
        let Some(way) = keys.way(view.forward) else {
            return 1.;
        };
        let rise = (floor.ground_height(at + AHEAD * way) - floor.ground_height(at)) / AHEAD;
        let [up, down] = CLIMBS;
        let slow = if rise > 0. { up } else { down };
        1. / (1. + slow * (rise.abs() - EVEN).max(0.))
    }

    /// The water answers him. Returns the lens, which goes up and down with his
    /// strokes, and what he is told once.
    pub fn stirs(
        &mut self,
        floor: &Footing,
        view: Camera,
        dt: f32,
    ) -> (Camera, Option<&'static str>) {
        let how = *self.swim.how();
        self.rises += (how.rises() - self.rises) * (1. - (-dt / SETTLES).exp());
        let lens = Camera {
            eye: view.eye + self.rises * Vec3::Z,
            ..view
        };
        let parts = how.outline(lens.eye, view.forward, self.paces);
        if let Some(level) = self.surface.stirs(floor, lens.eye, parts, &self.swim, dt) {
            self.surface.settles(floor, lens.eye, level, dt);
        }
        let deep = self.swim.floats() && !std::mem::replace(&mut self.told, true);
        self.told &= how.depth > 0. || deep;
        (lens, deep.then_some(DEEP))
    }

    /// His feet make no sound on the ground.
    pub fn wades(&self) -> bool {
        self.surface.wet
    }

    pub fn heard(&mut self, ears: Camera) -> Option<Strike> {
        self.surface.heard(ears)
    }

    pub fn show(&mut self, pose: &mut Pose) {
        pose.ripples.clone_from(&self.surface.ripples);
        self.surface.show(&mut self.objects);
        self.objects.show(pose);
    }
}

#[cfg(test)]
mod tests;
