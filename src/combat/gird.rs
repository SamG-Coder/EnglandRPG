//! The sword at his side. His hand goes to the hilt, draws the blade out of
//! the scabbard along its own length and lets it sink, or does all of that
//! the other way round. One time leads through the whole of it, so that he
//! can change his mind on the way. The sword has no weight until it is out.
use super::{
    Duel, Fighter, Footing, Frame, Intent, Make, Sword, Vec3,
    hang::{HANDLE, Hang, MOUTH},
    stroke::{CARRY, ease},
};
use crate::people::{Guard, Rigid, WeaponArm, joint::WAIST};
use glam::{Mat3, Quat};

/// Seconds until his hand has the hilt, until the point is out of the
/// scabbard, until the sword is his to use, and until it has sunk. For the
/// last tenth of a second before it is out his hand stays up there.
const TAKEN: f32 = 0.40;
const CLEAR: f32 = 1.10;
const FREE: f32 = 1.20;
const OUT: f32 = 1.70;
/// Seconds in which his body goes over from that to his guard.
const TURNS: f32 = 0.20;
/// He puts it back at this share of the pace.
const BACK: f32 = 0.8;
/// A blade for both hands sinks and rises at this share of it, or its weight
/// would swing the point into the ground.
const LONG: f32 = 0.55;
/// Seconds in which his arm goes over from the walk.
const OVER: f32 = 0.20;

/// Which way the blade and its edge lie in his rest pose as the left hand
/// tips it to meet the right one, and how far the middle of the handle is
/// from the belt then.
const MET: [Vec3; 2] = [
    Vec3::new(0.550, 0.817, -0.174),
    Vec3::new(0.562, -0.516, -0.646),
];
const MET_HANDLE: f32 = 0.118;
/// The same at the moment when the point leaves the scabbard. The left hand
/// has it there by so many seconds before, and afterwards lets it hang again
/// until this moment.
const LEAVES: [Vec3; 2] = [
    Vec3::new(0.592, 0.247, -0.766),
    Vec3::new(0.499, -0.851, 0.106),
];
const LAST: f32 = 0.06;
const LOOSE: f32 = 1.45;
/// His right hand gets so far away from the belt, in metres. For a longer
/// blade the left one draws the scabbard back in this time.
const REACH: f32 = 0.750;
const PULLED: [f32; 2] = [0.50, 0.95];

/// His arm on the way, from row to row a tenth of a second: how high the
/// hand is, how far the trunk turns, and the joints. A search found it. The
/// blade goes through one place on an even motion, the wrist stays near
/// straight and hand and forearm keep off his clothes.
const WAY: [[f32; 9]; 18] = [
    [0.726, 0., -0.12, 0.17, 0.06, 0.13, -0.02, -0.05, 0.13],
    [0.758, 0.024, 0., 0.226, 0.279, 0.291, -0.246, -0.076, 0.188],
    [
        0.857, 0.113, 0.21, 0.24, 0.691, 0.603, -0.661, -0.119, 0.304,
    ],
    [
        0.969, 0.271, 0.393, 0.226, 1.124, 0.954, -1.076, -0.164, 0.434,
    ],
    [1.019, 0.39, 0.441, 0.227, 1.401, 1.229, -1.3, -0.211, 0.515],
    [
        1.056, 0.273, 0.536, 0.467, 1.309, 1.33, -1.266, -0.273, 0.424,
    ],
    [
        1.153, 0.118, 0.746, 0.704, 1.275, 1.43, -1.24, -0.332, 0.316,
    ],
    [
        1.302, 0.015, 1.058, 0.887, 1.277, 1.541, -1.186, -0.387, 0.268,
    ],
    [
        1.461, -0.056, 1.412, 1.02, 1.282, 1.622, -1.086, -0.446, 0.268,
    ],
    [
        1.586, -0.135, 1.73, 1.11, 1.279, 1.637, -0.96, -0.525, 0.298,
    ],
    [
        1.653, -0.211, 1.912, 1.165, 1.266, 1.575, -0.857, -0.637, 0.335,
    ],
    [
        1.63, -0.203, 1.854, 1.158, 1.288, 1.497, -0.866, -0.661, 0.344,
    ],
    [
        1.522, -0.121, 1.517, 1.102, 1.242, 1.273, -0.899, -0.488, 0.312,
    ],
    [
        1.301, -0.05, 1.03, 0.974, 1.085, 0.967, -0.838, -0.344, 0.281,
    ],
    [
        1.041, -0.014, 0.547, 0.773, 0.827, 0.65, -0.671, -0.234, 0.252,
    ],
    [
        0.839, -0.001, 0.174, 0.526, 0.515, 0.383, -0.427, -0.151, 0.213,
    ],
    [
        0.749, 0.002, -0.044, 0.293, 0.225, 0.206, -0.173, -0.089, 0.165,
    ],
    [0.726, 0., -0.12, 0.17, 0.06, 0.13, -0.02, -0.05, 0.13],
];

