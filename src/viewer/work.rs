//! The week's work in the live scene: who stands where, who has the sword,
//! which gate is shut and what the weather is. The week itself only says when.
use super::{bout::Bout, *};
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
pub(super) const TO_THE_GATE: Vec2 = Vec2::new(-4., 3.6);
/// Where Alan and then Richard stand on each day, and what they face. They
/// are beside the lane while there is work, and near the gate on Friday.
/// Without the week they stay where they are on Tuesday.
pub(super) const PLACES: [[[Vec2; 2]; 4]; 2] = [
    [
        [Vec2::new(3.6, -24.5), Vec2::new(-2.4, 1.2)],
        [Vec2::new(4.2, -12.), Vec2::new(-2., -1.4)],
        [Vec2::new(0.5, -19.), Vec2::new(2., 1.6)],
        [Vec2::new(0.9, 12.2), Vec2::new(3.6, -6.2)],
    ],
    [
        [Vec2::new(-4.5, -46.), Vec2::new(2.4, 0.9)],
        [Vec2::new(-0.8, -44.), Vec2::new(-2.2, 1.)],
        [Vec2::new(-3.9, -50.), Vec2::new(2.4, 0.9)],
        [Vec2::new(1., 5.), Vec2::new(1.4, 2.6)],
    ],
];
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
    pub neighbours: Option<&'a mut neighbours::Neighbours>,
}

impl Work {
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
            ..self.seen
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
            neighbours,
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
            free: false,
        }));
        gate.set(floor, shut);
        errand.reset();
        if let (Some(others), Change::Morning) = (neighbours, change) {
            for (who, days) in PLACES.iter().enumerate() {
                others.put(who, days[self.week.day()], floor)?;
            }
        }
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
            neighbours: self.neighbours.as_mut(),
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
        if let Some(living) = &mut self.living {
            let down = self.bout.as_ref().is_some_and(|bout| bout.duel.down());
            if !down && !living.has_drowned() {
                return Ok(());
            }
            if living.is_dead() {
                return if living.dark() < 1. {
                    Ok(())
                } else {
                    self.go_back()
                };
            }
            if living.is_taken() {
                return Ok(());
            }
            living.carried_home();
            let floor = self.footing.as_ref().context("no ground")?;
            if living.is_away() {
                let place = living.stands(floor);
                return self.restart_duel(place);
            }
        }
        self.restart_duel(self.home)
    }

    /// Back to the last morning, for whoever has lost his head. He can have
    /// been in another place then.
    pub(super) fn go_back(&mut self) -> Result<()> {
        let living = self.living.as_mut().context("nobody lives here")?;
        living.goes_back();
        if living.asks_way().is_some() {
            return Ok(());
        }
        let floor = self.footing.as_ref().context("no ground")?;
        let place = living.stands(floor);
        if self.restart_duel(place).is_err() {
            self.restart_duel(self.home)?;
        }
        if let Some(living) = &mut self.living {
            living.keep();
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn neighbours_leave_the_way_to_the_oven_free_and_have_somebody_to_look_at() {
        let way = bread::ROUTE.map(Vec2::from);
        for ([at, side], day) in PLACES.iter().flat_map(|days| days.iter().zip(0..)) {
            let far = |w: &[Vec2]| {
                let along = w[1] - w[0];
                let t = ((at - w[0]).dot(along) / along.length_squared()).clamp(0., 1.);
                at.distance(w[0] + along * t)
            };
            let near = way.windows(2).map(far).fold(f32::MAX, f32::min);
            // Nobody has a load on Friday.
            let most = if day < 3 { 2. } else { 2.6 };
            assert!((1.2..most).contains(&near), "{at} is {near} m from the way");
            assert!(at.distance(SMITH) > 1.2, "{at} is too near the smith");
            assert!(side.length() > 1., "{at} faces nowhere");
        }
    }
}
