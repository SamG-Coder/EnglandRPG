//! What the two have done to each other, for everybody who has to know it.
use super::{Did, Duel, State};
use crate::sound::Blow;
use glam::Vec3;

/// A blow that the player feels in his own hands, or on his own body.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Shock {
    /// The way it went in the world, no longer than one.
    pub way: Vec3,
    /// How hard it was, up to one.
    pub force: f32,
    /// It has met him.
    pub got: bool,
    /// Two blades have met.
    pub steel: bool,
}

impl Duel {
    /// The player feels the hardest of several blows at once.
    pub(super) fn shakes(&mut self, shock: Shock) {
        if self.shock.is_none_or(|last| last.force < shock.force) {
            self.shock = Some(shock);
        }
    }

    /// What has happened since somebody last asked: who did it to whom, by
    /// their numbers in the scene.
    pub(crate) fn news(&mut self) -> Vec<([usize; 2], Did)> {
        std::mem::take(&mut self.news)
    }

    /// The hardest blow since the last time that the player gave or got, the
    /// way it went and how hard it was, up to one.
    pub(crate) fn shock(&mut self) -> Option<Shock> {
        self.shock.take()
    }

    /// What a sword has met since the last time that this was asked, and where.
    pub(crate) fn rang(&mut self) -> Option<(Blow, Vec3)> {
        let mut slid = self.fighters.iter_mut();
        let slid = slid.find_map(|man| Some((Blow::Draw, man.slid.take()?)));
        self.rang.take().or(slid)
    }

    /// The faster one of the two points, and how many metres a second.
    pub(crate) fn flies(&self) -> Option<(Vec3, f32)> {
        let held = self.fighters.iter().filter(|man| man.sword.held());
        held.map(|man| (man.sword.blade().tip, man.sword.gauge.speed))
            .max_by(|a, b| a.1.total_cmp(&b.1))
    }

    /// Where a fight is only a fight nobody asks.
    pub(super) fn tell(&mut self, by: usize, to: usize, did: Did) {
        if self.merciful() {
            self.news.push(([by, to], did));
        }
    }

    /// Who has lost his sword in this step, and who has gone down.
    pub(super) fn reckon(&mut self, held: [bool; 2], states: [State; 2]) {
        for i in 0..2 {
            let man = &self.fighters[i];
            let (state, by) = (man.response.state, man.struck_by);
            // It is something else when he lets go of it himself.
            if held[i] && man.is_disarmed() && man.plea.is_none() && !man.response.down() {
                self.tell(self.who[1 - i], self.who[i], Did::Disarmed);
            }
            if let (Some(by), true) = (by, state != states[i]) {
                let did = match state {
                    State::Fallen => Did::Felled,
                    _ => Did::Killed,
                };
                self.tell(by, self.who[i], did);
            }
        }
    }

    /// Whoever was hurt goes on bleeding while somebody else stands there.
    /// Nobody dies on his feet, because nothing would let him fall.
    pub(super) fn bleed(&mut self, dt: f32) {
        for i in 0..self.bench.len() {
            // Whoever stands round him goes on by himself.
            if self.ring.men.iter().any(|it| it.who == i) {
                continue;
            }
            let Some(man) = &mut self.bench[i] else {
                continue;
            };
            let before = man.response.state;
            if !man.response.down() {
                man.response.lost = man.response.lost.min(0.9);
            }
            man.response.advance(dt);
            if let (Some(by), true) = (man.struck_by, man.response.state != before) {
                self.tell(by, i, Did::Killed);
            }
        }
    }
}
