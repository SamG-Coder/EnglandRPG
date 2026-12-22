//! Motion of the linked segments in joint space. Composite inertias give
//! the mass matrix, a backward pass gives gravity and gyration, and the
//! branch order keeps the factorisation short. Muscle springs and tissue
//! damping enter at the end of the step, so a stiff joint cannot ring.
use super::super::{Rigid, skeleton::*};
use super::body::{Body, Kind, MAX, NONE, PARTS, Remnant, State};
use super::contact::{Contacts, Ground};
use super::limits::{self, Slack};
use glam::{Mat3, Quat, Vec2, Vec3};

pub(super) const STEP: f32 = 1. / 120.;
pub(super) const GRAVITY: f32 = 9.80665;

/// What the muscles try to hold during one step.
#[derive(Clone, Debug)]
pub(super) struct Drive {
    pub target: State,
    /// Spring in N m per radian, and the torque at which it gives way.
    pub stiff: [f32; PARTS],
    pub strength: [f32; PARTS],
    /// Resistance of moving tissue, N m s per radian.
    pub damp: [f32; PARTS],
    /// Dry resistance that brings a slack joint to a full stop, N m, and
    /// the speed in radians per second below which it lets go.
    pub drag: [f32; PARTS],
    pub creep: f32,
    /// How far the body has settled into the turf, from 0 to 1.
    pub cling: f32,
    /// Guiding hand on the pelvis: newtons per metre and N m per radian,
    /// each with its largest effort. Zero for anyone out of control.
    pub lift: [f32; 2],
    pub level: [f32; 2],
}

/// Work arrays for one step. Kept between steps to stay off the heap.
pub(super) struct Scratch {
    pub place: [Rigid; PARTS],
    /// Joint positions and segment centres.
    pub pivot: [Vec3; PARTS],
    pub centre: [Vec3; PARTS],
    pub axis: [Vec3; MAX],
    pub matrix: Box<[[f32; MAX]; MAX]>,
    /// Square roots of the diagonal factor, and their inverses.
    pub root: [f32; MAX],
    pub scale: [f32; MAX],
    pub spin: [Vec3; PARTS],
    pub drift: [Vec3; PARTS],
}

pub(super) struct Motion {
    pub body: Body,
    pub state: State,
    pub rest: Remnant,
    pub slack: Slack,
    /// Joint speeds. Ball joints turn about their parent's axes, a free
    /// segment moves and turns about the axes of the ground.
    pub speed: [f32; MAX],
    pub contacts: Contacts,
    /// Set while a man with his senses sorts out his own legs.
    pub untangle: bool,
    pub cling: f32,
    creep: f32,
    pub work: Scratch,
}

impl Motion {
    pub fn new(body: Body, place: &[Rigid; PARTS]) -> Self {
        let (state, rest) = State::read(&body, place);
        let slack = Slack::new(&body, &state);
        let contacts = Contacts::new(&body, place);
        Self {
            body,
            state,
            rest,
            slack,
            speed: [0.; MAX],
            contacts,
            untangle: false,
            cling: 0.,
            creep: 0.12,
            work: Scratch {
                place: *place,
                pivot: [Vec3::ZERO; PARTS],
                centre: [Vec3::ZERO; PARTS],
                axis: [Vec3::ZERO; MAX],
                matrix: Box::new([[0.; MAX]; MAX]),
                root: [0.; MAX],
                scale: [0.; MAX],
                spin: [Vec3::ZERO; PARTS],
                drift: [Vec3::ZERO; PARTS],
            },
        }
    }

