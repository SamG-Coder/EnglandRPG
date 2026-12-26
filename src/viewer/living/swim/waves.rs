//! The waves that he makes. The surface round him is a net of heights that
//! goes with him over the pond. Long waves run faster than short ones, as they
//! do on deep water, which spreads every push of his hands into rings (J.
//! Tessendorf, Interactive water surfaces, 2004). Whatever moves near the
//! surface takes water away where it goes and leaves it where it was. What beats
//! air into the water leaves foam, which is gone after some seconds.
use crate::{pond::Waters, renderer::Ripples};
use glam::Vec2;
use std::{f32::consts::TAU, sync::Arc};

const N: usize = Ripples::ROW;
const CELL: f32 = Ripples::CELL;
const STEP: f32 = 1. / 60.;
const GRAVITY: f32 = 9.81;
/// The net goes along by so many cells at once.
const BLOCK: i32 = 16;
/// How far the push of the water goes from cell to cell.
const REACH: usize = 6;
/// Waves lose this share of their speed in a second, and all of it at the edge
/// of the net and in the shallows. So many cells and metres of water are that.
const TIRES: f32 = 0.35;
const STOPS: f32 = 9.;
const EDGE: f32 = 26.;
const SHALLOW: f32 = 0.7;
/// The level itself comes back in about so many seconds.
const LEVELS: f32 = 2.;
/// How strongly the surface answers what he pushes aside, by eye. Most of the
/// water flows round whatever is thicker than the second number, in metres.
const LIFTS: [f32; 2] = [1.8, 0.07];
/// No wave of his is higher, and none lasts longer than so many seconds after
/// him.
const HIGHEST: f32 = 0.09;
const LASTS: f32 = 14.;
/// Foam fades to a third in so many seconds.
const FADES: f32 = 0.8;

/// What the height of one cell does to those so many cells to the side and
/// ahead of it. The sum is the height of each wave times the number of radians
/// that it has in one cell. Found by least squares over all waves from three
/// cells to sixty, each of which goes within six in a hundred as fast as it
/// should from four cells to twenty. All of them together leave level water
/// level.
#[rustfmt::skip]
const PUSH: [[f32; REACH + 1]; REACH + 1] = [
    [2.13070, -0.28916, -0.00677, 0.00884, -0.00332, 0.02173, 0.01676],
    [-0.28916, -0.10994, -0.03311, 0.01517, -0.02880, 0.00954, -0.02480],
    [-0.00677, -0.03311, -0.00705, 0.01077, -0.03154, 0.00789, -0.01849],
    [0.00884, 0.01517, 0.01077, 0.01460, -0.00566, 0.03707, 0.02485],
    [-0.00332, -0.02880, -0.03154, -0.00566, -0.02110, -0.01106, -0.05862],
    [0.02173, 0.00954, 0.00789, 0.03707, -0.01106, 0.01532, 0.04907],
    [0.01676, -0.02480, -0.01849, 0.02485, -0.05862, 0.04907, -0.05713],
];

/// Something round that is in the water, or was.
pub(in crate::viewer) type Part = (glam::Vec3, f32);

pub(super) struct Waves {
    /// The first cell of the net, counted from the middle of the village.
    corner: [i32; 2],
    now: Vec<f32>,
    before: Vec<f32>,
    /// The share of each cell that is foam.
    foam: Vec<f32>,
    /// How fast the waves tire in each cell. Nothing moves on land.
    tires: Vec<f32>,
    push: Vec<f32>,
    parts: Vec<Part>,
    left: f32,
    /// Seconds that there is still something to see.
    awake: f32,
}

impl Default for Waves {
    fn default() -> Self {
        Self {
            corner: [i32::MIN; 2],
            now: vec![],
            before: vec![],
            foam: vec![],
            tires: vec![],
            push: vec![],
            parts: vec![],
            left: 0.,
            awake: 0.,
        }
    }
}

