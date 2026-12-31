//! The fight. The player and one other have a body that swings, falls and
//! bleeds in full, and up to seven more stand round him (ring.rs). Input,
//! collision and presentation all use the same posed blade and the same fitted
//! actors. Time only advances in whole steps. Displays blend two of them.
mod alert;
mod anatomy;
mod arm;
mod armour;
mod bench;
pub(crate) use bench::{Stand, Whereabouts};
mod blood;
mod both;
mod burden;
pub(crate) use burden::Burden;
mod captive;
pub(crate) use captive::{Posed, Trunk, Wood};
mod clash;
mod crossing;
mod cut;
mod fists;
mod flesh;
mod gird;
mod hang;
mod impact;
mod mend;
mod mercy;
mod news;
pub(crate) use blood::{Marks, Pass};
pub(crate) use flesh::review::{Event, View};
mod opponent;
mod response;
mod ring;
pub(crate) use news::Shock;
pub(crate) use ring::MOST;
mod rise;
mod settings;
pub(crate) use settings::Settings;
mod stroke;
mod support;
mod sword;
mod target;
pub(crate) use target::Mark;
#[cfg(test)]
pub(crate) mod tests;
mod waster;
mod wound;
pub(crate) use sword::Make;
use sword::Sword;

use crate::{
    footing::Footing,
    motion::{Kind, Pose},
    parish::{Did, Hurt},
    people::{Fall, Frame, Hold, JOINTS, Rigid, Walk, WeaponArm, sword::ArmCommand},
    scene::{AT_FIRST, ROOMS, Rooms, Scene},
    sound::Blow,
    ways::Course,
};
use anatomy::Anatomy;
use anyhow::{Context, Result, ensure};
use glam::{Mat4, Quat, Vec2, Vec3};
use response::{Response, State};
use std::{collections::BTreeMap, path::Path, sync::Arc};
use stroke::{Reached, Sample, Stroke};

pub(crate) const DROPS: usize = 96;
/// Steps per second for both men. The blade divides each one further.
pub(crate) const RATE: u32 = 120;
pub(crate) const STEP: f32 = 1. / RATE as f32;
/// Two men who stand breast to breast are this far apart, in metres.
const ROOM: f32 = 0.565;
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
    make: &'static Make,
}
impl Blade {
    fn at(matrix: Mat4, make: &'static Make) -> Self {
        let [cross, point] = make.steel;
        Self {
            base: matrix.transform_point3(Vec3::Z * cross),
            tip: matrix.transform_point3(Vec3::Z * point),
            edge: matrix.x_axis.truncate(),
            make,
        }
    }

    /// As seen from a joint placed like this.
    fn local(self, place: Rigid) -> Self {
        let turn = place.rotation.conjugate();
        Self {
            base: turn * (self.base - place.offset),
            tip: turn * (self.tip - place.offset),
            edge: turn * self.edge,
            ..self
        }
    }

    /// Something solid stops the blade on its way from `old`. A point that
    /// only brushes the ground skids on, as the sword's own contact has it.
    fn blocked(self, old: Blade, floor: &Footing) -> bool {
        let sunk = old.tip.z - self.tip.z;
        let brushes = self.tip.z < floor.ground_height(self.tip.truncate()) + 0.02
            && sunk < 0.5 * old.tip.distance(self.tip);
        let end = self.base.lerp(self.tip, if brushes { 0.86 } else { 1. });
        floor.solid_distance(self.base, end, 0.009) < self.base.distance(end) - 0.001
    }
}

/// Two men who do not mean to fight: where the other one stands, which way he
/// looks, and which of them has a sword in his hand.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Truce {
    pub eye: Vec3,
    pub look: Vec2,
    pub armed: [bool; 2],
    /// Nothing holds the player to it. He may use his sword all the same.
    pub free: bool,
}

struct Fighter {
    walk: Arc<Walk>,
    anatomy: Anatomy,
    stroke: Stroke,
    arm: WeaponArm,
    bid: arm::Bid,
    /// Where the arm was bid to be, as the last step left it.
    reached: Reached,
    response: Response,
    sword: Sword,
    grip: f32,
    traction: f32,
    legs: [f32; 2],
    support: support::Balance,
    /// What his armour weighs.
    burden: Burden,
    muscles: arm::Arm,
    last: Option<Frame>,
    /// The frame before the last. A fall starts with the speed between them.
    earlier: Option<Frame>,
    fall: Option<Fall>,
    /// How he gets on once he is down.
    rise: rise::Rise,
    /// Cuts through skin, oldest first. Appearance and bleeding read these.
    wounds: Vec<wound::Wound>,
    /// Bones that were cut through, and where in the bind pose.
    stumps: Vec<(usize, Vec3)>,
    contacts: u32,
    /// This sword against either body, its owner's included.
    touch: [cut::Contact; 2],
    /// In whom his blade has just come to a stop, the way out of him, and for
    /// how long it has not moved.
    stuck: Option<impact::Stuck>,
    /// What has struck the sword arm since it last moved.
    blow: Option<arm::Blow>,
    parries: u32,
    /// Where his sword has just begun to slide in its scabbard.
    slid: Option<Vec3>,
    swings: u32,
    /// He goes without a sword, and may have something else in his hands.
    bare: bool,
    /// He has only the right one free.
    one_hand: bool,
    hold: Option<Hold>,
    fists: fists::Fists,
    /// The sword that he wears, where he can put one away. What carries it
    /// there, where each of his belts would have it, and where the one has it
    /// that he wears.
    gird: Option<gird::Gird>,
    hang: Option<hang::Hang>,
    straps: Vec<(u32, Vec3)>,
    belt: Vec3,
    /// He gives up.
    plea: Option<mercy::Plea>,
    /// Who struck him last, by his number in the scene.
    struck_by: Option<usize>,
    /// What hunger and tiredness have left of his strength.
    vigour: f32,
    trained: Trained,
    /// Others hold him like this.
    captive: Option<Box<Frame>>,
    /// What is in his hand is a blade of wood for practice.
    waster: Option<waster::Waster>,
    /// What the state knew of his wounds when he last heard of it.
    known: Hurt,
    /// His legs do not have to carry him.
    leans: bool,
}

