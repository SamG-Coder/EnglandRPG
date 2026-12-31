//! The encounter keeps its own time. Both men, their feet, muscles, blades
//! and wounds advance together, 120 steps a second. Every key, press and
//! drag takes effect on the first step after it happened. A display can
//! then look at any moment, at any rate, without changing the fight.
use super::{
    Footing,
    chase::{self, Gaze},
    input::{Act, Input, Reins, turn},
    player::{Carried, Player, Tether, Way},
    swim::Swimmer,
};
use crate::{
    bread::{Errand, Load},
    combat::{Duel, Mark, Moment, RATE, STEP, Shock, Stand},
    gate::Gate,
    motion::Pose,
    people::{Frame, Rigid},
    scene::Camera,
};
use anyhow::Result;
use glam::{Vec2, Vec3};
use std::{
    collections::VecDeque,
    time::{Duration, Instant},
};
use winit::{event::ElementState, keyboard::KeyCode};

#[cfg(test)]
mod tests;

/// Rounding left over from summing display intervals, in steps.
const SLACK: f64 = 1e-3;
/// As a blow lands the fight all but stops for a moment, so that he sees and
/// feels it: seconds for the lightest and for the hardest one, how much of that
/// where blade meets blade, and how fast it goes on meanwhile.
const STOPS: [f32; 2] = [0.035, 0.095];
const STEEL: f32 = 0.7;
const CRAWLS: f64 = 0.08;

/// The time of the fight against that of the wall. A blow holds it up from the
/// end of the step in which it lands, so every display shows the same fight.
#[derive(Clone, Copy, Default)]
struct Clock {
    /// Seconds on the wall since he began.
    real: f64,
    /// A moment on the wall and in the fight from which on they are known.
    since: [f64; 2],
    /// From when to when on the wall the last blow holds the fight up.
    halt: [f64; 2],
}

impl Clock {
    /// How far the fight is at this moment on the wall.
    fn fight(&self, real: f64) -> f64 {
        let [from, until] = self.halt;
        let slow = (real.min(until) - from).max(0.);
        self.since[1] + real - self.since[0] - slow * (1. - CRAWLS)
    }

    /// When on the wall the fight comes to this moment, at the earliest where
    /// the times are known from.
    fn real(&self, fight: f64) -> f64 {
        let [from, until] = self.halt;
        let left = fight - self.since[1];
        let free = from - self.since[0];
        let slow = (until - from) * CRAWLS;
        if left <= free {
            self.since[0] + left
        } else if left <= free + slow {
            from + (left - free) / CRAWLS
        } else {
            until + left - free - slow
        }
    }

    /// A blow lands at this moment of the fight and holds it up for so long.
    fn holds_up(&mut self, fight: f64, long: f64) {
        let from = self.real(fight);
        if from < self.halt[1] {
            self.halt[1] = self.halt[1].max(from + long);
        } else {
            self.since = [from, fight];
            self.halt = [from, from + long];
        }
    }
}

/// Who moves the viewpoint during this draw.
#[derive(Clone, Copy, PartialEq)]
pub(super) enum Lead {
    /// Keys and pointer.
    Player,
    /// A guided route. It takes the man along.
    Route,
    /// The lens flies on its own. The man stays and the fight goes on.
    Nobody,
}

pub(super) struct World<'a> {
    pub player: &'a mut Player,
    pub floor: &'a mut Footing,
    pub gate: Option<&'a mut Gate>,
    pub errand: Option<&'a mut Errand>,
    /// He cannot walk now, and he walks slowly with something in his arms.
    pub kept: bool,
    pub laden: bool,
    /// Where he goes by himself, while nobody is after him.
    pub way: Option<Way>,
    /// The rope that he has in his hand.
    pub tether: Option<Tether>,
    /// Where a horse has him at the end of this draw.
    pub carried: Option<Carried>,
}

pub(super) struct Shown {
    pub control: Camera,
    /// The player and everybody whom the duel moves, in its order.
    pub frames: Vec<Frame>,
    pub landing: Option<usize>,
    /// The man was set down somewhere else. Drop the image history.
    pub cut: bool,
}

#[derive(Clone)]
struct Stage {
    moment: Moment,
    eye: Vec3,
    shut: Option<[f32; 2]>,
    load: Option<Load>,
}

