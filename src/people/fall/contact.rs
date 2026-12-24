//! Where the body meets the ground, walls and itself. Every touch holds
//! one normal and two friction directions on the branch of joints that can
//! move it. Loads carry over between steps, so a body at rest stays put.
use super::super::{Rigid, ramp, skeleton::*};
use super::body::{Body, Capsule, Contact, Kind, MAX, NONE, PARTS};
use super::dynamics::{Motion, STEP};
use super::limits;
use glam::{Vec2, Vec3, Vec4};

/// The surface under a falling body. A plain height function will do.
pub(crate) trait Ground {
    fn height(&self, p: Vec2) -> f32;
    /// Upright solids whose footprint meets this rectangle.
    fn walls(&self, _low: Vec2, _high: Vec2, _found: &mut Vec<Wall>) {}
    /// The nearest place to this one where somebody has room to stand.
    fn stands(&self, at: Vec2) -> Vec2 {
        at
    }
}

impl<F: Fn(Vec2) -> f32> Ground for F {
    fn height(&self, p: Vec2) -> f32 {
        self(p)
    }
}

/// An upright box in world metres.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Wall {
    pub low: Vec3,
    pub high: Vec3,
}

/// Wool and leather on rough grass or trodden earth. A boot holds the same
/// slope, so no man slides from a place where he could stand.
const GRIP: f32 = 0.79;
/// Least stiffness of the ground and of a wall, in newtons per metre.
const TURF: f32 = 300_000.;
const REACH: usize = 44;
/// Passes that also push overlaps apart, passes over the ground alone, so
/// that it has the last word, then passes that take the speed of that push
/// out again.
const PASSES: [usize; 3] = [14, 3, 6];
/// Push on a part that began inside something solid, in newtons. A foot
/// comes out of loose timber, but the timber does not carry the man.
const COAX: f32 = 15.;
/// The gait keeps its middle a little less than this far from everything.
const WALKER: f32 = 0.24;

/// The hands, right one first.
const HANDS: [usize; 2] = [5 + HAND, 13 + HAND];

struct Touch {
    n: usize,
    dof: [u8; REACH],
    row: [Vec4; REACH],
    /// Normal, then two directions along the surface.
    frame: [Vec3; 3],
    point: Vec3,
    mass: f32,
    grip: [f32; 3],
    bias: f32,
    hard: f32,
    relax: f32,
    friction: f32,
    /// Largest push in N s. A man untangling himself can force his way.
    most: f32,
    load: Vec3,
    slot: usize,
}

struct Stop {
    n: usize,
    dof: [u8; 24],
    row: [f32; 24],
    mass: f32,
    bias: f32,
    load: f32,
    slot: (usize, usize),
}

/// A point where the body bears on the ground or on a wall. Clothing under
/// it is held, and a wound over it leaves its mark there.
#[allow(dead_code)]
#[derive(Clone, Copy, Debug)]
pub(crate) struct Press {
    /// Joint of the drawn skeleton that carries the point.
    pub joint: usize,
    pub point: Vec3,
    pub normal: Vec3,
    /// Push from the surface in newtons.
    pub force: Vec3,
}

#[derive(Default)]
pub(super) struct Contacts {
    touches: Vec<Touch>,
    stops: Vec<Stop>,
    /// Solids near the body, found for a larger area than it covers.
    walls: Vec<Wall>,
    area: [Vec2; 2],
    /// Those within reach of the segment in hand.
    close: Vec<Wall>,
    /// Segments that began inside something solid, each with the way from
    /// there to the rest of the man and the number of balls still inside.
    stuck: [Option<(Vec3, f32)>; PARTS],
    /// Last push on each ball from the ground, on each ball from a wall,
    /// and between each pair of links.
    held: Vec<Vec3>,
    stopped: Vec<[f32; 4]>,
    /// Overlap of linked shapes in the first pose. It is allowed, then
    /// runs out like the slack of the joints.
    overlap: Vec<f32>,
    /// Side on which each pair of links last met, in the axes of the
    /// second. A deep link is pushed back out the way it came.
    way: Vec<Vec3>,
    balls: usize,
    /// His hands are bound to each other and can only be so far apart.
    tied: Option<f32>,
    /// Greatest depth of any ball in the ground after the last step.
    pub depth: f32,
    /// Push of the ground and walls on each segment, in newtons.
    pub press: [f32; PARTS],
}

