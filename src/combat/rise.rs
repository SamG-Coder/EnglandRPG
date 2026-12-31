//! Getting up again. Whoever only lost his balance does so at once, and a man
//! who was struck down as soon as he has come to. He needs both legs for it
//! and most of his blood. As long as he has his senses his hand stays closed
//! round the handle. One that he lost he takes along on his way up if it lies
//! beside him. This belongs to the village. A fight that can only be begun
//! again ends with the fall.
use super::{Duel, Fighter, State, response::Response, stroke::Stroke, stroke::ease, sword::Make};
use crate::{
    footing::EYE,
    people::{Cause, Fall, Frame, Ground, Rigid, WeaponArm, joint::HAND, joint::limb},
};
use glam::{Quat, Vec3};

/// What each leg has to be good for, as a share of a sound one. With less his
/// knees would give way again. C
pub(super) const CARRIES: f32 = 0.40;
/// How clear his head has to be before he stirs. C
const CLEAR: f32 = 0.85;
/// He gets up in this share of the time that he takes at peace. C
const HASTE: f32 = 0.75;
/// With less of his senses, or a weaker hand, he lets go of it as he falls.
const KEEPS: f32 = 0.5;
const CLINGS: f32 = 0.35;
/// He takes his sword along if it lies within so many metres of his hand
/// between these two moments before he stands, and has it within so many
/// seconds.
const NEAR: f32 = 0.8;
const LEFT: [f32; 2] = [1.5, 0.5];
const SNATCHES: f32 = 0.30;
/// Seconds in which his arm goes over from the walk to the sword once he
/// stands.
const OVER: f32 = 0.22;
/// Whoever still lies there after so many seconds does not get up by himself.
const HELPLESS: f32 = 6.;

/// How somebody who fell gets on.
#[derive(Default)]
pub(super) struct Rise {
    /// Seconds since he went down, and since he stands again.
    down: f32,
    stood: Option<f32>,
    /// How the handle lay in his hand before he fell.
    lay: Option<Rigid>,
    /// Where the sword is since he has it with him, and for how many seconds.
    takes: Option<(Rigid, f32)>,
}

impl Rise {
    /// He has it with him no longer and does not take it along.
    pub fn lets_go(&mut self) {
        (self.lay, self.takes) = (None, None);
    }

    pub fn shift(&mut self, by: Vec3) {
        let takes = self.takes.iter_mut();
        takes.for_each(|(place, _)| place.offset += by);
    }
}

/// The sword on top of the ground. Its handle stays where it is as far as
/// possible, and a blade that would go into the ground lies down on it.
fn above(make: &Make, mut place: Rigid, ground: &impl Ground) -> Rigid {
    let floor = |p: Vec3, r: f32| ground.height(p.truncate()) + r;
    let deepest = |place: Rigid, far: bool| {
        let knobs = make.knobs().filter(|(p, _)| far == (p.length() > 0.25));
        (knobs.map(|(p, r)| (place.point(p), r)))
            .map(|(p, r)| (p, floor(p, r) - p.z))
            .max_by(|a, b| a.1.total_cmp(&b.1))
            .filter(|(_, by)| *by > 1e-4)
    };
    for _ in 0..4 {
        let near = deepest(place, false);
        if let Some((_, by)) = near {
            place.offset.z += by;
        }
        let Some((p, by)) = deepest(place, true) else {
            break;
        };
        let arm = p - place.offset;
        let long = arm.length();
        let flat = arm.with_z(0.);
        // One that points straight down goes aside along its edge.
        let steep = (1. - flat.length() / (0.3 * long)).max(0.);
        let edge = (place.rotation * Vec3::X).with_z(0.) * (0.3 * long * steep);
        let sinks = ((arm.z + by) / long).clamp(-1., 1.);
        let way = (flat + edge).normalize_or(Vec3::X) * (1. - sinks * sinks).sqrt();
        let turn = Quat::from_rotation_arc(arm / long, way + Vec3::Z * sinks);
        place.rotation = (turn * place.rotation).normalize();
    }
    place
}

pub(super) fn hand(frame: &Frame) -> Rigid {
    frame.joint(limb(0) + HAND)
}

impl Response {
    /// He goes down this way, as after a blow that left him so dazed.
    #[cfg(test)]
    pub fn fells(&mut self, way: Vec3, daze: f32) {
        (self.state, self.impact) = (State::Fallen, way);
        self.stun(daze);
    }

    /// He is on his feet again.
    fn stands(&mut self) {
        self.state = State::Standing;
        (self.stagger, self.impact) = (0., Vec3::ZERO);
    }
}

impl Fighter {
    /// Where the handle would be if he had it in his hand as before.
    #[cfg(test)]
    pub(super) fn palm_of(&self, frame: &Frame) -> Vec3 {
        self.rise
            .lay
            .map_or(Vec3::ZERO, |lay| hand(frame).then(lay).offset)
    }

    /// His legs would carry him, and he has his senses.
    pub(super) fn can_rise(&self) -> bool {
        let leg = |i: usize| self.legs[i] * self.response.leg(i);
        self.response.state == State::Fallen
            && self.captive.is_none()
            && self.stumps.is_empty()
            && leg(0).min(leg(1)) > CARRIES
    }