impl Waves {
    /// The time of one picture passes. `parts` are those of him that may be in
    /// the water.
    pub fn advance(&mut self, pond: &Waters, parts: Vec<Part>, dt: f32) {
        let his = parts.first().or(self.parts.first());
        let level = his.and_then(|(at, _)| pond.level(at.truncate()));
        let level = level.unwrap_or(f32::MIN);
        let wet = |all: &[Part]| all.iter().any(|(at, r)| at.z - r < level);
        let [was, is] = [&self.parts, &parts].map(|all| wet(all));
        if is {
            self.awake = LASTS;
        }
        self.awake -= dt;
        if self.awake <= 0. {
            self.now.clear();
            self.parts.clear();
            return;
        }
        if let Some((middle, _)) = parts.first() {
            self.follow(pond, middle.truncate());
        }
        if self.now.is_empty() {
            return;
        }
        // He is somewhere else at once.
        let far = |(a, b): (&Part, &Part)| a.0.distance(b.0) > 0.5;
        let cut = self.parts.len() != parts.len() || self.parts.iter().zip(&parts).any(far);
        if cut {
            self.parts.clone_from(&parts);
        }
        let fades = (-dt / FADES).exp();
        self.foam.iter_mut().for_each(|it| *it *= fades);
        self.left = (self.left + dt).min(4. * STEP);
        let count = (self.left / STEP) as usize;
        for i in 1..=count {
            if was || is {
                let t = i as f32 / count as f32;
                let next: Vec<_> = (self.parts.iter().zip(&parts))
                    .map(|(a, b)| (a.0.lerp(b.0, t), b.1))
                    .collect();
                let last = |i: usize| (i - 1) as f32 / count as f32;
                let old: Vec<_> = (self.parts.iter().zip(&parts))
                    .map(|(a, b)| (a.0.lerp(b.0, last(i)), b.1))
                    .collect();
                old.iter().for_each(|it| self.stir(level, it, -1.));
                next.iter().for_each(|it| self.stir(level, it, 1.));
            }
            self.step();
            self.left -= STEP;
        }
        if count > 0 {
            self.parts = parts;
        }
    }

    /// A drop falls back into it.
    pub fn drop(&mut self, at: glam::Vec3) {
        if self.now.is_empty() {
            return;
        }
        self.awake = self.awake.max(0.3 * LASTS);
        let wide = 1.1 * CELL;
        self.dent(at.truncate(), wide, -0.0016);
    }

    /// So much more of the water is foam there.
    pub fn froths(&mut self, at: Vec2, wide: f32, much: f32) {
        if self.now.is_empty() {
            return;
        }
        self.round(at, wide, |it, i, share| {
            it.foam[i] += (1. - it.foam[i]) * (much * share).min(1.);
        });
    }

    /// The net goes with him.
    fn follow(&mut self, pond: &Waters, middle: Vec2) {
        let cell = (middle / CELL).floor().as_ivec2() - N as i32 / 2;
        let goal = [cell.x, cell.y].map(|it| it.div_euclid(BLOCK) * BLOCK);
        let fresh = self.now.is_empty();
        let stays = |i: usize| (goal[i] - self.corner[i]).abs() < 2 * BLOCK;
        if !fresh && stays(0) && stays(1) {
            return;
        }
        let old = std::mem::replace(&mut self.corner, goal);
        let from = |all: &[f32]| -> Vec<f32> {
            let at = |i: usize, axis: usize| {
                let it = i as i64 + i64::from(goal[axis]) - i64::from(old[axis]);
                usize::try_from(it).ok().filter(|it| *it < N)
            };
            (0..N * N)
                .map(|i| match (at(i % N, 0), at(i / N, 1)) {
                    (Some(x), Some(y)) if !fresh => all[y * N + x],
                    _ => 0.,
                })
                .collect()
        };
        (self.now, self.before) = (from(&self.now), from(&self.before));
        self.foam = from(&self.foam);
        self.push = vec![0.; N * N];
        self.tires = (0..N * N)
            .map(|i| {
                let [x, y] = [i % N, i / N];
                let p = CELL * Vec2::new(goal[0] as f32 + x as f32, goal[1] as f32 + y as f32);
                let shore = pond.shore(p + 0.5 * CELL);
                if shore <= 0.02 {
                    return f32::INFINITY;
                }
                let edge = x.min(y).min(N - 1 - x).min(N - 1 - y) as f32;
                let near = (1. - edge / EDGE).max(1. - shore / SHALLOW).max(0.);
                TIRES + STOPS * near * near
            })
            .collect();
    }

