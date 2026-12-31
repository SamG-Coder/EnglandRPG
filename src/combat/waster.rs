//! A bout with blades of wood. Both have one in the hand from the moment they
//! have agreed on it, and each keeps his own sword at his side. It goes by the
//! same strokes, guards and binds as a sword, and it cuts nothing: a blow
//! knocks, pushes and hurts, and whoever has had enough of it goes down or
//! gives up. When it is over they put the blades down, and those lie there
//! until nobody sees them any more.
use super::{
    Duel, Fighter, Footing, Make, Moment, Rigid, STEP, STOWED, Sword, WeaponArm,
    gird::Gird,
    mercy::held_out,
    stroke::{Stroke, ease},
};
use crate::people::Guard;

/// Seconds after which he puts it down, in which he holds it away from him for
/// that, and after which he lets go of it wherever it is.
const PAUSE: f32 = 0.9;
const ASIDE: f32 = 0.45;
const LATEST: f32 = 4.;
/// Seconds in which his empty arm goes back to the walk, and how far out it
/// still is when it begins to.
const BACK: f32 = 0.45;
const NEAR: f32 = 0.35;
/// They look at each other for so many seconds before the first blow.
const BEGINS: f32 = 1.65;
/// Whoever holds back altogether leaves out so much of his strength. C
const SPARES: f32 = 0.5;

/// What somebody in such a bout has beside the blade in his hand.
#[derive(Clone, Copy)]
pub(super) struct Waster {
    /// His own sword at his side, if he has one, and where that is.
    pub own: Option<&'static Make>,
    pub side: Rigid,
    /// It is over, since so many seconds.
    over: Option<f32>,
    /// How far he holds it away from him, and how far his arm has gone back to
    /// the walk since his hand is empty.
    aside: f32,
    empty: f32,
}

impl Waster {
    /// The pose to reach for as long as he has it.
    pub fn pose(&self, pose: Guard) -> Guard {
        held_out(pose, ease(self.aside))
    }

    /// How far his arm is not that of the walk.
    pub fn share(&self) -> f32 {
        1. - ease(self.empty)
    }

    pub fn is_over(&self) -> bool {
        self.over.is_some()
    }
}

impl Fighter {
    /// A blade of wood is in his hand at once, and his own sword is at his
    /// side.
    fn takes_waster(&mut self) {
        let side = self.shown();
        let make = Make::waster();
        self.waster = Some(Waster {
            own: self.gird.take().map(|_| self.sword.make),
            side,
            over: None,
            aside: 0.,
            empty: 0.,
        });
        self.gird = Some(Gird::new(true));
        self.hang.get_or_insert_default();
        self.sword = Sword::new(make);
        self.arm = WeaponArm::with(make.steel);
        self.stroke = Stroke::lowered(self.stroke.fatigue);
        (self.bid, self.reached) = Default::default();
        self.muscles.rest();
        self.muscles.hand.start(self.grip);
        self.bare = false;
    }

    /// He has nothing but his own things again.
    pub(super) fn has_his_own_again(&mut self) {
        let Some(waster) = self.waster.take() else {
            return;
        };
        self.gird = None;
        self.disarm();
        self.sword.make = waster.own.unwrap_or_default();
        self.wear(waster.own, false);
    }

    /// It is out of his hand from now on, and goes on by itself. Nothing if it
    /// already does.
    fn lets_go_of_waster(&mut self) -> Option<Sword> {
        if self.clings()
            && let Some(gird) = &self.gird
        {
            // He has it with him on the ground.
            self.sword.take(gird.place(), STEP);
            self.rise.lets_go();
        }
        let mut empty = Sword::new(self.sword.make);
        empty.leave();
        let mut wood = std::mem::replace(&mut self.sword, empty);
        wood.drop();
        wood.is_there().then_some(wood)
    }

    /// One step after the bout. He waits until the other one has seen that it
    /// is over, holds the blade away from him and opens his hand. Then his arm
    /// goes back to the walk. Whoever lies there lets go of it at once, and
    /// whoever gives up lets it fall in his own way.
    fn puts_waster_down(&mut self, dt: f32) -> Option<Sword> {
        let has = self.sword.held() || self.clings();
        let sunk = self.stroke.sunk() && !self.stroke.in_use();
        let (down, pleads) = (self.response.down(), self.plea.is_some());
        let waster = self.waster.as_mut()?;
        let age = waster.over.as_mut()?;
        *age += dt;
        let age = *age;
        if has && !down {
            if !pleads && sunk && age > PAUSE {
                waster.aside += dt / ASIDE;
            }
            if pleads || waster.aside < 1. && age < LATEST {
                return None;
            }
        }
        waster.aside = (waster.aside - dt / ASIDE).max(0.);
        if !pleads && waster.aside < NEAR {
            waster.empty += dt / BACK;
        }
        let done = down || waster.empty >= 1.;
        let wood = self.lets_go_of_waster();
        if done {
            self.has_his_own_again();
        }
        wood
    }