/// What practice has given him, each from nothing up to one. It works through
/// his arm and his breath, never on what a blow does to somebody.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Trained {
    pub strength: f32,
    pub sword: f32,
    pub fists: f32,
}

/// A fight goes faster than the measured strokes that his muscles were set for.
/// So much more of his strength goes into each one.
const FORCEFUL: f32 = 1.3;
/// A strong arm pulls so much harder at the most, and gets so much more into a
/// stroke. C, like the others here
const MIGHT: f32 = 0.3;
const FORCE: f32 = 0.12;
/// Whoever knows the sword gets so much more of his strength into the stroke,
/// and one stroke costs him so much less breath.
const KNACK: f32 = 0.2;
const SPARES: f32 = 0.5;

/// What a man would do this step, before anything stands in his way.
struct Intent {
    sample: Sample,
    /// Nothing once he is down.
    command: Option<ArmCommand>,
    strength: [f32; 7],
    /// What the other hand can do for the sword.
    second: f32,
    /// How the walk alone has him, while his arm goes over to the sword, and
    /// how far it may have gone.
    walking: Option<([Rigid; JOINTS], f32)>,
    /// Where the sword is that he takes along as he gets up, and how the
    /// handle lies in his palm just after that.
    takes: Option<Rigid>,
    palms: Option<(Rigid, f32)>,
}

/// How fast a hard cut makes a man give ground, in metres per second.
const GIVES: f32 = 1.1;

impl Fighter {
    /// A cut of this many joules throws him. Steel alone hardly shifts a man,
    /// but he shrinks from the pain, and that takes him off his place.
    fn gives(&mut self, velocity: Vec3, joules: f32) {
        self.response.jolt(velocity, joules);
        self.support.shove(self.response.impact.truncate() * GIVES);
    }

    /// Give up a stroke that something has stopped, from where the arm
    /// was left.
    fn stop(&mut self, pose: crate::people::Guard, seconds: f32) {
        self.stroke.interrupt(pose, seconds);
        self.goes_on_from_here();
    }

    /// His arm is not where he meant it to be. He goes on from where it is.
    fn goes_on_from_here(&mut self) {
        let (angle, rate) = (self.muscles.angle, self.muscles.rate());
        self.bid.resume(angle, rate);
        (self.reached.angle, self.reached.rate) = (angle, rate);
    }

    #[cfg(test)]
    fn load(walk: Arc<Walk>, path: &Path) -> Result<Self> {
        let anatomy = Anatomy::load(path, &walk)?;
        Ok(Self::new(walk, anatomy))
    }

    fn new(walk: Arc<Walk>, anatomy: Anatomy) -> Self {
        Self {
            belt: hang::belt(walk.stature),
            walk,
            anatomy,
            response: Response::default(),
            stroke: Stroke::default(),
            arm: WeaponArm::default(),
            bid: Default::default(),
            reached: Reached::default(),
            sword: Sword::default(),
            grip: 1.,
            legs: [1.; 2],
            traction: 1.,
            support: Default::default(),
            burden: Default::default(),
            muscles: arm::Arm::new(1.),
            last: None,
            earlier: None,
            fall: None,
            rise: Default::default(),
            wounds: Vec::with_capacity(wound::WOUNDS),
            stumps: Vec::new(),
            contacts: 0,
            touch: Default::default(),
            stuck: None,
            blow: None,
            parries: 0,
            slid: None,
            swings: 0,
            bare: false,
            one_hand: false,
            hold: None,
            fists: Default::default(),
            gird: None,
            plea: None,
            struck_by: None,
            vigour: 1.,
            trained: Trained::default(),
            captive: None,
            waster: None,
            known: Hurt::default(),
            leans: false,
            hang: None,
            straps: vec![],
        }
    }

    fn reset(&mut self) {
        self.has_his_own_again();
        self.stroke = Stroke::default();
        self.arm = WeaponArm::with(self.sword.make.steel);
        self.bid = Default::default();
        self.reached = Reached::default();
        self.response = Response::default();
        self.sword = Sword::new(self.sword.make);
        self.support = Default::default();
        self.last = None;
        self.earlier = None;
        self.fall = None;
        self.rise = Default::default();
        self.wounds.clear();
        self.stumps.clear();
        self.muscles = arm::Arm::new(self.grip);
        self.anatomy.heal();
        self.contacts = 0;
        self.touch.iter_mut().for_each(cut::Contact::reset);
        self.blow = None;
        self.parries = 0;
        self.swings = 0;
        self.bare = false;
        self.one_hand = false;
        self.hold = None;
        self.fists = Default::default();
        self.gird = None;
        self.hang = None;
        self.plea = None;
        self.struck_by = None;
        self.captive = None;
        (self.known, self.leans) = Default::default();
    }

    /// He has no sword, and both arms belong to the walk.
    fn disarm(&mut self) {
        self.bare = true;
        self.sword.leave();
    }

