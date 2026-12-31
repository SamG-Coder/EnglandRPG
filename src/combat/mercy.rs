//! Giving up. He lets his blade sink, holds it away from him and opens his
//! hand. Then he shows that both of them are empty. Whoever has the sword at
//! his side leaves it there. The other man strikes no more, lowers his own
//! blade when he sees the empty hands, and puts it away. This belongs to the
//! village, where both go home afterwards. A fight that can only be begun
//! again does not know it.
use super::{
    Did, Duel, Fighter, Truce,
    alert::LOSE,
    gird::Gird,
    opponent::Opponent,
    stroke::{CARRY, ease},
};
use crate::people::{Frame, Guard};
use glam::Vec3;
use std::ops::Range;

/// Seconds until he holds the sword away from him, until his empty hand comes
/// up after that, until a hand is up, and until it hangs again.
const ASIDE: f32 = 0.45;
const OPENS: f32 = 0.20;
const RAISE: f32 = 0.55;
const LOWER: f32 = 0.90;
/// He shows his hands for so many seconds at least, and lets go of the sword
/// after so many at the latest.
const SHOWS: f32 = 2.5;
const LATEST: f32 = 3.;
/// Seconds for which he holds the key of his sword when he means to give up.
const HOLDS: f32 = 0.5;
/// The arm that holds the sword out. The point looks to the ground before him
/// and a little to him, so that the handle falls away from him.
const OUT: [f32; 7] = [0.09, 0.74, 0.66, 0.18, -0.62, -0.04, 0.06];

/// How far he has got with it.
#[derive(Clone, Copy, Debug, Default)]
pub(super) struct Plea {
    /// Seconds since he made up his mind.
    age: f32,
    /// How far he holds the sword out, and seconds since that hand has been
    /// empty.
    aside: f32,
    empty: f32,
    /// How far up his hands are, the right one first, and whether everybody
    /// has seen that it is empty.
    up: [f32; 2],
    seen: bool,
    /// He takes them down again.
    over: bool,
}

impl Plea {
    /// How far up each hand is as the eye sees it.
    pub fn hands(&self) -> [f32; 2] {
        self.up.map(ease)
    }

    /// Everybody sees that his hands are empty.
    pub fn plain(&self) -> bool {
        self.seen
    }

    /// He looks at the sword that he lets fall.
    pub fn drops(&self) -> bool {
        self.aside > 0.35 && self.empty < 0.15
    }

    /// The pose to reach for as long as he still has it.
    pub fn pose(&self, pose: Guard) -> Guard {
        held_out(pose, ease(self.aside))
    }
}

/// He holds what he has in his hand so far away from him, to let it fall.
pub(super) fn held_out(pose: Guard, share: f32) -> Guard {
    let from = pose.joints.or(CARRY.joints);
    Guard {
        joints: from
            .filter(|_| share > 0.)
            .map(|a| std::array::from_fn(|k| a[k] + (OUT[k] - a[k]) * share))
            .or(pose.joints),
        ..pose
    }
}

impl Fighter {
    /// There is a sword that he can use, in his hand or at his side.
    pub(super) fn has_sword(&self) -> bool {
        match &self.gird {
            Some(gird) => !gird.free() || self.sword.held(),
            None => !self.bare && self.sword.held(),
        }
    }

    /// He has lost it, or let go of it, and it is still his.
    pub(super) fn is_disarmed(&self) -> bool {
        let lost = self.gird.as_ref().is_some_and(Gird::free) && !self.sword.held();
        lost && !self.has_done()
    }

    /// He stands and has not given up.
    pub(super) fn is_up(&self) -> bool {
        !self.response.down() && self.plea.is_none()
    }

    /// He takes his hands down again.
    pub(super) fn takes_heart(&mut self) {
        if let Some(plea) = &mut self.plea {
            plea.over = true;
        }
    }

    /// One step of giving up. `calm` once there is nothing to fear any more.
    fn plead(&mut self, calm: bool, dt: f32) {
        let armed = self.sword.held();
        let rests = self.gird.as_ref().is_none_or(Gird::rests);
        let sunk = self.stroke.sunk() && !self.stroke.in_use();
        // An arm that is cut or broken does not come up so far.
        let arm = self.response.arm().into_iter().fold(1., f32::min);
        let able = [arm, 1. - self.response.lame()];
        let Some(plea) = self.plea.as_mut().filter(|_| !self.response.down()) else {
            self.plea = None;
            return;
        };
        plea.age += dt;
        if plea.over {
            plea.aside = (plea.aside - dt / ASIDE).max(0.);
        } else if armed {
            plea.aside += if sunk { dt / ASIDE } else { 0. };
            if plea.aside >= 1. || plea.age > LATEST {
                self.sword.drop();
            }
        } else if rests {
            plea.empty += dt;
        }
        plea.over |= calm && plea.empty > 0. && plea.age > SHOWS;
        // The empty hand tells at once what he means.
        let may = [plea.empty > OPENS, rests];
        for i in 0..2 {
            let goal = match plea.over {
                true => 0.,
                false if may[i] => able[i],
                false => plea.up[i],
            };
            plea.up[i] += (goal - plea.up[i]).clamp(-dt / LOWER, dt / RAISE);
        }
        plea.seen |= may[0] && plea.up[0] >= able[0];
        if plea.seen {
            plea.aside = 0.;
        }
        if plea.over && plea.up == [0.; 2] && plea.aside <= 0. {
            self.plea = None;
        }
    }

