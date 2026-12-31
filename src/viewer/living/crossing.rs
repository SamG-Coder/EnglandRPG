//! He goes over a lock from one place into the next, see `parish::lock`. The
//! people of the other place have waited there since `prepares`. All that
//! belongs to him comes along between two pictures.
use super::*;
use crate::{
    footing::EYE,
    parish::{Lock, Travels},
    scene::Camera,
};

/// So near to him things are his, or he has just laid them down.
const HIS: f32 = 4.;
/// Whoever is so near to him and so far from the middle of what he sees would
/// be missed, in metres and as a cosine. C
const MISSED: f32 = 90.;
const ASIDE: f32 = 0.5;

/// Who and what of a picture belongs to him, by the numbers of the place that
/// he leaves and of the one into which he comes.
pub(in crate::viewer) struct Along {
    /// He himself and his horse, and a carrier with the one before his cart.
    pub who: Vec<[usize; 2]>,
    /// The torch in his hand.
    torch: [u64; 2],
    /// The number of his own horse among all horses.
    horse: Option<[usize; 2]>,
    /// A cart has come along.
    cart: bool,
}

impl Living {
    /// The state in which the people of the other side of a lock wait for him,
    /// as if he stood in it.
    pub fn waits_behind(&self, lock: &Lock) -> Parish {
        let mut parish = self.parish.clone();
        let middle = 0.5 * lock.long();
        let [at, on] = [middle, middle + 1.].map(|along| lock.at(along));
        parish.arrives(lock.to);
        let eye = at.extend(0.) + lock.shift();
        parish.stood = Some([eye, (on - at).extend(0.)].map(Into::into));
        (parish.fell, parish.led) = (None, None);
        parish
    }

    /// Nothing is under way that has to end in this place.
    pub fn may_cross(&self, there: &Self) -> bool {
        let it = &self.systems;
        let parish = &self.parish;
        let waits = self.passage.is_some() || self.ways.trip.is_some() || self.moved.is_some();
        let held = parish.is_held() || parish.asked.is_some() || parish.doom.is_some();
        let kept = it.horses.up() <= 0. && self.keeps_him();
        !waits
            && !held
            && !kept
            && self.way().is_none()
            && parish.laden.is_none()
            && !it.hours.asks()
            && !it.speech.is_on()
            && it.torch.may_cross()
            && it.horses.may_cross(&there.systems.horses)
    }

    /// Somebody stands before his eyes whom he would not see in that place, or
    /// comes from it.
    pub fn sees_anybody(&self, floor: &Footing, view: Camera, to: Place) -> bool {
        let folk = self.cast.iter().skip(1);
        // Whoever takes him along is there as well.
        let folk = folk.filter(|who| !self.systems.horses.comes_along(who, to));
        let folk = folk.filter_map(|who| self.parish.folk.get(who));
        folk.filter(|it| it.here()).any(|it| {
            let at = Vec2::from(it.at);
            let at = at.extend(floor.ground_height(at) + EYE);
            let way = at - view.eye;
            way.length() < MISSED
                && way.normalize_or_zero().dot(view.forward) > ASIDE
                && floor.in_sight(view.eye, at)
        })
    }

    /// He has seen enough of this leg of his journey, and nothing is under way
    /// that keeps him in it.
    pub fn may_change(&self) -> bool {
        let parish = &self.parish;
        let waits = self.passage.is_some() || self.ways.trip.is_some();
        let bound = parish.is_held() || parish.asked.is_some() || parish.laden.is_some();
        !waits && !bound && !self.systems.hours.asks() && self.systems.horses.ends_leg()
    }

    /// They stand at the end of a leg, and have done so for a while.
    pub fn has_waited(&self) -> bool {
        self.systems.horses.has_waited()
    }

    /// Where his eyes are while something carries him.
    pub fn seat(&self) -> Option<Vec3> {
        self.systems.horses.seat()
    }

    /// Days have gone by, and he goes on in the place of this one, which was
    /// made ready for him. `from` is the one that he leaves.
    pub fn goes_on_from(&mut self, from: &mut Self, next: Travels, by: Vec3) {
        let there = self.parish.clone();
        let mut parish = from.parish.clone();
        let (then, dawn) = (parish.now, parish.now.next(MORNING));
        parish.goes_on_to(next);
        parish.arrives(next.here().place);
        parish.stands_at(next);
        let seconds = parish.now.since(then);
        torch::burn_down(&mut parish, seconds, &self.kinds);
        if dawn.since(parish.now) <= 0. {
            parish.dawns();
        }
        // Those who live there have been put where they belong already.
        (parish.folk, parish.errands) = (there.folk, there.errands);
        (parish.hidden, parish.lights) = (there.hidden, there.lights);
        self.parish = parish;
        self.brings(from, by);
        (self.dawned, self.passed, self.jumped) = (false, 0., false);
        (self.cue, self.wakes, self.before) = (None, 0., None);
        self.came = true;
        self.hint = "";
    }