    /// One step on the ground. He turns over and gets up if he can.
    pub(super) fn comes_round(&mut self, dt: f32) {
        if self.fall.is_none() {
            let place = self.sword.placement();
            let held = self.sword.held().then_some(self.last.as_ref()).flatten();
            let firm = self.grip * self.response.grip() > CLINGS;
            let keeps = held.is_some() && firm && self.response.senses() > KEEPS;
            self.rise = Rise {
                lay: held.map(|frame| hand(frame).undo().then(place)),
                takes: keeps.then_some((place, SNATCHES)),
                ..Rise::default()
            };
            if keeps {
                self.sword.leave();
            }
            return;
        }
        self.rise.down += dt;
        let able = self.can_rise() && self.response.senses() > CLEAR;
        let state = self.response.state;
        let Some(fall) = &mut self.fall else { return };
        if fall.rises().is_some() || fall.is_told() {
            // Killed on his way up he drops like anybody else.
            if state != State::Fallen
                && let Some(last) = &self.last
            {
                let mut again = Fall::by(&self.walk, last, self.response.impact, Cause::Head);
                if let Some(earlier) = &self.earlier {
                    again = again.carry(earlier);
                }
                *fall = again;
                // Now his hand opens.
                if self.rise.takes.take().is_some()
                    && let Some(gird) = &self.gird
                {
                    self.sword.take(gird.place(), dt);
                    self.sword.drop();
                }
                self.rise.lay = None;
            }
        } else if able && fall.settled() {
            *fall = fall.comes_to(&self.walk, HASTE);
        }
    }

    /// He has it in his hand all the way down.
    pub(super) fn clings(&self) -> bool {
        self.rise.takes.is_some()
    }

    /// Where the sword is that he has in his hand down there, or takes along
    /// on his way up.
    pub(super) fn takes_along(
        &mut self,
        frame: &Frame,
        dt: f32,
        ground: &impl Ground,
    ) -> Option<Rigid> {
        let lay = self.rise.lay?;
        let hand = hand(frame).then(lay);
        if self.rise.takes.is_none() {
            let left = self.fall.as_ref()?.rises()?;
            let lies = self.sword.placement();
            let near = lies.offset.distance(hand.offset) < NEAR;
            let late = !(LEFT[1]..LEFT[0]).contains(&left);
            if late || !near || self.sword.held() {
                return None;
            }
            self.rise.takes = Some((lies, 0.));
            self.sword.leave();
        }
        let (place, since) = self.rise.takes.as_mut()?;
        let left = 1. - ease(*since / SNATCHES);
        *since += dt;
        let share = 1. - (1. - ease(*since / SNATCHES)) / left.max(1e-6);
        // Always the short way from where it is now.
        *place = Rigid {
            rotation: place.rotation.slerp(hand.rotation, share),
            offset: place.offset.lerp(hand.offset, share),
        };
        Some(above(self.sword.make, *place, ground))
    }

    /// Once he stands: the ground under him and his heading. Whatever he had
    /// begun before he fell is over.
    pub(super) fn stands_up(&mut self) -> Option<(Vec3, f32)> {
        let place = self.fall.as_ref()?.standing()?;
        self.fall = None;
        self.response.stands();
        self.support = Default::default();
        self.stroke = Stroke::lowered(self.stroke.fatigue);
        (self.bid, self.reached) = Default::default();
        self.earlier = None;
        self.muscles.rest();
        let took = self.rise.takes.is_some();
        self.arm = WeaponArm::with(if took { self.sword.make.steel } else { [0.; 2] });
        if took {
            self.sword = super::sword::Sword::new(self.sword.make);
            self.muscles.hand.start(self.grip);
            if let Some(gird) = &mut self.gird {
                gird.holds();
            }
        }
        self.rise = Rise {
            stood: Some(0.),
            lay: self.rise.lay.filter(|_| took),
            ..Rise::default()
        };
        Some(place)
    }

    /// How far his arm has gone over from the walk to the sword since he
    /// stands again.
    pub(super) fn settles(&mut self, dt: f32) -> f32 {
        let Some(stood) = &mut self.rise.stood else {
            return 1.;
        };
        *stood += dt;
        let share = ease(*stood / OVER);
        if share >= 1. {
            (self.rise.stood, self.rise.lay) = (None, None);
        }
        share
    }

    /// While his arm goes over from the walk to the sword the handle stays
    /// in his palm: how it lay there as he got up, and how far it has gone
    /// from that.
    pub(super) fn palms(&self, share: f32) -> Option<(Rigid, f32)> {
        self.rise.stood?;
        Some((self.rise.lay?, share))
    }
}

impl Duel {
    /// Whoever can gets up again from now on, or stays down.
    pub(super) fn may_rise(&self) -> bool {
        self.truce.is_some() && self.wood.is_none()
    }

    /// This man lies there and gets up again as soon as he has come to.
    pub(super) fn gets_up(&self, man: &Fighter) -> bool {
        self.may_rise() && man.response.down() && man.can_rise()
    }

    /// The player stands on his feet again, with his eyes there and turned
    /// that way. Told once.
    pub(crate) fn risen(&mut self) -> Option<(Vec3, f32)> {
        let (feet, yaw) = self.fighters[0].stands_up()?;
        Some((feet + Vec3::Z * EYE, yaw))
    }

    /// Where the player's eyes would be if he stood where he is getting up.
    pub(crate) fn rising(&self) -> Option<Vec3> {
        let man = &self.fighters[0];
        man.fall.as_ref()?.rises()?;
        Some(man.last.as_ref()?.root + Vec3::Z * EYE)
    }

    /// The player lies there and does not get up by himself.
    pub(crate) fn helpless(&self) -> bool {
        let man = &self.fighters[0];
        let rises = man.fall.as_ref().is_some_and(|fall| fall.rises().is_some());
        let soon = self.may_rise() && man.response.state == State::Fallen;
        man.response.down() && !rises && !(soon && man.rise.down < HELPLESS)
    }
}