    /// So much of something comes into the water there.
    fn stir(&mut self, level: f32, (at, r): &Part, sign: f32) {
        let down = level - at.z;
        let inside = ((down + r) / (2. * r)).clamp(0., 1.);
        if inside <= 0. || down > 1.2 {
            return;
        }
        let size = 4.2 * r.powi(3) * inside * inside * (3. - 2. * inside);
        let share = sign * LIFTS[0] * (LIFTS[1] / r).min(1.);
        let deep = down.max(0.);
        let wide = (0.75 * r).max(1.3 * CELL) + 0.4 * deep;
        let high = share * size * (-2.5 * deep).exp() / (TAU * wide * wide);
        self.dent(at.truncate(), wide, high);
    }

    /// The surface goes up by so much there.
    fn dent(&mut self, at: Vec2, wide: f32, high: f32) {
        self.round(at, wide, |it, i, share| {
            let more = high * share;
            it.now[i] += more;
            it.before[i] += more;
        });
    }

    /// Does something to each cell of water round a place, by its share.
    fn round(&mut self, at: Vec2, wide: f32, does: impl Fn(&mut Self, usize, f32)) {
        let middle = at / CELL - Vec2::new(self.corner[0] as f32, self.corner[1] as f32) - 0.5;
        let round = (2.6 * wide / CELL).ceil();
        let span = |mid: f32| {
            let low = (mid - round).max(REACH as f32) as usize;
            low..((mid + round).max(0.) as usize + 1).min(N - REACH)
        };
        let fall = -0.5 * (CELL / wide).powi(2);
        for y in span(middle.y) {
            for x in span(middle.x) {
                let far = (Vec2::new(x as f32, y as f32) - middle).length_squared();
                let i = y * N + x;
                if self.tires[i].is_finite() {
                    does(self, i, (fall * far).exp());
                }
            }
        }
    }

    fn step(&mut self) {
        let mut folded = [[0f32; N]; REACH + 1];
        for y in REACH..N - REACH {
            let row = |y: usize| &self.now[y * N..][..N];
            folded[0].copy_from_slice(row(y));
            for (k, sum) in folded.iter_mut().enumerate().skip(1) {
                let both = row(y + k).iter().zip(row(y - k));
                for (sum, (a, b)) in sum.iter_mut().zip(both) {
                    *sum = a + b;
                }
            }
            let push = &mut self.push[y * N + REACH..][..N - 2 * REACH];
            push.fill(0.);
            for (sum, shares) in folded.iter().zip(&PUSH) {
                for (d, share) in shares.iter().enumerate() {
                    let twice = if d == 0 { 0.5 * share } else { *share };
                    let sides = sum[REACH + d..].iter().zip(&sum[REACH - d..]);
                    for (push, (a, b)) in push.iter_mut().zip(sides) {
                        *push += twice * (a + b);
                    }
                }
            }
        }
        let falls = GRAVITY / CELL * STEP * STEP;
        let levels = 1. - STEP / LEVELS;
        let cells = self.now.iter_mut().zip(&mut self.before);
        for ((now, before), (push, tires)) in cells.zip(self.push.iter().zip(&self.tires)) {
            if tires.is_infinite() {
                continue;
            }
            let half = 0.5 * tires * STEP;
            let next = (2. * *now - *before * (1. - half) - falls * push) / (1. + half);
            *before = *now * levels;
            *now = (next * levels).clamp(-HIGHEST, HIGHEST);
        }
    }