    /// World axes of every freedom at the present pose.
    fn axes(&mut self, blend: f32) {
        let b = &self.body;
        let w = &mut self.work;
        w.place = self.state.place(b, Some((&self.rest, blend)));
        for i in 0..PARTS {
            if !b.live[i] {
                continue;
            }
            w.pivot[i] = w.place[i].point(b.pivot[i]);
            w.centre[i] = w.place[i].point(b.com[i]);
            let base = match b.parent[i] {
                NONE => Quat::IDENTITY,
                p => w.place[p as usize].rotation,
            };
            let d = b.first[i] as usize;
            match b.kind[i] {
                Kind::Free => {
                    for (k, a) in Vec3::AXES.into_iter().enumerate() {
                        w.axis[d + k] = a;
                        w.axis[d + 3 + k] = a;
                    }
                }
                Kind::Ball => {
                    let m = Mat3::from_quat(base);
                    w.axis[d] = m.x_axis;
                    w.axis[d + 1] = m.y_axis;
                    w.axis[d + 2] = m.z_axis;
                }
                Kind::Pair => {
                    let [a, c] = b.axis[i];
                    w.axis[d] = base * a;
                    w.axis[d + 1] = base * (Quat::from_axis_angle(a, self.state.angle[i][0]) * c);
                }
                Kind::Hinge => w.axis[d] = base * b.axis[i][0],
            }
        }
    }

    /// Fill the mass matrix and return the torque needed to hold the
    /// present joint speeds against gravity and gyration.
    fn inertia(&mut self) -> [f32; MAX] {
        let b = &self.body;
        let w = &mut self.work;
        let v = &self.speed;
        let mut moment = [Mat3::ZERO; PARTS];
        let mut force = [Vec3::ZERO; PARTS];
        let mut torque = [Vec3::ZERO; PARTS];
        let mut turn = [Vec3::ZERO; PARTS];
        let mut rush = [Vec3::ZERO; PARTS];
        for i in 0..PARTS {
            if !b.live[i] {
                continue;
            }
            let d = b.first[i] as usize;
            let (mut spin, mut bend, velocity, thrust);
            match b.parent[i] {
                NONE => {
                    spin = Vec3::ZERO;
                    bend = Vec3::ZERO;
                    velocity = Vec3::new(v[d], v[d + 1], v[d + 2]);
                    thrust = Vec3::Z * GRAVITY;
                }
                p => {
                    let p = p as usize;
                    spin = w.spin[p];
                    bend = turn[p];
                    let arm = w.pivot[i] - w.centre[p];
                    velocity = w.drift[p] + spin.cross(arm);
                    thrust = rush[p] + bend.cross(arm) + spin.cross(spin.cross(arm));
                }
            }
            match b.kind[i] {
                Kind::Free => spin = Vec3::new(v[d + 3], v[d + 4], v[d + 5]),
                Kind::Ball => {
                    let u = w.axis[d] * v[d] + w.axis[d + 1] * v[d + 1] + w.axis[d + 2] * v[d + 2];
                    bend += spin.cross(u);
                    spin += u;
                }
                Kind::Pair | Kind::Hinge => {
                    for k in b.range(i) {
                        let u = w.axis[k] * v[k];
                        bend += spin.cross(u);
                        spin += u;
                    }
                }
            }
            let arm = w.centre[i] - w.pivot[i];
            w.spin[i] = spin;
            w.drift[i] = velocity + spin.cross(arm);
            turn[i] = bend;
            rush[i] = thrust + bend.cross(arm) + spin.cross(spin.cross(arm));
            let r = Mat3::from_quat(w.place[i].rotation);
            let m = b.moment[i];
            moment[i] =
                Mat3::from_cols(r.x_axis * m.x, r.y_axis * m.y, r.z_axis * m.z) * r.transpose();
            force[i] = rush[i] * b.mass[i];
            torque[i] = moment[i] * bend + spin.cross(moment[i] * spin) + arm.cross(force[i]);
            // Soft flesh and cloth on turf do not roll like a barrel.
            let press = self.contacts.press[i];
            if press > 0. {
                let lever = rolling(i) * (1. + 8. * self.cling);
                let hold = press * lever / spin.length().max(self.creep);
                torque[i] += spin * hold;
                moment[i] += Mat3::from_diagonal(Vec3::splat(STEP * hold));
            }
        }
        let mut mass = b.mass;
        let mut centre = w.centre;
        let mut load = [0.; MAX];
        for i in (0..PARTS).rev() {
            if !b.live[i] {
                continue;
            }
            for d in b.range(i) {
                let a = w.axis[d];
                let (l, n) = if b.linear[d] {
                    load[d] = a.dot(force[i]);
                    (a * mass[i], Vec3::ZERO)
                } else {
                    load[d] = a.dot(torque[i]);
                    (a.cross(centre[i] - w.pivot[i]) * mass[i], moment[i] * a)
                };
                let row = &mut w.matrix[d];
                let mut k = d;
                loop {
                    row[k] = if b.linear[k] {
                        w.axis[k].dot(l)
                    } else {
                        let arm = centre[i] - w.pivot[b.part[k] as usize];
                        w.axis[k].dot(n + arm.cross(l))
                    };
                    match b.up[k] {
                        NONE => break,
                        p => k = p as usize,
                    }
                }
            }
            if b.parent[i] != NONE {
                let p = b.parent[i] as usize;
                force[p] += force[i];
                torque[p] += torque[i] + (w.pivot[i] - w.pivot[p]).cross(force[i]);
                let (m, n) = (mass[p], mass[i]);
                let gap = centre[i] - centre[p];
                centre[p] += gap * (n / (m + n));
                mass[p] = m + n;
                moment[p] += moment[i] + parallel(gap, m * n / (m + n));
            }
        }
        load
    }