/// Soft tissue in place of a perfect spring: natural rate and damping.
fn soften(rate: f32, damping: f32) -> [f32; 3] {
    let w = std::f32::consts::TAU * rate;
    let a = 2. * damping + STEP * w;
    let b = STEP * w * a;
    let c = 1. / (1. + b);
    [w / a, b * c, c]
}

impl Contacts {
    pub fn new(body: &Body, place: &[Rigid; PARTS]) -> Self {
        let balls = body.balls.len();
        Self {
            touches: Vec::with_capacity(64),
            stops: Vec::with_capacity(32),
            walls: Vec::with_capacity(16),
            area: [Vec2::INFINITY, Vec2::NEG_INFINITY],
            close: Vec::new(),
            stuck: [None; PARTS],
            held: vec![Vec3::ZERO; 2 * balls + body.pairs.len() + 1],
            stopped: vec![[0.; 4]; PARTS],
            overlap: body
                .pairs
                .iter()
                .map(|p| {
                    let [a, b] = p.map(|i| &body.capsules[i as usize]);
                    let (x, y, r) = nearest(a, b, place);
                    (r - x.distance(y)).max(0.)
                })
                .collect(),
            way: body
                .pairs
                .iter()
                .map(|p| {
                    let [a, b] = p.map(|i| &body.capsules[i as usize]);
                    let (x, y, _) = nearest(a, b, place);
                    place[b.part].rotation.conjugate() * (x - y).normalize_or(Vec3::X)
                })
                .collect(),
            balls,
            tied: None,
            depth: 0.,
            press: [0.; PARTS],
        }
    }

    pub fn presses<'a>(&'a self, body: &'a Body) -> impl Iterator<Item = Press> + 'a {
        self.touches
            .iter()
            .filter(|t| t.slot < 2 * self.balls && t.load.x > 0.)
            .map(|t| Press {
                joint: body.balls[t.slot % self.balls].part,
                point: t.point,
                normal: t.frame[0],
                force: (t.frame[0] * t.load.x + t.frame[1] * t.load.y + t.frame[2] * t.load.z)
                    / STEP,
            })
    }

    /// Balls close to the ground in this step, with its normal there.
    pub fn near<'a>(&'a self, body: &'a Body) -> impl Iterator<Item = (Contact, Vec3)> + 'a {
        self.touches
            .iter()
            .filter(|t| t.slot < self.balls)
            .map(|t| (body.balls[t.slot], t.frame[0]))
    }