    /// What is left of a wish to move while he keeps his front to the other
    /// man. Sideways and backwards his boots cannot keep up with a walk. He
    /// holds back behind a stroke, unless he comes on at a run.
    fn pace(&self, wish: Vec2) -> Vec2 {
        const SIDE: f32 = 1.15;
        const BACK: f32 = 1.35;
        const HOLD: f32 = 0.64;
        let Some(facing) = self.last.as_ref().and_then(|f| f.facing) else {
            return wish;
        };
        let ahead = (facing * Vec3::NEG_Y).truncate().normalize_or(Vec2::NEG_Y);
        let strikes = self.stroke.aiming() || self.stroke.attacking() || self.fists.busy();
        let run = ((ahead.dot(wish) - 2.) / 1.4).clamp(0., 1.);
        let wish = wish
            * if strikes {
                HOLD + (1. - HOLD) * run
            } else {
                1.
            };
        let (along, across) = (ahead.dot(wish), ahead.perp_dot(wish));
        let over = Vec2::new(across / SIDE, along.min(0.) / BACK).length();
        wish / over.max(1.)
    }

    /// Keep an eye on the other man, and let his own state show. `notice` is
    /// how closely he does so at peace.
    fn watch(&mut self, other: &Self, notice: f32) {
        let poise = &mut self.arm.poise;
        // Whoever gives up does not take his eyes off the other one but once.
        poise.notice = self.plea.map_or(notice, |plea| notice.max(plea.hands()[1]));
        poise.watch = if self.plea.is_some_and(|plea| plea.drops()) {
            Some([self.sword.blade().tip; 3])
        } else {
            other.last.as_ref().map(|f| other.walk.marks(f))
        };
        poise.strain = crate::people::Strain {
            effort: self.stroke.fatigue,
            hurt: self.response.lost.max(0.6 * self.response.shock),
            stagger: self.response.stagger,
            lame: self.response.lame(),
        };
    }

    /// How much higher than under his feet the ground is where he carries the
    /// point of his sword, or will once he has turned the way he goes. If he
    /// goes with his hips low, the point is so much closer to it.
    fn rise(&self, frame: &Frame, floor: &Footing) -> f32 {
        let feet = frame.root.truncate();
        let longer = self.sword.make.steel[1] - <&Make>::default().steel[1];
        let ahead = 0.72 + 0.86 * longer;
        let point = |way: Vec2| floor.ground_height(feet + ahead * way - 0.36 * way.perp());
        let front = frame.facing.map_or(Vec3::NEG_Y, |q| q * Vec3::NEG_Y);
        let now = point(front.truncate());
        let going = self.support.velocity();
        let soon = if going.length() > 0.3 {
            point(going.normalize())
        } else {
            now
        };
        now.max(soon) - floor.ground_height(feet).min(frame.root.z)
    }

    fn travel(&mut self, floor: &Footing, from: Vec3, goal: Vec2, dt: f32) -> Vec3 {
        let Some(frame) = &self.last else {
            return from;
        };
        if self.response.down() || self.captive.is_some() || dt <= 0. {
            return from;
        }
        let surface = support::Surface {
            floor,
            sword: &self.sword,
            grip: 0.79 * self.traction,
            legs: std::array::from_fn(|i| {
                let left = if self.leans { 1. } else { self.response.leg(i) };
                self.legs[i] * left
            }),
            burden: self.burden,
        };
        let goal = goal * self.burden.pace();
        self.support
            .travel(self.walk.stance(frame), surface, from, goal, dt)
    }

    /// What he can put into a stroke. The weakest part of his arm or hand
    /// sets the pace.
    fn able(&self) -> f32 {
        let hand = self.grip * self.response.grip();
        self.response.capacity() * self.vigour * hand.min(self.muscles.vigour(self.response.arm()))
    }

    /// What a step is worth to his arm. See `stroke::pace`. He draws the sword
    /// and puts it away in his own time.
    fn clock(&self, dt: f32) -> f32 {
        if !self.sword.held() {
            return dt;
        }
        let up = self.gird.as_ref().map_or(1., gird::Gird::follows);
        let hurry = up * self.stroke.alert();
        dt * (1. + (stroke::pace(self.sword.make) - 1.) * hurry)
    }

