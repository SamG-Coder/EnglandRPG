//! What happens on the road north to whoever comes by (`parish::meets`): on the
//! cart of a carrier, on a horse or on his own feet. It begins where he goes past
//! the place for it, and what follows is the same as on the older journey
//! (`events`).
use super::{
    events::{self, Happens, Post, Scene, With},
    route::Hauler,
    *,
};
use crate::people::ride::Rider;

/// The numbers of what he can do about it.
const YES: usize = 590;
const LIFT: usize = 591;
/// Whoever is farther away from one picture to the next has been put there and
/// has not come by, in metres.
const STEP: f32 = 4.;
/// So far away from the place he has got rid of them.
const LOST: f32 = 45.;

#[derive(Default)]
pub(in crate::viewer::living::horses) struct Wayside {
    /// Where he was in the last picture.
    was: Option<Vec2>,
    happens: Option<Happens>,
    /// Where it has begun, and which way he went there.
    from: Vec2,
    way: Vec2,
    /// The one who drives him, among the carriers here.
    cart: Option<usize>,
    /// He has to get off his horse, once.
    down: bool,
}

/// Where they stand who have something to say to a rider.
fn round_a_horse(horse: &Horse, eye: Vec3) -> [Post; 4] {
    let (at, bearing) = (horse.at(), horse.strider.bearing());
    let way = ahead(bearing);
    let [beside, faces] = Rider::place(&horse.build, at, bearing);
    let looks = horse.point("seat").map_or(eye, |it| it + 0.75 * Vec3::Z);
    let him = || Post {
        to: beside - 0.35 * faces,
        faces,
        looks,
    };
    let behind = Post {
        to: at - 2.2 * way,
        faces: way,
        looks: (at - way).extend(looks.z - 0.9),
    };
    let before = Post {
        to: at + 2.1 * way + 0.35 * way.perp(),
        faces: -way,
        looks,
    };
    [him(), him(), behind, before]
}

/// The same for somebody on his own feet, who has come this way.
fn round_a_man(eye: Vec3, way: Vec2) -> [Post; 4] {
    let post = |ahead: f32, left: f32| {
        let off = ahead * way + left * way.perp();
        Post {
            to: eye.truncate() + off,
            faces: -off.normalize(),
            looks: eye,
        }
    };
    let him = || post(1.25, 0.);
    [him(), him(), post(-0.2, -1.35), post(0.3, 1.35)]
}

/// The horse that he has brought himself, and none that belongs to a carrier.
fn own_horse(now: &Now) -> Option<&'static Kept> {
    let own = now.parish.mounted.as_ref().or(now.parish.rope.as_ref())?;
    Kept::of(own).filter(|_| !now.parish.rents(own))
}

impl Wayside {
    /// The one who drives him has to stand meanwhile, and so has his own horse as
    /// long as they are before him.
    pub fn stops(&self, sits: bool) -> bool {
        let happens = self.happens.as_ref();
        happens.is_some_and(|it| sits || it.stops_him())
    }

    /// He has both his hands at a cart.
    pub fn holds_him(&self) -> bool {
        self.happens.as_ref().is_some_and(Happens::holds_him)
    }

    /// He has to get off, once.
    pub fn takes_him_down(&mut self) -> bool {
        std::mem::take(&mut self.down)
    }

