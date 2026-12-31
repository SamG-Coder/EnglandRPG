//! He goes over a lock between two places with the horse that he leads or
//! rides, or beside a carrier. They go on there in the same step.
use super::*;
use crate::parish::route::Route;

/// What has come along: the numbers of his own horse, there and here, and those
/// of each carrier and of his horse.
#[derive(Default)]
pub(in crate::viewer::living) struct Along {
    pub horse: Option<[usize; 2]>,
    pub men: Vec<[usize; 2]>,
    pub drawn: Vec<[usize; 2]>,
    pub routes: Vec<&'static Route>,
    /// Those of them who go on their own feet.
    pub walks: Vec<&'static Route>,
}

impl Horse {
    /// She goes on here as she did in the other place, whose measures lie so
    /// far from these.
    pub(super) fn takes_over(&mut self, his: &mut Self, by: Vec3) {
        std::mem::swap(&mut self.strider, &mut his.strider);
        self.strider.shift(by);
        self.dress = his.dress;
        self.last = his.last.take().map(|mut frame| {
            frame.shift(by);
            frame
        });
        // Whoever comes back to that place finds her where she belongs.
        (self.stands, his.stands) = (None, None);
    }
}

impl Horses {
    /// The horse that he has by the rope or sits on.
    fn his(&self) -> Option<usize> {
        let rides = self.ride.as_ref().map(|ride| ride.who);
        rides.or(self.lead.as_ref().map(|lead| lead.who))
    }

    fn number(&self, id: &str) -> Option<usize> {
        self.all.iter().position(|horse| horse.own.id == id)
    }

    /// He is not just getting on or off, and that place knows his horse and
    /// whoever takes him along.
    pub fn may_cross(&self, there: &Self) -> bool {
        let steady = self.ride.as_ref().is_none_or(Ride::is_steady);
        let known = |who: usize| there.number(&self.all[who].own.id).is_some();
        let hauls = self.hauls.iter().all(|it| {
            let mut all = there.hauls.iter();
            let own = all.any(|other| other.route().id == it.route().id);
            it.is_steady() && (!it.has_him() || own && it.draws().is_none_or(known))
        });
        let droves = self.droves.iter().all(|it| {
            let mut all = there.droves.iter();
            !it.is_away_with_him() || all.any(|other| other.route().id == it.route().id)
        });
        steady && hauls && droves && self.his().is_none_or(known)
    }

    /// This one drives a cart that goes on in that place as soon as he does.
    pub fn comes_along(&self, who: &str, to: Place) -> bool {
        let hauls = self.hauls.iter().filter_map(|it| it.goes_along(to));
        let droves = self.droves.iter().filter_map(|it| it.goes_along(to));
        hauls.chain(droves).any(|route| route.driver == who)
    }

    /// He goes on in the place of these, whose measures lie so far from those
    /// of the others.
    pub fn takes_over(&mut self, from: &mut Self, by: Vec3, floor: &mut Footing) -> Along {
        (self.taught, self.warned) = (from.taught, from.warned);
        self.hurries = from.hurries;
        self.eye = from.eye + by;
        let mut along = Along::default();
        for own in &mut self.hauls {
            let route = own.route();
            let Some(his) = from.hauls.iter_mut().find(|it| it.route().id == route.id) else {
                continue;
            };
            let men = [his.driver(), own.driver()];
            let both = (&mut self.all[..], &mut from.all[..]);
            if let Some(horse) = own.takes_over(his, by, both, floor) {
                along.men.push(men);
                along.drawn.push(horse);
                along.routes.push(route);
            }
        }
        for own in &mut self.droves {
            let route = own.route();
            let Some(his) = from.droves.iter_mut().find(|it| it.route().id == route.id) else {
                continue;
            };
            let men = [his.driver(), own.driver()];
            if let Some(horse) = own.takes_over(his, by, (&mut self.all, &mut from.all)) {
                along.men.push(men);
                along.drawn.push(horse);
                along.routes.push(route);
                along.walks.push(route);
            }
        }
        along.horse = self.takes_his(from, by);
        along
    }

    /// The numbers of his horse among them, there and here.
    fn takes_his(&mut self, from: &mut Self, by: Vec3) -> Option<[usize; 2]> {
        let there = from.his()?;
        let here = self.number(&from.all[there].own.id)?;
        self.all[here].takes_over(&mut from.all[there], by);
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

#[cfg(test)]
mod tests;