/// A blade for both hands is longer than his arm hangs high. While it sinks
/// his elbow stays bent by so much more, at the end and on the way there, in
/// radians.
const ELBOW: [f32; 2] = [0.125, 0.40];

/// His left hand at the mouth of the scabbard, by the joints of the arm.
/// The elbow is out of the way of the point. From when to when it goes there,
/// tips the sword and goes back.
const STEADY: [f32; 7] = [-0.224, 0.715, 0.764, 1.352, 0.049, -0.442, 0.126];
const THERE: [f32; 2] = [0., 0.26];
const TIPS: [f32; 2] = [0.08, 0.42];
const AWAY: [f32; 2] = [1.05, 1.50];
/// How far this arm hangs out from his side as long as the sword or an empty
/// scabbard is under it, in radians.
const ASIDE: f32 = 0.16;

/// At the side of a man in the rest pose: from its pommel to its point, from
/// one end of the cross to the other, and how far his arm hangs out for it.
#[cfg(test)]
pub(crate) fn at_rest(stature: f32, make: &Make) -> ([[Vec3; 2]; 2], f32) {
    let sword = super::hang::at_rest(stature, make.steel[1]);
    let apart = |of: fn(&Vec3) -> f32| {
        let by = |a: &Vec3, b: &Vec3| of(a).total_cmp(&of(b));
        let ends = [make.ends().min_by(by), make.ends().max_by(by)];
        ends.map(|end| sword.point(end.unwrap()))
    };
    ([apart(|p| p.z), apart(|p| p.x)], ASIDE)
}

/// A smooth line through the rows.
fn way(at: f32) -> [f32; 9] {
    let x = (at * 10.).clamp(0., WAY.len() as f32 - 1.);
    let i = (x as usize).min(WAY.len() - 2);
    let t = x - i as f32;
    let [a, b, c, d] = [i.saturating_sub(1), i, i + 1, (i + 2).min(WAY.len() - 1)].map(|i| WAY[i]);
    std::array::from_fn(|k| {
        let (a, b, c, d) = (a[k], b[k], c[k], d[k]);
        let bend = 2. * a - 5. * b + 4. * c - d + (3. * (b - c) + d - a) * t;
        b + 0.5 * t * (c - a + t * bend)
    })
}

pub(super) struct Gird {
    /// He wants it in his hand, but does not reach for it yet.
    drawn: bool,
    waits: bool,
    /// Seconds along the way out.
    at: f32,
    /// His arm goes where the stroke asks, and how far his body does so too.
    guards: bool,
    taken_up: f32,
    /// Where the sword is, and where it was a step ago.
    place: [Rigid; 2],
    palm: Rigid,
    /// How it lay in his palm when the scabbard took it back.
    lay: Rigid,
}

impl Gird {
    pub fn new(drawn: bool) -> Self {
        Self {
            drawn,
            waits: false,
            at: if drawn { OUT } else { 0. },
            guards: drawn,
            taken_up: f32::from(u8::from(drawn)),
            place: [super::STOWED; 2],
            palm: Rigid::ID,
            lay: Rigid::ID,
        }
    }

    pub fn shift(&mut self, by: Vec3) {
        let all = self.place.iter_mut().chain([&mut self.palm]);
        all.for_each(|it| it.offset += by);
    }

    pub fn wanted(&self) -> bool {
        self.drawn
    }

    /// The sword is his to use.
    pub fn free(&self) -> bool {
        self.at >= FREE
    }

    /// Where the sword is, and where it was a step before.
    pub fn place(&self) -> [Rigid; 2] {
        self.place
    }