impl Stage {
    /// A new footing is a cut. Nothing lies between the two places.
    fn between(&self, end: &Self, t: f32) -> Self {
        if t >= 1. || end.moment.frames[0].time - self.moment.frames[0].time > 0.2 {
            return end.clone();
        }
        let shut = self.shut.zip(end.shut);
        let load = self.load.zip(end.load);
        Self {
            moment: self.moment.between(&end.moment, t),
            eye: self.eye + (end.eye - self.eye) * t,
            shut: shut.map(|(a, b)| std::array::from_fn(|i| a[i] + (b[i] - a[i]) * t)),
            load: load.map(|(a, b)| a.between(b, t)),
        }
    }
}

pub(super) struct Bout {
    pub duel: Box<Duel>,
    /// The player in the water.
    pub swim: Swimmer,
    /// Replays the keys that were down during each step.
    input: Input,
    acts: VecDeque<(f64, Act)>,
    /// Simulated seconds reached by the display, and steps taken. The last
    /// step ends at that time or less than one step after it.
    now: f64,
    steps: u64,
    clock: Clock,
    /// The last blow, until the lens has had it.
    shock: Option<Shock>,
    /// The player's viewpoint after the last step, and how it was aimed at
    /// the start of that step.
    control: Camera,
    aim: Vec3,
    /// What the viewer was last given. Any other viewpoint is a cut.
    given: Option<Camera>,
    /// How the view turns while he is locked on to a man.
    gaze: Gaze,
    /// Whether he locked on to a man before he mounted.
    locked: Option<bool>,
    /// The lens is away from the man.
    away: bool,
    /// The left button is down.
    pulls: bool,
    stages: Option<[Stage; 2]>,
    shown: Option<Stage>,
}

impl Bout {
    /// The view stays the player's. He locks on to a man when he asks for it.
    pub fn new(mut duel: Box<Duel>, control: Camera) -> Self {
        duel.lock(false);
        duel.begin(false);
        Self {
            duel,
            swim: Swimmer::default(),
            input: Input::new(true),
            acts: VecDeque::new(),
            now: 0.,
            steps: 0,
            clock: Clock::default(),
            shock: None,
            control,
            aim: control.forward,
            given: None,
            gaze: Gaze::default(),
            locked: None,
            away: false,
            pulls: false,
            stages: None,
            shown: None,
        }
    }

    /// Start again. Keys that are still down stay down.
    pub fn restart(&mut self, control: Camera, floor: &Footing) -> Result<()> {
        self.duel.reset(control.eye, control.forward, floor)?;
        for (_, act) in std::mem::take(&mut self.acts) {
            if matches!(
                act,
                Act::Key(..) | Act::Stick(..) | Act::Release | Act::Lock
            ) {
                self.take(act, Lead::Nobody);
            }
        }
        self.input.clear_pending();
        self.now = 0.;
        self.steps = 0;
        (self.clock, self.shock) = (Clock::default(), None);
        self.given = None;
        self.away = false;
        self.stages = None;
        self.shown = None;
        self.swim.anew();
        Ok(())
    }

    /// This man is somewhere else at once, while nobody sees it. Returns his
    /// pose, and which of those whom the duel moves he is.
    pub fn puts(
        &mut self,
        man: usize,
        eye: Vec3,
        look: Vec2,
        floor: &Footing,
    ) -> Option<(usize, Frame)> {
        self.stages = None;
        self.duel.puts(man, eye, look, floor)
    }

    /// He comes from the place of the other one, whose measures lie so far from
    /// these, between two pictures. His keys, his clock and all that he does
    /// go on. The people of each place stay in it.
    pub fn takes_over(&mut self, from: &mut Self, by: Vec3) {
        std::mem::swap(self, from);
        std::mem::swap(&mut self.duel, &mut from.duel);
        self.duel.takes_over(&mut from.duel, by);
        let both = self.stages.is_some() && from.stages.is_some();
        if !both {
            (self.stages, from.stages) = (None, None);
        }
        let own = self.stages.iter_mut().flatten().chain(&mut self.shown);
        let theirs = from.stages.iter_mut().flatten().chain(&mut from.shown);
        for (own, theirs) in own.zip(theirs) {
            std::mem::swap(own, theirs);
            own.moment.takes_over(&mut theirs.moment, by);
            std::mem::swap(&mut own.eye, &mut theirs.eye);
            own.eye += by;
            theirs.eye -= by;
        }
        for (it, by) in [(self, by), (from, -by)] {
            it.control.eye += by;
            it.given.iter_mut().for_each(|given| given.eye += by);
            it.swim.anew();
        }
    }

