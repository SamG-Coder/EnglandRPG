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
            held: vec![Vec3::ZERO; 2 * balls + body.pairs.len()],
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
            self.area = [low - 0.4, high + 0.4];
            self.walls.clear();
            ground.walls(self.area[0], self.area[1], &mut self.walls);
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
            for k in balls {
                let ball = b.balls[k];
                let p = place.point(ball.centre);
                let speed = w.drift[i] + w.spin[i].cross(p - w.centre[i]);
                if level.is_nan() {
                    level = ground.height(middle);
                }
                if p.z - ball.radius < level + 0.40 {
                    if normal == Vec3::Z {
                        const E: f32 = 0.06;
                        let x = ground.height(middle + Vec2::new(E, 0.)) - level;
                        let y = ground.height(middle + Vec2::new(0., E)) - level;
                        normal = Vec3::new(-x / E, -y / E, 1. + 1e-9).normalize();
                    }
                    let gap = (p.z - ground.height(p.truncate())) * normal.z - ball.radius;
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
                if !self.walls.is_empty() {
                    let mut best = (f32::INFINITY, Vec3::X);
                    for wall in &self.walls {
                        let out = p - p.clamp(wall.low, wall.high);
                        let mut near = (out.length(), out);
                        if near.0 < 1e-5 {
                            // Inside: leave by the nearest open face.
                            near.0 = f32::NEG_INFINITY;
                            for (depth, n) in [
                                (p.x - wall.low.x, Vec3::NEG_X),
                                (wall.high.x - p.x, Vec3::X),
                                (p.y - wall.low.y, Vec3::NEG_Y),
                                (wall.high.y - p.y, Vec3::Y),
                                (wall.high.z - p.z, Vec3::Z),
                            ] {
                                if -depth > near.0 {
                                    near = (-depth, n);
                                }
                            }
                        }
                        if near.0 < best.0 {
                            best = (near.0, near.1.normalize());
                        }
                    }
                    let gap = best.0 - ball.radius;
                    if gap < near.max(0.010 - speed.dot(best.1) * STEP) {
                        let point = p - best.1 * ball.radius;
                        let t = self.touch(m, i, None, point, best.1, gap, 0.45, self.balls + k);
                        self.touches.push(t);
                    }
                }
            }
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
                let push = push.max(0.);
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