    /// Stand, move and reach as far as this body allows. The sword arm is
    /// posed where it is heading. Contact decides where it arrives.
    fn intend(
        &mut self,
        frame: &mut Frame,
        dt: f32,
        floor: &captive::Place,
        rises: bool,
    ) -> Intent {
        self.response.advance(dt);
        if !self.response.down() && self.support.failed() {
            self.response.state = State::Fallen;
            self.response.impact = self.support.velocity().extend(-0.07);
        }
        let knack = 1. + KNACK * self.trained.sword + FORCE * self.trained.strength;
        let able = self.able() * knack;
        let make = self.sword.make;
        let rested = self.stroke.fatigue;
        let second = self.joins();
        let quick = self.clock(dt);
        let mut sample = self.stroke.advance(quick, able, make, self.reached);
        let spent = self.burden.tire(rested, self.stroke.fatigue);
        self.stroke.fatigue = spent - SPARES * self.trained.sword * (spent - rested).max(0.);
        if sample.started {
            self.swings += 1;
        }
        let might = FORCEFUL * knack * (1. + MIGHT * self.trained.strength);
        let strength =
            self.response.capacity() * self.vigour * might * (1. - 0.21 * self.stroke.fatigue);
        self.draw(dt);
        let mut walking = None;
        let mut takes = None;
        let settled = self.settles(dt);
        let settled = self.waster.map_or(settled, |it| settled.min(it.share()));
        if self.response.down() && rises {
            self.comes_round(dt);
        }
        let command = if self.response.down() {
            let legs = std::array::from_fn(|i| self.legs[i] * self.response.leg(i));
            let cause = self.response.cause(legs);
            let keeps = self.clings();
            let fall = self.fall.get_or_insert_with(|| {
                let start = self.last.as_ref().unwrap_or(frame);
                let mut fall = Fall::by(&self.walk, start, self.response.impact, cause);
                if let Some(earlier) = &self.earlier {
                    fall = fall.carry(earlier);
                }
                for &(joint, place) in &self.stumps {
                    fall.lose(joint, place);
                }
                if self.captive.is_some() {
                    fall.tie();
                }
                if keeps {
                    fall = fall.holds(0);
                }
                fall
            });
            *frame = fall.advance(dt, floor);
            takes = self.takes_along(frame, dt, floor);
            None
        } else if let Some(held) = &self.captive {
            self.support = Default::default();
            *frame = Frame {
                time: frame.time,
                ..(**held).clone()
            };
            None
        } else if self.bare {
            self.support.apply(&self.walk, frame, dt);
            if let Some(hold) = self.hold {
                self.walk.carry(frame, hold);
            }
            self.spar(frame, dt);
            self.show(frame, 0..2);
            None
        } else {
            self.support.apply(&self.walk, frame, dt);
            let gird = self.gird.as_ref();
            walking = gird
                .filter(|g| g.share().min(settled) < 1.)
                .map(|_| (frame.joints, settled));
            let mut pose = gird.map_or(sample.pose, |gird| gird.pose(sample.pose, self.sword.make));
            pose = self.plea.map_or(pose, |plea| plea.pose(pose));
            pose = self.waster.map_or(pose, |waster| waster.pose(pose));
            self.response
                .react(&mut pose, frame.facing.unwrap_or(Quat::IDENTITY));
            let hold = self.grip * strength * self.response.grip();
            let grasps = self.sword.held() || gird.is_some_and(gird::Gird::grasps);
            let demand = if grasps { hold } else { 0. };
            self.muscles.hand.advance(demand, quick);
            let mut command = self.walk.prepare_weapon(
                frame,
                pose,
                &mut self.arm,
                quick,
                self.muscles.hand.closure,
            );
            let held = arm::Held {
                make: self.sword.make,
                firm: if self.sword.held() { hold } else { 1. },
                second: second * strength,
            };
            let left = self.response.arm().map(|s| s * strength);
            let haste = self.stroke.haste();
            (self.bid).follow(&mut command, &self.muscles, held, left, haste, quick);
            let hilt = command.links(command.base, command.angle).hilt;
            let hilt = Rigid {
                rotation: Quat::from_mat4(&hilt),
                offset: hilt.w_axis.truncate(),
            };
            self.reached = Reached {
                pose: self.walk.guard(frame, hilt, pose),
                angle: command.angle,
                rate: self.muscles.rate(),
                slips: if self.sword.held() {
                    self.sword.strain()
                } else {
                    0.
                },
                ..self.reached
            };
            self.muscles.mount(&command);
            self.walk
                .finish_weapon(frame, &command, self.muscles.ahead(quick));
            self.show(frame, 0..2);
            Some(command)
        };
        if !self.sword.held() || self.response.down() {
            sample.effort = 0.;
            sample.covering = false;
        }
        Intent {
            sample,
            command,
            strength: self.response.arm().map(|s| s * strength),
            second: second * strength,
            walking,
            takes,
            palms: self.palms(settled),
        }
    }
}

/// The visible state after one step.
#[derive(Clone)]
pub(crate) struct Moment {
    pub frames: [Frame; 2],
    swords: [Rigid; 2],
    /// What carries the sword of the player, as his waist sees it.
    pub sheath: Rigid,
    mark: Option<Mark>,
    who: [usize; 2],
    /// Everybody who stands round the player.
    round: Vec<(usize, Frame, Rigid)>,
    /// The blades of wood, each with the number of whoever has it or had it.
    wood: Vec<(usize, Rigid)>,
}

impl Moment {
    /// The pose of this man, by his number in the scene, and his sword.
    pub(crate) fn of(&self, man: usize) -> Option<(&Frame, Rigid)> {
        let place = self.who.iter().position(|who| *who == man);
        let round = || self.round.iter().find(|it| it.0 == man);
        match place {
            Some(i) => Some((&self.frames[i], self.swords[i])),
            None => round().map(|it| (&it.1, it.2)),
        }
    }

    /// The player, the man in the place and everybody round them.
    pub(crate) fn everybody(&self) -> Vec<Frame> {
        let round = self.round.iter().map(|it| &it.1);
        self.frames.iter().chain(round).cloned().collect()
    }

    /// Whoever takes the place of another one goes on as himself.
    pub(crate) fn between(&self, end: &Self, t: f32) -> Self {
        let frame = |man: usize, to: &Frame| {
            (self.of(man)).map_or_else(|| to.clone(), |(from, _)| from.between(to, t))
        };
        let sword =
            |man: usize, to: Rigid| self.of(man).map_or(to, |(_, from)| from.between(to, t));
        let round = end.round.iter();
        Self {
            frames: std::array::from_fn(|i| frame(end.who[i], &end.frames[i])),
            swords: std::array::from_fn(|i| sword(end.who[i], end.swords[i])),
            round: (round.map(|(man, to, his)| (*man, frame(*man, to), sword(*man, *his))))
                .collect(),
            sheath: self.sheath.between(end.sheath, t),
            mark: (self.mark.zip(end.mark))
                .map(|(from, to)| from.between(to, t))
                .or(end.mark),
            who: end.who,
            wood: (end.wood.iter())
                .map(|&(man, to)| {
                    let from = self.wood.iter().find(|it| it.0 == man);
                    (man, from.map_or(to, |from| from.1.between(to, t)))
                })
                .collect(),
        }
    }

    /// The player's waist has moved by so much, and the sword at his side
    /// with it.
    pub(crate) fn bend(&mut self, by: Rigid) {
        self.swords[0] = by.then(self.swords[0]);
    }