    pub fn grounded(&self) -> impl Iterator<Item = (usize, f32)> + '_ {
        self.touches
            .iter()
            .filter(|t| t.slot < self.balls && t.load.x > 0.)
            .map(|t| (t.slot, t.load.x / STEP))
    }

    /// Find everything that could touch before the next step.
    pub fn collect(&mut self, m: &Motion, ground: &impl Ground, allow: f32) {
        self.touches.clear();
        self.stops.clear();
        self.stops(m, allow);
        self.own(m, allow);
        self.bound(m);
        self.land(m, ground);
        self.held.fill(Vec3::ZERO);
        for s in &mut self.stopped {
            *s = [0.; 4];
        }
    }

    fn land(&mut self, m: &Motion, ground: &impl Ground) {
        let b = &m.body;
        let w = &m.work;
        self.depth = 0.;
        let mut low = Vec2::splat(f32::INFINITY);
        let mut high = Vec2::splat(f32::NEG_INFINITY);
        for i in (0..PARTS).filter(|&i| b.live[i]) {
            low = low.min(w.centre[i].truncate());
            high = high.max(w.centre[i].truncate());
        }
        (low, high) = (low - 0.35, high + 0.35);
        if low.cmplt(self.area[0]).any() || high.cmpgt(self.area[1]).any() {
            let first = self.area[0].x > self.area[1].x;
            self.area = [low - 0.4, high + 0.4];
            self.walls.clear();
            ground.walls(self.area[0], self.area[1], &mut self.walls);
            if first {
                self.begin(m);
            }
        }
        let mut from = 0;
        for i in 0..PARTS {
            let to = from + b.balls[from..].iter().take_while(|x| x.part == i).count();
            let balls = from..to;
            from = to;
            if !b.live[i] || balls.is_empty() {
                continue;
            }
            let place = w.place[i];
            let middle = w.centre[i].truncate();
            let mut level = f32::NAN;
            let mut normal = Vec3::Z;
            // A light limb can be whipped down within a single step.
            let whip = w.drift[i].length() + 0.1 * w.spin[i].length();
            let light = if b.mass[i] < 3. { 0.018 } else { 0. };
            let near = 0.012 + light + whip * STEP;
            self.close.clear();
            if !self.walls.is_empty() {
                let c = w.centre[i];
                let far = balls.clone().map(|k| {
                    let ball = b.balls[k];
                    place.point(ball.centre).distance(c) + ball.radius
                });
                let far = far.fold(0., f32::max);
                let fast = w.drift[i].length() + far * w.spin[i].length();
                let reach = far + near.max(0.010 + fast * STEP);
                let within = |x: &&Wall| c.distance(c.clamp(x.low, x.high)) < reach;
                self.close.extend(self.walls.iter().filter(within));
            }
            let stuck = self.stuck[i];
            let mut inside = 0.;
            for k in balls {
                let ball = b.balls[k];
                let p = place.point(ball.centre);
                let speed = w.drift[i] + w.spin[i].cross(p - w.centre[i]);
                if level.is_nan() {
                    level = ground.height(middle);
                }
                if p.z - ball.radius < level + 0.40 {
                    if normal == Vec3::Z {
                        normal = square(ground, middle, level, 0.06);
                    }
                    let under = ground.height(p.truncate());
                    // The edge of a flagstone or a rut is steeper than the
                    // ground below the limb as a whole.
                    let rise = normal.truncate().dot(middle - p.truncate()) / normal.z;
                    let uneven = (under - level - rise).abs() > 0.012;
                    let normal = if uneven && p.z - ball.radius < under + 0.05 {
                        square(ground, p.truncate(), under, 0.02)
                    } else {
                        normal
                    };
                    let gap = (p.z - under) * normal.z - ball.radius;
                    self.depth = self.depth.max(-gap);
                    if gap < near.max(0.010 - speed.dot(normal) * STEP) {
                        let point = p - normal * ball.radius;
                        // Cloth, limbs and turf catch on each other in time.
                        let grip = if i == HEAD { 0.60 } else { GRIP };
                        let grip = grip * (1. + 0.7 * m.cling);
                        let t = self.touch(m, i, None, point, normal, gap, grip, k);
                        self.touches.push(t);
                    }
                }
                if !self.close.is_empty() {
                    let (far, n) = apart(&self.close, p, stuck.map(|s| s.0));
                    let gap = far - ball.radius;
                    if gap < -0.003 {
                        inside += 1.;
                    }
                    if gap < near.max(0.010 - speed.dot(n) * STEP) {
                        let point = p - n * ball.radius;
                        let grip = if stuck.is_some() { 0. } else { 0.45 };
                        let mut t = self.touch(m, i, None, point, n, gap, grip, self.balls + k);
                        if let Some((_, count)) = stuck {
                            t.most = COAX * STEP / count;
                        }
                        self.touches.push(t);
                    }
                }
            }
            self.stuck[i] = stuck.filter(|_| inside > 0.).map(|s| (s.0, inside));
        }
    }

    /// The walker lets a man stand with a foot among loose timber or a hand
    /// in a wall. Note those parts, so that nothing holds him upright, and
    /// the way from there to the rest of him.
    fn begin(&mut self, m: &Motion) {
        let b = &m.body;
        let mut free = Vec4::ZERO;
        let mut held = [Vec4::ZERO; PARTS];
        for ball in b.balls.iter().filter(|x| b.live[x.part]) {
            let p = m.work.place[ball.part].point(ball.centre);
            let within = apart(&self.walls, p, None).0 < ball.radius - 0.010;
            let sum = if within {
                &mut held[ball.part]
            } else {
                &mut free
            };
            *sum += p.extend(1.);
        }
        let middle = |sum: Vec4| sum.truncate() / sum.w;
        for (way, sum) in self.stuck.iter_mut().zip(held) {
            *way = (sum.w > 0.).then(|| {
                let way = middle(free) - middle(sum);
                (way.try_normalize().unwrap_or(Vec3::Z), sum.w)
            });
        }
    }

    /// This segment began inside something solid and is not out yet.
    #[cfg(test)]
    pub fn stuck(&self, part: usize) -> bool {
        self.stuck[part].is_some()
    }

    /// Something solid stands near him.
    pub fn walled(&self) -> bool {
        !self.walls.is_empty()
    }

    /// The way aside that brings a posed body clear of all it cannot step
    /// over, on the side of `home`. The gait needs free space around its
    /// `centre` as well. None at all if there is no such place.
    pub fn aside(
        &self,
        body: &Body,
        place: &[Rigid; PARTS],
        centre: Option<Vec2>,
        home: Vec2,
    ) -> Vec2 {
        let balls = body.balls.iter();
        let balls = balls.map(|b| (place[b.part].point(b.centre), b.radius));
        let floor = balls.clone().map(|(p, r)| p.z - r);
        let floor = floor.fold(f32::INFINITY, f32::min);
        let tall = self.walls.iter().filter(|w| w.high.z > floor + 0.30);
        let tall: Vec<_> = tall.collect();
        let column = |c: Vec2| (1..5).map(move |k| (c.extend(floor + 0.35 * k as f32), WALKER));
        let column = centre.into_iter().flat_map(column);
        let mut shift = Vec2::ZERO;
        for _ in 0..24 {
            let mut most = (0.004, Vec2::X);
            for (p, r) in balls.clone().chain(column.clone()) {
                let p = p + shift.extend(0.);
                let way = (home - p.truncate()).normalize_or_zero();
                for w in &tall {
                    let (low, high) = (p - w.low + r, w.high + r - p);
                    if low.cmple(Vec3::ZERO).any() || high.cmple(Vec3::ZERO).any() {
                        continue;
                    }
                    let out = [
                        (low.x, Vec2::NEG_X),
                        (high.x, Vec2::X),
                        (low.y, Vec2::NEG_Y),
                        (high.y, Vec2::Y),
                    ];
                    let cost = |o: &(f32, Vec2)| o.0 - 0.5 * o.1.dot(way);
                    let out = out.into_iter().min_by(|a, b| cost(a).total_cmp(&cost(b)));
                    if let Some(out) = out.filter(|o| o.0 > most.0) {
                        most = out;
                    }
                }
            }
            if most.0 <= 0.004 {
                return shift;
            }
            shift += most.1 * most.0;
            if shift.length() > 0.7 {
                break;
            }
        }
        Vec2::ZERO
    }

    /// Bind his hands to each other, about as they are now.
    pub fn tie(&mut self, m: &Motion) {
        const LEAST: f32 = 0.09;
        let [a, b] = HANDS.map(|part| m.work.place[part].point(m.body.com[part]));
        self.tied = Some(a.distance(b).max(LEAST));
    }

    /// The cord pulls the two of them together.
    fn bound(&mut self, m: &Motion) {
        let Some(long) = self.tied.filter(|_| HANDS.iter().all(|i| m.body.live[*i])) else {
            return;
        };
        let w = &m.work;
        let [a, b] = HANDS.map(|part| w.centre[part]);
        let way = b - a;
        let far = way.length();
        let n = way / far.max(1e-4);
        let closing = (w.drift[HANDS[0]] - w.drift[HANDS[1]]).dot(n);
        if long - far < 0.02 - closing * STEP {
            let slot = self.held.len() - 1;
            let [x, y] = HANDS;
            let t = self.touch(m, x, Some(y), 0.5 * (a + b), n, long - far, 0., slot);
            self.touches.push(t);
        }
    }

    fn own(&mut self, m: &Motion, allow: f32) {
        let b = &m.body;
        let w = &m.work;
        for (k, pair) in b.pairs.iter().enumerate() {
            let [x, y] = pair.map(|i| &b.capsules[i as usize]);
            if !b.live[x.part] || !b.live[y.part] {
                continue;
            }
            let (p, q, thick) = nearest(x, y, &w.place);
            let apart = p - q;
            let far = apart.length();
            let gap = far - thick + self.overlap[k] * allow;
            if gap > 0.08 {
                continue;
            }
            let turn = w.place[y.part].rotation;
            let (n, gap) = if far > 0.6 * thick {
                let n = apart / far;
                self.way[k] = turn.conjugate() * n;
                (n, gap)
            } else {
                let n = turn * self.way[k];
                (n, apart.dot(n) - thick + self.overlap[k] * allow)
            };
            // A man who gets up untangles his legs. Links on the wrong
            // side of each other must not hold them crossed.
            let leg = |i: usize| i >= 5 && (i - 5) % 8 >= THIGH;
            if m.untangle
                && leg(x.part)
                && leg(y.part)
                && n.dot(w.place[PELVIS].rotation * Vec3::X) * (x.part as f32 - y.part as f32) < 0.
            {
                continue;
            }
            let at = |i: usize, p: Vec3| w.drift[i] + w.spin[i].cross(p - w.centre[i]);
            let speed = (at(x.part, p) - at(y.part, q)).dot(n);
            if gap < 0.006 - speed * STEP {
                let point = 0.5 * (p - n * x.ra + q + n * y.ra);
                let slot = 2 * self.balls + k;
                let mut t = self.touch(m, x.part, Some(y.part), point, n, gap, 0.35, slot);
                if m.untangle {
                    t.most = 260. * STEP;
                }
                self.touches.push(t);
            }
        }
    }

    #[allow(clippy::too_many_arguments)]
    fn touch(
        &self,
        m: &Motion,
        a: usize,
        b: Option<usize>,
        point: Vec3,
        normal: Vec3,
        gap: f32,
        friction: f32,
        slot: usize,
    ) -> Touch {
        let body = &m.body;
        let w = &m.work;
        let u = normal.any_orthonormal_vector();
        let v = normal.cross(u);
        let mut x = [Vec4::ZERO; MAX];
        let near = body.reach(a);
        let far = b.map_or(0, |b| body.reach(b));
        for (chain, sign) in [(near & !far, 1.), (far & !near, -1.)] {
            let mut bits = chain;
            while bits != 0 {
                let d = bits.trailing_zeros() as usize;
                bits &= bits - 1;
                let axis = w.axis[d];
                let j = if body.linear[d] {
                    axis
                } else {
                    axis.cross(point - w.pivot[body.part[d] as usize])
                } * sign;
                x[d] = Vec4::new(j.dot(normal), j.dot(u), j.dot(v), 0.);
            }
        }
        let mut t = Touch {
            n: 0,
            dof: [0; REACH],
            row: [Vec4::ZERO; REACH],
            frame: [normal, u, v],
            point,
            mass: 0.,
            grip: [0.; 3],
            bias: 0.,
            hard: 1.,
            relax: 0.,
            friction,
            most: f32::INFINITY,
            load: Vec3::ZERO,
            slot,
        };
        let mut bits = near | far;
        let (mut nn, mut uu, mut vv, mut uv) = (0., 0., 0., 0.);
        while bits != 0 {
            let i = 63 - bits.leading_zeros() as usize;
            bits &= !(1 << i);
            let y = x[i];
            let row = &w.matrix[i];
            let mut j = body.up[i];
            while j != NONE {
                x[j as usize] -= y * row[j as usize];
                j = body.up[j as usize];
            }
            let y = y * w.scale[i];
            nn += y.x * y.x;
            uu += y.y * y.y;
            vv += y.z * y.z;
            uv += y.y * y.z;
            t.dof[t.n] = i as u8;
            t.row[t.n] = y;
            t.n += 1;
        }
        t.mass = 1. / nn.max(1e-9);
        let det = 1. / (uu * vv - uv * uv).max(1e-12);
        t.grip = [vv * det, uu * det, -uv * det];
        if gap > 0. {
            t.bias = gap / STEP;
        } else {
            // Ground and flesh give a little and take the shock. They
            // stiffen with depth, so no weight can press one part through
            // another, and creep back without throwing anything off.
            // A hand under the trunk carries far more than its own mass, so
            // the ground is never softer than TURF.
            let deep = ramp(0.004, 0.016, -gap);
            let least = if b.is_none() {
                (TURF / t.mass).sqrt() / std::f32::consts::TAU
            } else {
                0.
            };
            let [rate, hard, relax] = soften((26. + 44. * deep).max(least), 3.5 + 8.5 * deep);
            t.bias = (rate * gap).max(-0.40);
            t.hard = hard;
            t.relax = relax;
        }
        let last = self.held[slot];
        t.load = Vec3::new(last.dot(normal).max(0.), last.dot(u), last.dot(v));
        t
    }

    fn stops(&mut self, m: &Motion, allow: f32) {
        let b = &m.body;
        for i in 0..PARTS {
            if !b.live[i] || b.kind[i] == Kind::Free {
                continue;
            }
            let d = b.first[i] as usize;
            if b.kind[i] == Kind::Ball {
                let s = limits::swing(i, m.state.turn[i]);
                let spare = [
                    s.reach + m.slack.high[i][0] * allow - s.angle,
                    s.twist - s.range[0] + m.slack.low[i][1] * allow,
                    s.range[1] + m.slack.high[i][1] * allow - s.twist,
                ];
                let rows = [s.spare_row, s.twist_row, -s.twist_row];
                for k in 0..3 {
                    if spare[k] < 0.35 {
                        self.stop(m, i, d, &rows[k].to_array(), spare[k], k);
                    }
                }
            } else {
                for (n, r) in limits::angles(i)
                    .into_iter()
                    .take(b.count[i] as usize)
                    .enumerate()
                {
                    let a = m.state.angle[i][n];
                    let low = a - r[0] + m.slack.low[i][n] * allow;
                    let high = r[1] + m.slack.high[i][n] * allow - a;
                    if low < 0.35 {
                        self.stop(m, i, d + n, &[1.], low, 2 * n);
                    }
                    if high < 0.35 {
                        self.stop(m, i, d + n, &[-1.], high, 2 * n + 1);
                    }
                }
            }
        }
    }

    fn stop(&mut self, m: &Motion, part: usize, first: usize, row: &[f32], spare: f32, k: usize) {
        let rate: f32 = row
            .iter()
            .enumerate()
            .map(|(n, r)| r * m.speed[first + n])
            .sum();
        // Gravity can still speed the joint up during this step.
        if spare > 0.02 + (0.5 - rate) * STEP * 1.5 {
            return;
        }
        let b = &m.body;
        let w = &m.work;
        let mut x = [0.; MAX];
        x[first..first + row.len()].copy_from_slice(row);
        let mut s = Stop {
            n: 0,
            dof: [0; 24],
            row: [0.; 24],
            mass: 0.,
            bias: if spare > 0. {
                spare / STEP
            } else {
                (spare * 12.).max(-1.5)
            },
            load: self.stopped[part][k],
            slot: (part, k),
        };
        let mut sum = 0.;
        let mut i = (first + row.len() - 1) as u8;
        while i != NONE {
            let d = i as usize;
            let y = x[d];
            let line = &w.matrix[d];
            let mut j = b.up[d];
            while j != NONE {
                x[j as usize] -= y * line[j as usize];
                j = b.up[j as usize];
            }
            let y = y * w.scale[d];
            sum += y * y;
            s.dof[s.n] = i;
            s.row[s.n] = y;
            s.n += 1;
            i = b.up[d];
        }
        s.mass = 1. / sum.max(1e-9);
        self.stops.push(s);
    }

    /// Share the loads out between all touches and stops. The first round
    /// also pushes overlaps apart. Its result moves the body. The second
    /// leaves the speed to carry on with, without the push.
    pub fn solve(&mut self, body: &Body, w: &mut [f32; MAX]) -> [f32; MAX] {
        for t in &self.touches {
            t.apply(w, t.load);
        }
        for s in &self.stops {
            s.apply(w, s.load);
        }
        self.passes(w, PASSES[0]);
        for _ in 0..PASSES[1] {
            let ground = 0..2 * self.balls;
            for t in self.touches.iter_mut().filter(|t| ground.contains(&t.slot)) {
                let v = t.speed(w).x;
                let push = t.load.x - t.mass * t.hard * (v + t.bias) - t.relax * t.load.x;
                let push = push.clamp(0., t.most);
                if push != t.load.x {
                    t.apply(w, Vec3::X * (push - t.load.x));
                    t.load.x = push;
                }
            }
        }
        let moving = *w;
        for t in &mut self.touches {
            t.bias = t.bias.max(0.);
            t.hard = 1.;
            t.relax = 0.;
        }
        for s in &mut self.stops {
            s.bias = s.bias.max(0.);
        }
        self.passes(w, PASSES[2]);
        self.press = [0.; PARTS];
        for t in &self.touches {
            self.held[t.slot] =
                t.frame[0] * t.load.x + t.frame[1] * t.load.y + t.frame[2] * t.load.z;
            if t.slot < 2 * self.balls {
                self.press[body.balls[t.slot % self.balls].part] += t.load.x / STEP;
            }
        }
        for s in &self.stops {
            self.stopped[s.slot.0][s.slot.1] = s.load;
        }
        moving
    }

    fn passes(&mut self, w: &mut [f32; MAX], count: usize) {
        for _ in 0..count {
            for s in &mut self.stops {
                let rate = s.rate(w);
                let load = (s.load - s.mass * (rate + s.bias)).max(0.);
                let change = load - s.load;
                s.load = load;
                if change != 0. {
                    s.apply(w, change);
                }
            }
            for t in &mut self.touches {
                let v = t.speed(w);
                let push = t.load.x - t.mass * t.hard * (v.x + t.bias) - t.relax * t.load.x;
                let push = push.clamp(0., t.most);
                if push == 0. && t.load == Vec3::ZERO {
                    continue;
                }
                // The normal push also moves the point sideways.
                let mut side = Vec2::new(v.y, v.z);
                if push != t.load.x {
                    t.apply(w, Vec3::X * (push - t.load.x));
                    let v = t.speed(w);
                    side = Vec2::new(v.y, v.z);
                }
                let [a, b, c] = t.grip;
                let want = Vec2::new(t.load.y, t.load.z)
                    - Vec2::new(a * side.x + c * side.y, c * side.x + b * side.y);
                let kept = want.clamp_length_max(t.friction * push);
                t.apply(w, Vec3::new(0., kept.x - t.load.y, kept.y - t.load.z));
                t.load = Vec3::new(push, kept.x, kept.y);
            }
        }
    }
}

