//! Who stands against the player. There is one place for that, and everybody
//! who has an anatomy can have it. Whoever leaves it takes along what is his:
//! his strength, his wounds and limbs, his sword and how he goes. The card has
//! room for the wounds and the blood of a few, and that goes to those who need
//! it and are the nearest.
use super::*;
use crate::people::Locomotion;

/// How somebody stands and where he goes, as he takes the place or leaves it.
pub(crate) struct Stand {
    pub walk: Arc<Walk>,
    pub gait: Locomotion,
    pub eye: Vec3,
    /// What he has before him where he stops.
    pub side: Vec2,
    pub course: Option<Course>,
    pub velocity: Vec2,
    pub frame: Frame,
    /// He lies there and stays in this pose.
    pub down: bool,
}

/// Where somebody is while it is decided who has a room.
#[derive(Clone, Copy)]
pub(crate) struct Whereabouts {
    /// Metres from the player.
    pub far: f32,
    /// Nobody can see him.
    pub hidden: bool,
}

/// Everybody who can fight, by his number in the scene.
pub(super) fn everybody<'a>(
    fighters: &'a [Fighter; 2],
    who: [usize; 2],
    bench: &'a [Option<Fighter>],
) -> Vec<Option<&'a Fighter>> {
    let mut all: Vec<_> = bench.iter().map(Option::as_ref).collect();
    for (who, fighter) in who.into_iter().zip(fighters) {
        all[who] = Some(fighter);
    }
    all
}

impl Duel {
    /// The number of the man who stands against the player.
    pub(crate) fn second(&self) -> usize {
        self.who[1]
    }

    /// Whether he could stand there instead.
    pub(crate) fn can_fight(&self, man: usize) -> bool {
        self.who[1] == man || self.bench.get(man).is_some_and(Option::is_some)
    }

    pub(super) fn man(&self, man: usize) -> Option<&Fighter> {
        match self.who.iter().position(|who| *who == man) {
            Some(place) => Some(&self.fighters[place]),
            None => self.bench.get(man)?.as_ref(),
        }
    }

    pub(super) fn man_mut(&mut self, man: usize) -> Option<&mut Fighter> {
        match self.who.iter().position(|who| *who == man) {
            Some(place) => Some(&mut self.fighters[place]),
            None => self.bench.get_mut(man)?.as_mut(),
        }
    }

    /// He lies on the ground and does not get up again.
    pub(crate) fn lies(&self, man: usize) -> bool {
        self.man(man).is_some_and(|man| man.response.down())
    }

    /// Nothing holds the present man in the place. He is at peace and his
    /// sword is away, or he has come to rest on the ground.
    pub(crate) fn idle(&self) -> bool {
        let man = &self.fighters[1];
        let still = match &man.fall {
            Some(fall) => fall.resting(),
            None => self.rival.lets_go(&self.fighters[0]) && !man.response.down() && man.sheathed(),
        };
        let still = still && man.fists.up() <= 0.;
        still && !man.sword.moving() && self.fighters.iter().all(|man| man.plea.is_none())
    }

    /// The room of whoever stands here.
    pub(super) fn room(&self, place: usize) -> usize {
        let his = |who: &Option<usize>| *who == Some(self.who[place]);
        self.rooms.iter().position(his).unwrap_or(place)
    }

    /// What a blade could do to him has room to be shown.
    pub(crate) fn housed(&self, man: usize) -> bool {
        self.rooms.contains(&Some(man))
    }

    /// Everybody whom a fight has marked, the man in the place and the one who
    /// is to have it need a room. If there are too few the nearest have them.
    /// Nobody loses his wounds or his stains before anybody's eyes.
    pub(crate) fn house(&mut self, next: Option<usize>, all: &[Whereabouts]) {
        let first = |man: usize| man == self.who[1] || Some(man) == next;
        let needs = |man: &usize| self.can_fight(*man) && (self.marked[*man] || first(*man));
        let mut order: Vec<usize> = (1..self.bench.len()).filter(needs).collect();
        order.sort_by(|&a, &b| {
            let far = |man: usize| if first(man) { 0. } else { all[man].far };
            far(a).total_cmp(&far(b))
        });
        order.truncate(self.spaces - 1);
        for &man in &order {
            if self.housed(man) {
                continue;
            }
            // An empty one, or else that of somebody who has nothing to show.
            let cost = |room: usize| match self.rooms[room] {
                None => Some(0),
                Some(owner) if order.contains(&owner) => None,
                Some(owner) if !self.marked[owner] => Some(1),
                Some(owner) => all[owner].hidden.then_some(2),
            };
            let free = (1..self.spaces).filter_map(|room| Some((cost(room)?, room)));
            if let Some((_, room)) = free.min() {
                self.enter(room, man);
            }
        }
    }

    pub(super) fn enter(&mut self, room: usize, man: usize) {
        self.rooms[room] = Some(man);
        self.effects.enter(room, man);
        self.flesh.enter(room, man);
    }

    /// He stands against the player from now on, just as he stood before. The
    /// one before him comes back with all that he has to go on with.
    pub(crate) fn face(&mut self, man: usize, stand: Stand) -> Option<Stand> {
        let frame = self.fighters[1].last.clone()?;
        let mut next = self.bench.get_mut(man)?.take()?;
        next.takes_part(&stand);
        let mut last = std::mem::replace(&mut self.fighters[1], next);
        self.parts(&mut last);
        self.target.reset();
        let men = [&self.fighters[1], &last];
        let out = self.rival.change(stand, men, frame);
        self.bench[self.who[1]] = Some(last);
        self.who[1] = man;
        Some(out)
    }

    /// Nobody's blade lies in anybody any more, now that this one has gone.
    pub(super) fn parts(&mut self, last: &mut Fighter) {
        for man in self.fighters.iter_mut().chain([last]) {
            man.touch.iter_mut().for_each(cut::Contact::reset);
            man.blow = None;
        }
        self.bind = Default::default();
        self.swung = self.fighters.each_ref().map(|man| man.swings);
    }

    /// Somebody else has the place, and he goes about in this pose with his
    /// sword at his side.
    pub(crate) fn rest(&mut self, man: usize, frame: &mut Frame) {
        if self.who.contains(&man) {
            return;
        }
        if let Some(man) = self.bench.get_mut(man).and_then(Option::as_mut) {
            man.take_along(frame);
            man.last = Some(frame.clone());
        }
    }

    /// Others stand against him than in this moment. It shows whoever is new
    /// there as he stands.
    pub(crate) fn renew(&self, moment: &mut Moment) {
        let now = self.moment();
        *moment = Moment {
            mark: moment.mark.filter(|_| moment.who == now.who),
            ..moment.between(&now, 0.)
        };
    }
}

impl Fighter {
    /// He fights from here on, just as he stood before.
    pub(super) fn takes_part(&mut self, stand: &Stand) {
        self.support = Default::default();
        self.support.shove(stand.velocity);
        (self.last, self.earlier) = (Some(stand.frame.clone()), None);
    }
}