    /// One man's sword hand, and a place beside it as he faces.
    pub(crate) fn beside(&self, man: usize, offset: Vec3) -> [Vec3; 2] {
        let turn = self.frames[man].facing.unwrap_or(Quat::IDENTITY);
        let hand = self.in_hand(man).offset;
        [hand, hand + turn * offset]
    }
}

pub(crate) struct Duel {
    fighters: [Fighter; 2],
    /// Their numbers in the scene, and all others who could fight, by theirs.
    who: [usize; 2],
    bench: Vec<Option<Fighter>>,
    /// Who has which room for his wounds and his blood, how many rooms the
    /// scene has, and who has been marked by a fight.
    rooms: Rooms,
    spaces: usize,
    marked: Vec<bool>,
    /// How often each had struck before they stood against each other.
    swung: [u32; 2],
    settings: [Settings; 2],
    rival: opponent::Opponent,
    ring: ring::Ring,
    alert: alert::Alert,
    lesson: alert::Lesson,
    target: target::Target,
    bind: impact::Bind,
    /// Joints within reach of each blade, kept to reuse their storage.
    near: [[Vec<cut::Near>; 2]; 2],
    /// The parts of every sword that somebody could have in his hand, two for
    /// each make.
    slots: Vec<Vec<usize>>,
    drops: Vec<usize>,
    effects: blood::Effects,
    flesh: flesh::Flesh,
    steps: u32,
    cue: (&'static str, f32),
    history: std::collections::VecDeque<serde_json::Value>,
    news: Vec<([usize; 2], Did)>,
    /// What a sword has just met, and where.
    rang: Option<(Blow, Vec3)>,
    /// The hardest blow that the player has just given or got.
    shock: Option<news::Shock>,
    /// Seconds for which the player has held the key of his sword.
    held: f32,
    /// The left button went down as he drew his sword, and whether it still
    /// is.
    early: Option<bool>,
    truce: Option<Truce>,
    /// The block that somebody lies on.
    wood: Option<Wood>,
    /// Blades of wood that lie on the ground after a bout or fall there, each
    /// with the number of whoever had it.
    lying: Vec<(usize, Sword)>,
}

impl Duel {
    /// `paths` are the manifests of all who can fight, by their numbers in the
    /// scene. The first is the player, and the second stands against him.
    pub(crate) fn new(
        scene: &Scene,
        paths: &[Option<&Path>],
        floor: &Footing,
        eye: Vec3,
        forward: Vec3,
        settings: Settings,
    ) -> Result<Self> {
        ensure!(scene.armed(), "combat requires two fitted characters");
        let mut slots = vec![vec![]; paths.len()];
        let mut drops = vec![0; DROPS];
        for (i, part) in scene.parts.iter().enumerate() {
            match part.kind {
                Kind::Equipment => slots[part.actor].push(i),
                Kind::Droplet => drops[part.actor] = i,
                _ => {}
            }
        }
        // Most of a crowd never have a sword.
        let count = slots[0].len();
        let all = |(his, path): (&Vec<usize>, &Option<&Path>)| {
            his.is_empty() || his.len() == count && path.is_some()
        };
        ensure!(
            count > 0
                && count.is_multiple_of(2)
                && slots.iter().zip(paths).all(all)
                && !drops.contains(&0),
            "incomplete sword rig"
        );
        let makes = &Make::all()[..count / 2];
        let walks: Vec<_> = scene.men().iter().map(|a| a.walk.clone()).collect();
        // Several of a crowd share a body, which is read once.
        let mut bodies = BTreeMap::new();
        for (path, walk) in paths.iter().zip(&walks) {
            if let Some(path) = path {
                bodies
                    .entry(*path)
                    .or_insert_with(|| (walk.clone(), Ok(None)));
            }
        }
        rayon_core::scope(|scope| {
            for (path, (walk, slot)) in &mut bodies {
                scope.spawn(move |_| *slot = Anatomy::load(path, walk).map(Some));
            }
        });
        let bodies = bodies.into_iter().map(|(path, (_, it))| {
            let reading = || format!("reading the body of {}", path.display());
            Ok((path, it.with_context(reading)?))
        });
        let bodies = bodies.collect::<Result<BTreeMap<&Path, Option<Anatomy>>>>()?;
        let man = |(path, walk): (&Option<&Path>, &Arc<Walk>)| {
            let anatomy = bodies.get((*path)?)?.clone()?;
            Some(Fighter::new(walk.clone(), anatomy))
        };
        let mut bench: Vec<Option<Fighter>> = paths.iter().zip(&walks).map(man).collect();
        for (man, actor) in bench.iter_mut().zip(&scene.actors) {
            if let Some(man) = man {
                man.straps = hang::straps(scene, actor);
            }
        }
        let effects = blood::Effects::prepare(paths, walks, makes);
        let place = |man: &mut Option<Fighter>| man.take().context("nobody to fight with");
        let mut fighters = [place(&mut bench[0])?, place(&mut bench[1])?];
        let settings = [settings, Settings::default()];
        for (s, f) in settings.into_iter().zip(&mut fighters) {
            s.ready(f);
        }
        Ok(Self {
            fighters,
            who: [0, 1],
            marked: vec![false; bench.len()],
            spaces: bench.len().min(ROOMS),
            bench,
            rooms: AT_FIRST,
            swung: [0; 2],
            settings,
            rival: opponent::Opponent::new(eye, forward, floor)?,
            ring: Default::default(),
            alert: Default::default(),
            lesson: Default::default(),
            target: Default::default(),
            bind: Default::default(),
            near: Default::default(),
            slots,
            drops,
            effects,
            flesh: flesh::Flesh::new(scene, paths)?,
            steps: 0,
            cue: ("", 0.),
            history: Default::default(),
            news: vec![],
            rang: None,
            shock: None,
            held: 0.,
            early: None,
            truce: None,
            wood: None,
            lying: vec![],
        })
    }