    /// It is in his hand, and has been there for a while.
    pub fn holds(&mut self) {
        *self = Self {
            drawn: self.drawn,
            guards: true,
            ..Self::new(true)
        };
    }

    /// His left hand has nothing to do at the girdle.
    pub fn rests(&self) -> bool {
        self.at <= 0. || self.at >= AWAY[1]
    }

    /// His fingers close, or are closed, on a handle that has no weight yet.
    pub fn grasps(&self) -> bool {
        let from = if self.drawn { -0.06 } else { 0.06 };
        !self.free() && self.at > TAKEN + from
    }

    /// The pose to reach for while he draws this sword, and then what the
    /// stroke asks.
    pub fn pose(&self, stroke: Guard, make: &Make) -> Guard {
        if self.guards && self.taken_up >= 1. {
            return stroke;
        }
        let [height, turn, mut joints @ ..] = way(self.at);
        if make.left.is_some() {
            let sinks = ((self.at - FREE) / (OUT - FREE)).clamp(0., 1.);
            let [ends, bends] = ELBOW;
            joints[3] += ends * ease(sinks) + bends * (sinks * std::f32::consts::PI).sin();
        }
        let way = Guard {
            grip: Vec3 {
                z: height,
                ..CARRY.grip
            },
            turn,
            joints: Some(joints),
            ..CARRY
        };
        let arm = if self.guards { stroke } else { way };
        arm.on(way.blend(stroke, ease(self.taken_up)))
    }

    /// Before a foe he takes his guard as soon as the sword is his to use. If
    /// he let it sink first, its point would come down into the ground that
    /// he walks over.
    fn take_up(&mut self, guards: bool, dt: f32) {
        self.guards = self.at >= OUT || guards && self.free();
        let step = if self.guards { dt } else { -dt } / TURNS;
        self.taken_up = (self.taken_up + step).clamp(0., 1.);
    }

    /// How far his arm goes where the stroke asks.
    pub fn follows(&self) -> f32 {
        ease(self.taken_up)
    }

    /// How far his arm is no longer that of the walk.
    pub fn share(&self) -> f32 {
        self.since([0., OVER])
    }

    /// How much of the way between these two moments is behind him.
    fn since(&self, [from, to]: [f32; 2]) -> f32 {
        ease((self.at - from) / (to - from))
    }

    /// How far his left hand is at the mouth of the scabbard.
    fn steadies(&self) -> f32 {
        self.since(THERE) * (1. - self.since(AWAY))
    }

    /// Where the sword is as long as the scabbard has it, and where the
    /// scabbard is: its place at the belt, which way it goes and its edge. The
    /// blade always goes through that place, and the handle comes to the hand.
    /// Both lie the same way until the point is out.
    fn hung(
        &self,
        side: Rigid,
        hang: &Hang,
        palm: Option<Rigid>,
        point: f32,
    ) -> (Rigid, [Vec3; 3]) {
        let tipped = self.since(TIPS);
        let turned = |all: [Vec3; 2]| all.map(|v| side.rotation * v);
        let [blade, edge] = turned(MET);
        let blade = hang.way.lerp(blade, tipped).normalize();
        let edge = hang.edge.lerp(edge, tipped);
        let hilt = hang.belt - (HANDLE + (MET_HANDLE - HANDLE) * tipped) * blade;
        let free = self.since([CLEAR, FREE]);
        let palm = palm.map(|palm| palm.then(Rigid::ID.between(self.lay, free)));
        let (hilt, edge) = palm.map_or((hilt, edge), |palm| {
            let share = self.since([TAKEN - 0.10, TAKEN + 0.08]);
            let own = palm.rotation * Vec3::X;
            (hilt.lerp(palm.offset, share), edge.lerp(own, share))
        });
        let blade = (hang.held(side, edge) - hilt).normalize();
        let edge = edge.reject_from_normalized(blade).normalize();
        let leaves = self.since([CLEAR - LAST, CLEAR]);
        let [last, last_edge] = turned(LEAVES);
        let way = blade.lerp(last, leaves).normalize();
        let its_edge = edge.lerp(last_edge, leaves);
        let back = (point + HANDLE - MOUTH - REACH).max(0.) * self.since(PULLED);
        let lies = [hang.held(side, its_edge) + back * way, way, its_edge];
        let held = Rigid {
            rotation: Quat::from_mat3(&Mat3::from_cols(edge, blade.cross(edge), blade)),
            offset: hilt,
        };
        let shown = palm.map_or(held, |palm| held.between(palm, free));
        (shown, lies)
    }
}