    /// Add what the muscles and tissue do, taken at the end of the step.
    /// Returns the change of momentum that they and gravity call for.
    fn effort(&mut self, load: &[f32; MAX], drive: &Drive, allow: f32) -> [f32; MAX] {
        let b = &self.body;
        let m = &mut self.work.matrix;
        let mut push: [f32; MAX] = std::array::from_fn(|i| -STEP * load[i]);
        for i in 0..PARTS {
            if !b.live[i] {
                continue;
            }
            let d = b.first[i] as usize;
            let mut spring = |m: &mut [[f32; MAX]; MAX], d: usize, error: f32, k: f32, c: f32| {
                let v = self.speed[d];
                let hold = STEP * (c + STEP * k);
                m[d][d] += hold;
                push[d] += STEP * k * error - hold * v;
            };
            if b.kind[i] == Kind::Free {
                if i != 0 {
                    continue;
                }
                let gap = drive.target.at[i] - self.state.at[i];
                let [k, most] = drive.lift;
                if k > 0. {
                    let k = k.min(most / gap.length().max(1e-4));
                    let c = 2. * (k * 74.).sqrt() * 0.9;
                    for n in 0..3 {
                        spring(m, d + n, gap[n], k, c);
                    }
                }
                let [k, most] = drive.level;
                if k > 0. {
                    let e = between(self.state.turn[i], drive.target.turn[i]);
                    let k = k.min(most / e.length().max(1e-4));
                    let c = 2. * (k * 9.).sqrt() * 0.9;
                    for n in 0..3 {
                        spring(m, d + 3 + n, e[n], k, c);
                    }
                }
                continue;
            }
            let (stiff, most) = (drive.stiff[i], drive.strength[i]);
            let e = match b.kind[i] {
                Kind::Ball => between(self.state.turn[i], drive.target.turn[i]),
                _ => {
                    let (a, t) = (self.state.angle[i], drive.target.angle[i]);
                    Vec3::new(t[0] - a[0], t[1] - a[1], 0.)
                }
            };
            let k = stiff.min(most / e.length().max(1e-4));
            for n in 0..b.count[i] as usize {
                let v = self.speed[d + n];
                let c = drive.damp[i] + drive.drag[i] / v.abs().max(drive.creep);
                spring(m, d + n, e[n], k, c);
            }
            // Ligaments and stretched muscle resist before the bony end.
            let soft = soft(i);
            match b.kind[i] {
                Kind::Ball => {
                    let s = limits::swing(i, self.state.turn[i]);
                    let spare = s.reach + self.slack.high[i][0] * allow - s.angle;
                    let low = s.twist - s.range[0] + self.slack.low[i][1] * allow;
                    let high = s.range[1] + self.slack.high[i][1] * allow - s.twist;
                    for (row, spare) in [
                        (s.spare_row, spare),
                        (s.twist_row, low),
                        (-s.twist_row, high),
                    ] {
                        let into = soft[1] - spare;
                        if into <= 0. {
                            continue;
                        }
                        let k = soft[0];
                        let hold = STEP * STEP * k + STEP * k * 0.04;
                        let rate = row.x * self.speed[d]
                            + row.y * self.speed[d + 1]
                            + row.z * self.speed[d + 2];
                        for n in 0..3 {
                            push[d + n] += row[n] * (STEP * k * into - hold * rate);
                            for o in 0..=n {
                                m[d + n][d + o] += hold * row[n] * row[o];
                            }
                        }
                    }
                }
                _ => {
                    for (n, r) in limits::angles(i)
                        .into_iter()
                        .take(b.count[i] as usize)
                        .enumerate()
                    {
                        let a = self.state.angle[i][n];
                        let low = a - r[0] + self.slack.low[i][n] * allow;
                        let high = r[1] + self.slack.high[i][n] * allow - a;
                        let into = (soft[1] - low).max(0.) - (soft[1] - high).max(0.);
                        if into != 0. {
                            spring(m, d + n, into, soft[0], soft[0] * 0.04);
                        }
                    }
                }
            }
        }
        push
    }

