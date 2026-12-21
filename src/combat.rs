//! Opt-in two-person encounter in the live Village. Input, collision and
//! presentation all use the same posed blade and the same fitted actors.
//! Time only advances in whole steps. Displays blend two of them.
mod anatomy;
mod arm;
mod blood;
mod clash;
mod impact;
pub(crate) use blood::Marks;
mod opponent;
mod response;
mod settings;
pub(crate) use settings::Settings;
mod stroke;
mod support;
mod sword;
#[cfg(test)]
pub(crate) mod tests;
mod wound;
use sword::Sword;

use crate::{
    footing::Footing,
    motion::{Kind, Pose},
    people::{Fall, Frame, Rigid, Walk, WeaponArm},
    scene::Scene,
};
use anatomy::Anatomy;
use anyhow::{Result, ensure};
use glam::{Mat4, Quat, Vec2, Vec3};
use response::{Response, State};
use std::{path::Path, sync::Arc};
use stroke::{Sample, Stroke};

pub(crate) const DROPS: usize = 40;
/// Steps per second for both men. The blade divides each one further.
pub(crate) const RATE: u32 = 120;
pub(crate) const STEP: f32 = 1. / RATE as f32;
/// Unused weapons and droplets wait far below the ground.
const STOWED: Rigid = Rigid {
    rotation: Quat::IDENTITY,
    offset: Vec3::new(0., 0., -16.),
};

#[derive(Clone, Copy)]
struct Blade {
    base: Vec3,
    tip: Vec3,
    edge: Vec3,
}
impl Blade {
    fn at(matrix: Mat4) -> Self {
        // Guard and point measured from the grip in the IX.13 fixture.
        Self {
            base: matrix.transform_point3(Vec3::Z * 0.051),
            tip: matrix.transform_point3(Vec3::Z * 0.746),
            edge: matrix.x_axis.truncate(),
        }
    }

    fn local(self, inverse: Mat4) -> Self {
        Self {
            base: inverse.transform_point3(self.base),
            tip: inverse.transform_point3(self.tip),
            edge: inverse.transform_vector3(self.edge),
        }
    }

    fn blocked(self, floor: &Footing) -> bool {
        floor.camera_distance(self.base, self.tip, 0.009) < self.base.distance(self.tip) - 0.001
    }
}

struct Fighter {
    walk: Arc<Walk>,
    anatomy: Anatomy,
    stroke: Stroke,
    arm: WeaponArm,
    response: Response,
    sword: Sword,
    grip: f32,
    traction: f32,
    legs: [f32; 2],
    support: support::Balance,
    muscles: arm::Arm,
    last: Option<Frame>,
    fall: Option<Fall>,
    /// Cuts through skin, oldest first. Appearance and bleeding read these.
    wounds: Vec<wound::Wound>,
    contacts: u32,
    separated: [f32; 2],
    parries: u32,
    swings: u32,
}

impl Fighter {
    fn load(walk: Arc<Walk>, path: &Path) -> Result<Self> {
        let anatomy = Anatomy::load(path, &walk)?;
        Ok(Self::new(walk, anatomy))
    }

    fn new(walk: Arc<Walk>, anatomy: Anatomy) -> Self {
        Self {
            walk,
            anatomy,
            response: Response::default(),
            stroke: Stroke::default(),
            arm: WeaponArm::default(),
            sword: Sword::default(),
            grip: 1.,
            legs: [1.; 2],
            traction: 1.,
            support: Default::default(),
            muscles: arm::Arm::new(1.),
            last: None,
            fall: None,
            wounds: Vec::with_capacity(wound::WOUNDS),
            contacts: 0,
            separated: [1.; 2],
            parries: 0,
            swings: 0,
        }
    }

    fn reset(&mut self) {
        self.stroke = Stroke::default();
        self.arm = WeaponArm::default();
        self.response = Response::default();
        self.sword = Sword::default();
        self.support = Default::default();
        self.last = None;
        self.fall = None;
        self.wounds.clear();
        self.muscles = arm::Arm::new(self.grip);
        self.contacts = 0;
        self.separated = [1.; 2];
        self.parries = 0;
        self.swings = 0;
    }