impl Fighter {
    /// This is the sword he owns, and he wants it in his hand or at his side.
    /// When he takes his place it is there already. Another sword takes the
    /// place of the first only at his side.
    pub(super) fn wear(&mut self, make: Option<&'static Make>, drawn: bool) {
        let off = self.hang.get_or_insert_default().off;
        if let Some(waster) = &mut self.waster {
            // It stays at his side as long as he has something else in his hand.
            waster.own = make;
            return;
        }
        let Some(gird) = &mut self.gird else {
            if let Some(make) = make {
                self.gird = Some(Gird::new(drawn));
                self.sword.make = make;
                if drawn {
                    self.bare = false;
                    self.arm = WeaponArm::with(make.steel);
                    self.sword = Sword::new(make);
                }
            }
            return;
        };
        let same = make.is_some_and(|make| std::ptr::eq(make, self.sword.make));
        gird.drawn = drawn && same && off.is_none();
        // Somebody else has taken the one that he let fall.
        let gone = !same && gird.free() && !self.sword.held();
        if gone {
            *gird = Gird::new(false);
            self.disarm();
        }
        if gone || !same && self.gird.as_ref().is_some_and(|gird| gird.at <= 0.) {
            match make {
                Some(make) => self.sword.make = make,
                None => self.gird = None,
            }
        }
    }

    /// He wants his sword in his hand, or at his side.
    pub(super) fn reach(&mut self, drawn: bool) {
        let off = self.hang.as_ref().is_some_and(|hang| hang.off.is_some());
        if let Some(gird) = self.gird.as_mut().filter(|_| self.waster.is_none()) {
            gird.drawn = drawn && !off;
        }
    }

    /// He draws his sword, and it is not his to use yet. Out of the scabbard
    /// it still points behind him. A stroke from there would have to go
    /// through him.
    pub(super) fn draws(&self) -> bool {
        let front = self.last.as_ref().and_then(|frame| frame.facing);
        let front = front.unwrap_or(Quat::IDENTITY) * Vec3::NEG_Y;
        let blade = self.sword.blade();
        let behind = (blade.tip - blade.base).dot(front) < 0.;
        let soon = |gird: &Gird| gird.wanted() && (!gird.free() || gird.at < OUT && behind);
        !self.response.down() && self.gird.as_ref().is_some_and(soon)
    }

    /// His hand does not go to the hilt as long as this is so.
    pub(super) fn dally(&mut self, waits: bool) {
        if let Some(gird) = &mut self.gird {
            gird.waits = waits;
        }
    }

    /// One step of drawing it or putting it away, before his arm moves.
    pub(super) fn draw(&mut self, dt: f32) {
        let Some(gird) = &mut self.gird else {
            return;
        };
        let before = gird.at;
        if self.response.down() {
            // What he had in his hand falls with him.
            if !gird.free() && before > TAKEN {
                gird.at = FREE;
                self.sword.take(gird.place, dt);
                self.sword.drop();
            } else if !gird.free() {
                gird.at = 0.;
            }
            return;
        }
        if gird.free() && !self.sword.held() {
            // It fell out of his hand. The other one leaves the scabbard.
            gird.at = (before + dt).min(OUT);
            gird.take_up(false, dt);
            return;
        }
        // Whoever gives up leaves it at his side, or has it in his hand until
        // he lets go of it.
        let out = match self.plea {
            Some(_) => self.sword.held(),
            None => gird.drawn && (before > 0. || !gird.waits),
        };
        let long = gird.free() && self.sword.make.left.is_some();
        let pace = if long { LONG } else { 1. };
        gird.at = if out {
            (before + pace * dt).min(OUT)
        } else {
            (before - pace * BACK * dt).max(0.)
        };
        // When he puts it away he ends his stroke first and leaves his guard.
        if gird.free() && !out && !self.stroke.sunk() {
            gird.at = OUT;
        }
        gird.take_up(!self.stroke.at_peace(), dt);
        if before <= 0. && gird.at > 0. {
            self.bare = false;
            // Nothing in his hand has to keep clear of him yet.
            self.arm = WeaponArm::with([0.; 2]);
            self.bid = Default::default();
            self.muscles.rest();
        } else if before > 0. && gird.at <= 0. {
            self.bare = true;
        }
        let slides = |to: f32| (before < to) != (gird.at < to);
        if slides(if out { TAKEN } else { FREE }) {
            self.slid = Some(gird.place[0].offset);
        }
        if before < FREE && gird.free() {
            self.arm.steel = self.sword.make.steel;
            self.sword.take(gird.place, dt);
        } else if before >= FREE && !gird.free() {
            self.arm.steel = [0.; 2];
            gird.lay = gird.palm.undo().then(self.sword.placement());
            self.sword.leave();
        }
    }