    /// The sword that is his, in his hand or at his side.
    pub(super) fn own_sword(&self) -> Option<&'static Make> {
        match &self.waster {
            Some(waster) => waster.own,
            None => Some(self.sword.make),
        }
    }

    /// The bout is over, and what he still does with the blade of wood does
    /// not count.
    pub(super) fn has_done(&self) -> bool {
        self.waster.is_some_and(|waster| waster.is_over())
    }
}

impl Duel {
    /// Both have blades of wood in their hands as long as this is so, at once
    /// and with their own swords at their sides. Afterwards they put them down.
    /// True if they have just got them.
    pub(crate) fn practises(&mut self, on: bool) -> bool {
        let still = |man: &Fighter| man.waster.is_some() && !man.has_done();
        if on {
            let free = |man: &Fighter| {
                man.waster.is_none() && man.is_up() && man.captive.is_none() && man.fall.is_none()
            };
            if !self.fighters.iter().all(free) {
                return false;
            }
            self.lying.clear();
            self.cancel();
            self.fighters.iter_mut().for_each(Fighter::takes_waster);
            self.bind = Default::default();
            self.rival.waits_for(BEGINS);
            return true;
        }
        if self.fighters.iter().any(still) {
            for waster in self.fighters.iter_mut().filter_map(|it| it.waster.as_mut()) {
                waster.over.get_or_insert(0.);
            }
            self.cancel();
            self.fighters[1].stroke.cancel_input();
            self.rival.relents(self.fighters[1].fists.taken);
        }
        false
    }

    /// They have blades of wood in their hands, or are putting them down.
    pub(crate) fn has_wood(&self) -> bool {
        self.fighters.iter().any(|man| man.waster.is_some())
    }

    /// How hard the other one comes at him, from nothing up to one.
    pub(crate) fn comes_so_hard(&mut self, hard: f32) {
        self.rival.hard = hard.clamp(0., 1.);
        self.fighters[1].vigour = 1. - SPARES * (1. - self.rival.hard);
    }

    /// Nobody sees those that lie there, and they are gone.
    pub(crate) fn clears(&mut self) {
        self.lying.clear();
    }

    /// One step of putting them down, before any arm moves.
    pub(super) fn puts_wood_down(&mut self, floor: &Footing, dt: f32) {
        for (_, wood) in &mut self.lying {
            wood.falls(floor, dt);
        }
        if self.fighters.iter().any(Fighter::has_done) {
            // A blow that was still on its way is no reason to begin again.
            self.rival.relents(self.fighters[1].fists.taken);
        }
        for place in 0..2 {
            if !self.fighters[place].has_done() {
                continue;
            }
            if let Some(wood) = self.fighters[place].puts_waster_down(dt) {
                self.lying.push((self.who[place], wood));
            }
            // They lower their guard for it, and whoever lies there does not
            // take it up again.
            let over = self.fighters[place].waster.and_then(|it| it.over);
            if over.is_none_or(|age| age > PAUSE) {
                match place {
                    0 => self.alert.sink(),
                    _ => self.rival.ready &= self.fighters[1].plea.is_some(),
                }
            }
        }
    }

    /// Where the blades of wood are, each with the number of whoever has it or
    /// had it.
    pub(super) fn wood_now(&self) -> Vec<(usize, Rigid)> {
        let held = self.who.into_iter().zip(&self.fighters);
        let held = held.filter(|(_, man)| man.waster.is_some());
        let held = held.map(|(who, man)| match &man.gird {
            Some(gird) if man.clings() => (who, gird.place()[0]),
            _ => (who, man.sword.placement()),
        });
        let lying = self.lying.iter().map(|(who, it)| (*who, it.placement()));
        let there = |(_, at): &(usize, Rigid)| at.offset != STOWED.offset;
        lying.chain(held).filter(there).collect()
    }
}

impl Moment {
    /// The blades of wood that can be seen, each with a number of its own.
    pub(crate) fn wood(&self) -> &[(usize, Rigid)] {
        &self.wood
    }

    /// What this man has in his hand.
    pub(super) fn in_hand(&self, man: usize) -> Rigid {
        let wood = self.wood.iter().find(|it| it.0 == self.who[man]);
        wood.map_or(self.swords[man], |it| it.1)
    }
}
