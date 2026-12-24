//! What a fight has taken from somebody. It heals with the hours, whether
//! anybody sees him or not, and stands in the file. Whatever has come off
//! stays off.
use super::{HIM, Moment, Parish};
use serde::{Deserialize, Serialize};

/// The neck, and each arm, forearm, thigh, shin and hand.
pub const LIMBS: usize = 11;
/// Days until the worst that anybody survives has healed. In truth it takes
/// weeks. C
const WORST: f32 = 7.;
/// Asleep he heals so many times as fast. C
const ASLEEP: f32 = 1.5;
/// More cuts than this do not take longer. One takes a night or two. C
const CUTS: f32 = 5.;
/// A bone holds again as soon as no more than this share of it is missing. C
const HOLDS: f32 = 0.35;
/// Whoever still bleeds when hours go by is bound up before he has lost more
/// than this share of his blood. Seconds in which a cut closes, as the fight
/// has it. C
const BOUND: f32 = 0.9;
const CLOSES: f32 = 85.;
/// It heals in steps of so many seconds, so that it does not depend on how
/// many pictures there are.
const STEP: f64 = 60.;

/// Shares cut through at the worst place, from nothing to one.
#[derive(Default, Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct Limb {
    pub muscle: f32,
    pub bone: f32,
    /// What was left of the bone has snapped.
    pub broken: bool,
    /// Nothing holds it any more.
    pub off: bool,
}

#[derive(Default, Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct Hurt {
    /// Share of his blood that he has lost, and what he loses each second.
    pub blood: f32,
    pub flow: f32,
    /// How many cuts are still open.
    pub cuts: f32,
    pub limbs: [Limb; LIMBS],
}

impl Hurt {
    /// He has nothing any more.
    pub fn is_well(&self) -> bool {
        let sound = |limb: &Limb| *limb == Limb::default();
        self.blood.max(self.flow).max(self.cuts) <= 0. && self.limbs.iter().all(sound)
    }

    /// What the fight has done to him between these two moments.
    pub fn adds(&mut self, before: &Self, now: &Self) {
        let add = |all: &mut f32, from: f32, to: f32| *all = (*all + to - from).max(0.);
        add(&mut self.flow, before.flow, now.flow);
        add(&mut self.cuts, before.cuts, now.cuts);
        // Nobody loses more of anything than he has.
        let add = |all: &mut f32, from: f32, to: f32| *all = (*all + to - from).clamp(0., 1.);
        add(&mut self.blood, before.blood, now.blood);
        let limbs = before.limbs.iter().zip(&now.limbs);
        for (limb, (before, now)) in self.limbs.iter_mut().zip(limbs) {
            add(&mut limb.muscle, before.muscle, now.muscle);
            add(&mut limb.bone, before.bone, now.bone);
            if now.broken && !before.broken {
                (limb.broken, limb.bone) = (true, 1.);
            }
            limb.off |= now.off;
        }
    }

    /// Hours go by in which nobody sees him, or others have him with them. They
    /// have bound up his cuts.
    pub fn is_bound(&mut self) {
        let loses = self.flow * CLOSES;
        self.blood = (self.blood + loses).min(self.blood.max(BOUND));
        self.flow = 0.;
    }

    fn heals(&mut self, days: f32) {
        let by = days / WORST;
        let less = |x: &mut f32, by: f32| *x = (*x - by).max(0.);
        less(&mut self.blood, by);
        self.cuts = self.cuts.min(CUTS);
        less(&mut self.cuts, CUTS * by);
        for limb in self.limbs.iter_mut().filter(|limb| !limb.off) {
            less(&mut limb.muscle, by);
            less(&mut limb.bone, by);
            limb.broken &= limb.bone > HOLDS;
        }
    }

    fn is_sound(&self) -> bool {
        let shares = self.limbs.iter().flat_map(|limb| [limb.muscle, limb.bone]);
        shares.chain([self.blood]).all(|x| (0.0..=1.).contains(&x))
            && self.flow.max(self.cuts).is_finite()
            && self.flow.min(self.cuts) >= 0.
    }
}

impl Parish {
    /// The time from then until now has healed them.
    pub(super) fn heals(&mut self, before: Moment, unseen: bool, asleep: bool) {
        let first = Moment::at(super::START.0, 0.);
        let steps = |it: Moment| (it.since(first) / STEP).floor();
        let days = ((steps(self.now) - steps(before)) * STEP / super::DAY) as f32;
        for (who, hurt) in &mut self.hurt {
            if unseen {
                hurt.is_bound();
            }
            if days > 0. {
                let rests = asleep && who == HIM;
                hurt.heals(if rests { ASLEEP * days } else { days });
            }
        }
        self.hurt.retain(|_, hurt| !hurt.is_well());
    }