    /// Nothing is under way that only this place could end.
    pub fn may_cross(&self) -> bool {
        self.duel.may_cross() && !self.swim.floats() && !self.swim.carries()
    }

    /// Another man stands against him from the next picture on, just where he
    /// is. The one before comes back.
    pub fn face(&mut self, man: usize, stand: Stand) -> Option<Stand> {
        let last = self.duel.face(man, stand)?;
        self.renew();
        Some(last)
    }

    /// Somebody stands round him beside that one from the next picture on.
    pub fn joins(&mut self, man: usize, stand: Stand) {
        self.duel.joins(man, stand);
        self.renew();
    }

    /// He has done with it and comes back.
    pub fn leaves(&mut self, man: usize) -> Option<Stand> {
        let last = self.duel.leaves(man)?;
        self.renew();
        Some(last)
    }

    fn renew(&mut self) {
        for stage in self.stages.iter_mut().flatten() {
            self.duel.renew(&mut stage.moment);
        }
    }

    /// Something about him has changed while nothing moves. The next picture
    /// shows him with it.
    pub fn anew(&mut self) {
        self.stages = None;
    }

    /// Place acts on this clock, `age` before the end of the coming draw.
    /// One that is older than the draw, as after a stall, counts at once.
    pub fn hear(&mut self, act: Act, age: Duration, dt: f32) {
        let since = (f64::from(dt) - age.as_secs_f64()).max(0.);
        self.acts.push_back((self.clock.real + since, act));
    }

    /// The blow that he has felt since the last picture.
    pub fn shock(&mut self) -> Option<Shock> {
        self.shock.take()
    }

    /// While the picture is dark only the keys go on. What the hand does with
    /// the mouse then is forgotten.
    pub fn listen_in_the_dark(&mut self, input: &mut Input) {
        for (_, act) in input.take_acts() {
            if matches!(act, Act::Key(..) | Act::Stick(..) | Act::Release) {
                self.hear(act, Duration::ZERO, 0.);
            }
        }
        self.pulls = false;
    }

    /// He holds down the left button, or the key for whatever is before him.
    /// Without a sword that is how he works.
    pub fn pulls(&self) -> bool {
        self.pulls || self.input.holds(KeyCode::KeyX)
    }

    /// A replay has no clock on the wall. Its acts start with the draw.
    pub fn listen(&mut self, input: &mut Input, drawn: Instant, dt: f32, replay: bool) {
        for (at, act) in input.take_acts() {
            let age = if replay {
                Duration::from_secs_f32(dt)
            } else {
                drawn.saturating_duration_since(at)
            };
            self.hear(act, age, dt);
        }
    }

