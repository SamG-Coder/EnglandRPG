//! Camera-relative movement. The support point, skeleton and orbit lens
//! each have their own frame of reference. Only the first steers the player.
use super::{
    Footing, Renderer, chase,
    input::{Body, CameraKeys, turned},
};
use crate::{
    footing::EYE,
    people::{Frame, Hold, Locomotion, Motion, Walk},
    scene::{Camera, Scene},
};
use anyhow::{Context, Result, ensure};
use glam::{Vec2, Vec3};
use std::{f32::consts::PI, sync::Arc};

/// Metres a second of somebody who takes a few steps in a house, and how much
/// of it he gains and loses in a second.
const STROLL: f32 = 1.2;
const GAIN: f32 = 6.;
const BRAKE: f32 = 2.4;
/// He turns over the last bit of the way, in metres, and begins so much
/// earlier if he has to turn right round.
const TURNS: f32 = 0.45;
const ROUND: f32 = 0.4;
/// Seconds in which his view comes round to a seat, and how far down it looks
/// from there.
const ROUND_IN: f32 = 0.8;
const LEVEL: f32 = -0.07;
/// How hard a rope that runs out slows him down, and how fast it draws him
/// along for each metre that it is too short.
const DRAWS: f32 = 4.;
const DRAGS: f32 = 5.;

/// Somewhere he goes by himself, and the side he has to the front there.
/// Without one he only passes by.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(super) struct Way {
    pub to: Vec2,
    pub front: Option<Vec2>,
}

/// The rope in his hand. Its other end is here and goes on so fast, and he can
/// get so many metres away from it.
#[derive(Clone, Copy, Debug)]
pub(super) struct Tether {
    pub at: Vec2,
    pub goes: Vec2,
    pub most: f32,
}

/// Something has him on its back or sets him down beside it: where his eyes
/// would be if he stood there, and which way he is turned, in radians from
/// the south to the left of it.
#[derive(Clone, Copy, Debug)]
pub(super) struct Carried {
    pub eye: Vec3,
    pub yaw: f32,
    /// He sits before a load.
    pub seat: Option<Seat>,
}

/// A seat before a load, so that the lens has to stay above that. On his way up
/// to it his view comes round to where the seat looks, and on his way down to
/// what he climbs down from.
#[derive(Clone, Copy, Debug)]
pub(super) struct Seat {
    pub ahead: Vec2,
    pub comes_round: bool,
    /// How far it has turned since the last picture, in radians. Whoever sits
    /// there turns with it.
    pub turns: f32,
}

impl Seat {
    /// The view after so many seconds.
    pub fn looks(self, forward: Vec3, dt: f32) -> Vec3 {
        let way = forward.truncate().normalize_or(self.ahead);
        let mut way = Vec2::from_angle(self.turns).rotate(way);
        let mut steep = forward.z;
        if self.comes_round {
            let off = way.perp_dot(self.ahead).atan2(way.dot(self.ahead));
            let share = 1. - (-dt / ROUND_IN).exp();
            way = Vec2::from_angle(off * share).rotate(way);
            steep += (LEVEL - steep) * share;
        }
        // The more he looks ahead the more of the load is before the lens.
        let most = LEVEL + 0.35 * (1. - way.dot(self.ahead)).clamp(0., 1.);
        let steep = steep.min(most);
        (way * (1. - steep * steep).sqrt()).extend(steep)
    }
}

pub(super) struct Player {
    walk: Arc<Walk>,
    gait: Locomotion,
    camera: chase::Chase,
    velocity: Vec3,
    eye: Vec3,
}

fn feet(eye: Vec3) -> Vec3 {
    eye - Vec3::Z * EYE
}

/// Presets aim the first-person eye at objects as close as the workbench.
/// Moving the lens back along that steep ray would push it into the roof.
/// Preserve the position and bearing, then frame the whole person again.
pub(super) fn cut(renderer: &mut Renderer, player: &mut Option<Player>, mut view: Camera) {
    if let Some(player) = player {
        view = chase::control(view.eye, view.forward);
        player.relocate(view);
    }
    renderer.camera = view;
    renderer.cut();
}