impl Touch {
    fn speed(&self, w: &[f32; MAX]) -> Vec4 {
        let mut v = Vec4::ZERO;
        for (d, r) in self.dof[..self.n].iter().zip(&self.row) {
            v += *r * w[*d as usize & (MAX - 1)];
        }
        v
    }

    fn apply(&self, w: &mut [f32; MAX], load: Vec3) {
        let load = load.extend(0.);
        for (d, r) in self.dof[..self.n].iter().zip(&self.row) {
            w[*d as usize & (MAX - 1)] += r.dot(load);
        }
    }
}

impl Stop {
    fn rate(&self, w: &[f32; MAX]) -> f32 {
        let mut v = 0.;
        for (d, r) in self.dof[..self.n].iter().zip(&self.row) {
            v += r * w[*d as usize & (MAX - 1)];
        }
        v
    }

    fn apply(&self, w: &mut [f32; MAX], load: f32) {
        for (d, r) in self.dof[..self.n].iter().zip(&self.row) {
            w[*d as usize & (MAX - 1)] += r * load;
        }
    }
}

/// Height of the lowest point of a posed body over the ground.
pub(super) fn clearance(body: &Body, place: &[Rigid; PARTS], ground: &impl Ground) -> f32 {
    let over = |b: &Contact| {
        let p = place[b.part].point(b.centre);
        p.z - b.radius - ground.height(p.truncate())
    };
    body.balls.iter().map(over).fold(f32::INFINITY, f32::min)
}

