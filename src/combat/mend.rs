//! Between two fights. What is wrong with somebody stands in the state of the
//! village and heals there, and with every picture he feels what is left of it.
//! What a blade has opened can be seen until all of it has healed and nobody
//! watches it close.
use super::{
    Duel, State, cut,
    response::Response,
    rise::{CARRIES, Rise},
    stroke::Stroke,
};
use crate::parish::Hurt;

/// Whoever has at least so much of his strength gets up from his bed. C
const FIT: f32 = 0.85;
/// A cut that gives less than this share of his blood each second has closed.
const CLOSED: f32 = 1e-5;

impl Response {
    fn bears(&mut self, hurt: &Hurt) {
        (self.lost, self.flow, self.limbs) = (hurt.blood, hurt.flow, hurt.limbs);
        self.wounds = hurt.cuts.ceil() as u32;
    }
}

impl Hurt {
    /// How he is with it once the pain has gone.
    fn left(&self) -> Response {
        let mut left = Response::default();
        left.bears(self);
        left
    }

    /// Both his legs carry him.
    pub fn walks(&self) -> bool {
        let left = self.left();
        left.leg(0).min(left.leg(1)) > CARRIES
    }

    /// He walks and is no longer faint.
    pub fn is_fit(&self) -> bool {
        self.walks() && self.left().capacity() > FIT
    }
}

impl Duel {
    /// `hurt` is what the state knows of this man. It learns what the duel has
    /// done to him since the last time, and he has what is left of all that.
    /// After a restart that is as much as before.
    pub(crate) fn tend(&mut self, man: usize, hurt: &mut Hurt) {
        let Some(it) = self.man_mut(man) else {
            return;
        };
        let (known, now) = (it.known, &mut it.response);
        let new = now.wounds as f32 - known.cuts.ceil();
        let has = Hurt {
            blood: now.lost,
            flow: if now.flow > CLOSED { now.flow } else { 0. },
            cuts: known.cuts + new.max(0.),
            limbs: now.limbs,
        };
        hurt.adds(&known, &has);
        let before = now.wounds;
        now.bears(hurt);
        let after = now.wounds;
        it.known = *hurt;
        if let Some(mind) = self.mind_mut(man) {
            mind.heals([before, after]);
        }
    }

    /// He is dead, and nothing of it heals.
    pub(crate) fn is_dead(&self, man: usize) -> bool {
        let over = |state| matches!(state, State::Catastrophic | State::BledOut);
        self.man(man).is_some_and(|man| over(man.response.state))
    }

    /// Others help him along, or he takes his time and holds on to something.
    /// His legs do not have to carry him then.
    pub(crate) fn leans(&mut self, man: usize, leans: bool) {
        if let Some(man) = self.man_mut(man) {
            man.leans = leans;
        }
    }

    /// Somebody has found him where he lay, and he is on his feet again as far
    /// as the duel goes. He keeps his wounds and has his sword at his side.
    pub(crate) fn helps_up(&mut self, man: usize) {
        self.give_back(man);
        let Some(it) = self.man_mut(man) else {
            return;
        };
        it.response = it.known.left();
        (it.fall, it.earlier, it.rise) = (None, None, Rise::default());
        (it.support, it.struck_by) = Default::default();
        it.stroke = Stroke::default();
        if let Some(mind) = self.mind_mut(man) {
            mind.rouse(false);
            mind.ready = false;
        }
    }

    /// All of it has healed. Nothing of it is to be seen any more, and he has
    /// washed. Only while nobody sees him.
    pub(crate) fn is_whole(&mut self, man: usize) {
        if !std::mem::take(&mut self.marked[man]) {
            return;
        }
        if let Some(it) = self.man_mut(man) {
            it.anatomy.heal();
            it.wounds.clear();
            it.stumps.clear();
            it.touch.iter_mut().for_each(cut::Contact::reset);
        }
        self.flesh.heal(man);
        let room = self.rooms.iter().position(|it| *it == Some(man));
        self.effects.wash(room, man);
    }
}
