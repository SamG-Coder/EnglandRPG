//! The week's work in the live scene: who stands where, who has the sword,
//! which gate is shut and what the weather is. The week itself only says when.
use super::{bout::Bout, *};
use crate::week::SPEAK;
use crate::{
    combat::Truce,
    week::{Change, Seen, Week},
};
use glam::Vec2;

/// He wakes beside the dough on the table. The smith stands on the far side
/// of the lane, below the yard gate, and shows the sword to those who pass.
/// The door is that of his mother's house.
pub(super) const TABLE: Vec2 = Vec2::new(-5.97, 15.806);
pub(super) const SMITH: Vec2 = Vec2::new(4.5, 6.);
const TO_THE_GATE: Vec2 = Vec2::new(-4., 3.6);
pub(super) const DOOR: Vec2 = Vec2::new(-7.35, 12.2);
/// He is home when he is this near his mother's door. Metres.
const STEP: f32 = 1.1;

pub(super) struct Work {
    pub week: Week,
    /// What to set up before the next picture.
    due: Option<Change>,
    pub seen: Seen,
}

/// What stands in the lane and in the house.
pub(super) struct Place<'a> {
    pub bout: &'a mut Bout,
    pub floor: &'a mut Footing,
    pub gate: &'a mut gate::Gate,
    pub errand: &'a mut bread::Errand,
}

impl Work {
    /// The smith has something to say to him.
    pub fn spoken_to(&self) -> bool {
        self.seen.smith.is_some_and(|far| far < SPEAK)
    }

    pub fn new() -> Self {
        Self {
            week: Week::new(),
            due: None,
            seen: Seen::default(),
        }
    }

    pub fn home(floor: &Footing) -> scene::Camera {
        chase::control(floor.step(TABLE.extend(0.), Vec3::ZERO), Vec3::X)
    }

    /// Go on by one picture. Returns how much of it the world goes on by.
    pub fn pass(
        &mut self,
        dt: f32,
        eye: Option<Vec3>,
        bout: &Bout,
        gate: &gate::Gate,
        errand: &bread::Errand,
    ) -> f32 {
        let from = |place: Vec2| eye.map(|eye| eye.truncate().distance(place));
        self.seen = Seen {
            delivered: errand.delivered(),
            shut: gate.closed(),
            smith: from(bout.duel.other().0.truncate()),
            home: from(DOOR).is_some_and(|far| far < STEP),
        };
        self.due = self.week.advance(dt, self.seen).or(self.due.take());
        if self.week.still() { 0. } else { dt }
    }

    /// Set the scene for what comes next, with the man at `now` or at home.
    /// Returns where he has to stand, if anything has changed.
    pub fn arrange(&mut self, now: scene::Camera, place: Place) -> Result<Option<scene::Camera>> {
        let Some(change) = self.due.take() else {
            return Ok(None);
        };
        let Place {
            bout,
            floor,
            gate,
            errand,
        } = place;
        let (now, eye, look, shut) = match change {
            Change::Morning => (
                Self::home(floor),
                floor.step(SMITH.extend(0.), Vec3::ZERO),
                TO_THE_GATE,
                [self.week.gate_shut(); 2],
            ),
            Change::Sword => {
                let (eye, look) = bout.duel.other();
                (now, eye, look, gate.shut().map(|q| q > 0.5))
            }
        };
        bout.duel.agree(Some(Truce {
            eye,
            look,
            armed: self.week.armed(),
        }));
        gate.set(floor, shut);
        errand.reset();
        bout.restart(now, floor)?;
        Ok(Some(now))
    }
}

impl Live {
    /// Set up what the week asks for while nobody sees it.
    pub(super) fn arrange_week(&mut self) -> Result<()> {
        let (Some(work), Some(bout), Some(floor), Some(gate), Some(errand)) = (
            &mut self.work,
            &mut self.bout,
            &mut self.footing,
            &mut self.gate,
            &mut self.errand,
        ) else {
            return Ok(());
        };
        let place = Place {
            bout,
            floor,
            gate,
            errand,
        };
        let Some(now) = work.arrange(self.renderer.camera, place)? else {
            return Ok(());
        };
        self.playback.weather = work.week.weather();
        self.grounded = true;
        self.playback.follow = false;
        self.input.clear_pending();
        player::cut(&mut self.renderer, &mut self.player, now);
        Ok(())
    }

    /// The day or the fight once more from its start.
    pub(super) fn begin_again(&mut self) -> Result<()> {
        if let Some(work) = &mut self.work {
            work.week.again();
            return Ok(());
        }
        self.restart_duel(self.home)
    }
}