    /// Whoever cannot walk is at home until his legs carry him again.
    pub fn is_laid_up(&self, who: &str) -> bool {
        self.hurt.get(who).is_some_and(|hurt| !hurt.walks())
    }

    /// It is morning, and the player is at home. Whether he has to stay in his
    /// bed for another day. Somebody brings him something to eat then. Nobody
    /// could go on without a hand or a leg, so his grow on again.
    pub fn keeps_his_bed(&mut self) -> bool {
        let Some(hurt) = self.hurt.get_mut(HIM) else {
            return false;
        };
        for limb in hurt.limbs.iter_mut().filter(|limb| limb.off) {
            *limb = Limb {
                muscle: 1.,
                bone: 1.,
                broken: true,
                off: false,
            };
        }
        let stays = !hurt.is_fit();
        if stays {
            self.man.body.eat(1.);
        }
        stays
    }

    pub(super) fn wounds_are_sound(&self) -> bool {
        self.hurt.values().all(Hurt::is_sound)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{DAY, Kinds, UNSEEN};

    const THIGH: usize = 5;

    fn worst() -> Hurt {
        let mut hurt = Hurt {
            blood: 1.,
            cuts: 9.,
            ..Hurt::default()
        };
        hurt.limbs[THIGH] = Limb {
            muscle: 1.,
            bone: 1.,
            broken: true,
            off: false,
        };
        hurt
    }

    fn parish() -> Parish {
        Parish::begin(&Kinds::read().unwrap(), &[])
    }

    /// Days until nothing is left of it.
    fn takes(hurt: Hurt) -> f64 {
        let mut it = parish();
        it.hurt.insert("nicholas".into(), hurt);
        let begun = it.now;
        while !it.hurt.is_empty() {
            assert!(it.now.since(begun) < 30. * DAY);
            it.pass(1800., false);
        }
        it.now.since(begun) / DAY
    }

    #[test]
    fn a_small_cut_heals_in_a_night_or_two_and_the_worst_in_a_week() {
        let mut small = Hurt {
            blood: 0.04,
            cuts: 1.,
            ..Hurt::default()
        };
        small.limbs[THIGH].muscle = 0.12;
        assert!((0.9..2.).contains(&takes(small)), "{}", takes(small));
        assert!((6.5..7.1).contains(&takes(worst())), "{}", takes(worst()));
    }

    /// He heals by the clock of the village, whether that goes by picture by
    /// picture or in one night.
    #[test]
    fn healing_does_not_depend_on_the_pictures() {
        let after = |step: f64| {
            let mut it = parish();
            it.hurt.insert("nicholas".into(), worst());
            for _ in 0..(3. * 3600. / step).round() as usize {
                it.pass(step, false);
            }
            it.hurt["nicholas"]
        };
        let night = after(3. * 3600.);
        assert!(night.blood < 0.985);
        for step in [0.125, 0.25, 0.5, UNSEEN] {
            let it = after(step);
            assert!((it.blood - night.blood).abs() < 1e-4, "{step} s: {it:?}");
            assert!((it.cuts - night.cuts).abs() < 1e-3, "{step} s: {it:?}");
        }
    }

    /// The player gets up sooner when he sleeps, and what has come off him is
    /// back once he has been in his bed. Nobody else has that.
    #[test]
    fn whatever_has_come_off_a_neighbour_stays_off() {
        let mut it = parish();
        let mut hurt = worst();
        hurt.limbs[THIGH].off = true;
        for who in [HIM, "nicholas"] {
            it.hurt.insert(who.into(), hurt);
        }
        assert!(it.is_laid_up("nicholas"));
        let mut nights = 0;
        while it.keeps_his_bed() {
            it.pass(DAY, true);
            nights += 1;
        }
        assert!((2..=5).contains(&nights), "{nights}");
        assert!(!it.is_laid_up(HIM));
        it.pass(20. * DAY, false);
        assert!(it.is_laid_up("nicholas") && !it.hurt.contains_key(HIM));
        let rest = it.hurt["nicholas"];
        assert!(rest.blood == 0. && rest.limbs[THIGH].off);
    }

    #[test]
    fn a_saved_wound_is_as_it_was() {
        let mut it = parish();
        let old = serde_json::to_value(&it).unwrap();
        assert!(old.get("hurt").is_none());
        it.hurt.insert(HIM.into(), worst());
        let text = serde_json::to_string(&it).unwrap();
        assert_eq!(serde_json::from_str::<Parish>(&text).unwrap(), it);
        // A file from before that has nothing of it.
        assert!(
            serde_json::from_value::<Parish>(old)
                .unwrap()
                .hurt
                .is_empty()
        );
    }
}