impl Player {
    pub fn prepare(scene: &Scene, floor: &mut Footing) -> Result<(Self, Camera)> {
        let actor = scene
            .actors
            .first()
            .context("fit an animated resident with --walk first")?;
        // Use the authored player start. The resident placement belongs to
        // the stand-alone animation preview, which can be on another path.
        let origin = scene.camera.eye;
        ensure!(
            floor.clear(origin.truncate()),
            "resident spawn is obstructed"
        );
        floor.prepare_camera(scene);
        let eye = floor.step(origin, Vec3::ZERO);
        let facing = scene.camera.forward;
        let control = chase::control(eye, facing);
        Ok((Self::standing(actor.walk.clone(), control), control))
    }

    /// How he walks, with the measures of his body.
    pub fn body(&self) -> Arc<Walk> {
        self.walk.clone()
    }

    pub fn standing(walk: Arc<Walk>, control: Camera) -> Self {
        let f = control.forward;
        Self {
            walk,
            gait: Locomotion::new(feet(control.eye), f.x.atan2(-f.y)),
            camera: chase::Chase::default(),
            velocity: Vec3::ZERO,
            eye: control.eye,
        }
    }

    pub fn eye(&self) -> Vec3 {
        self.eye
    }

    /// He goes on in a place whose measures lie so far from these.
    pub fn shift(&mut self, by: Vec3) {
        self.eye += by;
        self.gait.shift(by);
        self.camera.shift(by);
    }

    pub fn man(&self) -> &Walk {
        &self.walk
    }

    pub fn facing(&self) -> Vec2 {
        self.gait.facing()
    }

    pub fn velocity(&self) -> Vec3 {
        self.velocity
    }

    /// The water carries him on. His feet would go along under him, turned to
    /// the same side, so that he can stand up at any time.
    pub fn drifts(
        &mut self,
        floor: &Footing,
        eye: Vec3,
        velocity: Vec3,
        facing: Vec2,
        dt: f32,
    ) -> Vec3 {
        self.gait.calm(false);
        self.gait.head(None);
        self.gait.regard(Some(facing));
        let next = floor.step(eye, velocity * dt);
        self.velocity = velocity;
        next
    }

    pub fn zoom(&mut self, steps: f32) {
        self.camera.zoom(steps);
    }

    /// A blow throws the lens round a little.
    pub fn throw(&mut self, way: Vec3, looks: Vec3, force: f32) {
        self.camera.throw(way, looks, force);
    }

    /// Fit an opponent into the view beside the man himself.
    pub fn frame_pair(&mut self, proximity: f32, dt: f32) {
        self.camera.frame_pair(proximity, dt);
    }

    /// Behind his fists his left foot goes first, behind a sword the right one.
    pub fn lead(&mut self, fists: bool) {
        self.gait.lead(fists);
    }

    pub fn face(&mut self, forward: Vec3) {
        self.gait.calm(false);
        self.gait.face(forward.truncate());
    }

    /// For a stroke he sets his right foot so many metres farther ahead.
    pub fn lunge(&mut self, far: f32) {
        self.gait.lunge(far);
    }

    /// Go where the keys lead him, without a front to keep. While he stands he
    /// turns to this side, if he is given one.
    pub fn relax(&mut self, side: Option<Vec3>) {
        self.gait.calm(false);
        self.gait.regard(side.map(Vec3::truncate));
    }

    /// Go somewhere by himself. Returns where his eyes are then.
    pub fn go(&mut self, way: Way, floor: &Footing, eye: Vec3, dt: f32) -> Vec3 {
        let left = way.to - eye.truncate();
        let far = left.length();
        self.gait.calm(true);
        let facing = self.gait.facing();
        let turns = |front: &Vec2| far < TURNS + ROUND * facing.angle_to(*front).abs() / PI;
        self.gait.regard(way.front.filter(turns));
        if dt == 0. || far < 1e-5 {
            self.stop();
            return eye;
        }
        self.gait.head(Some(left));
        let stop = way
            .front
            .map_or(f32::INFINITY, |_| (2. * BRAKE * far).sqrt());
        // Over the last bit he steps aside or back if he has to.
        let most = if self.gait.is_free() {
            STROLL * turned(self.gait.facing().angle_to(left))
        } else {
            STROLL
        };
        let speed = self.velocity.length() + GAIN * dt;
        let step = speed.min(most).min(stop) * dt;
        let next = floor.step(eye, (left * (step / far).min(1.)).extend(0.));
        self.velocity = ((next - eye).with_z(0.) / dt).clamp_length_max(speed);
        next
    }