    pub fn advance(&mut self, dt: f32, view: Camera, lead: Lead, mut world: World) -> Shown {
        // The lens comes back to the man, who has not moved.
        let mut cut = lead == Lead::Player && self.away;
        self.away = lead == Lead::Nobody;
        if lead == Lead::Player && self.given != Some(view) && !cut {
            let mut control = view;
            // The water goes on carrying whoever has only turned his head.
            if self.swim.carries() && self.given.is_some_and(|it| it.eye == view.eye) {
                control.eye = self.control.eye;
            }
            if self.control.eye != control.eye {
                self.stages = None;
                self.swim.anew();
            }
            self.control = control;
            self.aim = view.forward;
        }
        let mut landing = None;
        if self.stages.is_none() {
            let stage = self.step(&mut world, lead, view, 0.).0;
            self.stages = Some([stage.clone(), stage]);
        }
        self.clock.real += f64::from(dt);
        loop {
            self.now = self.clock.fight(self.clock.real);
            let due = (self.now * f64::from(RATE) - SLACK).ceil().max(0.) as u64;
            if self.steps >= due {
                break;
            }
            // Spread a route's travel over all the steps of this draw.
            let mut goal = view;
            let share = 1. / (due - self.steps) as f32;
            let to = world.carried.map_or(view.eye, |at| at.eye);
            goal.eye = self.control.eye.lerp(to, share);
            let (stage, impact, landed) = self.step(&mut world, lead, goal, STEP);
            self.steps += 1;
            landing = impact.or(landing);
            cut |= landed;
            let [_, last] = self.stages.take().unwrap();
            self.stages = Some([last, stage]);
            if let Some(shock) = self.duel.shock() {
                let long = STOPS[0] + (STOPS[1] - STOPS[0]) * shock.force;
                let long = f64::from(long * if shock.steel { STEEL } else { 1. });
                (self.clock).holds_up(self.steps as f64 / f64::from(RATE), long);
                self.shock = Some(shock);
            }
        }
        let reached = self.now * f64::from(RATE);
        let ahead = (self.steps as f64 - reached).clamp(0., 1.) as f32;
        let [from, to] = self.stages.as_ref().unwrap();
        let ahead = if f64::from(ahead) <= SLACK { 0. } else { ahead };
        let shown = from.between(to, 1. - ahead);
        let control = if lead == Lead::Player {
            // The horse and the lens are at the end of the draw already.
            let eye = world.carried.map_or(shown.eye, |at| at.eye);
            let control = self.view(eye, 1. - ahead);
            self.given = Some(control);
            control
        } else {
            self.given = None;
            view
        };
        let frames = shown.moment.everybody();
        self.shown = Some(shown);
        Shown {
            control,
            frames,
            landing,
            cut,
        }
    }

    /// A lens that stays beside one man's sword hand, or beside a hand that
    /// carries the trough.
    pub fn close(&self, (man, offset): (usize, Vec3)) -> Option<Camera> {
        let shown = self.shown.as_ref()?;
        let load = shown.load.filter(|_| man == 0 && self.duel.bare());
        let [hand, eye] = load.map_or_else(
            || shown.moment.beside(man, offset),
            |load| load.beside(offset),
        );
        Camera::new(eye, hand, 40.).ok()
    }

    /// He bends down for something after the last step, and his waist moves
    /// by so much.
    pub fn bend(&mut self, by: Rigid) {
        if let Some(shown) = self.shown.as_mut().filter(|_| self.duel.girt()) {
            shown.moment.bend(by);
        }
    }

    /// He sits on a horse after the last step, and what is at his side hangs
    /// that way there as far as the share says.
    pub fn astride(&mut self, frame: &Frame, hangs: (Vec3, f32), dt: f32) {
        if let Some(shown) = &mut self.shown {
            (self.duel).astride(&mut shown.moment, frame, hangs, dt);
        }
    }

    /// He goes no faster than that, on foot or on a horse.
    pub fn limits(&mut self, pace: Option<f32>) {
        self.input.limit = pace;
    }

    /// What the keys ask of the horse below him.
    pub fn reins(&self) -> Reins {
        self.input.reins(self.control.forward)
    }

    /// What carries his sword, as his waist sees it.
    pub fn sheath(&self) -> Option<Rigid> {
        Some(self.shown.as_ref()?.moment.sheath)
    }

    /// The blades of wood that can be seen, each with a number of its own.
    pub fn wood(&self) -> &[(usize, Rigid)] {
        (self.shown.as_ref()).map_or(&[], |shown| shown.moment.wood())
    }

    /// What he aims at in the moment shown.
    pub fn mark(&self) -> Option<Mark> {
        self.shown.as_ref()?.moment.mark()
    }

    /// The gate and the trough at the moment shown.
    pub fn shut(&self) -> Option<[f32; 2]> {
        self.shown.as_ref()?.shut
    }

    /// Somebody else has turned a leaf, and it is seen where he has it.
    pub fn turned(&mut self, shut: [f32; 2]) {
        for stage in (self.stages.iter_mut().flatten()).chain(&mut self.shown) {
            stage.shut = Some(shut);
        }
    }

    pub fn load(&self) -> Option<Load> {
        self.shown.as_ref()?.load
    }

    pub fn apply(&self, pose: &mut Pose) {
        if let Some(shown) = &self.shown {
            let ahead = self.steps as f64 / f64::from(RATE) - self.now;
            self.duel.apply(pose, &shown.moment, ahead.max(0.) as f32);
        }
    }

