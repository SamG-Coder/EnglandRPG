//! A severed part as one rigid body. It leaves with the speed the limb had,
//! falls, rolls out against the ground and comes to rest.
use crate::{
    accel::AROUND,
    combat::sword::{AXIAL, CENTRE, MASS, TRANSVERSE},
};
use glam::{Mat3, Mat4, Quat, Vec2, Vec3};

const G: f32 = 9.80665;
const HZ: f32 = 480.;
/// Flesh and cloth on earth or boards.
const FRICTION: f32 = 0.72;
const BOUNCE: f32 = 0.12;

/// Mass, centre and moment of a closed surface, in its own coordinates.
#[derive(Clone, Copy, Debug)]
pub(super) struct Weight {
    pub mass: f32,
    pub centre: Vec3,
    pub moment: Mat3,
}

impl Weight {
    /// Integrate over the solid below a closed skin. `density` in kg/m³.
    pub fn solid(faces: impl Iterator<Item = [Vec3; 3]>, about: Vec3, density: f32) -> Self {
        let (mut volume, mut first) = (0f64, glam::DVec3::ZERO);
        let mut second = [0f64; 6];
        for f in faces {
            let [a, b, c] = f.map(|p| (p - about).as_dvec3());
            let v = a.dot(b.cross(c)) / 6.;
            volume += v;
            let s = a + b + c;
            first += s * (v / 4.);
            for (to, (i, j)) in
                second
                    .iter_mut()
                    .zip([(0, 0), (1, 1), (2, 2), (0, 1), (0, 2), (1, 2)])
            {
                *to += v / 20. * (a[i] * a[j] + b[i] * b[j] + c[i] * c[j] + s[i] * s[j]);
            }
        }
        // Faces may all turn inwards.
        let sign = volume.signum();
        let volume = (volume * sign).max(1e-6);
        let c = first * sign / volume;
        let [xx, yy, zz, xy, xz, yz] = second.map(|v| v * sign);
        let d = f64::from(density);
        let m = d * volume;
        let moment = glam::DMat3::from_cols_array(&[
            d * (yy + zz) - m * (c.y * c.y + c.z * c.z),
            -d * xy + m * c.x * c.y,
            -d * xz + m * c.x * c.z,
            -d * xy + m * c.x * c.y,
            d * (xx + zz) - m * (c.x * c.x + c.z * c.z),
            -d * yz + m * c.y * c.z,
            -d * xz + m * c.x * c.z,
            -d * yz + m * c.y * c.z,
            d * (xx + yy) - m * (c.x * c.x + c.y * c.y),
        ]);
        Self {
            mass: m as f32,
            centre: about + c.as_vec3(),
            moment: moment.as_mat3(),
        }
    }

    /// The same limb as a pile of flat discs. A bent one keeps its balance
    /// when each of them follows its own joint.
    pub fn discs(self, points: impl Iterator<Item = Vec3>) -> Vec<Self> {
        const STEP: f32 = 0.012;
        let mut slices = std::collections::BTreeMap::new();
        for p in points {
            let slice = slices.entry((p.z / STEP).floor() as i32);
            let [low, high] = slice.or_insert([p; 2]);
            *low = low.min(p);
            *high = high.max(p);
        }
        let mut discs = vec![];
        for (k, [low, high]) in slices {
            let half = ((high - low) * 0.5).max(Vec3::splat(0.002));
            let [x, y] = [half.x * half.x / 4., half.y * half.y / 4.];
            let mass = half.x * half.y;
            let thin = STEP * STEP / 12.;
            discs.push(Self {
                mass,
                centre: ((low + high) * 0.5).with_z((k as f32 + 0.5) * STEP),
                moment: Mat3::from_diagonal(Vec3::new(y + thin, x + thin, x + y) * mass),
            });
        }
        let share = self.mass / discs.iter().map(|d| d.mass).sum::<f32>();
        for d in &mut discs {
            d.mass *= share;
            d.moment *= share;
        }
        discs
    }

    pub fn turned(self, rotation: Quat, point: impl Fn(Vec3) -> Vec3) -> Self {
        let r = Mat3::from_quat(rotation);
        Self {
            mass: self.mass,
            centre: point(self.centre),
            moment: r * self.moment * r.transpose(),
        }
    }