/// Way up from the ground at this point, whose height is `level`.
fn square(ground: &impl Ground, p: Vec2, level: f32, reach: f32) -> Vec3 {
    let x = ground.height(p + Vec2::new(reach, 0.)) - level;
    let y = ground.height(p + Vec2::new(0., reach)) - level;
    Vec3::new(-x / reach, -y / reach, 1. + 1e-9).normalize()
}

/// Gap from a point to the nearest solid, less than nothing inside it, and
/// the way off it. A point inside leaves by the nearest open face, or by
/// one that leads `home`.
fn apart(walls: &[Wall], p: Vec3, home: Option<Vec3>) -> (f32, Vec3) {
    let mut best = (f32::INFINITY, Vec3::X);
    for wall in walls {
        let out = p - p.clamp(wall.low, wall.high);
        let mut near = (out.length(), out);
        if near.0 < 1e-5 {
            let mut least = f32::INFINITY;
            for (depth, n) in [
                (p.x - wall.low.x, Vec3::NEG_X),
                (wall.high.x - p.x, Vec3::X),
                (p.y - wall.low.y, Vec3::NEG_Y),
                (wall.high.y - p.y, Vec3::Y),
                (wall.high.z - p.z, Vec3::Z),
            ] {
                let cost = depth - home.map_or(0., |way| 0.25 * way.dot(n));
                if cost < least {
                    least = cost;
                    near = (-depth, n);
                }
            }
        }
        if near.0 < best.0 {
            best = (near.0, near.1.normalize());
        }
    }
    best
}