    pub(crate) fn reset(&mut self, eye: Vec3, forward: Vec3, floor: &Footing) -> Result<()> {
        let skill = self.rival.skill;
        self.rival = match self.truce {
            Some(Truce { eye, look, .. }) => opponent::Opponent::standing(eye, look),
            None => opponent::Opponent::new(eye, forward, floor)?,
        };
        self.rival.skill = skill;
        self.disperses();
        let armed = self.truce.map_or([true; 2], |truce| truce.armed);
        for ((s, f), armed) in self.settings.into_iter().zip(&mut self.fighters).zip(armed) {
            f.reset();
            s.ready(f);
            if !armed {
                f.disarm();
            }
        }
        for man in self.bench.iter_mut().flatten() {
            man.reset();
            self.settings[1].ready(man);
            man.disarm();
        }
        self.swung = [0; 2];
        self.marked.fill(false);
        self.steps = 0;
        self.alert.reset();
        self.rival.ready = self.alert.on;
        self.target.reset();
        self.bind = Default::default();
        self.cue = ("", 0.);
        self.history.clear();
        self.news.clear();
        self.held = 0.;
        self.early = None;
        self.effects.reset();
        self.flesh.reset();
        self.wood = None;
        self.lying.clear();
        self.rooms = AT_FIRST;
        // Whoever stands there now still does.
        let second = self.who[1];
        if !self.housed(second) {
            let empty = self.rooms.iter().position(Option::is_none);
            self.enter(empty.unwrap_or(1), second);
        }
        Ok(())
    }

    /// What everybody wears now, one bit for each fitted item, and what his
    /// armour weighs.
    pub(crate) fn dress(&mut self, dress: &[u32], burdens: &[Burden]) {
        for (man, (&now, &burden)) in dress.iter().zip(burdens).enumerate() {
            if let Some(man) = self.man_mut(man) {
                man.fasten(now);
                man.anatomy.put_on(now);
                man.burden = burden;
            }
        }
        self.flesh.dress(dress);
    }

    /// Seconds since both men took their places.
    fn time(&self) -> f32 {
        self.steps as f32 * STEP
    }

    /// The button is down and the mouse moves the sword, not the view.
    pub(crate) fn aiming(&self) -> bool {
        self.fighters[0].stroke.pressed() || self.fighters[0].fists.pressed()
    }

    /// He is on his feet with a sword in his hand, and may use it.
    pub(crate) fn armed(&self) -> bool {
        let player = &self.fighters[0];
        let may = self.truce.is_none_or(|truce| truce.free) && player.plea.is_none();
        !player.response.down() && player.sword.held() && may && !player.has_done()
    }

    /// His hands are free for something else.
    pub(crate) fn bare(&self) -> bool {
        self.fighters[0].bare
    }

    /// The water carries him, or it does not any more. Then no foot of his has
    /// to be under him.
    pub(crate) fn floats(&mut self, on: bool) {
        self.fighters[0].support.floats = on;
    }

    /// Both his hands are on a load.
    pub(crate) fn laden(&self) -> bool {
        self.fighters[0].hold.is_some()
    }

    /// Nobody fights from the next start on, or the two of them do again.
    pub(crate) fn agree(&mut self, truce: Option<Truce>) {
        self.truce = truce;
        self.begin(false);
    }

    /// He has no fight on his hands and stands on his own feet.
    pub(crate) fn at_peace(&self) -> bool {
        !self.rival.ready && !self.fighters[1].response.down()
    }

    /// Where the other man stands, and which way he looks.
    pub(crate) fn other(&self) -> (Vec3, Vec2) {
        let front = (self.fighters[1].last.as_ref())
            .and_then(|f| f.facing)
            .map_or(Vec3::NEG_Y, |q| q * Vec3::NEG_Y);
        (self.rival.eye, front.truncate())
    }

    /// What he carries in both hands during the next step.
    pub(crate) fn carry(&mut self, hold: Option<Hold>) {
        self.fighters[0].hold = hold;
    }

    pub(crate) fn press(&mut self, down: bool) {
        let armed = self.armed();
        if down {
            self.early = self.fighters[0].draws().then_some(true);
        } else if self.early.is_some() {
            // A click before the sword is out means nothing.
            self.early = armed.then_some(false);
        }
        if self.early.is_some() {
            if armed && down {
                self.ring.asks = true;
                self.picks();
            }
            return;
        }
        let boxes = self.boxes();
        if (armed || boxes) && down {
            self.alert.rise();
        }
        if boxes || !down {
            self.fighters[0].fists.press(down);
        }
        if armed && down {
            self.ring.asks = true;
            self.picks();
        }
        if armed || !down {
            self.fighters[0].stroke.press(down);
        }
    }

    /// The sword is his to use now, and the button went down before that.
    fn begins(&mut self) {
        if self.fighters[0].draws() {
            return;
        }
        if let Some(held) = self.early.take()
            && self.armed()
        {
            self.press(true);
            if !held {
                self.press(false);
            }
        }
    }

    /// Whether the sword took this movement of the mouse.
    pub(crate) fn drag(&mut self, motion: Vec2) -> bool {
        let man = &mut self.fighters[0];
        man.stroke.drag(motion) || man.fists.drag(motion)
    }

    pub(crate) fn cover(&mut self, active: bool) {
        if active {
            self.early = None;
        }
        if active && (self.armed() || self.boxes()) {
            self.alert.rise();
        }
        self.fighters[0].fists.covers = active && self.boxes();
        self.fighters[0].stroke.cover(active);
    }

    pub(crate) fn cancel(&mut self) {
        self.early = None;
        self.fighters[0].stroke.cancel_input();
        self.fighters[0].fists.cancel();
        self.fighters[0].fists.covers = false;
    }