    /// Factor in place without fill, children first.
    fn factor(&mut self) {
        let b = &self.body;
        let m = &mut self.work.matrix;
        for k in (0..b.dofs).rev() {
            let (head, tail) = m.split_at_mut(k);
            let row = &mut tail[0];
            let inverse = 1. / row[k];
            let mut i = b.up[k];
            while i != NONE {
                let n = i as usize;
                let a = row[n] * inverse;
                let mut j = i;
                while j != NONE {
                    head[n][j as usize] -= a * row[j as usize];
                    j = b.up[j as usize];
                }
                row[n] = a;
                i = b.up[n];
            }
            let root = row[k].max(1e-9).sqrt();
            self.work.root[k] = root;
            self.work.scale[k] = 1. / root;
        }
    }

    /// Joint momentum to weighted speed, in which every freedom counts
    /// alike and a contact needs only its own branch.
    pub fn whiten(&self, x: &mut [f32; MAX]) {
        let b = &self.body;
        for i in (0..b.dofs).rev() {
            let v = x[i];
            let row = &self.work.matrix[i];
            let mut j = b.up[i];
            while j != NONE {
                x[j as usize] -= row[j as usize] * v;
                j = b.up[j as usize];
            }
            x[i] = v * self.work.scale[i];
        }
    }

    fn weigh(&self, v: &[f32; MAX]) -> [f32; MAX] {
        let b = &self.body;
        let mut out = [0.; MAX];
        for i in 0..b.dofs {
            let row = &self.work.matrix[i];
            let mut x = v[i];
            let mut j = b.up[i];
            while j != NONE {
                x += row[j as usize] * v[j as usize];
                j = b.up[j as usize];
            }
            out[i] = x * self.work.root[i];
        }
        out
    }

    fn unweigh(&self, w: &[f32; MAX]) -> [f32; MAX] {
        let b = &self.body;
        let mut out = [0.; MAX];
        for i in 0..b.dofs {
            let row = &self.work.matrix[i];
            let mut x = w[i] * self.work.scale[i];
            let mut j = b.up[i];
            while j != NONE {
                x -= row[j as usize] * out[j as usize];
                j = b.up[j as usize];
            }
            out[i] = x;
        }
        out
    }

    /// One fixed step. `blend` is the share of the first pose's odd
    /// offsets that remains, `allow` the share of its joint slack.
    pub fn step(&mut self, ground: &impl Ground, drive: &Drive, blend: f32, allow: f32) {
        (self.cling, self.creep) = (drive.cling, drive.creep);
        self.axes(blend);
        let load = self.inertia();
        let mut push = self.effort(&load, drive, allow);
        self.factor();
        self.whiten(&mut push);
        let mut w = self.weigh(&self.speed);
        for (w, p) in w.iter_mut().zip(push) {
            *w += p;
        }
        let mut contacts = std::mem::take(&mut self.contacts);
        contacts.collect(self, ground, allow);
        let moving = contacts.solve(&self.body, &mut w);
        self.contacts = contacts;
        self.speed = self.unweigh(&moving);
        self.integrate();
        self.speed = self.unweigh(&w);
        limits::clamp(&self.body, &mut self.state, &self.slack, allow);
        self.rescue(ground, blend, 0.008);
    }

