//! The player goes on in another place, where others could fight with him. He
//! brings along all that belongs to him: his strength, his wounds, the sword at
//! his side and how it swings there. His stand-in goes back to the place that
//! he leaves.
use super::*;

impl Fighter {
    fn shift(&mut self, by: Vec3) {
        self.sword.shift(by);
        self.muscles.shift(by);
        self.rise.shift(by);
        self.fists.shift(by);
        self.gird.iter_mut().for_each(|gird| gird.shift(by));
        self.hang.iter_mut().for_each(|hang| hang.shift(by));
        let frames = self.last.iter_mut().chain(&mut self.earlier);
        frames.for_each(|frame| frame.shift(by));
        self.slid = self.slid.map(|at| at + by);
        self.arm.poise.watch = None;
    }
}

impl Duel {
    /// Nobody is against him, and he stands on his feet. He can have his sword
    /// in his hand.
    pub(crate) fn may_cross(&self) -> bool {
        let man = &self.fighters[0];
        let bound = man.plea.is_some() || man.captive.is_some() || self.wood.is_some();
        !bound && man.waster.is_none() && !self.down() && !self.hostile() && man.fall.is_none()
    }

    /// He comes from the place of the other one, whose measures lie so far from
    /// these.
    pub(crate) fn takes_over(&mut self, from: &mut Self, by: Vec3) {
        std::mem::swap(&mut self.fighters[0], &mut from.fighters[0]);
        self.fighters[0].shift(by);
        from.fighters[0].shift(-by);
        std::mem::swap(&mut self.alert, &mut from.alert);
        std::mem::swap(&mut self.lesson, &mut from.lesson);
        std::mem::swap(&mut self.marked[0], &mut from.marked[0]);
        std::mem::swap(&mut self.swung[0], &mut from.swung[0]);
        self.settings[0] = from.settings[0];
        for it in [self, from] {
            // Whoever struck him stays behind, and his number may be nobody's
            // here. That he was struck still counts.
            let second = it.who[1];
            let struck_by = &mut it.fighters[0].struck_by;
            *struck_by = struck_by.map(|_| second);
            it.target.reset();
            it.bind = Default::default();
            (it.held, it.early, it.rang, it.shock) = (0., None, None, None);
        }
    }
}

impl Moment {
    /// He is seen in it as in the other one, and everybody else as he was.
    pub(crate) fn takes_over(&mut self, from: &mut Self, by: Vec3) {
        std::mem::swap(&mut self.frames[0], &mut from.frames[0]);
        std::mem::swap(&mut self.swords[0], &mut from.swords[0]);
        std::mem::swap(&mut self.sheath, &mut from.sheath);
        for (it, by) in [(self, by), (from, -by)] {
            it.frames[0].shift(by);
            it.swords[0].offset += by;
            it.mark = None;
        }
    }
}