    fn travel(&mut self, floor: &Footing, from: Vec3, goal: Vec2, dt: f32) -> Vec3 {
        let Some(frame) = &self.last else {
            return from;
        };
        if self.response.down() || dt <= 0. {
            return from;
        }
        let surface = support::Surface {
            floor,
            sword: &self.sword,
            grip: 0.79 * self.traction,
            legs: self.legs.map(|s| s * self.response.capacity()),
        };
        self.support
            .travel(self.walk.stance(frame), surface, from, goal, dt)
    }

    fn advance(&mut self, frame: &mut Frame, dt: f32, floor: &Footing) -> Sample {
        self.response.advance(dt);
        if !self.response.down() && self.support.failed() {
            self.response.state = State::Fallen;
            self.response.impact = self.support.velocity().extend(-0.07);
        }
        let mut sample = self.stroke.advance(dt, self.response.capacity());
        if sample.started {
            self.swings += 1;
        }
        if self.response.down() {
            let fall = self.fall.get_or_insert_with(|| {
                Fall::new(
                    &self.walk,
                    self.last.as_ref().unwrap_or(frame),
                    self.response.impact,
                )
            });
            *frame = fall.advance(dt, &|p| floor.ground_height(p));
            self.sword.advance(None, dt, floor);
        } else {
            self.support.apply(&self.walk, frame);
            let mut pose = sample.pose;
            self.response
                .react(&mut pose, frame.facing.unwrap_or(Quat::IDENTITY));
            let demand = if self.sword.held() { self.grip } else { 0. };
            let strength = self.response.capacity() * (1. - 0.21 * self.stroke.fatigue);
            self.muscles.hand.advance(demand * strength, dt);
            let target =
                self.walk
                    .prepare_weapon(frame, pose, &mut self.arm, dt, self.muscles.hand.closure);
            self.sword.advance(
                Some(arm::Drive {
                    target: &target,
                    arm: &mut self.muscles,
                    strength,
                }),
                dt,
                floor,
            );
            self.walk.finish_weapon(frame, &target, self.muscles.angle);
        }
        if !self.sword.held() || self.response.down() {
            sample.effort = 0.;
            sample.covering = false;
        }
        sample
    }
}

/// The visible state after one step.
#[derive(Clone)]
pub(crate) struct Moment {
    pub frames: [Frame; 2],
    swords: [Rigid; 2],
}

impl Moment {
    pub(crate) fn between(&self, end: &Self, t: f32) -> Self {
        Self {
            frames: std::array::from_fn(|i| self.frames[i].between(&end.frames[i], t)),
            swords: std::array::from_fn(|i| self.swords[i].between(end.swords[i], t)),
        }
    }
}

pub(crate) struct Duel {
    fighters: [Fighter; 2],
    settings: [Settings; 2],
    rival: opponent::Opponent,
    slots: [Vec<usize>; 2],
    drops: Vec<usize>,
    effects: blood::Effects,
    steps: u32,
    cue: (&'static str, f32),
    history: std::collections::VecDeque<serde_json::Value>,
}

impl Duel {
    pub(crate) fn new(
        scene: &Scene,
        paths: [&Path; 2],
        floor: &Footing,
        eye: Vec3,
        forward: Vec3,
        settings: Settings,
    ) -> Result<Self> {
        ensure!(
            scene.actors.len() == 2,
            "combat requires two fitted characters"
        );
        let mut slots: [Vec<usize>; 2] = Default::default();
        let mut drops = vec![0; DROPS];
        for (i, part) in scene.parts.iter().enumerate() {
            match part.kind {
                Kind::Equipment => slots[part.actor].push(i),
                Kind::Droplet => drops[part.actor] = i,
                _ => {}
            }
        }
        ensure!(
            slots.iter().all(|s| s.len() == 2) && !drops.contains(&0),
            "incomplete sword rig"
        );
        let load = |i: usize| Fighter::load(scene.actors[i].walk.clone(), paths[i]);
        let mut fighters = [load(0)?, load(1)?];
        let settings = [settings, Settings::default()];
        for (s, f) in settings.into_iter().zip(&mut fighters) {
            s.ready(f);
        }
        Ok(Self {
            fighters,
            settings,
            rival: opponent::Opponent::new(eye, forward, floor)?,
            slots,
            drops,
            effects: Default::default(),
            steps: 0,
            cue: ("", 0.),
            history: Default::default(),
        })
    }