    /// Leading a joint back inside its range can press a pinned limb into
    /// the ground. Then the whole body gives way, by a hair.
    pub fn rescue(&mut self, ground: &impl Ground, blend: f32, most: f32) {
        let b = &self.body;
        let root = (0..PARTS).find(|&i| b.live[i] && b.parent[i] == NONE);
        let place = self.state.place(b, Some((&self.rest, blend)));
        let mut lift = Vec3::ZERO;
        for (ball, normal) in self.contacts.near(b) {
            let p = place[ball.part].point(ball.centre) + lift;
            let gap = (p.z - ground.height(p.truncate())) * normal.z - ball.radius;
            if gap < -most {
                lift -= normal * (gap + most);
            }
        }
        if let Some(i) = root {
            self.state.at[i] += lift;
        }
    }

    /// A pose between two others can reach into a wall that neither
    /// touches. Then he stands a little further off, towards `home`.
    pub fn keep_off(&mut self, blend: f32, home: Vec2) {
        if self.contacts.walled() {
            let place = self.state.place(&self.body, Some((&self.rest, blend)));
            let aside = self.contacts.aside(&self.body, &place, None, home);
            self.state.at[0] += aside.extend(0.);
        }
    }

    fn integrate(&mut self) {
        let b = &self.body;
        for i in 0..PARTS {
            if !b.live[i] {
                continue;
            }
            let d = b.first[i] as usize;
            for v in &mut self.speed[b.range(i)] {
                *v = v.clamp(-45., 45.);
            }
            let v = &self.speed;
            match b.kind[i] {
                Kind::Free => {
                    self.state.at[i] += Vec3::new(v[d], v[d + 1], v[d + 2]) * STEP;
                    let w = Vec3::new(v[d + 3], v[d + 4], v[d + 5]);
                    self.state.turn[i] =
                        (Quat::from_scaled_axis(w * STEP) * self.state.turn[i]).normalize();
                }
                Kind::Ball => {
                    let w = Vec3::new(v[d], v[d + 1], v[d + 2]);
                    self.state.turn[i] =
                        (Quat::from_scaled_axis(w * STEP) * self.state.turn[i]).normalize();
                }
                Kind::Pair | Kind::Hinge => {
                    for n in 0..b.count[i] as usize {
                        self.state.angle[i][n] += v[d + n] * STEP;
                    }
                }
            }
        }
    }

    /// Joint speeds that lead from one posed body to the present one.
    pub fn carry(&mut self, before: &State, dt: f32) {
        let b = &self.body;
        let now = &self.state;
        for i in (0..PARTS).filter(|&i| b.live[i]) {
            let d = b.first[i] as usize;
            let turn = (between(before.turn[i], now.turn[i]) / dt).clamp_length_max(12.);
            match b.kind[i] {
                Kind::Free => {
                    let go = ((now.at[i] - before.at[i]) / dt).clamp_length_max(5.);
                    for n in 0..3 {
                        self.speed[d + n] += go[n];
                        self.speed[d + 3 + n] += turn[n];
                    }
                }
                Kind::Ball => {
                    for n in 0..3 {
                        self.speed[d + n] += turn[n];
                    }
                }
                Kind::Pair | Kind::Hinge => {
                    for n in 0..b.count[i] as usize {
                        let turn = (now.angle[i][n] - before.angle[i][n]) / dt;
                        self.speed[d + n] += turn.clamp(-12., 12.);
                    }
                }
            }
        }
    }