    /// What he wears, what he has in his hands and how his eyes and his body are
    /// used to it. Returns the numbers of his torch there and here.
    fn brings(&mut self, from: &mut Self, by: Vec3) -> [u64; 2] {
        let (own, his) = (&mut self.systems, &mut from.systems);
        own.fight.takes_over(&his.fight);
        own.hours.takes_over(&mut his.hours, by);
        own.dress.takes_over(&mut his.dress);
        std::mem::swap(&mut own.hands, &mut his.hands);
        own.eat.takes_over(&mut his.eat, by);
        std::mem::swap(&mut self.file, &mut from.file);
        (self.unsaved, self.trouble) = (from.unsaved.take(), from.trouble.take());
        own.torch.takes_over(&mut his.torch, by)
    }

    /// He goes on in the place of this one, and `from` is the one that he
    /// leaves.
    pub fn takes_over(&mut self, from: &mut Self, lock: &Lock, floor: &mut Footing) -> Along {
        let by = lock.shift();
        from.parish.crosses(lock, &mut self.parish);
        std::mem::swap(&mut self.parish, &mut from.parish);
        let torch = self.brings(from, by);
        let (own, his) = (&mut self.systems.horses, &mut from.systems.horses);
        let all = own.takes_over(his, by, floor);
        for route in &all.walks {
            let theirs = &mut from.systems.folk;
            (self.systems.folk).takes_over(theirs, &route.driver, by, floor);
            self.parish.hidden.remove(&route.driver);
            if let Some(it) = self.parish.folk.get_mut(&route.driver) {
                // Whoever has spoken to her there did so before she came.
                it.called = None;
            }
        }
        for route in &all.routes {
            // Where they came from he is seen no more.
            from.systems.folk.sends_away(&route.driver);
            from.parish.folk.remove(&route.driver);
            from.parish.errands.remove(&route.driver);
            from.parish.hidden.insert(route.driver.clone());
        }
        (self.dawned, self.passed, self.jumped) = (from.dawned, from.passed, from.jumped);
        self.came = true;
        // Whoever gets away from the officers knows what it costs him.
        let prices = self.parish.bounties();
        if let Some((place, sum)) = prices.into_iter().find(|(place, _)| *place == lock.from) {
            let sum = parish::money::written(sum);
            let line = format!("There is a price of {sum} on your head in {}", place.name());
            self.trouble = self.trouble.or(Some(legend::kept(line)));
        }
        (self.cue, self.wakes, self.before) = (from.cue.take(), 0., None);
        self.hint = "";
        let men = [&from.systems.horses, &self.systems.horses].map(|it| it.men());
        let beast = |[there, here]: [usize; 2]| [men[0] + there, men[1] + here];
        let beasts = all.horse.into_iter().chain(all.drawn).map(beast);
        Along {
            who: std::iter::once([0, 0])
                .chain(all.men)
                .chain(beasts)
                .collect(),
            torch,
            horse: all.horse,
            cart: !all.routes.is_empty(),
        }
    }

    /// The same for what is seen of him: how the last picture would have been
    /// in this place. `last` is how it was, and `first` has the people of this
    /// one already.
    pub fn follows(
        &mut self,
        from: &Self,
        along: &Along,
        lock: &Lock,
        last: &Pose,
        first: &mut Pose,
    ) {
        let by = lock.shift();
        for [there, here] in along.who.iter().copied() {
            let mut frame = last.actors[there].clone();
            frame.shift(by);
            first.actors[here] = frame;
            first.dress[here] = last.dress[there];
        }
        let number = |(name, id): objects::Holder| match (name, along.horse) {
            ("torch", _) if id == along.torch[0] => (name, along.torch[1]),
            ("horses", Some([there, here])) if id / 100 == there as u64 => {
                (name, 100 * here as u64 + id % 100)
            }
            _ => (name, id),
        };
        let him = last.actors[0].root;
        let near = |(name, _): objects::Holder, at: Vec3| match name {
            horses::CART => along.cart,
            _ => at.distance(him) < HIS,
        };
        (self.objects).takes_over(
            &from.objects,
            last,
            first,
            |holder, at| near(holder, at).then_some(by),
            number,
        );
        first.soaked = last.soaked;
    }
}