    pub(crate) fn reset(&mut self, eye: Vec3, forward: Vec3, floor: &Footing) -> Result<()> {
        self.rival = opponent::Opponent::new(eye, forward, floor)?;
        for (s, f) in self.settings.into_iter().zip(&mut self.fighters) {
            f.reset();
            s.ready(f);
        }
        self.steps = 0;
        self.cue = ("", 0.);
        self.history.clear();
        self.effects = Default::default();
        Ok(())
    }

    /// Seconds since both men took their places.
    fn time(&self) -> f32 {
        self.steps as f32 * STEP
    }

    pub(crate) fn aiming(&self) -> bool {
        self.fighters[0].stroke.aiming()
    }

    /// A press now would start to draw the sword back.
    pub(crate) fn ready(&self) -> bool {
        let player = &self.fighters[0];
        !player.response.down() && player.sword.held() && player.stroke.ready()
    }

    pub(crate) fn press(&mut self, down: bool) {
        let player = &mut self.fighters[0];
        if !player.response.down() && player.sword.held() {
            if down {
                player.stroke.begin();
            } else {
                player.stroke.release();
            }
        }
    }

    pub(crate) fn drag(&mut self, motion: Vec2) -> bool {
        self.fighters[0].stroke.drag(motion)
    }

    pub(crate) fn cover(&mut self, active: bool) {
        self.fighters[0].stroke.cover(active);
    }

    pub(crate) fn cancel(&mut self) {
        self.fighters[0].stroke.cancel_input();
    }

    pub(crate) fn framing(&self, eye: Vec3, forward: Vec3) -> f32 {
        let d = (self.rival.eye - eye).truncate();
        let side = d
            .normalize_or_zero()
            .dot(forward.truncate().normalize_or_zero());
        let subject = ((side - 0.29) / 0.48).clamp(0., 1.);
        subject * ((4.35 - d.length()) / 1.85).clamp(0., 1.)
    }

    pub(crate) fn down(&self) -> bool {
        self.fighters[0].response.down()
    }

    pub(crate) fn constrain(&mut self, floor: &Footing, from: Vec3, next: Vec3, dt: f32) -> Vec3 {
        if self.down() || dt <= 0. {
            return from;
        }
        let mut step = next - from;
        let f = &self.fighters[0];
        if f.stroke.aiming() || f.stroke.attacking() {
            step *= 0.64;
        }
        step *= f.response.capacity();
        let delta = (from + step - self.rival.eye).truncate();
        if delta.length_squared() < 0.565 * 0.565 && !self.fighters[1].response.down() {
            step += (delta.normalize_or(Vec2::X) * (0.565 - delta.length())).extend(0.);
        }
        self.fighters[0].travel(
            floor,
            from,
            (step.truncate() / dt).clamp_length_max(5.8),
            dt,
        )
    }

    pub(crate) fn hint(&self) -> &'static str {
        if self.down() {
            return "You fell     /     R   Restart";
        }
        match self.fighters[1].response.state {
            State::BledOut => return "Opponent bled out     /     R   Restart",
            State::Fallen | State::Catastrophic => return "Opponent fell     /     R   Restart",
            State::Standing => {}
        }
        if !self.fighters[0].sword.held() {
            return "Grip lost     /     R   Restart";
        }
        if self.cue.1 > 0. {
            return self.cue.0;
        }
        if self.fighters[0].response.flow > 0.01 {
            return "Bleeding";
        }
        if self.time() < 6. && !self.aiming() {
            return "Hold left mouse and drag to swing     /     Right mouse to guard";
        }
        ""
    }