    /// Cut a limb off and return it as a body of its own, both moving on
    /// as they were.
    pub fn sever(&mut self, joint: usize, along: f32, blend: f32) -> Self {
        self.axes(blend);
        self.inertia();
        let old = self.body.clone();
        let place = self.work.place;
        let mut limb = old.clone();
        limb.cut(joint, along, true);
        let mut limb = Self::new(limb, &place);
        let speed = self.speed;
        let copy = |to: &mut Self| {
            to.speed = [0.; MAX];
            for i in (0..PARTS).filter(|&i| to.body.live[i] && to.body.count[i] == old.count[i]) {
                let (a, b) = (to.body.first[i] as usize, old.first[i] as usize);
                let n = old.count[i] as usize;
                to.speed[a..a + n].copy_from_slice(&speed[b..b + n]);
            }
        };
        copy(&mut limb);
        let w = &self.work;
        let go = w.drift[joint] + w.spin[joint].cross(w.pivot[joint] - w.centre[joint]);
        let d = limb.body.first[joint] as usize;
        for n in 0..3 {
            limb.speed[d + n] = go[n];
            limb.speed[d + 3 + n] = w.spin[joint][n];
        }
        limb.axes(1.);
        self.body.cut(joint, along, false);
        copy(self);
        self.contacts = Contacts::new(&self.body, &place);
        self.axes(blend);
        limb
    }

    /// Speeds of the segments at the present pose, for the tests.
    #[cfg(test)]
    pub fn refresh(&mut self, blend: f32) {
        self.axes(blend);
        self.inertia();
    }

    /// Give a point of one segment a push in N s.
    pub fn strike(&mut self, part: usize, point: Vec3, impulse: Vec3) {
        if !self.body.live[part] {
            return;
        }
        self.axes(1.);
        self.inertia();
        self.factor();
        let b = &self.body;
        let mut x = [0.; MAX];
        let mut k = b.first[part] + b.count[part] - 1;
        while k != NONE {
            let d = k as usize;
            let a = self.work.axis[d];
            x[d] = if b.linear[d] {
                a.dot(impulse)
            } else {
                a.dot((point - self.work.pivot[b.part[d] as usize]).cross(impulse))
            };
            k = b.up[d];
        }
        self.whiten(&mut x);
        let v = self.unweigh(&x);
        for (s, v) in self.speed.iter_mut().zip(v) {
            *s += v;
        }
    }

    /// Fastest movement of any segment, in metres per second.
    pub fn pace(&self) -> f32 {
        let b = &self.body;
        let w = &self.work;
        (0..PARTS)
            .filter(|&i| b.live[i])
            .map(|i| w.drift[i].length() + w.spin[i].length() * 0.12)
            .fold(0., f32::max)
    }
}

/// How far the push of the ground shifts ahead of a rolling segment, in
/// metres. It stands for the give of flesh, cloth and turf.
fn rolling(part: usize) -> f32 {
    match part {
        PELVIS | WAIST | CHEST => 0.025,
        i if i > HEAD && (i - 5) % 8 >= THIGH => 0.012,
        _ => 0.008,
    }
}

/// Stiffness of the tissue near a joint's end, and where it starts.
fn soft(part: usize) -> [f32; 2] {
    match part {
        0 => [0., 0.],
        1 | 2 => [260., 0.20],
        3 | 4 => [26., 0.20],
        i => [
            [40., 34., 22., 5., 90., 70., 26., 6.][(i - 5) % 8],
            [0.08, 0.25, 0.20, 0.25, 0.25, 0.16, 0.20, 0.15][(i - 5) % 8],
        ],
    }
}

/// The short turn from one attitude to another, as a rotation vector.
pub(super) fn between(from: Quat, to: Quat) -> Vec3 {
    let q = to * from.conjugate();
    let q = if q.w < 0. { -q } else { q };
    let v = Vec3::new(q.x, q.y, q.z);
    let s = v.length();
    if s < 1e-6 {
        v * 2.
    } else {
        v * (2. * s.atan2(q.w) / s)
    }
}

fn parallel(d: Vec3, m: f32) -> Mat3 {
    let s = d.length_squared();
    Mat3::from_cols(
        Vec3::new(s - d.x * d.x, -d.x * d.y, -d.x * d.z) * m,
        Vec3::new(-d.x * d.y, s - d.y * d.y, -d.y * d.z) * m,
        Vec3::new(-d.x * d.z, -d.y * d.z, s - d.z * d.z) * m,
    )
}