/// Closest points on the middle lines of two links, and their thickness.
fn nearest(a: &Capsule, b: &Capsule, place: &[Rigid; PARTS]) -> (Vec3, Vec3, f32) {
    let (p, q) = (place[a.part], place[b.part]);
    let (p0, p1) = (p.point(a.a), p.point(a.b));
    let (q0, q1) = (q.point(b.a), q.point(b.b));
    let (u, v, r) = (p1 - p0, q1 - q0, p0 - q0);
    let uu = u.length_squared();
    let vv = v.length_squared();
    let uv = u.dot(v);
    let (ur, vr) = (u.dot(r), v.dot(r));
    let det = uu * vv - uv * uv;
    let mut s = if det > 1e-8 {
        ((uv * vr - vv * ur) / det).clamp(0., 1.)
    } else {
        0.5
    };
    let t = if vv > 1e-8 {
        ((uv * s + vr) / vv).clamp(0., 1.)
    } else {
        0.
    };
    s = if uu > 1e-8 {
        ((uv * t - ur) / uu).clamp(0., 1.)
    } else {
        0.
    };
    let (x, y) = (p0 + u * s, q0 + v * t);
    let ra = a.ra + (a.rb - a.ra) * s;
    let rb = b.ra + (b.rb - b.ra) * t;
    (x, y, ra + rb)
}