    /// `behind` is how long before the latest step the display looks.
    pub(crate) fn apply(&self, pose: &mut Pose, moment: &Moment, behind: f32) {
        for (sword, slots) in moment.swords.iter().zip(&self.slots) {
            for i in slots {
                pose.transforms[*i] = sword.matrix();
            }
        }
        self.effects.apply(pose, &self.drops, behind);
    }

    pub(crate) fn moment(&self) -> Moment {
        Moment {
            frames: self
                .fighters
                .each_ref()
                .map(|f| f.last.clone().expect("take places before drawing")),
            swords: self.fighters.each_ref().map(|f| f.sword.placement()),
        }
    }

    /// Advance both men by one step, or by nothing to take their places.
    /// `player` and `eye` already belong to the end of this step.
    pub(crate) fn step(&mut self, floor: &Footing, player: Frame, eye: Vec3, dt: f32) {
        debug_assert!(dt == 0. || dt == STEP);
        if dt > 0. {
            self.steps += 1;
        }
        self.cue.1 = (self.cue.1 - dt).max(0.);
        let enemy = self.rival.advance(&mut self.fighters, eye, floor, dt);
        let mut frames = [player, enemy];
        let before = self.fighters.each_ref().map(|f| f.sword.blade());
        let held = self.fighters.each_ref().map(|f| f.sword.held());
        let samples: [Sample; 2] =
            std::array::from_fn(|i| self.fighters[i].advance(&mut frames[i], dt, floor));
        if dt > 0. {
            for (i, was_held) in held.into_iter().enumerate() {
                if was_held && !self.fighters[i].sword.held() {
                    self.record(
                        serde_json::json!({"kind":"release","time":self.time(),"by":i,
                    "grip":self.fighters[i].sword.gauge}),
                    );
                    self.fighters[i].stroke.cancel_input();
                }
            }
            self.resolve(before, &frames, &samples, floor, dt);
            let flow = self.fighters.each_ref().map(|f| {
                f.response.flow
                    * if f.response.down() {
                        (1. - f.response.lost) * 0.3
                    } else {
                        1.
                    }
            });
            self.effects.advance(&frames, flow, dt, floor);
        }
        for (f, frame) in self.fighters.iter_mut().zip(frames) {
            f.last = Some(frame);
        }
    }

    /// Lossless pose input for repeatable garment and reach diagnostics.
    pub(crate) fn export_poses(&self, output: &mut impl std::io::Write) -> Result<()> {
        let poses = self.fighters.each_ref().map(|f| {
            let frame = f.last.as_ref().expect("record after draw");
            let joints: Vec<_> = frame
                .joints
                .iter()
                .map(|j| {
                    let [x, y, z, w] = j.rotation.to_array();
                    [x, y, z, w, j.offset.x, j.offset.y, j.offset.z]
                })
                .collect();
            serde_json::json!({"time":frame.time,"root":frame.root.to_array(),
                "facing":frame.facing.unwrap_or(Quat::IDENTITY).to_array(), "joints":joints,
                "hilt": f.sword.transform().to_cols_array(), "grip":f.sword.gauge,"arm":f.muscles,"support":f.support.gauge})
        });
        serde_json::to_writer(&mut *output, &poses)?;
        writeln!(output)?;
        Ok(())
    }

    pub(crate) fn report(&self) -> serde_json::Value {
        serde_json::json!({"settings":self.settings[0],"opponent_settings":self.settings[1],"effects":self.effects.report(),"muscles":arm::muscle_names(),"events":self.history,"time":self.time(),
        "actors":self.fighters.each_ref().map(|f| serde_json::json!({
            "support":f.support.gauge,"grip":f.sword.gauge,"state": format!("{:?}", f.response.state), "loss":f.response.lost,
            "shock":f.response.shock, "wounds": f.response.wounds, "rate": f.response.flow,
            "parries": f.parries, "swings": f.swings, "contacts": f.contacts,
            "cuts": f.wounds.iter().map(wound::Wound::report).collect::<Vec<_>>()
        }))})
    }
}