    /// Does the pointer hold a sword, counting acts that no step has reached
    /// yet? Then it does not turn the view, whether he can strike or not.
    pub fn aiming(&self) -> bool {
        self.acts
            .iter()
            .fold(self.holds(), |on, (_, act)| self.aims(on, act))
    }

    /// While he holds the button the mouse belongs to the sword, even if he
    /// has covered himself since or his stroke is over.
    fn holds(&self) -> bool {
        self.duel.aiming() || self.pulls && self.duel.armed()
    }

    fn aims(&self, on: bool, act: &Act) -> bool {
        match act {
            Act::Strike(down) => *down && (on || self.duel.armed() || self.duel.boxes()),
            Act::Lower => false,
            _ => on,
        }
    }

    /// The lens follows the hand at once, ahead of the next step.
    fn view(&self, eye: Vec3, t: f32) -> Camera {
        let mut view = self.control;
        view.eye = eye;
        if self.aim != self.control.forward && t < 1. {
            view.forward = self.aim.lerp(self.control.forward, t).normalize();
        }
        let mut aiming = self.holds();
        let mut locked = self.duel.foe().is_some();
        for (_, act) in &self.acts {
            aiming = self.aims(aiming, act);
            locked &= !matches!(act, Act::Lock);
            if let Act::Point { turn: by, .. } = act
                && !aiming
                && !locked
            {
                turn(&mut view, by.x, by.y);
            }
        }
        chase::limit_pitch(&mut view);
        view
    }

    fn take(&mut self, act: Act, lead: Lead) {
        match act {
            Act::Stick(way, run) => self.input.stick(way, run),
            Act::Key(k, down) => {
                let state = if down {
                    ElementState::Pressed
                } else {
                    ElementState::Released
                };
                self.input.key(k, state, false, false);
            }
            Act::Point { motion, turn: by } => {
                let holds = self.holds();
                if self.duel.drag(motion) || holds || lead != Lead::Player {
                    return;
                }
                if self.duel.foe().is_some() {
                    self.duel.pick(by);
                    return;
                }
                self.input.begin_pointer_turn(self.control, by.x);
                turn(&mut self.control, by.x, by.y);
                chase::limit_pitch(&mut self.control);
            }
            // He needs both arms to swim.
            Act::Strike(true) | Act::Guard(true) | Act::Lock if self.swim.floats() => {}
            Act::Strike(down) => {
                self.pulls = down;
                self.duel.press(down);
            }
            Act::Guard(up) => self.duel.cover(up),
            Act::Lock => self.duel.switch(),
            Act::Lower => self.duel.cancel(),
            Act::Release => {
                self.pulls = false;
                self.input.cancel_motion();
            }
        }
    }