    /// How the surface leans, for the picture.
    pub fn show(&self) -> Option<Ripples> {
        if self.now.is_empty() {
            return None;
        }
        let mut cells = vec![0u32; Ripples::WORDS];
        for (word, four) in cells[Ripples::FOAM..].iter_mut().zip(self.foam.chunks(4)) {
            let share = |it: &f32| (255. * it.clamp(0., 1.)).round() as u8;
            *word = u32::from_le_bytes([0, 1, 2, 3].map(|i| share(&four[i])));
        }
        for y in 1..N - 1 {
            let rows = [y - 1, y, y + 1].map(|y| &self.now[y * N..][..N]);
            for x in 1..N - 1 {
                let along = rows[1][x + 1] - rows[1][x - 1];
                let across = rows[2][x] - rows[0][x];
                cells[y * N + x] = Ripples::pack([along, across].map(|it| it / (2. * CELL)));
            }
        }
        Some(Ripples {
            corner: self.corner.map(|it| it as f32 * CELL),
            cells: Arc::new(cells),
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::pond::Pond;
    use glam::Vec3;

    /// How high it stands, wherever one asks.
    const SOMEWHERE: Vec2 = Vec2::ZERO;

    fn pond() -> Waters {
        Waters::Mill(Pond::read().unwrap())
    }

    /// In the middle of the water, at its surface.
    fn there(pond: &Waters) -> Vec3 {
        Vec2::new(-54., -300.).extend(pond.level(SOMEWHERE).unwrap())
    }

    impl Waves {
        fn at(&self, p: Vec2) -> f32 {
            let cell = (p / CELL).floor().as_ivec2();
            let [x, y] = [cell.x - self.corner[0], cell.y - self.corner[1]];
            self.now[y as usize * N + x as usize]
        }
    }

    #[test]
    fn level_water_stays_level() {
        let count = |x: usize, y: usize| [1., 2.][x.min(1)] * [1., 2.][y.min(1)];
        let cells = (0..=REACH).flat_map(|y| (0..=REACH).map(move |x| (x, y)));
        let sum: f32 = cells.map(|(x, y)| PUSH[y][x] * count(x, y)).sum();
        assert!(sum.abs() < 2e-3, "{sum}");
    }

    #[test]
    fn long_waves_run_faster_than_short_ones() {
        let pond = pond();
        for long in [0.4f32, 0.6, 1.0] {
            let mut it = Waves::default();
            it.follow(&pond, there(&pond).truncate());
            let k = TAU / long;
            // A swell that stands on the spot goes up and down once in the
            // time that the same wave takes to run its own length.
            for (i, h) in it.now.iter_mut().enumerate() {
                *h = 0.01 * (k * CELL * (i % N) as f32).cos();
            }
            it.before.clone_from(&it.now);
            it.tires.fill(0.);
            let middle = N / 2 * N + (long / CELL * (64. * CELL / long).round()) as usize;
            let start = it.now[middle];
            let mut turns = 0;
            while it.now[middle].signum() == start.signum() {
                it.step();
                turns += 1;
            }
            let quarter = turns as f32 * STEP;
            let right = 0.25 * TAU / (GRAVITY * k).sqrt();
            assert!(
                (quarter - right).abs() < 0.024,
                "{long} m: {quarter} {right}"
            );
        }
    }

    #[test]
    fn a_push_runs_out_in_rings_and_dies_away() {
        let pond = pond();
        let mut it = Waves::default();
        let from = there(&pond);
        let part = |z: f32| vec![(from + z * Vec3::Z, 0.1)];
        it.advance(&pond, part(0.3), STEP);
        for i in 0..20 {
            it.advance(&pond, part(0.3 - 0.02 * i as f32), STEP);
        }
        let ring = |it: &Waves, far: f32| {
            let at = |i: usize| {
                let way = Vec2::from_angle(i as f32 * TAU / 24.);
                it.at(from.truncate() + far * way).abs()
            };
            (0..24).map(at).fold(0f32, f32::max)
        };
        assert!(ring(&it, 2.) < 0.0001);
        let mut most = 0f32;
        for _ in 0..240 {
            it.advance(&pond, part(-0.1), STEP);
            most = most.max(ring(&it, 2.));
        }
        assert!((0.0006..0.02).contains(&most), "{most}");
        for _ in 0..720 {
            it.advance(&pond, part(-0.1), STEP);
        }
        let left = it.now.iter().fold(0f32, |a, b| a.max(b.abs()));
        assert!(left < 0.0005, "{left}");
    }

    #[test]
    fn foam_stays_where_it_was_made_and_is_gone_after_some_seconds() {
        let pond = pond();
        let mut it = Waves::default();
        let from = there(&pond);
        let mut at = from;
        it.advance(&pond, vec![(at, 0.1)], STEP);
        it.froths(from.truncate(), 0.08, 0.8);
        let left = |it: &Waves| {
            let cell = (from.truncate() / CELL).floor().as_ivec2();
            let [x, y] = [cell.x - it.corner[0], cell.y - it.corner[1]];
            it.foam[y as usize * N + x as usize]
        };
        assert!(left(&it) > 0.6);
        // The net goes on with him, and the foam does not.
        for _ in 0..90 {
            at.x += 0.03;
            it.advance(&pond, vec![(at, 0.1)], STEP);
        }
        assert!((0.1..0.2).contains(&left(&it)), "{}", left(&it));
        let shown = it.show().unwrap().cells;
        assert!(shown.len() == Ripples::WORDS && shown[Ripples::FOAM..].iter().any(|it| *it > 0));
    }

    #[test]
    fn nothing_moves_on_land_and_nothing_is_kept_after_a_while() {
        let pond = pond();
        let mut it = Waves::default();
        for i in 0..90 {
            let x = -58. - 0.05 * i as f32;
            let at = Vec3::new(x, -300., pond.level(SOMEWHERE).unwrap() - 0.1);
            it.advance(&pond, vec![(at, 0.15)], STEP);
        }
        for i in 0..N * N {
            let cell = Vec2::new((i % N) as f32, (i / N) as f32) + 0.5;
            let corner = Vec2::new(it.corner[0] as f32, it.corner[1] as f32);
            let dry = pond.shore((corner + cell) * CELL) < 0.;
            assert!(!dry || it.now[i] == 0.);
        }
        assert!(it.show().is_some());
        for _ in 0..(LASTS / STEP) as usize + 2 {
            let at = Vec3::new(-66., -300., pond.level(SOMEWHERE).unwrap() + 2.);
            it.advance(&pond, vec![(at, 0.15)], STEP);
        }
        assert!(it.show().is_none());
    }

    #[test]
    fn the_waves_do_not_depend_on_the_pictures() {
        let pond = pond();
        let swims = |hz: usize| {
            let mut it = Waves::default();
            for i in 0..=2 * hz {
                let x = -56. + 0.6 * i as f32 / hz as f32;
                let at = Vec3::new(x, -300., pond.level(SOMEWHERE).unwrap() - 0.05);
                it.advance(&pond, vec![(at, 0.1)], 1. / hz as f32);
            }
            [0.3, 0.8, 1.4].map(|back| it.at(Vec2::new(-54.8 - back, -299.9)))
        };
        let [slow, usual, fast] = [30, 60, 144].map(swims);
        for ((a, b), c) in slow.iter().zip(&usual).zip(&fast) {
            assert!(
                (a - b).abs() < 0.003 && (c - b).abs() < 0.003,
                "{a} {b} {c}"
            );
        }
    }
}
