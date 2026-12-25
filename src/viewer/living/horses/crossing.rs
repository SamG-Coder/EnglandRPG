//! He goes over a lock between two places with the horse that he leads or
//! rides. She goes on there in the same step.
use super::*;

impl Horses {
    /// The horse that he has by the rope or sits on.
    fn his(&self) -> Option<usize> {
        let rides = self.ride.as_ref().map(|ride| ride.who);
        rides.or(self.lead.as_ref().map(|lead| lead.who))
    }

    fn number(&self, id: &str) -> Option<usize> {
        self.all.iter().position(|horse| horse.own.id == id)
    }

    /// He is not just getting on or off, and that place knows his horse.
    pub fn may_cross(&self, there: &Self) -> bool {
        let steady = self.ride.as_ref().is_none_or(Ride::is_steady);
        let known = |who: usize| there.number(&self.all[who].own.id).is_some();
        steady && self.his().is_none_or(known)
    }

    /// He goes on in the place of these, whose measures lie so far from those
    /// of the others. Returns the numbers of his horse among them, there and
    /// here.
    pub fn takes_over(&mut self, from: &mut Self, by: Vec3) -> Option<[usize; 2]> {
        (self.taught, self.warned) = (from.taught, from.warned);
        self.hurries = from.hurries;
        self.eye = from.eye + by;
        let there = from.his()?;
        let here = self.number(&from.all[there].own.id)?;
        let (own, his) = (&mut self.all[here], &mut from.all[there]);
        std::mem::swap(&mut own.strider, &mut his.strider);
        own.strider.shift(by);
        own.dress = his.dress;
        own.last = his.last.take().map(|mut frame| {
            frame.shift(by);
            frame
        });
        // Whoever comes back to that place finds her where she belongs.
        (own.stands, his.stands) = (None, None);
        self.lead = from.lead.take().map(|mut lead| {
            lead.shift(by);
            lead.who = here;
            lead
        });
        self.ride = from.ride.take().map(|mut ride| {
            ride.shift(by);
            ride.who = here;
            ride
        });
        Some([there, here])
    }
}