    pub(crate) fn framing(&self, eye: Vec3, forward: Vec3) -> f32 {
        if !self.alert.on {
            return 0.;
        }
        let d = (self.meant().1 - eye).truncate();
        let side = d
            .normalize_or_zero()
            .dot(forward.truncate().normalize_or_zero());
        let subject = ((side - 0.29) / 0.48).clamp(0., 1.);
        subject * ((4.35 - d.length()) / 1.85).clamp(0., 1.)
    }

    pub(crate) fn down(&self) -> bool {
        self.fighters[0].response.down()
    }

    /// Nothing has thrown the player off his balance so far.
    #[cfg(test)]
    pub(crate) fn stands_firm(&mut self) {
        self.fighters[0].support = Default::default();
    }

    /// The player has so much of his strength, as far as he has eaten and
    /// slept.
    pub(crate) fn feel(&mut self, vigour: f32) {
        self.fighters[0].vigour = vigour;
    }

    /// The player has learnt so much.
    pub(crate) fn knows(&mut self, trained: Trained) {
        self.fighters[0].trained = trained;
    }

    /// How many blows the player has warded off since the start, with his
    /// sword and with his forearms.
    pub(crate) fn warded(&self) -> [u32; 2] {
        let man = &self.fighters[0];
        [man.parries, man.fists.stopped]
    }

    /// Something that he holds changes his speed by so much.
    pub(crate) fn pulls(&mut self, by: Vec2) {
        self.fighters[0].support.shove(by);
    }

    pub(crate) fn constrain(&mut self, floor: &Footing, from: Vec3, next: Vec3, dt: f32) -> Vec3 {
        if self.down() || dt <= 0. {
            return from;
        }
        let him = &self.fighters[0];
        let able = if him.leans {
            1.
        } else {
            him.response.capacity()
        };
        let mut step = (next - from).truncate() * able;
        if self.alert.on {
            step = self.fighters[0].pace(step / dt) * dt;
            step = self.follow_up(from, step, dt);
            step += self.steps_in(from, dt) * dt;
            step = self.keep_measure(from, step, dt);
        }
        let men: Vec<usize> = self.led().filter(|man| !self.lies(*man)).collect();
        let mut met = vec![];
        // The way out of one can lead into the next.
        for again in 0..men.len().min(2) {
            for &man in &men {
                let Some((eye, _)) = self.stands(man) else {
                    continue;
                };
                let apart = (from - eye).truncate();
                let away = apart.normalize_or(Vec2::X);
                // He may close the gap, and gives way without a leap where they
                // already stand too close.
                let deep = ROOM - apart.length();
                let least = deep.min(0.6 * dt);
                let along = step.dot(away);
                if along < least {
                    step += away * (least - along);
                    met.extend((again == 0).then_some((man, away)));
                }
            }
        }
        for (man, away) in met {
            self.collide(man, away);
        }
        let goal = (step / dt).clamp_length_max(5.8);
        self.fighters[0].travel(floor, from, goal, dt)
    }

    /// Two men run into each other. They share what speed they had towards one
    /// another, the heavier one less of it, and the one who is run into has to
    /// find his feet again. `away` leads from the other man to the player.
    fn collide(&mut self, man: usize, away: Vec2) {
        let [a, second] = &mut self.fighters;
        let beside = self.bench[man].as_mut();
        let b = beside.unwrap_or(second);
        let closing = (b.support.velocity() - a.support.velocity()).dot(away);
        if closing < 0.6 {
            return;
        }
        let part = closing / (a.burden.mass() + b.burden.mass());
        a.support.shove(away * part * b.burden.mass());
        let push = -away * part * a.burden.mass();
        b.support.shove(push);
        if closing > 1.6 {
            b.struck_by = Some(self.who[0]);
            let pose = b.reached.pose;
            b.response.shoved(push);
            b.stop(pose, b.response.stagger + 0.10);
            self.record(
                serde_json::json!({"kind":"shove","time":self.time(),"by":0,"speed":closing}),
            );
        }
    }

    pub(crate) fn hint(&self) -> &'static str {
        if self.down() {
            return "You fell     /     R   Restart";
        }
        if self.truce.is_some_and(|truce| !truce.free) {
            return "";
        }
        // Nobody begins again in the village.
        let bout = self.truce.is_none();
        match self.fighters[1].response.state {
            // Afterwards he may go wherever he likes.
            _ if !self.alert.on || !bout => {}
            State::BledOut => return "Opponent bled out     /     R   Restart",
            State::Fallen | State::Catastrophic => return "Opponent fell     /     R   Restart",
            State::Standing => {}
        }
        if !self.fighters[0].sword.held() && bout {
            return "Grip lost     /     R   Restart";
        }
        if self.cue.1 > 0. {
            return self.cue.0;
        }
        if self.alert.on && self.fighters[0].is_disarmed() {
            return "You have lost your sword     /     Hold Z   Give up";
        }
        if self.fighters[0].response.flow > 0.01 {
            return if self.alert.on && !bout {
                "Bleeding     /     Hold Z   Give up"
            } else {
                "Bleeding"
            };
        }
        if self.time() < 6. && !self.alert.on && bout {
            return "Q   Fight the other man     /     Left mouse to strike     /     Right mouse to guard";
        }
        ""
    }