    /// One step, or none (`dt` of zero) to take up the first pose.
    fn step(
        &mut self,
        world: &mut World,
        lead: Lead,
        goal: Camera,
        dt: f32,
    ) -> (Stage, Option<usize>, bool) {
        let start = self.steps as f64 + SLACK;
        while let Some(&(at, act)) = self.acts.front()
            && self.clock.fight(at) * f64::from(RATE) <= start
        {
            self.acts.pop_front();
            self.take(act, lead);
        }
        self.duel.hold_key(self.input.holds(KeyCode::KeyZ), dt);
        let World {
            player,
            floor,
            gate,
            errand,
            kept,
            laden,
            way,
            tether,
            carried,
        } = world;
        let mut keys = self.input.camera_keys(dt);
        if *kept {
            keys.axes = Vec3::ZERO;
        }
        if *laden || errand.as_ref().is_some_and(|job| job.busy()) {
            keys.carrying();
        }
        keys.axes.z = 0.;
        self.aim = self.control.forward;
        let holds = self.holds();
        if carried.is_none()
            && let Some(locked) = self.locked.take()
        {
            self.duel.lock(locked);
        }
        let control = &mut self.control;
        // His way is found on the ground, and on the bed of the pond.
        control.eye = self.swim.lowers(control.eye);
        if let Some((eye, yaw)) = self.duel.risen() {
            control.eye = eye;
            player.stands_up(eye, yaw, floor);
        }
        let from = control.eye;
        let mut landed = false;
        if let Some(gate) = gate.as_mut().filter(|gate| gate.busy()) {
            gate.advance(floor, control, dt);
            player.stop();
        } else if lead == Lead::Route {
            *control = goal;
            player.stop();
            self.swim.anew();
        } else if let Some(at) = carried.filter(|_| lead == Lead::Player) {
            // He looks round freely, whoever is after him.
            self.locked.get_or_insert(self.duel.locks());
            self.duel.lock(false);
            self.duel.carried();
            self.swim.anew();
            turn(control, keys.yaw * dt, keys.tilt * dt);
            if let Some(seat) = at.seat {
                control.forward = seat.looks(control.forward, dt);
            }
            chase::limit_pitch(control);
            control.eye = goal.eye;
            player.carried(
                Carried {
                    eye: goal.eye,
                    ..at
                },
                floor,
            );
        } else if lead == Lead::Player {
            if let Some(foe) = self.duel.foe() {
                self.gaze.keep_to(control, foe, self.duel.aside(), dt);
            } else {
                turn(control, keys.yaw * dt, keys.tilt * dt);
                match self.duel.minds() {
                    Some(foe) if !holds => self.gaze.goes_with(control, foe, dt),
                    _ => self.gaze.rest(),
                }
                chase::limit_pitch(control);
            }
            let way = way.filter(|_| !self.duel.on_guard() && !self.duel.down());
            floor.wades = true;
            let (eye, support) = match way {
                Some(way) => (player.go(way, floor, control.eye, dt), false),
                None if self.swim.floats() => {
                    let sight = [control.eye, control.forward];
                    (
                        self.swim.goes(&mut **player, &keys, floor, sight, dt),
                        false,
                    )
                }
                None => {
                    let here = control.eye.truncate();
                    let depth = floor.depth(here);
                    if depth > 0. {
                        keys.wades(self.swim.slows(depth, floor.reeds(here), keys.pace()));
                    }
                    player.walk(&keys, floor, *control, dt)
                }
            };
            let eye = tether.map_or(eye, |rope| player.held(floor, [from, eye], rope, dt).0);
            landed = support;
            if self.duel.on_guard() {
                player.lunge(self.duel.lunges());
                player.lead(self.duel.bare());
                player.face(self.duel.front(control.eye, control.forward));
            } else if let Some(along) = errand.as_ref().and_then(|job| job.front()) {
                player.front(Some(along));
            } else if way.is_none() && !self.swim.floats() {
                let turns = self.duel.turns_away() && keys.axes == Vec3::ZERO;
                player.relax(turns.then_some(control.forward));
            }
            let eye = self.duel.constrain(floor, from, eye, dt);
            // Whatever way his weight takes him, the rope stops that as well.
            control.eye = tether.map_or(eye, |rope| {
                let (held, pull) = player.held(floor, [from, eye], rope, dt);
                self.duel.pulls(pull);
                held
            });
            control.eye = self.swim.stays_dry(floor, [from, control.eye]);
            self.swim.step(floor, &**player, control.eye, dt);
            self.duel.floats(self.swim.carries());
            floor.wades = false;
            if self.duel.down() {
                player.stop();
                // The lens goes along with him as he gets up.
                control.eye = self.duel.rising().unwrap_or(control.eye);
            }
            if let Some(job) = errand {
                job.beware(Some(self.duel.other().0.truncate()));
                job.advance(floor, from, control, dt);
            }
        }
        let place = (lead != Lead::Nobody).then_some(control.eye);
        let mut motion = player.stride(place, floor, dt);
        self.swim.pose(player, &mut motion.frame);
        let feet = control.eye;
        control.eye = self.swim.lifts(feet);
        let eye = player.eye() + (control.eye - feet);
        self.duel.look(control.forward);
        self.duel
            .carry(errand.as_ref().and_then(|job| job.hold(eye)));
        self.duel.step(floor, motion.frame, eye, dt);
        let stage = Stage {
            moment: self.duel.moment(),
            eye,
            shut: gate.as_ref().map(|gate| gate.shut()),
            load: errand.as_ref().map(|job| job.load()),
        };
        (stage, motion.landing, landed)
    }
}