    /// A step with a rope in his hand. He feels its end in time to stop there,
    /// may always come nearer, and has to where the horse draws him.
    /// The second is by how much that has changed his speed.
    pub fn held(
        &mut self,
        floor: &Footing,
        step: [Vec3; 2],
        rope: Tether,
        dt: f32,
    ) -> (Vec3, Vec2) {
        let [from, to] = step;
        let [was, way] = [from, to].map(|p| p.truncate() - rope.at);
        let (was, far) = (was.length(), way.length());
        let out = way / far.max(1e-6);
        let left = rope.most - was;
        let goes = rope.goes.dot(out);
        let fast = if left > 0. {
            (goes + (2. * DRAWS * left).sqrt()).max(0.)
        } else {
            goes + DRAGS * left
        };
        let most = was + fast * dt;
        if far <= most || dt <= 0. {
            return (to, Vec2::ZERO);
        }
        let draws = self.velocity.truncate().dot(out) - fast;
        self.velocity -= (out * draws.max(0.)).extend(0.);
        let place = rope.at + out * most - from.truncate();
        let pull = out * ((most - far) / dt);
        (floor.step(from, place.extend(0.)), pull)
    }

    /// Both hands are at a load on this side of him, if there is one.
    pub fn front(&mut self, along: Option<Vec2>) {
        self.gait.front(along);
    }

    /// Put his hands to the load.
    pub fn carry(&self, frame: &mut Frame, hold: Option<Hold>) {
        if let Some(hold) = hold {
            self.walk.carry(frame, hold);
        }
    }

    pub fn stop(&mut self) {
        self.velocity = Vec3::ZERO;
        self.gait.head(None);
    }

    /// A viewpoint change is a cut, not a stride between the two places.
    fn relocate(&mut self, control: Camera) {
        self.stop();
        self.eye = control.eye;
        let f = control.forward;
        self.gait.reset(feet(self.eye), f.x.atan2(-f.y));
        self.camera.cut();
    }

    /// He has got up here and is turned that way.
    pub fn stands_up(&mut self, eye: Vec3, yaw: f32, floor: &Footing) {
        self.stop();
        self.eye = eye;
        self.gait
            .rises(&self.walk, feet(eye), yaw, |p| floor.ground_height(p));
    }

    /// He is there without a step of his own.
    pub fn carried(&mut self, at: Carried, floor: &Footing) {
        self.stop();
        self.eye = at.eye;
        let ground = |p| floor.ground_height(p);
        self.gait.carried(&self.walk, feet(at.eye), at.yaw, ground);
    }

    /// How far he is up on a horse, from nothing to one. The lens goes back so
    /// that both of them are in the picture.
    pub fn rides(&mut self, share: f32) {
        self.camera.rides = share;
    }

    pub fn walk(
        &mut self,
        keys: &CameraKeys,
        floor: &Footing,
        control: Camera,
        dt: f32,
    ) -> (Vec3, bool) {
        if dt == 0. || self.eye.distance_squared(control.eye) > 0.64 {
            self.stop();
        }
        self.gait.head(keys.way(control.forward));
        let body = Body {
            facing: self.gait.is_free().then(|| self.gait.facing()),
            velocity: &mut self.velocity,
        };
        keys.walk_from(floor, control, dt, Some(body))
    }

    /// Step both feet towards the place the world admitted. A free-flight
    /// inspection gives none and leaves the man where he is.
    pub fn stride(&mut self, eye: Option<Vec3>, floor: &Footing, dt: f32) -> Motion {
        match eye {
            Some(eye) => self.eye = eye,
            None => self.stop(),
        }
        self.gait
            .step(&self.walk, feet(self.eye), dt, |p| floor.ground_height(p))
    }

    /// Follow him with the lens. Only the display depends on this.
    pub fn follow(&mut self, control: Camera, floor: &Footing, dt: f32, aspect: f32) -> Camera {
        let lens = self.camera.follow(
            control,
            dt,
            aspect,
            |pivot, end, radius| floor.camera_distance(pivot, end, radius),
            |pivot, end| floor.view_distance(pivot, end),
        );
        Camera {
            eye: floor.over_water(lens.eye),
            ..lens
        }
    }
}