    /// `behind` is how long before the latest step the display looks.
    pub(crate) fn apply(&self, pose: &mut Pose, moment: &Moment, behind: f32) {
        self.flesh.apply(pose, behind);
        for (man, slots) in self.slots.iter().enumerate() {
            let Some(fighter) = self.man(man) else {
                continue;
            };
            // A severed hand takes the sword with it. A broken arm turns it.
            let shown = moment.of(man).map(|(_, sword)| sword);
            let whole = shown.unwrap_or_else(|| fighter.shown());
            let held = fighter.sword.held() && fighter.waster.is_none();
            let sword = self.flesh.sword(man, whole.matrix(), held, pose, behind);
            let own = fighter.own_sword();
            for (make, parts) in Make::all().iter().zip(slots.chunks(2)) {
                let his = own.is_some_and(|own| std::ptr::eq(make, own));
                for i in parts {
                    pose.transforms[*i] = if his { sword } else { STOWED.matrix() };
                }
            }
        }
        self.effects.apply(pose, &self.drops, behind);
        if let Some(Ok(camera)) = self.close_up(pose) {
            pose.camera = camera;
        }
    }

    pub(crate) fn moment(&self) -> Moment {
        Moment {
            frames: self
                .fighters
                .each_ref()
                .map(|f| f.last.clone().expect("take places before drawing")),
            swords: self.fighters.each_ref().map(Fighter::shown),
            sheath: self.fighters[0].sheath(),
            mark: self.mark(),
            who: self.who,
            round: self.round(),
            wood: self.wood_now(),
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
        self.begins();
        if self.ring.asks {
            self.picks();
        }
        self.consider(eye, dt);
        self.holds();
        self.mercy(eye, dt);
        self.puts_wood_down(floor, dt);
        self.teach();
        self.fighters[0].stroke.lower(!self.alert.on, dt);
        if let Some((feet, yaw)) = self.fighters[1].stands_up() {
            let walk = &self.fighters[1].walk;
            self.rival.stands_up(walk, feet, yaw, floor);
        }
        self.gather(eye, dt);
        let menace = self.threatens(self.who[1]);
        let [man, other] = &mut self.fighters;
        let enemy = (self.rival).advance(man, other, menace, eye, floor, dt);
        let gap = if self.fighters.iter().any(|f| f.response.down()) {
            f32::INFINITY
        } else {
            (eye - self.rival.eye).truncate().length()
        };
        let lines = self.fighters.each_ref().map(|f| f.stroke.line());
        for (f, line) in self.fighters.iter_mut().zip([lines[1], lines[0]]) {
            f.stroke.measure(gap, dt);
            f.stroke.watch(line.filter(|_| gap < 2.2), dt);
        }
        self.take_aim(&player, eye, dt);
        self.squares_up(eye);
        let mut frames = [player, enemy];
        for (f, frame) in self.fighters.iter_mut().zip(&frames) {
            f.stroke.climb(f.rise(frame, floor), dt);
        }
        let before = self.fighters.each_ref().map(|f| f.sword.blade());
        let held = self.fighters.each_ref().map(|f| f.sword.held());
        let states = self.fighters.each_ref().map(|f| f.response.state);
        let stood = self.fighters.each_ref().map(|f| f.fall.is_none());
        let place = captive::Place {
            floor,
            wood: self.wood,
        };
        let rises = self.may_rise();
        let intents: [Intent; 2] =
            std::array::from_fn(|i| self.fighters[i].intend(&mut frames[i], dt, &place, rises));
        let mut beside = self.surround(eye, &place, rises, dt);
        self.meet(&mut frames, &mut beside, dt);
        self.contend(&frames, &intents, floor, dt);
        for ((f, frame), intent) in self.fighters.iter_mut().zip(&mut frames).zip(&intents) {
            if let Some(command) = &intent.command {
                f.walk.finish_weapon(frame, command, f.muscles.angle);
                f.show(frame, 0..1);
            }
            f.keep(frame, intent, floor, dt);
        }
        self.close_ring(beside, floor, dt);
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
            for (i, stood) in stood.into_iter().enumerate() {
                if stood && self.fighters[i].fall.is_some() {
                    let state = format!("{:?}", self.fighters[i].response.state);
                    let support = self.fighters[i].support.gauge;
                    self.record(serde_json::json!({"kind":"down","time":self.time(),"who":i,"state":state,"support":support}));
                }
            }
            self.settle(before, &frames, &intents, floor);
            self.reckon(held, states);
            self.bleed(dt);
            let men = bench::everybody(&self.fighters, self.who, &self.bench);
            let bleeds = |who: Option<usize>| {
                let who = who?;
                let man = men[who]?;
                let place = self.who.iter().position(|it| *it == who);
                let share = match man.response.down() {
                    true => (1. - man.response.lost) * 0.3,
                    false => 1.,
                };
                let sword = self.flesh.taken(who);
                Some(blood::Bleeds {
                    frame: place.map_or(man.last.as_ref(), |place| Some(&frames[place]))?,
                    sword: sword.unwrap_or_else(|| man.shown().matrix()),
                    make: man.own_sword().unwrap_or_default(),
                    flow: man.response.flow * share,
                })
            };
            self.effects.advance(self.rooms.map(bleeds), dt, floor);
        }
        for (f, frame) in self.fighters.iter_mut().zip(frames) {
            f.earlier = f.last.replace(frame);
        }
        for (place, man) in self.who.into_iter().enumerate() {
            let [own, other] = [place, 1 - place].map(|place| &self.fighters[place]);
            if other.swings > self.swung[1 - place] {
                self.flesh.expect(man);
            }
            for wound in &own.wounds {
                self.flesh.open(man, wound);
            }
        }
        let men = bench::everybody(&self.fighters, self.who, &self.bench);
        self.flesh.advance(&men, dt, floor);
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
            "capacity": f.response.capacity(), "limbs": f.response.limbs,
            "parries": f.parries, "swings": f.swings, "contacts": f.contacts,
            "cuts": f.wounds.iter().map(wound::Wound::report).collect::<Vec<_>>()
        }))})
    }
}