    /// Where the sword and its scabbard are at the end of the step, and how
    /// much of the pose is still that of the walk.
    pub(super) fn keep(&mut self, frame: &mut Frame, intent: &Intent, floor: &Footing, dt: f32) {
        let Some(hang) = &mut self.hang else {
            return;
        };
        let at_side = self.waster.and_then(|waster| waster.own);
        let filled = self.gird.as_ref().is_some_and(|gird| gird.at < CLEAR) || at_side.is_some();
        let blade = at_side.unwrap_or(self.sword.make).steel[1];
        hang.swing(
            (&*self.walk, &*frame),
            self.belt,
            (blade, filled),
            floor,
            dt,
        );
        let Some(gird) = &mut self.gird else {
            return;
        };
        let palm = intent.command.as_ref().map(|command| {
            let hilt = command.links(command.base, self.muscles.angle).hilt;
            Rigid {
                rotation: Quat::from_mat4(&hilt),
                offset: hilt.w_axis.truncate(),
            }
        });
        let own = super::rise::hand(frame);
        if let Some((walking, share)) = &intent.walking {
            let closed = frame.joints;
            frame.leave(walking, gird.share().min(*share));
            if intent.palms.is_some() {
                frame.close(&closed);
            }
        }
        let share = gird.steadies();
        if share > 0. {
            self.walk.lay_left(frame, STEADY, share);
        }
        // Unless he has a load in his arms.
        let free = 1. - self.hold.map_or(0., |hold| hold.share.clamp(0., 1.));
        // On guard he holds this arm somewhere else.
        let empty = if hang.scabbard || at_side.is_some() {
            self.reached.pose.ease
        } else {
            0.
        };
        let under = (1. - gird.since([TAKEN, CLEAR])).max(empty);
        let raised = self.plea.map_or(self.fists.up(), |plea| plea.hands()[1]);
        let aside = ASIDE * under * free * (1. - share) * (1. - raised);
        if aside > 0. {
            self.walk.part_left(frame, aside);
        }
        gird.palm = palm.unwrap_or(gird.palm);
        let mut place = self.sword.placement();
        if gird.at < LOOSE {
            let (hung, lies) = gird.hung(frame.joint(WAIST), hang, palm, blade);
            hang.follow(lies, 1. - gird.since([CLEAR, LOOSE]));
            place = if gird.free() { place } else { hung };
        }
        if let Some(waster) = &mut self.waster {
            let hung = Gird::new(false).hung(frame.joint(WAIST), hang, None, blade);
            waster.side = at_side.map_or(super::STOWED, |_| hung.0);
            if at_side.is_some() {
                hang.follow(hung.1, 1.);
            }
        }
        if let Some((lay, share)) = intent.palms {
            let now = own.undo().then(place);
            place = super::rise::hand(frame).then(lay.between(now, share));
        }
        gird.place = [intent.takes.unwrap_or(place), gird.place[0]];
    }

    /// He has no sword in his hand, nor a hand on its hilt.
    pub(super) fn sheathed(&self) -> bool {
        match &self.gird {
            Some(gird) => gird.at <= 0. || gird.free() && !self.sword.held(),
            None => self.bare,
        }
    }

    /// The sword at his side goes along with a pose that is not of the fight.
    pub(super) fn take_along(&mut self, frame: &mut Frame) {
        let gird = self.gird.as_mut().filter(|gird| gird.at <= 0.);
        let Some((gird, hang)) = gird.zip(self.hang.as_mut()) else {
            return;
        };
        if !self.response.down() {
            self.walk.part_left(frame, ASIDE);
        }
        let blade = self.sword.make.steel[1];
        hang.rest(frame, self.belt, (blade, true));
        let (place, _) = gird.hung(frame.joint(WAIST), hang, None, blade);
        gird.place = [place, gird.place[0]];
    }

