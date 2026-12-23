//! The sword at his side. His hand goes to the hilt, draws the blade out of
//! the girdle along its own length and lets it sink, or does all of that the
//! other way round. One time leads through the whole of it, so that he can
//! change his mind on the way. The sword has no weight until it is out.
use super::{
    Duel, Fighter, Frame, Intent, Make, Sword, Vec3,
    stroke::{CARRY, ease},
};
use crate::people::{Guard, Rigid, WeaponArm, joint::PELVIS};
use glam::{Mat3, Quat};

/// Seconds until his hand has the hilt, until the point is out of the
/// girdle, until the sword is his to use, and until it has sunk.
const TAKEN: f32 = 0.40;
const CLEAR: f32 = 1.00;
const FREE: f32 = 1.10;
const OUT: f32 = 1.60;
/// He puts it back at this share of the pace.
const BACK: f32 = 0.8;
/// Seconds in which his arm goes over from the walk.
const OVER: f32 = 0.20;

/// Where the girdle holds the blade. Then which way the blade and its edge
/// lie, and how far the middle of the handle is from the girdle: at his side,
/// and as the left hand tips it to meet the right one. In the rest pose of a
/// man of middle height.
const GIRDLE: Vec3 = Vec3::new(0.170, -0.122, 0.990);
const LIES: [(Vec3, Vec3, f32); 2] = [
    (
        Vec3::new(0.375, 0.522, -0.766),
        Vec3::new(-0.447, -0.622, -0.643),
        0.100,
    ),
    (
        Vec3::new(0.550, 0.817, -0.174),
        Vec3::new(0.562, -0.516, -0.646),
        0.118,
    ),
];

/// His arm on the way, from row to row a tenth of a second: how high the
/// hand is, how far the trunk turns, and the joints. A search found it. The
/// blade goes through one place on an even motion, the wrist stays near
/// straight and hand and forearm keep off his clothes.
const WAY: [[f32; 9]; 17] = [
    [0.726, 0., -0.12, 0.17, 0.06, 0.13, -0.02, -0.05, 0.13],
    [0.757, 0.025, 0., 0.226, 0.277, 0.285, -0.245, -0.076, 0.189],
    [
        0.852, 0.115, 0.208, 0.239, 0.688, 0.587, -0.66, -0.118, 0.305,
    ],
    [
        0.961, 0.276, 0.387, 0.226, 1.121, 0.931, -1.075, -0.164, 0.437,
    ],
    [1.009, 0.396, 0.43, 0.23, 1.401, 1.209, -1.3, -0.214, 0.519],
    [
        1.054, 0.274, 0.548, 0.49, 1.31, 1.323, -1.267, -0.281, 0.428,
    ],
    [
        1.174, 0.115, 0.797, 0.745, 1.278, 1.449, -1.244, -0.344, 0.321,
    ],
    [
        1.347, 0.014, 1.151, 0.93, 1.28, 1.589, -1.188, -0.399, 0.273,
    ],
    [
        1.508, -0.04, 1.525, 1.052, 1.281, 1.687, -1.079, -0.455, 0.269,
    ],
    [
        1.611, -0.08, 1.811, 1.122, 1.282, 1.691, -0.959, -0.523, 0.287,
    ],
    [
        1.634, -0.103, 1.867, 1.151, 1.288, 1.571, -0.9, -0.619, 0.308,
    ],
    [
        1.554, -0.075, 1.58, 1.11, 1.24, 1.306, -0.906, -0.497, 0.301,
    ],
    [
        1.34, -0.039, 1.098, 0.987, 1.088, 0.976, -0.841, -0.365, 0.284,
    ],
    [
        1.067, -0.018, 0.598, 0.787, 0.835, 0.647, -0.676, -0.253, 0.26,
    ],
    [
        0.849, -0.007, 0.202, 0.538, 0.522, 0.378, -0.433, -0.164, 0.22,
    ],
    [0.75, 0., -0.036, 0.298, 0.228, 0.204, -0.176, -0.094, 0.169],
    [0.726, 0., -0.12, 0.17, 0.06, 0.13, -0.02, -0.05, 0.13],
];

/// His left hand on the girdle beside the blade, by the joints of the arm.
/// The elbow is out of the way of the point. From when to when it goes there,
/// tips the sword and goes back.
const STEADY: [f32; 7] = [-0.224, 0.715, 0.764, 1.352, 0.049, -0.442, 0.126];
const THERE: [f32; 2] = [0., 0.26];
const TIPS: [f32; 2] = [0.08, 0.42];
const AWAY: [f32; 2] = [0.95, 1.40];
/// How far this arm hangs out from his side as long as the sword is under
/// it, in radians.
const ASIDE: f32 = 0.16;