    fn with<'a>(&self, hauls: &'a [Hauler], now: &Now) -> With<'a> {
        With {
            guide: self.cart.map(|it| hauls[it].route().driver.as_str()),
            horse: own_horse(now),
        }
    }

    /// Whoever has gone past it now meets them, if they are there today.
    fn begins(&mut self, was: Vec2, hauls: &[Hauler], now: &mut Now) {
        let at = now.view.eye.truncate();
        let cart = hauls.iter().position(Hauler::has_him);
        let awake = cart.is_none_or(|it| hauls[it].is_awake());
        let bound = now.fights() || now.parish.is_held() || now.parish.travels.is_some();
        if bound || !awake || now.passage.is_some() || was == at {
            return;
        }
        let Some(meeting) = now.parish.meets([was, at], cart.is_some()) else {
            return;
        };
        (self.from, self.cart) = (at, cart);
        self.way = (at - was).normalize();
        self.happens = Some(Happens::new(meeting.what, &meeting.who));
        if let Some(cart) = cart.filter(|_| meeting.what == Event::Wheel) {
            now.tell(&hauls[cart].route().driver, events::PIN);
        } else if matches!(meeting.what, Event::Search | Event::Oath) {
            now.tell(&meeting.who[0], "Stand there, in the name of the warden!");
        }
    }

    /// It begins, or goes on by one picture. `rides` is the number of the horse on
    /// which he sits.
    pub fn advance(
        &mut self,
        now: &mut Now,
        frames: &[Frame],
        (all, hauls): (&[Horse], &mut [Hauler]),
        rides: Option<usize>,
    ) {
        let at = now.view.eye.truncate();
        let was = self.was.replace(at).filter(|it| it.distance(at) < STEP);
        if self.happens.is_none()
            && let Some(was) = was
        {
            self.begins(was, hauls, now);
        }
        let works = self.happens.as_ref().is_some_and(Happens::needs_the_driver);
        for (i, haul) in hauls.iter_mut().enumerate() {
            haul.works(works && self.cart == Some(i));
        }
        let Some(mut it) = self.happens.take() else {
            return;
        };
        let with = self.with(hauls, now);
        let sits = self.cart.filter(|cart| hauls[*cart].has_him());
        let over = if it.what == Event::Wheel {
            let cart = self.cart.map(|it| &mut hauls[it]);
            cart.is_none_or(|cart| cart.mends(&mut it, now, frames))
        } else if at.distance(self.from) > LOST {
            it.leaves(now);
            true
        } else {
            let on_cart = sits.and_then(|cart| hauls[cart].scene(all, now.floor));
            let (posts, middle, way) = match (on_cart, rides) {
                (Some(scene), _) => scene,
                (None, Some(horse)) => {
                    let way = ahead(all[horse].strider.bearing());
                    (round_a_horse(&all[horse], now.view.eye), at, way)
                }
                _ => (round_a_man(now.view.eye, self.way), at, self.way),
            };
            let scene = Scene {
                posts,
                middle,
                way,
                down: sits.is_none() && rides.is_none(),
                with,
            };
            it.goes_on(&scene, now, frames)
        };
        self.gets_down_for(&mut it, hauls, now);
        if !over {
            self.happens = Some(it);
        }
    }

    fn gets_down_for(&mut self, it: &mut Happens, hauls: &mut [Hauler], now: &mut Now) {
        if it.takes_him_down() {
            self.down = true;
            for haul in hauls.iter_mut().filter(|it| it.has_him()) {
                haul.sets_him_down(now.parish);
            }
        }
    }

    /// Who has to be where from the next picture on, once.
    pub fn calls_out(&mut self) -> Vec<(String, [Vec2; 2])> {
        let happens = self.happens.as_mut();
        happens.map_or_else(Vec::new, Happens::calls_out)
    }

    /// What he can do about it now. Nothing else is offered to him then.
    pub fn offers(&self, now: &Now, hauls: &[Hauler]) -> Option<Offer> {
        let it = self.happens.as_ref()?;
        let lift = || {
            let cart = &hauls[self.cart?];
            it.lift(cart.cart()?, !cart.has_him(), LIFT)
        };
        it.answer(YES, now).or_else(lift)
    }

    /// Returns whether it was one of those.
    pub fn take(&mut self, id: usize, hauls: &mut [Hauler], now: &mut Now) -> bool {
        match id {
            YES => drop(self.is_answered(true, hauls, now)),
            LIFT => {
                let cart = self.cart.and_then(|it| hauls[it].cart());
                if let Some((it, cart)) = self.happens.as_mut().zip(cart) {
                    it.begins_to_lift(cart, now);
                }
            }
            _ => return false,
        }
        true
    }

    /// He says yes or no to whoever stands there. Returns whether anybody has
    /// asked.
    pub fn is_answered(&mut self, yes: bool, hauls: &mut [Hauler], now: &mut Now) -> bool {
        let Some(mut it) = self.happens.take() else {
            return false;
        };
        let asks = it.is_answered(yes, self.with(hauls, now), now);
        self.gets_down_for(&mut it, hauls, now);
        self.happens = Some(it);
        asks
    }

    /// He wants to walk somewhere else.
    pub fn is_left(&mut self) {
        self.happens.iter_mut().for_each(Happens::lets_it_lie);
    }

    pub fn way(&self, hauls: &[Hauler]) -> Option<Way> {
        let cart = hauls[self.cart?].cart()?;
        self.happens.as_ref()?.goes_to_lift(events::lifting(cart))
    }

    /// Their hands at the cart and at the wheel.
    pub fn poses(&self, walks: &[Arc<Walk>], frames: &mut [Frame], hauls: &[Hauler]) {
        let Some((it, haul)) = self.happens.as_ref().zip(self.cart.map(|it| &hauls[it])) else {
            return;
        };
        if let Some(cart) = haul.cart() {
            it.helps(cart, &walks[0], &mut frames[0]);
        }
        haul.holds_the_wheel(walks, frames);
    }
}

#[cfg(test)]
mod tests;