    /// Where his sword is, in his hand or at his side.
    pub(super) fn shown(&self) -> Rigid {
        let off = self.hang.as_ref().and_then(|hang| hang.off);
        if let Some(waster) = &self.waster {
            return waster.side;
        }
        match &self.gird {
            Some(gird) => off.unwrap_or(gird.place[0]),
            None => self.sword.placement(),
        }
    }
}

impl Duel {
    /// The sword that the player owns, and whether he wants it in his hand.
    pub(crate) fn gird(&mut self, make: Option<&'static Make>, drawn: bool) {
        let man = &mut self.fighters[0];
        man.wear(make, drawn);
        let done = man.gird.as_ref().is_some_and(|gird| !gird.drawn);
        if done {
            man.stroke.leaves_off();
        }
        if done && !man.bare && !man.stroke.in_use() {
            self.alert.sink();
        }
    }

    /// He has a scabbard at his side, whether a sword is in it or not.
    pub(crate) fn sling(&mut self, scabbard: bool) {
        self.fighters[0].hang.get_or_insert_default().scabbard = scabbard;
    }

    /// Nothing moves behind a page. The sword that he has chosen there is at
    /// his side at once, and one that he has given away is gone. True if he
    /// had another one before, or another belt.
    pub(crate) fn change(&mut self, make: Option<&'static Make>, drawn: bool) -> bool {
        let man = &mut self.fighters[0];
        let moved = (man.hang.as_ref()).is_none_or(|hang| hang.moved(man.belt));
        if man.waster.is_some() {
            man.wear(make, drawn);
            return moved;
        }
        let had = man.gird.as_ref().map(|_| man.sword.make.index());
        if had == make.map(Make::index) {
            return moved;
        }
        if man.gird.take().is_some() {
            man.disarm();
        }
        man.wear(make, drawn);
        true
    }

    /// He sits or lies, or no longer does. At his side the sword would go
    /// through the seat or the bed, so for so long it lies there.
    pub(crate) fn lay_aside(&mut self, there: Option<Rigid>) {
        let man = &mut self.fighters[0];
        let hangs = man.gird.as_ref().is_none_or(|gird| gird.at <= 0.);
        if let Some(hang) = &mut man.hang {
            hang.off = there.filter(|_| hangs);
        }
    }

    /// Where he has laid it for so long.
    pub(crate) fn laid_aside(&self) -> Option<Rigid> {
        self.fighters[0].hang.as_ref()?.off
    }

    /// It hangs at his side, and no hand is on it.
    pub(crate) fn girt(&self) -> bool {
        let gird = self.fighters[0].gird.as_ref();
        gird.is_some_and(|gird| gird.at <= 0.) && self.laid_aside().is_none()
    }

    /// Where on him the belt has it.
    pub(crate) fn belt(&self) -> Vec3 {
        self.fighters[0].belt
    }

    /// Where the sword lies that he has let fall, if he can still take it.
    pub(crate) fn lost(&self) -> Option<Vec3> {
        self.lost_by(0)
    }

    /// He has it at his side again.
    pub(crate) fn regain(&mut self) {
        self.give_back(0);
    }

    /// The same for anybody, by his number in the scene.
    pub(crate) fn lost_by(&self, man: usize) -> Option<Vec3> {
        let man = self.man(man)?;
        let can = man.is_disarmed() && !man.response.down() && man.waster.is_none();
        can.then(|| man.sword.placement().offset)
    }

    pub(crate) fn give_back(&mut self, man: usize) {
        let Some(man) = self.man_mut(man) else {
            return;
        };
        man.has_his_own_again();
        if let Some(gird) = &mut man.gird {
            *gird = Gird::new(false);
            man.takes_heart();
            man.disarm();
        }
    }

    /// The sword that one of the others owns. He draws it when he has to.
    pub(crate) fn arm(&mut self, man: usize, make: Option<&'static Make>) {
        // Nothing can be drawn of a sword for which the scene has no parts.
        let make = make.filter(|_| self.slots.get(man).is_none_or(|own| !own.is_empty()));
        if let Some(man) = self.man_mut(man) {
            let drawn = man.gird.as_ref().is_some_and(|gird| gird.drawn);
            man.wear(make, drawn);
        }
    }
}