/// At the side of a man in the rest pose: from its pommel to its point, from
/// one end of the cross to the other, and how far his arm hangs out for it.
#[cfg(test)]
pub(crate) fn at_rest(stature: f32) -> ([[Vec3; 2]; 2], f32) {
    let (blade, edge, handle) = LIES[0];
    let blade = blade.normalize();
    let edge = edge.reject_from_normalized(blade).normalize();
    let hilt = GIRDLE + Vec3::Z * (0.7 * stature) - blade * handle;
    let along = [-0.088, 0.82].map(|z| hilt + z * blade);
    let across = [-0.095, 0.095].map(|x| hilt + 0.061 * blade + x * edge);
    ([along, across], ASIDE)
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
    /// He has laid it aside, out of sight.
    off: bool,
    /// Seconds along the way out.
    at: f32,
    /// Where the sword is, and where it was a step ago.
    place: [Rigid; 2],
    palm: Rigid,
    /// How it lay in his palm when the girdle took it back.
    lay: Rigid,
}

impl Gird {
    fn new(drawn: bool) -> Self {
        Self {
            drawn,
            waits: false,
            off: false,
            at: if drawn { OUT } else { 0. },
            place: [super::STOWED; 2],
            palm: Rigid::ID,
            lay: Rigid::ID,
        }
    }