    /// The right hand, the left one or both go up.
    pub(super) fn show(&self, frame: &mut Frame, hands: Range<usize>) {
        if let Some(plea) = &self.plea {
            for i in hands {
                self.walk.show_hand(frame, i, plea.hands()[i]);
            }
        }
    }
}

impl Duel {
    /// Whether anybody can give up here.
    pub(super) fn merciful(&self) -> bool {
        self.truce.is_some_and(|Truce { free, .. }| free)
    }

    /// The key of his sword is down, or it is not. Held for long enough it
    /// means that he lays down his sword and shows his hands. There has to be
    /// a sword in one of their hands, or else he only held it a little long.
    pub(crate) fn hold_key(&mut self, down: bool, dt: f32) {
        let before = self.held;
        self.held = if down { before + dt } else { 0. };
        let now = before < HOLDS && self.held >= HOLDS;
        let drawn = self.fighters[0].sword.held() || self.rival.ready || self.ring.hunted;
        if now && drawn && self.laid_aside().is_none() {
            self.submit(0);
        }
    }

    /// He gives up to those who call on him to.
    pub(crate) fn give_up(&mut self) {
        self.submit(0);
    }

    /// Others are after him because he has killed somebody, or no longer.
    pub(crate) fn hunt(&mut self, on: bool) {
        self.ring.hunted = on;
    }

    /// He has thought better of it and wants his sword.
    pub(crate) fn relent(&mut self) {
        self.fighters[0].takes_heart();
    }

    /// Whether this man shows his empty hands or is about to, by his number in
    /// the scene.
    pub(crate) fn gives_up(&self, man: usize) -> bool {
        let plea = self.man(man).and_then(|man| man.plea);
        plea.is_some_and(|plea| !plea.over)
    }

    /// The other man means to fight from now on.
    pub(crate) fn rouse(&mut self) {
        self.rival.rouse(true);
    }

    /// Nobody gives up where there is nobody to see it.
    fn submit(&mut self, place: usize) {
        let [man, other] = [place, 1 - place].map(|i| &self.fighters[i]);
        let ends = man.last.as_ref().zip(other.last.as_ref());
        let near = ends.is_some_and(|(a, b)| a.root.distance(b.root) < LOSE);
        let able = man.plea.is_none() && man.hold.is_none() && !man.response.down();
        // Whoever is hunted has others round him than the one in the place.
        let seen = near && !other.response.down() || place == 0 && self.ring.hunted;
        if !self.merciful() || !able || !seen {
            return;
        }
        let man = &mut self.fighters[place];
        man.plea = Some(Plea::default());
        man.stroke.cancel_input();
        if place == 0 {
            self.alert.sink();
            // He holds back a cut that is on its way as well as he can.
            let other = &mut self.fighters[1];
            if other.stroke.attacking() {
                other.stop(other.reached.pose, 0.5);
            }
        }
        self.tell(self.who[place], self.who[1 - place], Did::GaveUp);
    }

    /// Whoever has had enough gives up, and whoever has done so goes on with
    /// it.
    pub(super) fn mercy(&mut self, eye: Vec3, dt: f32) {
        // Whoever has had a fist in his face spares nobody.
        let struck = self.fighters[1].fists.taken > 0;
        self.rival.spares = self.merciful() && !self.rival.hunts && !struck;
        self.rival.waits = self.merciful() && self.held > 0.;
        if !self.merciful() || dt <= 0. {
            return;
        }
        let menace = self.alert.on && self.is_meant(self.who[1]);
        let [player, rival] = &self.fighters;
        if (self.rival).loses_heart(player, rival, menace, eye, dt) {
            self.submit(1);
        }
        let ready = self.rival.ready;
        let far = eye.distance(self.rival.eye) > LOSE;
        let [player, rival] = &mut self.fighters;
        // Nobody reaches for his sword who may mean the other thing.
        let thinks = ready && self.held > 0. && self.held < HOLDS;
        player.dally(thinks || player.fists.up() > 0.);
        rival.goes_on(&self.rival, player, dt);
        player.plead(rival.sheathed() || far, dt);
    }
}

impl Fighter {
    /// Whether he wants his sword in his hand, and how he goes on once he has
    /// given up. Whoever runs after the player keeps it drawn.
    pub(super) fn goes_on(&mut self, mind: &Opponent, player: &Self, dt: f32) {
        self.dally(self.fists.up() > 0.);
        let fights = mind.ready || mind.hunts && mind.hostile();
        self.reach(fights && (mind.draws || !player.bare || !self.sheathed()));
        self.plead(!mind.ready, dt);
    }
}
