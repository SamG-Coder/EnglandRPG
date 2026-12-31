//! Where a place has beds and benches of its own, whoever belongs to one of
//! them lies or sits there. His place in the rounds is before it, as the feet
//! of the seat are. He sits down and gets up like the player (rest.rs), and
//! only then does he go on.
use super::*;
use crate::people::Seat;
use rest::Goal;

/// So near to it, in metres, and turned to it, as a cosine, he uses it.
const HIS: f32 = 0.12;
const TURNED: f32 = 0.98;
/// The same for somebody whom the story has sit there.
const NEAR: f32 = 0.35;
/// Steps a second, and seconds after which he is there in any case.
const RATE: f32 = 60.;
const WHOLE: f32 = 9.;

impl Village {
    pub(super) fn has_seats(&mut self, seats: &[Seat]) {
        self.seats = seats.to_vec();
    }

    /// The seat that belongs to a place where he can be.
    fn seat_at(&self, i: usize, place: usize) -> Option<usize> {
        let [at, side] = self.rounds.spot(self.all[i].round?, place);
        let does = self.rounds.places[place].does;
        let fits = |seat: &Seat| {
            let fits = match does {
                Act::Sleep => seat.bed.is_some(),
                Act::Eat | Act::Rest => seat.bed.is_none(),
                _ => false,
            };
            fits && Vec2::from(seat.feet).distance(at) < HIS
                && Vec2::from(seat.front).dot(side) > TURNED
        };
        self.seats.iter().position(fits)
    }

    /// He has a bed there, and nobody has to think of him as gone.
    pub(super) fn has_bed(&self, i: usize) -> bool {
        self.seat_at(i, self.all[i].place).is_some()
    }

    /// Everybody goes on with sitting down or getting up. After a leap he has
    /// done it already.
    pub(super) fn sit(&mut self, leap: bool, now: &Now) {
        if self.seats.is_empty() {
            return;
        }
        for i in 0..self.bodies {
            let man = &self.all[i];
            // Somebody who has been asked to sit there does so before anything
            // else.
            let asked = man
                .errand
                .filter(|it| it.post.is_some_and(|post| post.sits));
            let asked = asked.map(|it| Vec2::from(it.to));
            let calm = matches!(man.goes, Goes::Nowhere) && man.errand.is_none() || asked.is_some();
            let calm = calm && matches!(man.feet, Feet::Neighbour(_)) && !self.fights(i, now);
            let (own, near) = match asked {
                Some(to) => {
                    let there = |seat: &Seat| {
                        seat.bed.is_none() && Vec2::from(seat.feet).distance(to) < NEAR
                    };
                    (self.seats.iter().position(there), NEAR)
                }
                None => (self.seat_at(i, man.place), HIS),
            };
            let seat = own.filter(|seat| {
                let feet = Vec2::from(self.seats[*seat].feet);
                let at = self.stand(i, now).map(|(at, ..)| at);
                calm && at.is_some_and(|at| at.distance(feet) < near)
            });
            let goal = match seat {
                Some(seat) if self.seats[seat].bed.is_some() => Goal::Sleep,
                Some(_) if man.called.is_none() || asked.is_some() => Goal::Sit,
                _ => Goal::Up,
            };
            let man = &mut self.all[i];
            man.seat = seat.or(man.seat);
            let seconds = if leap { WHOLE } else { now.dt };
            let steps = (seconds * RATE).ceil();
            for _ in 0..steps as u32 {
                man.body_rests.step(goal, seconds / steps);
            }
            if man.body_rests.stands() {
                man.seat = seat;
            }
        }
    }

    /// He is where he belongs and stays there, on a seat of his own.
    pub(super) fn has_seat(&self, i: usize) -> bool {
        matches!(self.all[i].goes, Goes::Nowhere) && self.has_bed(i)
    }

    /// He has not got up yet.
    pub(super) fn sits(&self, i: usize) -> bool {
        !self.all[i].body_rests.stands()
    }

    /// His pose there. The frame has him as he stands before it.
    pub(super) fn rests(&self, i: usize, frame: &mut Frame, floor: &Footing) {
        let man = &self.all[i];
        let Some(seat) = man.seat.filter(|_| self.sits(i)) else {
            return;
        };
        let seat = &self.seats[seat];
        let feet = Vec2::from(seat.feet);
        let front = Vec2::from(seat.front);
        frame.root = feet.extend(floor.ground_height(feet));
        frame.facing = Some(glam::Quat::from_rotation_z(front.x.atan2(-front.y)));
        self.walks[i].rest(frame, seat, man.body_rests.posture());
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::viewer::living::folk::tests::Stage;

    #[test]
    fn whoever_has_a_bed_lies_in_it_and_gets_up_before_he_goes() {
        let mut it = Stage::small(Vec2::new(12., 12.));
        // It is night, and he is where he sleeps.
        it.living.parish.now = it.living.parish.now.next(23.5);
        it.run(60., 0.2);
        it.living.parish.folk.clear();
        it.run(60., 0.2);
        let village = it.living.systems.folk.0.as_mut().unwrap();
        let alan = village
            .all
            .iter()
            .position(|man| man.who == "alan")
            .unwrap();
        let round = village.all[alan].round.unwrap();
        let own = village.all[alan].place;
        assert_eq!(village.rounds.places[own].does, Act::Sleep);
        let [feet, front] = village.rounds.spot(round, own);
        let [x, y] = feet.to_array();
        let at = feet - 0.36 * front;
        let hips = at - 0.36 * front;
        let seat = serde_json::json!({
            "id": "bed", "house": "a", "part": "Bed", "sort": "bed",
            "at": [at.x, at.y, 0.42], "front": front.to_array(), "edge": 0.13, "feet": [x, y],
            "sword": [[x + 0.6, y], [x + 1.4, y]],
            "bed": { "hips": [hips.x, hips.y, 0.40], "head": front.perp().to_array(),
                     "pillow": 0.52, "heels": [0.42, 0.42] }
        });
        village.has_seats(&[serde_json::from_value(seat).unwrap()]);
        it.living.parish.folk.clear();
        it.run(60., 0.5);
        let head = |it: &Stage| {
            let frame = &it.frames[alan + 1];
            frame
                .joint(crate::people::joint::HEAD)
                .point(1.6 * Vec3::Z)
                .z
        };
        let village = it.living.systems.folk.0.as_ref().unwrap();
        assert!(village.sits(alan) && !it.living.parish.hidden.contains("alan"));
        assert!(head(&it) < 1., "{}", head(&it));
        // In the morning he gets up in his own time, and then he goes.
        it.living.parish.now = it.living.parish.now.next(8.);
        it.living.systems.folk.0.as_mut().unwrap().all[alan].left = 0.;
        it.run(60., 1.);
        let first = it.frames[alan + 1].root;
        assert!(first.truncate().distance(feet) < 0.05);
        it.run(60., 14.);
        assert!(head(&it) > 1.4, "{}", head(&it));
    }
}