    /// The sword is his to use.
    pub fn free(&self) -> bool {
        self.at >= FREE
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

    /// The pose to reach for while he draws, and then what the stroke asks.
    pub fn pose(&self, stroke: Guard) -> Guard {
        if self.at >= OUT {
            return stroke;
        }
        let [height, turn, joints @ ..] = way(self.at);
        Guard {
            grip: Vec3 {
                z: height,
                ..CARRY.grip
            },
            turn,
            joints: Some(joints),
            ..CARRY
        }
    }

    /// How far his arm is no longer that of the walk.
    pub fn share(&self) -> f32 {
        self.since([0., OVER])
    }

    /// How much of the way between these two moments is behind him.
    fn since(&self, [from, to]: [f32; 2]) -> f32 {
        ease((self.at - from) / (to - from))
    }

    /// How far his left hand is on the girdle.
    fn steadies(&self) -> f32 {
        self.since(THERE) * (1. - self.since(AWAY))
    }

    /// Where the sword is as long as the girdle has it. The blade always goes
    /// through the same place there, and the handle comes to the hand.
    fn hung(&self, side: Rigid, stature: f32, palm: Option<Rigid>) -> Rigid {
        let [rest, met] = LIES;
        let tipped = self.since(TIPS);
        let blade = rest.0.lerp(met.0, tipped).normalize();
        let handle = rest.2 + (met.2 - rest.2) * tipped;
        let raised = GIRDLE + Vec3::Z * (0.7 * stature);
        let girdle = side.point(raised);
        let hilt = side.point(raised - blade * handle);
        let edge = side.rotation * rest.1.lerp(met.1, tipped);
        let free = self.since([CLEAR, FREE]);
        let palm = palm.map(|palm| palm.then(Rigid::ID.between(self.lay, free)));
        let (hilt, edge) = palm.map_or((hilt, edge), |palm| {
            let share = self.since([TAKEN - 0.10, TAKEN + 0.08]);
            let own = palm.rotation * Vec3::X;
            (hilt.lerp(palm.offset, share), edge.lerp(own, share))
        });
        let blade = (girdle - hilt).normalize();
        let edge = edge.reject_from_normalized(blade).normalize();
        let held = Rigid {
            rotation: Quat::from_mat3(&Mat3::from_cols(edge, blade.cross(edge), blade)),
            offset: hilt,
        };
        palm.map_or(held, |palm| held.between(palm, free))
    }
}

impl Fighter {
    /// This is the sword he owns, and he wants it in his hand or at his side.
    /// When he takes his place it is there already. Another sword takes the
    /// place of the first only at his side.
    pub(super) fn wear(&mut self, make: Option<&'static Make>, drawn: bool) {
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
        gird.drawn = drawn && same && !gird.off;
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
        if let Some(gird) = &mut self.gird {
            gird.drawn = drawn && !gird.off;
        }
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
            return;
        }
        // Whoever gives up leaves it at his side, or has it in his hand until
        // he lets go of it.
        let out = match self.plea {
            Some(_) => self.sword.held(),
            None => gird.drawn && (before > 0. || !gird.waits),
        };
        gird.at = if out {
            (before + dt).min(OUT)
        } else {
            (before - BACK * dt).max(0.)
        };
        // He may strike before it has sunk. When he puts it away he ends his
        // stroke first and leaves his guard.
        if gird.free() && (self.stroke.in_use() || !out && !self.stroke.sunk()) {
            gird.at = OUT;
        }
        if before <= 0. && gird.at > 0. {
            self.bare = false;
            // Nothing in his hand has to keep clear of him yet.
            self.arm = WeaponArm::with([0.; 2]);
            self.bid = Default::default();
            self.muscles.rest();
        } else if before > 0. && gird.at <= 0. {
            self.bare = true;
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

    /// Where the sword is at the end of the step, and how much of the pose
    /// is still that of the walk.
    pub(super) fn keep(&mut self, frame: &mut Frame, intent: &Intent) {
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
        if let Some(walking) = &intent.walking {
            frame.leave(walking, gird.share());
        }
        let share = gird.steadies();
        if share > 0. {
            self.walk.lay_left(frame, STEADY, share);
        }
        // Unless he has a load in his arms.
        let free = 1. - self.hold.map_or(0., |hold| hold.share.clamp(0., 1.));
        let under = 1. - gird.since([TAKEN, CLEAR]);
        let raised = self.plea.map_or(0., |plea| plea.hands()[1]);
        let aside = ASIDE * under * free * (1. - share) * (1. - raised);
        if aside > 0. {
            self.walk.part_left(frame, aside);
        }
        gird.palm = palm.unwrap_or(gird.palm);
        let place = if gird.free() {
            self.sword.placement()
        } else {
            gird.hung(frame.joint(PELVIS), self.walk.stature, palm)
        };
        gird.place = [place, gird.place[0]];
    }

    /// He has no sword in his hand, nor a hand on its hilt.
    pub(super) fn sheathed(&self) -> bool {
        match &self.gird {
            Some(gird) => gird.at <= 0. || gird.free() && !self.sword.held(),
            None => self.bare,
        }
    }

    /// The sword at his side goes along with a pose that is not of the fight.
    pub(super) fn hang(&mut self, frame: &mut Frame) {
        let Some(gird) = self.gird.as_mut().filter(|gird| gird.at <= 0.) else {
            return;
        };
        if !self.response.down() {
            self.walk.part_left(frame, ASIDE);
        }
        let place = gird.hung(frame.joint(PELVIS), self.walk.stature, None);
        gird.place = [place, gird.place[0]];
    }

    /// Where his sword is, in his hand or at his side.
    pub(super) fn shown(&self) -> Rigid {
        match &self.gird {
            Some(gird) if gird.off => super::STOWED,
            Some(gird) => gird.place[0],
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
        if done && !man.stroke.in_use() {
            self.alert.sink();
        }
    }

    /// Nothing moves behind a page. The sword that he has chosen there is at
    /// his side at once, and one that he has given away is gone. True if he
    /// had another one before.
    pub(crate) fn change(&mut self, make: Option<&'static Make>, drawn: bool) -> bool {
        let man = &mut self.fighters[0];
        let had = man.gird.as_ref().map(|_| man.sword.make.index());
        if had == make.map(Make::index) {
            return false;
        }
        if man.gird.take().is_some() {
            man.disarm();
        }
        man.wear(make, drawn);
        true
    }

    /// He sits or lies, or no longer does. The bare sword at his side would go
    /// through the seat or the bed, so he has laid it aside for so long.
    pub(crate) fn lay_aside(&mut self, off: bool) {
        if let Some(gird) = &mut self.fighters[0].gird {
            gird.off = off && gird.at <= 0.;
        }
    }

    /// It hangs in his girdle, and no hand is on it.
    pub(crate) fn girt(&self) -> bool {
        let gird = self.fighters[0].gird.as_ref();
        gird.is_some_and(|gird| gird.at <= 0. && !gird.off)
    }

    pub(crate) fn laid_aside(&self) -> bool {
        self.fighters[0].gird.as_ref().is_some_and(|gird| gird.off)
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
        let can = man.is_disarmed() && !man.response.down();
        can.then(|| man.sword.placement().offset)
    }

    pub(crate) fn give_back(&mut self, man: usize) {
        let Some(man) = self.man_mut(man) else {
            return;
        };
        if let Some(gird) = &mut man.gird {
            *gird = Gird::new(false);
            man.takes_heart();
            man.disarm();
        }
    }

    /// The sword that one of the others owns. He draws it when he has to.
    pub(crate) fn arm(&mut self, man: usize, make: Option<&'static Make>) {
        if let Some(man) = self.man_mut(man) {
            let drawn = man.gird.as_ref().is_some_and(|gird| gird.drawn);
            man.wear(make, drawn);
        }
    }
}