    /// Two bodies held together.
    pub fn with(self, other: Self) -> Self {
        let mass = self.mass + other.mass;
        let centre = (self.centre * self.mass + other.centre * other.mass) / mass;
        let shift = |w: &Self| {
            let d = w.centre - centre;
            let square = Mat3::from_cols(d * d.x, d * d.y, d * d.z);
            w.moment + (Mat3::IDENTITY * d.length_squared() - square) * w.mass
        };
        Self {
            mass,
            centre,
            moment: shift(&self) + shift(&other),
        }
    }
}

/// The sword, from the numbers its own physics uses.
pub(super) fn sword(at: Mat4) -> (Weight, impl Iterator<Item = Vec3>) {
    let z = at.transform_vector3(Vec3::Z);
    let long = Mat3::from_cols(z * z.x, z * z.y, z * z.z);
    let weight = Weight {
        mass: MASS,
        centre: at.transform_point3(Vec3::Z * CENTRE),
        moment: Mat3::IDENTITY * TRANSVERSE + long * (AXIAL - TRANSVERSE),
    };
    // Pommel, both quillons, forte and point.
    let ends = [
        Vec3::new(-0.011, 0.009, -0.080),
        Vec3::new(0.011, -0.009, -0.080),
        Vec3::new(-0.092, 0., 0.061),
        Vec3::new(0.092, 0., 0.061),
        Vec3::new(0., 0., 0.40),
        Vec3::new(0., 0., 0.746),
    ];
    (
        weight,
        ends.into_iter().map(move |p| at.transform_point3(p)),
    )
}

/// A shin or a foot that a falling part may meet: a line with a thickness.
#[derive(Clone, Copy, Debug)]
pub(super) struct Bar {
    pub ends: [Vec3; 2],
    pub thick: f32,
}

impl Bar {
    /// Distance of a point from its surface, and the way out.
    fn gap(&self, p: Vec3) -> (f32, Vec3) {
        let [a, b] = self.ends;
        let along = b - a;
        let t = (p - a).dot(along) / along.length_squared();
        let out = p - a - along * t.clamp(0., 1.);
        (out.length() - self.thick, out.normalize_or(Vec3::Z))
    }
}

/// Points of the loop, two for every row that it moves.
const LOOP: usize = 2 * AROUND;

/// A sleeve that has come away with its arm. Nothing holds it up any more: one
/// loop of its cloth, halfway along, falls around the arm, lies down on it and
/// folds up on the ground. The rest of the sleeve does the same.
#[derive(Clone, Debug)]
pub(super) struct Sleeve {
    /// First of its palette rows.
    pub rows: u8,
    /// The joint in whose bind pose everything here is measured.
    pub joint: usize,
    /// Middle of the arm there, its half width all around and the usual slack
    /// of the cloth.
    pub middle: Vec3,
    pub wide: [f32; LOOP],
    pub loose: f32,
    /// The loop around that middle, before and after the last step.
    cloth: [[Vec2; LOOP]; 2],
    /// Its speed in the world.
    speed: [Vec3; LOOP],
    /// Where the arm was at the end of the last step, and for how long.
    arm: Mat4,
    still: f32,
    pub moving: bool,
}

impl Sleeve {
    /// Cloth that stands `SPAN` times the usual slack off the skin still lies
    /// down on it.
    pub const SPAN: f32 = 2.;

    pub fn new(rows: u8, joint: usize, middle: Vec3, wide: [f32; LOOP], loose: f32) -> Self {
        let mut sleeve = Self {
            rows,
            joint,
            middle,
            wide,
            loose,
            cloth: [[Vec2::ZERO; LOOP]; 2],
            speed: [Vec3::ZERO; LOOP],
            arm: Mat4::IDENTITY,
            still: 0.,
            moving: true,
        };
        sleeve.cloth = [std::array::from_fn(|k| sleeve.round(k)); 2];
        sleeve
    }

    /// Where a point of the loop starts.
    fn round(&self, k: usize) -> Vec2 {
        way(k) * (self.wide[k % LOOP] + self.loose)
    }

    /// How deep a point is in the arm.
    fn sunk(&self, p: Vec2) -> f32 {
        let at = p.y.atan2(p.x) / std::f32::consts::TAU * LOOP as f32 + LOOP as f32;
        let k = at as usize;
        let [a, b] = [k, k + 1].map(|k| self.wide[k % LOOP]);
        a + (b - a) * at.fract() - p.length()
    }

