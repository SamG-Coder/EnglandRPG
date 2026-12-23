//! Peace and fight. At peace he walks and runs as he likes and lets the
//! sword hang. On guard he keeps his front to where he looks, on bent knees
//! with the blade between himself and the other man. He goes on guard when he
//! means to use the sword or when an enemy stands before him, and he leaves
//! it by turning his view away.
use super::Duel;
use glam::{Vec2, Vec3};

/// He gives up a fight with a man who is further away than this, and takes
/// it up again with an enemy who comes this near. Metres.
pub(super) const LOSE: f32 = 6.5;
const MEET: f32 = 4.;
/// A man further than this from the middle of his view is no longer before
/// him, and an enemy within this has his attention. Radians.
pub(super) const AWAY: f32 = 1.05;
const BEFORE: f32 = 0.42;
/// How far he has to push the view off a man he is locked on to, and how
/// fast it comes back when he stops. Radians, and radians each second.
pub(super) const PUSH: f32 = 0.35;
const BACK: f32 = 0.4;
/// Seconds in which he turns to where he looks after he has left a fight.
const TURNS: f32 = 1.2;

pub(super) struct Alert {
    /// Whether he is on guard when he takes his place.
    first: bool,
    pub on: bool,
    /// Seconds without anybody before him to fight.
    lost: f32,
    /// Seconds that an enemy has stood before him.
    met: f32,
    /// Seconds left in which no enemy draws him back into a fight that he
    /// has just turned away from.
    free: f32,
    /// How far the view is pushed off the man he is locked on to, to the
    /// right.
    pub push: f32,
    /// Seconds for which he still turns away from a fight that he has left.
    turns: f32,
}

/// What the keys do, told when a fight begins and when he leaves it. Twice
/// is enough.
#[derive(Default)]
pub(super) struct Lesson {
    on: bool,
    told: [u8; 2],
}

impl Lesson {
    fn learn(&mut self, on: bool) -> Option<(&'static str, f32)> {
        if on == self.on {
            return None;
        }
        self.on = on;
        let told = &mut self.told[usize::from(on)];
        *told = told.saturating_add(1);
        (*told <= 2).then_some(if on {
            (
                "Left click to strike, hold it to strike hard     /     Right mouse to guard     /     \
                 Q   Lock on or off     /     Look away to leave",
                6.,
            )
        } else {
            ("You leave the fight     /     Q   Go back to it", 3.)
        })
    }
}

impl Default for Alert {
    fn default() -> Self {
        Self::new(true)
    }
}

impl Alert {
    fn new(first: bool) -> Self {
        Self {
            first,
            on: first,
            lost: 0.,
            met: 0.,
            free: 0.,
            push: 0.,
            turns: 0.,
        }
    }

    pub fn reset(&mut self) {
        *self = Self::new(self.first);
    }

    fn turn(&mut self, on: bool) {
        *self = Self {
            on,
            free: if on { 0. } else { 2.5 },
            turns: if on { 0. } else { TURNS },
            ..Self::new(self.first)
        };
    }

    /// Take up the guard, if he has not already.
    pub fn rise(&mut self) {
        if !self.on {
            self.turn(true);
        }
    }

    /// Leave the guard, if he is on it.
    pub fn sink(&mut self) {
        if self.on {
            self.turn(false);
        }
    }

    /// The mouse goes on past the edge of the man he is locked on to. A
    /// short push only leans the view away from him. A longer one lets go.
    pub fn lean(&mut self, by: f32) {
        self.push += by;
        if self.push.abs() > PUSH {
            self.turn(false);
        }
    }
}

impl Duel {
    /// Let both men take their places on guard, or at peace until one of
    /// them means to fight.
    pub(crate) fn begin(&mut self, on_guard: bool) {
        self.alert = Alert::new(on_guard);
        self.rival.ready = on_guard;
    }

    pub(crate) fn on_guard(&self) -> bool {
        self.alert.on
    }

    /// He has just left a fight and turns away from it.
    pub(crate) fn turns_away(&self) -> bool {
        self.alert.turns > 0.
    }

    /// They keep the peace. One that binds nobody lasts until the other man
    /// means to fight.
    pub(super) fn at_truce(&self) -> bool {
        (self.truce).is_some_and(|truce| !truce.free || !self.hostile())
    }

    /// Say what he can do now, when that has changed.
    pub(super) fn teach(&mut self) {
        // In the village there is nothing to go back to.
        let over = self.fighters[1].response.down() || self.truce.is_some() && !self.alert.on;
        if let Some(cue) = self.lesson.learn(self.alert.on)
            && !over
        {
            let fists = self.alert.on && self.boxes();
            self.cue = if fists { super::fists::LESSON } else { cue };
        }
    }

    /// Where the man whom he means stands from here: metres, and radians from
    /// the middle of the view.
    pub(super) fn bearing(&self, eye: Vec3, look: Vec3) -> [f32; 2] {
        let to = (self.meant().1 - eye).truncate();
        let look = look.truncate().normalize_or(Vec2::Y);
        [to.length(), look.angle_to(to).abs()]
    }

    /// Go on guard or leave it by what he sees and does.
    pub(super) fn consider(&mut self, eye: Vec3, dt: f32) {
        let Some(look) = self.target.look else {
            return;
        };
        let [far, off] = self.bearing(eye, look);
        let (man, (other, _)) = (&self.fighters[0], self.meant());
        // Nobody stays on guard before empty hands. Whoever lies there and
        // gets up again goes on with it.
        let up = !other.response.down() && other.plea.is_none();
        let fights_on = up || self.gets_up(other);
        let busy = man.stroke.in_use() || man.fists.busy();
        let armed = self.armed() || self.boxes();
        let hostile = self.hostile() && !self.at_truce();
        let a = &mut self.alert;
        a.push -= a.push.clamp(-BACK * dt, BACK * dt);
        a.free = (a.free - dt).max(0.);
        a.turns = (a.turns - dt).max(0.);
        if off > AWAY {
            a.free = a.free.min(0.3);
        }
        if a.on {
            let near = fights_on && far < LOSE;
            a.lost = if busy || near && off < AWAY {
                0.
            } else {
                a.lost + dt
            };
            // With nobody left he looks round before he lowers the sword.
            if a.lost > if near { 0.25 } else { 1.4 } {
                a.turn(false);
            }
        } else {
            let met = up && hostile && armed && far < MEET && off < BEFORE && a.free <= 0.;
            a.met = if met { a.met + dt } else { 0. };
            if a.met > 0.35 {
                a.turn(true);
            }
        }
    }
}
