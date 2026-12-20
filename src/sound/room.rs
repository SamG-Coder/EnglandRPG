//! Short stereo returns and four mutually coupled delays. Decay follows
//! the enclosed fraction and the hardness measured around both ears.
use glam::Vec2;

struct Delay {
    line: Box<[f32]>,
    at: usize,
}

impl Delay {
    fn new(rate: u32, ms: f32) -> Self {
        Self {
            line: vec![0.; (rate as f32 * ms * 0.001).round() as usize].into_boxed_slice(),
            at: 0,
        }
    }
    #[inline]
    fn tick(&mut self, x: f32) -> f32 {
        let result = self.line[self.at];
        self.line[self.at] = x;
        self.at += 1;
        if self.at == self.line.len() {
            self.at = 0;
        }
        result
    }
}

pub struct Room {
    early: [Delay; 2],
    late: [Delay; 4],
    feedback: [f32; 4],
    high_cut: f32,
}

impl Room {
    pub fn new(rate: u32) -> Self {
        Self {
            early: [13.7, 22.3].map(|ms| Delay::new(rate, ms)),
            late: [33.7, 42.1, 53.3, 61.7].map(|ms| Delay::new(rate, ms)),
            feedback: [0.; 4],
            high_cut: super::mix::smoothing(rate, 1. / (std::f32::consts::TAU * 4100.)),
        }
    }

    #[inline]
    pub fn reflect(&mut self, signal: Vec2, enclosure: f32, stone: f32) -> Vec2 {
        let send = signal * enclosure;
        let l = self.early[0].tick(send.y);
        let r = self.early[1].tick(send.x);
        let gain = (0.35 + 0.55 * stone) * enclosure.sqrt();
        let inputs = [send.x, send.y, l, -r];
        let [a, b, c, d] =
            std::array::from_fn(|i| self.late[i].tick(inputs[i] + gain * self.feedback[i]));
        // Normalized Hadamard feedback keeps energy bounded as the
        // listener moves between soft interiors and hard masonry.
        let mixed = [a + b + c + d, a - b + c - d, a + b - c - d, a - b - c + d];
        for (last, x) in self.feedback.iter_mut().zip(mixed) {
            *last += (x * 0.5 - *last) * self.high_cut;
            if last.abs() < 1e-12 {
                *last = 0.;
            }
        }
        let early = Vec2::new(l, r) * (0.135 + 0.19 * stone);
        let late = Vec2::new(a + c, b - d) * (0.071 + 0.275 * stone);
        early + late
    }
}