    /// Leave with the arm, at the speed that each place on it has.
    pub fn start(&mut self, arm: Mat4, speed: impl Fn(Vec3) -> Vec3) {
        self.arm = arm;
        self.speed = std::array::from_fn(|k| speed(self.place(&arm, self.cloth[1][k])));
    }

    fn place(&self, arm: &Mat4, p: Vec2) -> Vec3 {
        arm.transform_point3(self.middle + p.extend(0.))
    }

    pub fn advance(&mut self, dt: f32, arm: Mat4, ground: impl Fn(Vec3) -> f32) {
        let old = self.cloth[1];
        self.cloth[0] = old;
        if dt <= 0. {
            return;
        }
        let from = std::mem::replace(&mut self.arm, arm);
        let still = arm.abs_diff_eq(from, 1e-5);
        self.still = if still { self.still + dt } else { 0. };
        self.moving = self.still < 1.2;
        if !self.moving {
            return;
        }
        let back = arm.inverse();
        let mut new: [Vec2; LOOP] = std::array::from_fn(|k| {
            let fall = (self.speed[k] - Vec3::Z * G * dt) * dt;
            let p = back.transform_point3(self.place(&from, old[k]) + fall);
            (p - self.middle).truncate()
        });
        // How the height over the ground changes across the arm.
        let up = Vec2::new(arm.x_axis.z, arm.y_axis.z);
        let centre = self.place(&arm, Vec2::ZERO);
        let floor = ground(centre) + 0.002 - centre.z;
        let links: [f32; LOOP] = std::array::from_fn(|k| self.round(k).distance(self.round(k + 1)));
        let mut touching = [false; LOOP];
        for _ in 0..16 {
            for (i, link) in links.into_iter().enumerate() {
                // It keeps its length and only folds over so sharply.
                for (step, low, high) in [(1, 0.95 * link, link), (2, 0.8 * link, f32::MAX)] {
                    let j = (i + step) % LOOP;
                    let d = new[j] - new[i];
                    let long = d.length().max(1e-6);
                    let fix = d * (0.5 * (long - long.clamp(low, high)) / long);
                    new[i] += fix;
                    new[j] -= fix;
                }
            }
            for (k, (p, touching)) in new.iter_mut().zip(&mut touching).enumerate() {
                // It goes all the way around the arm. However fast that moves,
                // no point gets past it to the other side.
                let d = way(k);
                let least = 0.3 * d.perp_dot(*p).abs() + 1e-4;
                *p += d * (least - p.dot(d)).max(0.);
                let deep = self.sunk(*p) + 0.0015;
                if deep > 0. {
                    *p += p.normalize_or(Vec2::X) * deep;
                    *touching = true;
                }
                let deep = floor - p.dot(up);
                if deep > 0. && up.length_squared() > 0.2 {
                    *p += up * (deep / up.length_squared());
                    *touching = true;
                }
            }
        }
        for k in 0..LOOP {
            let moved = |p: Vec2| (self.place(&arm, p) - self.place(&from, old[k])) / dt;
            let along = moved(old[k]);
            let drag = if touching[k] { 30. } else { 6. };
            self.speed[k] = along + (moved(new[k]) - along) * (-drag * dt).exp();
        }
        self.cloth[1] = new;
    }

    /// How far each row has gone, `t` of the way through the last step, for
    /// cloth that goes all the way. It only goes in and out, so that no part
    /// of it is ever inside the arm.
    pub fn shifts(&self, t: f32) -> [Vec3; AROUND] {
        let [a, b] = &self.cloth;
        let cloth: [Vec2; LOOP] = std::array::from_fn(|k| a[k].lerp(b[k], t));
        std::array::from_fn(|k| {
            let d = way(2 * k);
            // Where the loop crosses this direction.
            let far = (0..LOOP).filter_map(|i| {
                let [p, q] = [cloth[i], cloth[(i + 1) % LOOP]];
                let [u, v] = [d.perp_dot(p), d.perp_dot(q)];
                let cross = p.lerp(q, u / (u - v)).dot(d);
                ((u < 0.) != (v < 0.) && cross > 0.).then_some(cross)
            });
            // A fold that is flung out stops where it could hang at rest.
            let skin = self.wide[2 * k];
            let far = far.fold(skin, f32::max).min(skin + 4.2 * self.loose);
            ((far - skin - self.loose) * Self::SPAN * d).extend(0.)
        })
    }
}

