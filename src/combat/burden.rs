//! What the harness on a man costs him. He runs a little slower, starts and
//! stops more slowly, and every stroke takes more of his breath. A blow moves
//! him less. The measurements behind the figures stand in
//! docs/history/armour.md.
use super::support::MASS;
use crate::people::Stance;
use glam::Vec3;

/// Share of his speed at a run that a kilogram takes. Men in vests of 18 kg
/// ran 3.6 to 5.6 per cent slower.
const SLOWS: f32 = 0.056 / 18.;
/// How much more breath he needs for a share of his own weight. A harness of
/// 46 per cent of it took 66 per cent more.
const BREATH: f32 = 0.66 / 0.46;

/// Kilograms of armour on his trunk and arms, and on his head.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub(crate) struct Burden {
    pub trunk: f32,
    pub head: f32,
}

impl std::iter::Sum for Burden {
    fn sum<I: Iterator<Item = Self>>(all: I) -> Self {
        all.fold(Self::default(), |a, b| Self {
            trunk: a.trunk + b.trunk,
            head: a.head + b.head,
        })
    }
}

impl Burden {
    fn weight(self) -> f32 {
        self.trunk + self.head
    }

    /// Kilograms that his legs carry, with himself.
    pub fn mass(self) -> f32 {
        MASS + self.weight()
    }

    /// Where the middle of all this weight is.
    pub fn centre(self, stance: &Stance) -> Vec3 {
        let own = stance.mass_centre;
        let from = |p: Vec3, weight: f32| (p - own) * (weight / self.mass());
        own + from(stance.chest, self.trunk) + from(stance.head, self.head)
    }

    /// What is left of his speed.
    pub fn pace(self) -> f32 {
        1. - SLOWS * self.weight()
    }

    /// How tired he is after an effort that would have led from one to the
    /// other without the weight. At rest he gets his breath back as before.
    pub fn tire(self, from: f32, to: f32) -> f32 {
        let more = BREATH * self.weight() / MASS;
        (to + (to - from).max(0.) * more).min(1.)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Aketon, mail shirt and bascinet.
    const HARNESS: Burden = Burden {
        trunk: 12.8,
        head: 3.5,
    };

    #[test]
    fn a_harness_costs_a_man_a_little_speed_and_a_third_more_breath() {
        assert!((0.94..0.96).contains(&HARNESS.pace()));
        assert!((HARNESS.tire(0.2, 0.3) - 0.3315).abs() < 0.001);
        assert_eq!(HARNESS.tire(0.3, 0.2), 0.2);
        assert_eq!(HARNESS.tire(0.9, 1.), 1.);
        let bare = Burden::default();
        assert_eq!((bare.pace(), bare.tire(0.4, 0.5)), (1., 0.5));
    }

    #[test]
    fn a_helmet_lifts_the_middle_of_his_weight_more_than_a_coat_does() {
        let sole = crate::people::Sole {
            heel: [Vec3::ZERO; 2],
            toe: [Vec3::ZERO; 2],
            ball: Vec3::ZERO,
            reach: 1.,
            knee: 0.,
        };
        let stance = Stance {
            feet: [sole; 2],
            mass_centre: Vec3::Z * 0.95,
            chest: Vec3::Z * 1.18,
            head: Vec3::Z * 1.65,
        };
        let z = |trunk, head| Burden { trunk, head }.centre(&stance).z;
        assert_eq!(z(0., 0.), 0.95);
        assert!(z(0., 3.) > z(3., 0.) && z(3., 0.) > 0.95);
        assert!((0.03..0.07).contains(&(HARNESS.centre(&stance).z - 0.95)));
    }
}
