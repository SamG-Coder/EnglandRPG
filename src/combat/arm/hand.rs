//! Each finger drives its own chain and pad. A thumb must reach the
//! opposite face of the handle before the four fingers can clamp it.
use super::{Angles, muscle::contractile};
use crate::people::grip_bends;
use crate::people::sword::{MAX, MIN, STRAIGHT};

#[derive(Clone, serde::Serialize)]
pub(crate) struct Hand {
    pub closure: [f32; 5],
    pub drive: [f32; 5],
    tension: [f32; 5],
    fatigue: [f32; 5],
    pub pad_n: [f32; 4],
    pub posture: f32,
    pub tendon_nm: f32,
    #[serde(skip)]
    rate: [f32; 5],
}

impl Default for Hand {
    fn default() -> Self {
        Self::new(1.)
    }
}

impl Hand {
    pub fn new(force: f32) -> Self {
        Self {
            closure: [(force * 8.).min(1.); 5],
            drive: [1.; 5],
            tension: [force; 5],
            fatigue: [0.; 5],
            pad_n: [0.; 4],
            posture: 1.,
            rate: [0.; 5],
            tendon_nm: 0.,
        }
    }

    pub fn start(&mut self, force: f32) {
        self.tension = self.drive.map(|v| v * force);
        self.closure = self.tension.map(|v| (v * 8.).min(1.));
        self.rate = [0.; 5];
    }

    pub fn advance(&mut self, force: f32, dt: f32) {
        for (i, drive) in self.drive.into_iter().enumerate() {
            let target = force * drive;
            let rate = if target > self.tension[i] { 61. } else { 37. };
            self.tension[i] += (target - self.tension[i]) * (1. - (-rate * dt).exp());
            let a = self.tension[i];
            self.fatigue[i] =
                (self.fatigue[i] + dt * (0.007 * a * a - 0.036 * (1. - a))).clamp(0., 0.34);
            let travel = (target * 8.).min(1.) - self.closure[i];
            let speed = [6.9, 7.5, 7.7, 7.8, 6.4][i];
            // One closing coordinate per digit drives three flexing joints.
            // An implicit spring provides finite acceleration and damping.
            let w = 53.;
            let v = (self.rate[i] + w * w * dt * travel) / (1. + w * dt).powi(2);
            self.rate[i] = v.clamp(-9., speed);
            self.closure[i] = (self.closure[i] + dt * self.rate[i]).clamp(0., 1.);
        }
    }

    /// The deep flexor crosses all three phalangeal hinges. The shallow
    /// flexor crosses only the first two. Both also cross the wrist.
    /// Excursions and fibre lengths below are in mm. The fitted closed
    /// hand at slight extension supplies the reference operating length.
    pub(super) fn clamp_grip(&mut self, q: Angles, v: Angles, brace: f32, wrap: [f32; 4]) {
        let reference = grip_bends(1., [1.; 5]);
        let bends = grip_bends(brace, self.closure);
        let speeds = grip_bends(brace, self.rate);
        // Strongest a little towards the little finger.
        let aside = q[5] - STRAIGHT - 0.12;
        let stop = if aside < 0. { MIN[5] } else { MAX[5] } - STRAIGHT - 0.12;
        let deviation = 1. - (aside / stop).powi(2) * if aside < 0. { 0.31 } else { 0.22 };
        let flex = q[6] + 0.21;
        // Keeping the handle stable requires extensor reserve. Wrist
        // flexion costs some of it even with fully recruited fingers.
        let support = 1. - 0.275 * (flex.max(0.) / (MAX[6] + 0.21)).powi(2);
        let opposed = self.tension[4] * (1. - self.fatigue[4]);
        let mut potential = 0.;
        for i in 0..4 {
            let [a, b, c] = std::array::from_fn(|k| bends[i][k] - reference[i][k]);
            let [u, w, t] = speeds[i];
            let factor = |dx: f32, speed: f32, length: f32| {
                contractile(1. - dx / length, speed / (11. * length))
            };
            let deep = factor(
                12.6 * a + 12.3 * b + 4.5 * c + 13.2 * flex,
                12.6 * u + 12.3 * w + 4.5 * t + 13.2 * v[6],
                56.,
            );
            let shallow = factor(
                13.6 * a + 9. * b + 10.6 * flex,
                13.6 * u + 9. * w + 10.6 * v[6],
                60.,
            );
            let leverage = deviation * support * (0.53 * deep + 0.34 * shallow + 0.13);
            potential += leverage;
            let share = if i == 0 {
                0.41 + 0.59 * self.tension[i]
            } else {
                1.
            };
            let strength = (self.tension[i] * (1. - self.fatigue[i])).min(opposed);
            self.pad_n[i] = [72., 124., 161., 117.][i] * share * wrap[i] * leverage * strength;
        }
        self.posture = 0.25 * potential;
        // Net flexion bias left by a power grip after local co-contraction.
        // The wrist extensors must now provide a counter-moment.
        self.tendon_nm = self.pad_n.iter().sum::<f32>() * 0.0023;
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn flexion_and_missing_opposition_limit_grip() {
        let mut hand = Hand::default();
        let mut posture = [0.; 7];
        let sum = |pads: [f32; 4]| pads.into_iter().sum::<f32>();
        hand.clamp_grip(posture, [0.; 7], 1., [1.; 4]);
        let neutral = sum(hand.pad_n);
        assert!(hand.tendon_nm > 0.8);
        posture[6] = MAX[6];
        hand.clamp_grip(posture, [0.; 7], 1., [1.; 4]);
        let bent = sum(hand.pad_n);
        assert!((0.5..0.62).contains(&(bent / neutral)));
        hand.drive[0] = 0.;
        for _ in 0..60 {
            hand.advance(1., 1. / 120.);
        }
        hand.clamp_grip(posture, [0.; 7], 1., [1.; 4]);
        let partial = hand.pad_n;
        assert!(partial[0] < 0.001 && partial[1] > 10.);
        hand.drive[4] = 0.;
        for _ in 0..60 {
            hand.advance(1., 1. / 120.);
        }
        hand.clamp_grip(posture, [0.; 7], 1., [1.; 4]);
        assert!(sum(hand.pad_n) < 0.001);
        assert!(hand.tendon_nm < 1e-5);
    }
}
