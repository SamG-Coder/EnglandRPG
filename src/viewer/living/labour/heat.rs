//! The coals of a forge and a piece of iron, as far as a smith sees them. Air
//! makes the coals hotter, the iron takes their heat on, and in the open it
//! loses it again by what it radiates. The colours follow from the heat.

/// Coals that get no air have this heat, and with all the air that they can
/// use so much more, in degrees. Charcoal under two hand bellows welds iron. R
const COALS: f32 = 720.;
const BLAST: f32 = 700.;
/// Boards that go down in a second while somebody blows evenly. Seconds in
/// which that much air makes the coals hot, and those in which they lose it.
const STEADY: f32 = 0.8;
const RISES: f32 = 3.5;
const SINKS: f32 = 20.;
/// How hot a fire stays that is looked after, and one that is left alone.
const KEPT: f32 = 0.25;
const LEFT: f32 = 0.02;
/// Seconds in which iron in the coals comes most of the way to their heat,
/// and in which water takes it away.
const SOAKS: f32 = 14.;
const QUENCHES: f32 = 0.22;
/// A bar 11 mm thick loses so many degrees a second for the fourth power of
/// its heat, and so much more where the anvil draws it out.
const LOSES: f32 = 2.31e-12;
const DRAWN: f32 = 1.8;
const ICE: f32 = 273.15;
/// The air of the yard, and the water of the tub.
const COOL: f32 = 18.;
const BATH: f32 = 45.;

/// The iron is yellow and gives way under the hammer. It is near to burning.
/// It is too cold to be struck.
pub(super) const READY: f32 = 1100.;
pub(super) const WARNS: f32 = 1240.;
pub(super) const COLD: f32 = 850.;

/// How well the coals burn, up to one.
#[derive(Clone, Copy, Debug)]
pub(super) struct Coals(f32);

impl Default for Coals {
    fn default() -> Self {
        Self(KEPT)
    }
}

impl Coals {
    /// So much air comes in, in boards that go down in a second. Somebody
    /// looks after it, or nobody does.
    pub fn step(&mut self, air: f32, kept: bool, dt: f32) {
        let rest = if kept { KEPT } else { LEFT };
        let gains = air / STEADY * (1. - self.0) / RISES;
        self.0 = (self.0 + dt * (gains - (self.0 - rest) / SINKS)).clamp(0., 1.);
    }

    /// Hours have gone by.
    pub fn settle(&mut self, kept: bool) {
        self.0 = if kept { KEPT } else { LEFT };
    }

    pub fn glow(self) -> f32 {
        self.0
    }

    /// In degrees.
    pub fn heat(self) -> f32 {
        COALS + BLAST * self.0
    }
}

/// What is round the hot end of a bar.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum Round {
    Coals,
    Air,
    /// It lies on the anvil.
    Anvil,
    Water,
}

/// The hot end of a bar has this heat a step later.
pub(super) fn cools(heat: f32, round: Round, coals: Coals, dt: f32) -> f32 {
    let nears = |to: f32, seconds: f32| to + (heat - to) * (-dt / seconds).exp();
    let radiates = |more: f32| {
        let fourth = |heat: f32| (heat + ICE).powi(4);
        (heat - more * LOSES * (fourth(heat) - fourth(COOL)) * dt).max(COOL)
    };
    match round {
        Round::Coals => nears(coals.heat(), SOAKS),
        Round::Air => radiates(1.),
        Round::Anvil => radiates(DRAWN),
        Round::Water => nears(BATH, QUENCHES),
    }
}

/// Cold iron.
pub(super) const RAW: f32 = COOL;

#[cfg(test)]
mod tests {
    use super::*;

    /// It throws sparks and is lost.
    const BURNS: f32 = 1300.;

    /// Seconds until the iron has this heat while somebody blows.
    fn until(goal: f32, mut heat: f32, mut coals: Coals, dt: f32) -> f32 {
        (1..100_000)
            .find(|_| {
                coals.step(STEADY, true, dt);
                heat = cools(heat, Round::Coals, coals, dt);
                heat >= goal
            })
            .map_or(f32::MAX, |k| k as f32 * dt)
    }

    #[test]
    fn a_bar_is_yellow_after_a_while_and_burns_if_he_goes_on() {
        let kept = Coals::default();
        let [yellow, warns, burns] =
            [READY, WARNS, BURNS].map(|goal| until(goal, RAW, kept, 1. / 120.));
        println!("yellow after {yellow:.1} s, he warns at {warns:.1} and it burns at {burns:.1}");
        assert!((20.0..32.).contains(&yellow) && warns - yellow > 8. && burns - warns > 4.);
        // The second heat is shorter, for the iron is still red.
        let again = until(READY, COLD, Coals(0.6), 1. / 120.);
        assert!((5.0..15.).contains(&again), "{again}");
        // Coals that nobody blows never make it yellow, and do not burn it.
        let (mut heat, mut coals) = (RAW, Coals(1.));
        for _ in 0..200_000 {
            coals.step(0., true, 1. / 120.);
            heat = cools(heat, Round::Coals, coals, 1. / 120.);
        }
        assert!((800.0..COLD + 60.).contains(&heat), "{heat}");
    }

    #[test]
    fn on_the_anvil_there_is_time_for_one_heat_of_blows() {
        for from in [READY, 1180., WARNS] {
            let (mut heat, mut seconds) = (from, 0.);
            while heat > COLD {
                heat = cools(heat, Round::Anvil, Coals::default(), 1. / 120.);
                seconds += 1. / 120.;
            }
            println!("from {from} degrees he has {seconds:.1} s");
            assert!((14.0..34.).contains(&seconds));
        }
        let wet = (0..120).fold(900., |heat, _| {
            cools(heat, Round::Water, Coals::default(), 1. / 120.)
        });
        assert!((BATH..BATH + 20.).contains(&wet));
    }

    #[test]
    fn it_is_the_same_at_any_rate() {
        let after = |hz: u32| {
            let (mut coals, mut heat) = (Coals::default(), RAW);
            for _ in 0..20 * hz {
                coals.step(STEADY, true, 1. / hz as f32);
                heat = cools(heat, Round::Coals, coals, 1. / hz as f32);
            }
            heat
        };
        assert!((after(60) - after(480)).abs() < 6.);
    }
}