/// Direction of a point of the loop.
fn way(k: usize) -> Vec2 {
    Vec2::from_angle(k as f32 / LOOP as f32 * std::f32::consts::TAU)
}

pub(super) struct Loose {
    weight: Weight,
    /// Where the centre is now, and how far the body has turned since.
    position: Vec3,
    turn: Quat,
    /// The same before the last step, and how long that took.
    before: (Vec3, Quat),
    span: f32,
    velocity: Vec3,
    spin: Vec3,
    /// Outline at the start, relative to the centre.
    points: Vec<Vec3>,
    /// The furthest of them from the centre.
    size: f32,
    /// Ankle, relative to the centre, and the way up from it to the knee.
    ankle: Option<[Vec3; 2]>,
    quiet: f32,
    pub resting: bool,
    /// What it leans against, and where that was when it came to rest.
    props: Vec<(usize, Bar)>,
}

impl Loose {
    /// Everything in world space at the moment the part came away.
    pub fn new(
        weight: Weight,
        points: &[Vec3],
        ankle: Option<[Vec3; 2]>,
        [velocity, spin]: [Vec3; 2],
    ) -> Self {
        // The furthest points in many directions stand for the whole outline.
        let mut picked = std::collections::BTreeSet::new();
        for k in 0..120 {
            let z = 1. - (2 * k + 1) as f32 / 120.;
            let (s, c) = (k as f32 * 2.399_963).sin_cos();
            let r = (1. - z * z).sqrt();
            let d = Vec3::new(r * c, r * s, z);
            let far =
                (0..points.len()).max_by(|&a, &b| points[a].dot(d).total_cmp(&points[b].dot(d)));
            picked.extend(far);
        }
        let points: Vec<Vec3> = picked
            .into_iter()
            .map(|i| points[i] - weight.centre)
            .collect();
        Self {
            position: weight.centre,
            size: points.iter().map(|p| p.length()).fold(0., f32::max),
            points,
            ankle: ankle.map(|[at, up]| [at - weight.centre, up]),
            props: vec![],
            before: (weight.centre, Quat::IDENTITY),
            span: 0.,
            weight,
            turn: Quat::IDENTITY,
            velocity,
            spin,
            quiet: 0.,
            resting: false,
        }
    }

    /// How far through the last step a moment is, `behind` seconds before its
    /// end.
    pub fn along(&self, behind: f32) -> f32 {
        if self.span > 0. {
            1. - (behind / self.span).clamp(0., 1.)
        } else {
            1.
        }
    }

    /// How it has moved since it came away, up to that moment.
    pub fn motion(&self, behind: f32) -> Mat4 {
        let t = self.along(behind);
        let turn = self.before.1.lerp(self.turn, t);
        let centre = self.before.0.lerp(self.position, t);
        Mat4::from_rotation_translation(turn, centre - turn * self.weight.centre)
    }

    /// `ground` gives height and upward normal below a point.
    pub fn advance(&mut self, dt: f32, ground: &impl Fn(Vec3) -> (f32, Vec3), bars: &[Bar]) {
        if dt <= 0. {
            return;
        }
        self.before = (self.position, self.turn);
        self.span = dt;
        // A foot that it lay against may step away.
        let still = |(i, was): &(usize, Bar)| {
            bars.get(*i)
                .is_some_and(|b| (0..2).all(|k| b.ends[k].distance(was.ends[k]) < 0.004))
        };
        if self.resting && self.props.iter().all(still) {
            return;
        }
        self.resting = false;
        let steps = (dt * HZ).ceil().clamp(1., 96.) as usize;
        let h = dt / steps as f32;
        for _ in 0..steps {
            self.step(h, ground, bars);
            if self.resting {
                break;
            }
        }
    }

    fn step(&mut self, h: f32, ground: &impl Fn(Vec3) -> (f32, Vec3), bars: &[Bar]) {
        let r = Mat3::from_quat(self.turn);
        let inverse = (r * self.weight.moment * r.transpose()).inverse();
        self.velocity.z -= G * h;
        let mut touching: Vec<(Vec3, Vec3, f32, f32)> = vec![];
        let mut below: Vec<(Vec3, Vec3)> = vec![];
        let mut deepest = 0f32;
        let near = |b: &Bar| b.gap(self.position).0 < self.size;
        let close: Vec<(usize, &Bar)> = bars.iter().enumerate().filter(|b| near(b.1)).collect();
        self.props.clear();
        let (mut aside, mut most, mut up) = (Vec3::ZERO, 0f32, Vec3::Z);
        for p in &self.points {
            let arm = r * *p;
            let at = self.position + arm;
            for &(i, bar) in &close {
                let (gap, normal) = bar.gap(at);
                if gap < 0.0005 {
                    touching.push((arm, normal, 0., 0.));
                    if self.props.last().is_none_or(|p| p.0 != i) {
                        self.props.push((i, *bar));
                    }
                    if -gap > most {
                        (aside, most) = (normal, -gap);
                    }
                }
            }
            // Skip the ground query for what is clearly above it.
            if at.z > self.position.z + 0.02 && self.points.len() > 24 {
                continue;
            }
            let (height, normal) = ground(at);
            let gap = (at.z - height) * normal.z;
            if gap < 0.0005 {
                deepest = deepest.max(-gap);
                up = normal;
                below.push((arm, normal));
            }
        }
        // An ankle with nothing to hold it turns freely, however flat the sole
        // lies. So the ground can only push along a line through it.
        let ankle = self.ankle.map(|a| a.map(|v| r * v));
        let stands = ankle.filter(|[_, shin]| shin.z > 0.5 && !below.is_empty());
        if let Some([at, _]) = stands {
            let lowest = below.iter().map(|b| b.0.z).fold(f32::MAX, f32::min);
            below = vec![(at.with_z(lowest), up)];
        }
        touching.extend(below.into_iter().map(|(arm, normal)| (arm, normal, 0., 0.)));
        for _ in 0..8 {
            for (arm, normal, pushed, rubbed) in &mut touching {
                let speed = self.velocity + self.spin.cross(*arm);
                let along = |axis: Vec3| {
                    let m = arm.cross(axis);
                    (1. / self.weight.mass + m.dot(inverse * m)).recip()
                };
                let closing = speed.dot(*normal);
                let bounce = if closing < -0.6 { BOUNCE } else { 0. };
                let push = (-(1. + bounce) * closing * along(*normal)).max(-*pushed);
                *pushed += push;
                self.velocity += *normal * (push / self.weight.mass);
                self.spin += inverse * arm.cross(*normal * push);
                let speed = self.velocity + self.spin.cross(*arm);
                let slide = speed.reject_from_normalized(*normal);
                let rate = slide.length();
                if rate > 1e-5 {
                    let axis = slide / rate;
                    let most = (FRICTION * *pushed - *rubbed).max(0.);
                    let rub = (rate * along(axis)).min(most);
                    *rubbed += rub;
                    self.velocity -= axis * (rub / self.weight.mass);
                    self.spin -= inverse * arm.cross(axis * rub);
                }
            }
        }
        if !touching.is_empty() {
            // Soft parts give way, so rolling dies down quickly.
            if stands.is_none() {
                self.spin *= (-9. * h).exp();
                self.velocity *= (-0.8 * h).exp();
            }
            self.position += up * ((deepest - 0.0008).max(0.) * 0.2);
            self.position += aside * ((most - 0.002).max(0.) * 0.1);
        }
        self.position += self.velocity * h;
        self.turn = (Quat::from_scaled_axis(self.spin * h) * self.turn).normalize();
        let slow = self.velocity.length() < 0.05 && self.spin.length() < 0.5;
        if !touching.is_empty() && slow && stands.is_none() {
            self.quiet += h;
            self.resting = self.quiet > 0.25;
        } else {
            self.quiet = 0.;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn block(size: Vec3) -> Vec<[Vec3; 3]> {
        let c = |k: usize| {
            Vec3::new((k & 1) as f32, ((k >> 1) & 1) as f32, (k >> 2) as f32) * size - size * 0.5
        };
        [
            [0, 2, 1],
            [1, 2, 3],
            [4, 5, 6],
            [5, 7, 6],
            [0, 1, 4],
            [1, 5, 4],
            [2, 6, 3],
            [3, 6, 7],
            [0, 4, 2],
            [2, 4, 6],
            [1, 3, 5],
            [3, 7, 5],
        ]
        .map(|f| f.map(c))
        .to_vec()
    }

    #[test]
    fn weight_of_a_block_matches_the_textbook() {
        let size = Vec3::new(0.08, 0.05, 0.2);
        let at = Vec3::new(0.3, -0.1, 0.9);
        let faces = block(size).into_iter().map(|f| f.map(|p| p + at));
        let w = Weight::solid(faces, at + 0.02, 1000.);
        assert!((w.mass - 0.8).abs() < 1e-3 && w.centre.distance(at) < 1e-4);
        let expected = 0.8 / 12. * (size.y * size.y + size.z * size.z);
        assert!((w.moment.x_axis.x / expected - 1.).abs() < 1e-3);
        assert!(w.moment.x_axis.y.abs() < 1e-6);
    }

    #[test]
    fn a_pile_of_discs_weighs_as_much_as_the_limb() {
        let size = Vec3::new(0.09, 0.07, 0.48);
        let ends = [Vec3::NEG_Z, Vec3::Z].map(|z| Mat4::from_translation(z * 0.12));
        let half = block(size * Vec3::new(1., 1., 0.5));
        let place = |m: &Mat4| {
            half.iter()
                .map(|f| f.map(|p| m.transform_point3(p)))
                .collect::<Vec<_>>()
        };
        let faces = ends.iter().flat_map(place);
        let whole = Weight::solid(faces, Vec3::ZERO, 1060.);
        let layers = (0..480).flat_map(|k| {
            let z = -0.2395 + 0.001 * k as f32;
            [-0.5, 0.5].map(|s| (size * s).with_z(z))
        });
        let discs = whole.discs(layers);
        assert_eq!(discs.len(), 40);
        let sum = discs.into_iter().reduce(Weight::with).unwrap();
        assert!((sum.mass / whole.mass - 1.).abs() < 1e-3);
        assert!(sum.centre.distance(whole.centre) < 1e-3);
        assert!((sum.moment.x_axis.x / whole.moment.x_axis.x - 1.).abs() < 0.03);
    }

    #[test]
    fn a_loose_sleeve_lies_down_on_its_arm() {
        const START: f32 = 0.045;
        let dt = 1. / 120.;
        let run = |arm: Mat4| {
            let middle = Vec3::new(0.26, 0., 0.9);
            let mut s = Sleeve::new(60, 7, middle, [0.027; LOOP], 0.018);
            s.start(arm, |_| Vec3::ZERO);
            let mut time = 0.;
            while s.moving && time < 5. {
                s.advance(dt, arm, |_| 0.);
                time += dt;
            }
            assert!(time < 2., "still moving after {time} s");
            // In the world, from the middle of the arm.
            let loop_ = s.cloth[1].map(|p| arm.transform_vector3(p.extend(0.)));
            let long = |c: [Vec2; LOOP]| -> f32 {
                (0..LOOP).map(|k| c[k].distance(c[(k + 1) % LOOP])).sum()
            };
            let whole = long(std::array::from_fn(|k| s.round(k)));
            let ratio = long(s.cloth[1]) / whole;
            assert!((0.9..1.03).contains(&ratio), "stretched to {ratio}");
            assert_eq!(s.cloth[0], s.cloth[1]);
            for (k, shift) in s.shifts(1.).into_iter().enumerate() {
                // Cloth with the usual slack goes half as far as the row.
                let end = s.round(2 * k) + shift.truncate() / Sleeve::SPAN;
                assert!(s.sunk(end) < 1e-5 && end.distance(s.round(2 * k)) < 0.05);
            }
            loop_
        };
        let most = |c: &[Vec3; LOOP], d: Vec3| c.iter().map(|p| p.dot(d)).fold(f32::MIN, f32::max);
        for turn in [0f32, 0.3, 1.1, 2.9] {
            // The forearm lies flat, on any side.
            let turn = Quat::from_rotation_arc(Vec3::Z, Vec3::Y) * Quat::from_rotation_z(turn);
            let lay = |height: f32| {
                let middle = turn * Vec3::new(0.26, 0., 0.9);
                run(Mat4::from_rotation_translation(
                    turn,
                    Vec3::Z * height - middle,
                ))
            };
            let ground = lay(0.030);
            assert!(most(&ground, Vec3::Z) < 0.033, "stands off the arm");
            assert!(most(&ground, Vec3::NEG_Z) < 0.030, "below the ground");
            let wide = most(&ground, Vec3::X) + most(&ground, Vec3::NEG_X);
            assert!(wide > 2. * START + 0.004, "does not spread");
            let air = lay(1.);
            assert!(most(&air, Vec3::Z) < 0.033);
            assert!(most(&air, Vec3::NEG_Z) > START + 0.010, "does not hang");
        }
        // An arm that stands upright leaves the cloth where it was.
        let upright = run(Mat4::from_translation(Vec3::Z * 0.2));
        assert!(most(&upright, Vec3::X) > START - 0.004);
    }

    #[test]
    fn a_sleeve_stays_around_a_tumbling_arm() {
        let middle = Vec3::new(0.26, 0., 0.9);
        let dt = 1. / 60.;
        for seed in 0..200 {
            let random = |salt| {
                let cell = glam::IVec3::new(seed, 5, 1);
                super::super::look::random(cell, salt) - 0.5
            };
            let place = |turn: Quat, at| Mat4::from_rotation_translation(turn, at - turn * middle);
            let mut turn = Quat::from_rotation_x(3. * random(0));
            let mut at = Vec3::Z * 1.1;
            let mut speed = 4. * Vec3::new(random(1), random(2), random(3));
            let mut spin = 30. * Vec3::new(random(4), random(5), random(6));
            let mut s = Sleeve::new(60, 7, middle, [0.027; LOOP], 0.010);
            s.start(place(turn, at), |_| speed);
            for step in 0..150 {
                speed.z -= G * dt;
                at += speed * dt;
                if at.z < 0.03 {
                    at.z = 0.03;
                    speed *= Vec3::new(0.5, 0.5, -0.3);
                    spin *= -0.4;
                }
                turn = (Quat::from_scaled_axis(spin * dt) * turn).normalize();
                s.advance(dt, place(turn, at), |_| 0.);
                let angle = |k: usize| {
                    let [a, b] = [s.cloth[1][k], s.cloth[1][(k + 1) % LOOP]];
                    a.perp_dot(b).atan2(a.dot(b))
                };
                let around: f32 = (0..LOOP).map(angle).sum();
                assert!(
                    (around - std::f32::consts::TAU).abs() < 0.01,
                    "{seed}: off the arm after step {step}"
                );
                let far = s.shifts(1.).map(|v| v.length() / Sleeve::SPAN);
                assert!(far.iter().all(|d| *d < 0.033), "{seed}, {step}: {far:?}");
            }
        }
    }

    #[test]
    fn a_dropped_part_comes_to_rest_on_the_ground() {
        let faces = block(Vec3::new(0.09, 0.04, 0.19));
        let lift = Vec3::new(0., 0., 1.05);
        let w = Weight::solid(faces.iter().map(|f| f.map(|p| p + lift)), lift, 1060.);
        let points: Vec<Vec3> = faces.iter().flatten().map(|p| *p + lift).collect();
        let motion = [Vec3::new(0.8, 0.3, 0.2), Vec3::new(4., 2., 1.)];
        let mut body = Loose::new(w, &points, None, motion);
        let ground = |p: Vec3| (0.02 * p.x, Vec3::new(-0.02, 0., 1.).normalize());
        let mut time = 0.;
        while !body.resting && time < 6. {
            body.advance(1. / 60., &ground, &[]);
            time += 1. / 60.;
        }
        assert!(body.resting, "still moving after {time} s");
        let motion = body.motion(0.);
        let low = points
            .iter()
            .map(|p| motion.transform_point3(*p))
            .map(|p| p.z - 0.02 * p.x)
            .fold(f32::MAX, f32::min);
        assert!((-0.003..0.003).contains(&low), "lowest point {low}");
    }

    #[test]
    fn a_part_does_not_come_to_rest_inside_a_boot() {
        let faces = block(Vec3::new(0.09, 0.04, 0.19));
        let lift = Vec3::new(0.01, -0.05, 0.9);
        let w = Weight::solid(faces.iter().map(|f| f.map(|p| p + lift)), lift, 1060.);
        let points: Vec<Vec3> = faces.iter().flatten().map(|p| *p + lift).collect();
        let mut body = Loose::new(w, &points, None, [Vec3::ZERO, Vec3::new(1., 2., 0.)]);
        let ground = |_: Vec3| (0., Vec3::Z);
        let mut foot = Bar {
            ends: [Vec3::new(0., 0.045, 0.045), Vec3::new(0., -0.115, 0.035)],
            thick: 0.046,
        };
        let settle = |body: &mut Loose, foot: Bar| {
            let mut time = 0.;
            while (time < 0.1 || !body.resting) && time < 6. {
                body.advance(1. / 60., &ground, &[foot]);
                time += 1. / 60.;
            }
            assert!(body.resting, "still moving after {time} s");
        };
        settle(&mut body, foot);
        let place = |body: &Loose| -> Vec<Vec3> {
            let motion = body.motion(0.);
            points.iter().map(|p| motion.transform_point3(*p)).collect()
        };
        let gaps = place(&body).into_iter().map(|p| foot.gap(p).0);
        let gap = gaps.fold(f32::MAX, f32::min);
        assert!(gap > -0.006, "{gap}");
        // It falls down once the foot is gone.
        foot.ends = foot.ends.map(|p| p + Vec3::Y);
        settle(&mut body, foot);
        let low = place(&body)
            .into_iter()
            .map(|p| p.z)
            .fold(f32::MAX, f32::min);
        assert!((-0.003..0.003).contains(&low), "lowest point {low}");
    }

    #[test]
    fn a_leg_does_not_stay_on_its_foot() {
        let shin = block(Vec3::new(0.08, 0.09, 0.26));
        let foot = block(Vec3::new(0.09, 0.25, 0.06));
        let shin = shin.into_iter().map(|f| f.map(|p| p + Vec3::Z * 0.19));
        let sole = Vec3::new(0., -0.06, 0.03);
        let foot = foot.into_iter().map(|f| f.map(|p| p + sole));
        let faces: Vec<[Vec3; 3]> = shin.chain(foot).collect();
        let w = Weight::solid(faces.iter().copied(), Vec3::Z * 0.1, 1060.);
        let points: Vec<Vec3> = faces.concat();
        let ground = |_: Vec3| (0., Vec3::Z);
        let ankle = [Vec3::Z * 0.08, Vec3::Z];
        let mut body = Loose::new(w, &points, Some(ankle), [Vec3::X * 0.1, Vec3::ZERO]);
        let up = |body: &Loose| body.motion(0.).transform_vector3(Vec3::Z).z;
        let (mut time, mut fell) = (0., 0.);
        while !body.resting && time < 6. {
            body.advance(1. / 60., &ground, &[]);
            time += 1. / 60.;
            if up(&body) > 0.5 {
                fell = time;
            }
        }
        assert!(
            body.resting && fell < 1.2,
            "fell in {fell} s, rests at {time} s"
        );
        assert!(up(&body) < 0.5);
        let motion = body.motion(0.);
        let low = points.iter().map(|p| motion.transform_point3(*p).z);
        let low = low.fold(f32::MAX, f32::min);
        assert!((-0.003..0.003).contains(&low), "lowest point {low}");
    }

    #[test]
    fn a_pose_between_two_steps_lies_between_them() {
        let faces = block(Vec3::new(0.09, 0.04, 0.19));
        // Far from the origin, as anywhere in the Village.
        let at = Vec3::new(41., -28., 1.4);
        let w = Weight::solid(faces.iter().map(|f| f.map(|p| p + at)), at, 1060.);
        let points: Vec<Vec3> = faces.iter().flatten().map(|p| *p + at).collect();
        let mut body = Loose::new(w, &points, None, [Vec3::X, Vec3::new(3., 9., 1.)]);
        let ground = |_: Vec3| (0., Vec3::Z);
        const STEP: f32 = 1. / 120.;
        body.advance(STEP, &ground, &[]);
        let old = body.motion(0.);
        body.advance(STEP, &ground, &[]);
        let corner = points[0];
        let place = |m: Mat4| m.transform_point3(corner);
        assert!(place(body.motion(STEP)).distance(place(old)) < 5e-5);
        let half = place(body.motion(0.5 * STEP));
        let middle = (place(old) + place(body.motion(0.))) * 0.5;
        assert!(half.distance(middle) < 2e-4, "{half} {middle}");
    }
}
