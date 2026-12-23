//! Eight numbers at a time. The compiler turns these short loops into the
//! vector instructions of the target it compiles the caller for.
use glam::{Vec3, Vec4};
use std::ops::{Add, Div, Mul, Sub};

pub(super) const WIDE: usize = 8;

#[derive(Clone, Copy)]
#[repr(align(32))]
pub(super) struct Lane(pub [f32; WIDE]);

macro_rules! each {
    ($name:ident, $call:ident, $op:tt) => {
        impl $name for Lane {
            type Output = Self;
            #[inline(always)]
            fn $call(mut self, b: Self) -> Self {
                for i in 0..WIDE {
                    self.0[i] $op b.0[i];
                }
                self
            }
        }
    };
}
each!(Add, add, +=);
each!(Sub, sub, -=);
each!(Mul, mul, *=);
each!(Div, div, /=);

impl Lane {
    #[inline(always)]
    pub fn all(v: f32) -> Self {
        Self([v; WIDE])
    }

    #[inline(always)]
    pub fn load(from: &[f32], i: usize) -> Self {
        Self(from[i..i + WIDE].try_into().unwrap())
    }

    #[inline(always)]
    pub fn store(self, to: &mut [f32], i: usize) {
        to[i..i + WIDE].copy_from_slice(&self.0);
    }

    #[inline(always)]
    pub fn max(mut self, b: Self) -> Self {
        for i in 0..WIDE {
            self.0[i] = if self.0[i] > b.0[i] {
                self.0[i]
            } else {
                b.0[i]
            };
        }
        self
    }

    #[inline(always)]
    pub fn min(mut self, b: Self) -> Self {
        for i in 0..WIDE {
            self.0[i] = if self.0[i] < b.0[i] {
                self.0[i]
            } else {
                b.0[i]
            };
        }
        self
    }

    #[inline(always)]
    pub fn sqrt(mut self) -> Self {
        for i in 0..WIDE {
            self.0[i] = self.0[i].sqrt();
        }
        self
    }

    /// `yes` where this is below `limit`, otherwise `no`.
    #[inline(always)]
    pub fn below(self, limit: Self, yes: Self, no: Self) -> Self {
        let mut out = no;
        for i in 0..WIDE {
            out.0[i] = if self.0[i] < limit.0[i] {
                yes.0[i]
            } else {
                no.0[i]
            };
        }
        out
    }

    /// One in so many of the first numbers and zero in the others.
    #[inline(always)]
    pub fn first(count: usize) -> Self {
        let mut out = [0.; WIDE];
        for (i, v) in out.iter_mut().enumerate() {
            *v = f32::from(i < count);
        }
        Self(out)
    }

    #[inline(always)]
    pub fn largest(self) -> f32 {
        self.0.into_iter().fold(f32::NEG_INFINITY, f32::max)
    }

    /// The last numbers of one lane, followed by the first of the next.
    #[inline(always)]
    pub fn follow<const N: usize>(self, next: Self) -> Self {
        let mut out = next;
        for i in 0..WIDE {
            out.0[i] = if i < N {
                self.0[WIDE - N + i]
            } else {
                next.0[i - N]
            };
        }
        out
    }
}

macro_rules! mix {
    ($a:ident $b:ident; $($name:ident: $($from:ident $i:literal)*;)*) => {
        $(
            #[inline(always)]
            fn $name($a: Lane, $b: Lane) -> Lane {
                Lane([$($from.0[$i]),*])
            }
        )*
    };
}
// Each of these is a single instruction.
mix! {
    a b;
    low: a 0 b 0 a 1 b 1 a 4 b 4 a 5 b 5;
    high: a 2 b 2 a 3 b 3 a 6 b 6 a 7 b 7;
    front: a 0 a 1 b 0 b 1 a 4 a 5 b 4 b 5;
    back: a 2 a 3 b 2 b 3 a 6 a 7 b 6 b 7;
    first: a 0 a 1 a 2 a 3 b 0 b 1 b 2 b 3;
    last: a 4 a 5 a 6 a 7 b 4 b 5 b 6 b 7;
}

/// Eight rows of eight numbers as columns.
#[inline(always)]
pub(super) fn columns(r: [Lane; WIDE]) -> [Lane; WIDE] {
    let half = |r: [Lane; 4]| {
        let (a, b) = (low(r[0], r[1]), high(r[0], r[1]));
        let (c, d) = (low(r[2], r[3]), high(r[2], r[3]));
        [front(a, c), back(a, c), front(b, d), back(b, d)]
    };
    let (a, b) = (
        half([r[0], r[1], r[2], r[3]]),
        half([r[4], r[5], r[6], r[7]]),
    );
    [
        first(a[0], b[0]),
        first(a[1], b[1]),
        first(a[2], b[2]),
        first(a[3], b[3]),
        last(a[0], b[0]),
        last(a[1], b[1]),
        last(a[2], b[2]),
        last(a[3], b[3]),
    ]
}

/// Eight points in a row as one lane for each axis.
#[inline(always)]
pub(super) fn gather(from: &[Vec4], i: usize) -> Points {
    let from: &[f32] = bytemuck::cast_slice(&from[i..i + WIDE]);
    let [a, b, c, d] = [0, 1, 2, 3].map(|k| Lane::load(from, k * WIDE));
    let (p, q) = (first(a, c), last(a, c));
    let (r, s) = (first(b, d), last(b, d));
    let (xy, more) = (low(p, q), low(r, s));
    Points {
        x: front(xy, more),
        y: back(xy, more),
        z: front(high(p, q), high(r, s)),
    }
}

/// And back.
#[inline(always)]
pub(super) fn scatter(to: &mut [Vec4], i: usize, p: Points) {
    let zero = Lane::all(0.);
    let to: &mut [f32] = bytemuck::cast_slice_mut(&mut to[i..i + WIDE]);
    let (xz, more) = (low(p.x, p.z), high(p.x, p.z));
    let (y, last_y) = (low(p.y, zero), high(p.y, zero));
    let (a, b) = (low(xz, y), high(xz, y));
    let (c, d) = (low(more, last_y), high(more, last_y));
    first(a, b).store(to, 0);
    first(c, d).store(to, WIDE);
    last(a, b).store(to, 2 * WIDE);
    last(c, d).store(to, 3 * WIDE);
}

/// Eight points or directions.
#[derive(Clone, Copy)]
pub(super) struct Points {
    pub x: Lane,
    pub y: Lane,
    pub z: Lane,
}

impl Add for Points {
    type Output = Self;
    #[inline(always)]
    fn add(self, b: Self) -> Self {
        Self {
            x: self.x + b.x,
            y: self.y + b.y,
            z: self.z + b.z,
        }
    }
}

impl Sub for Points {
    type Output = Self;
    #[inline(always)]
    fn sub(self, b: Self) -> Self {
        Self {
            x: self.x - b.x,
            y: self.y - b.y,
            z: self.z - b.z,
        }
    }
}

impl Mul<Lane> for Points {
    type Output = Self;
    #[inline(always)]
    fn mul(self, b: Lane) -> Self {
        Self {
            x: self.x * b,
            y: self.y * b,
            z: self.z * b,
        }
    }
}

impl Points {
    #[inline(always)]
    pub fn all(v: Vec3) -> Self {
        Self {
            x: Lane::all(v.x),
            y: Lane::all(v.y),
            z: Lane::all(v.z),
        }
    }

    #[inline(always)]
    pub fn dot(self, b: Self) -> Lane {
        self.x * b.x + self.y * b.y + self.z * b.z
    }

    #[inline(always)]
    pub fn cross(self, b: Self) -> Self {
        Self {
            x: self.y * b.z - self.z * b.y,
            y: self.z * b.x - self.x * b.z,
            z: self.x * b.y - self.y * b.x,
        }
    }

    #[inline(always)]
    pub fn length(self) -> Lane {
        (self.dot(self) + Lane::all(1e-12)).sqrt()
    }

    #[inline(always)]
    pub fn sum(self) -> Vec3 {
        Vec3::from([self.x, self.y, self.z].map(|v| v.0.into_iter().sum::<f32>()))
    }

    #[inline(always)]
    pub fn follow<const N: usize>(self, next: Self) -> Self {
        Self {
            x: self.x.follow::<N>(next.x),
            y: self.y.follow::<N>(next.y),
            z: self.z.follow::<N>(next.z),
        }
    }
}

/// Eight rotations as quaternions.
#[derive(Clone, Copy)]
pub(super) struct Turns {
    pub v: Points,
    pub w: Lane,
}

impl Turns {
    #[inline(always)]
    pub fn rotate(self, p: Points) -> Points {
        let t = self.v.cross(p) * Lane::all(2.);
        p + t * self.w + self.v.cross(t)
    }

    #[inline(always)]
    pub fn undo(self) -> Self {
        Self {
            v: self.v * Lane::all(-1.),
            w: self.w,
        }
    }

    /// First `b`, then this.
    #[inline(always)]
    pub fn after(self, b: Self) -> Self {
        Self {
            v: b.v * self.w + self.v * b.w + self.v.cross(b.v),
            w: self.w * b.w - self.v.dot(b.v),
        }
    }

    #[inline(always)]
    pub fn unit(self) -> Self {
        let size = (self.v.dot(self.v) + self.w * self.w + Lane::all(1e-12)).sqrt();
        let scale = Lane::all(1.) / size;
        Self {
            v: self.v * scale,
            w: self.w * scale,
        }
    }
}

/// One vector for every slot of the cloth, one axis after another.
#[derive(Clone, Debug, PartialEq)]
pub(super) struct Field {
    pub x: Vec<f32>,
    pub y: Vec<f32>,
    pub z: Vec<f32>,
}

impl Field {
    pub fn new(n: usize) -> Self {
        Self {
            x: vec![0.; n],
            y: vec![0.; n],
            z: vec![0.; n],
        }
    }

    #[inline(always)]
    pub fn load(&self, i: usize) -> Points {
        Points {
            x: Lane::load(&self.x, i),
            y: Lane::load(&self.y, i),
            z: Lane::load(&self.z, i),
        }
    }

    #[inline(always)]
    pub fn store(&mut self, i: usize, p: Points) {
        p.x.store(&mut self.x, i);
        p.y.store(&mut self.y, i);
        p.z.store(&mut self.z, i);
    }

    #[inline(always)]
    pub fn get(&self, i: usize) -> Vec3 {
        Vec3::new(self.x[i], self.y[i], self.z[i])
    }

    #[inline(always)]
    pub fn set(&mut self, i: usize, p: Vec3) {
        self.x[i] = p.x;
        self.y[i] = p.y;
        self.z[i] = p.z;
    }

    pub fn copy(&mut self, from: &Self) {
        self.x.copy_from_slice(&from.x);
        self.y.copy_from_slice(&from.y);
        self.z.copy_from_slice(&from.z);
    }

    pub fn clear(&mut self) {
        self.x.fill(0.);
        self.y.fill(0.);
        self.z.fill(0.);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn numbers_keep_their_order_when_rows_turn_into_columns() {
        let rows: [[f32; 8]; 8] =
            std::array::from_fn(|r| std::array::from_fn(|c| (10 * r + c) as f32));
        for (c, column) in columns(rows.map(Lane)).into_iter().enumerate() {
            assert_eq!(column.0, rows.map(|r| r[c]));
        }
        let points: Vec<Vec4> = (0..16)
            .map(|i| Vec4::new(i as f32, i as f32 + 0.25, i as f32 + 0.5, 0.))
            .collect();
        let p = gather(&points, 8);
        for l in 0..WIDE {
            assert_eq!(
                [p.x.0[l], p.y.0[l], p.z.0[l]],
                points[8 + l].to_array()[..3]
            );
        }
        let mut back = vec![Vec4::ONE; 16];
        scatter(&mut back, 8, p);
        assert_eq!(back[..8], [Vec4::ONE; 8]);
        assert_eq!(back[8..], points[8..]);
        assert_eq!(Lane::first(3).0, [1., 1., 1., 0., 0., 0., 0., 0.]);
        let (a, b) = (Lane(rows[1]), Lane(rows[2]));
        assert_eq!(a.follow::<1>(b).0, [17., 20., 21., 22., 23., 24., 25., 26.]);
        assert_eq!(a.follow::<4>(b).0, [14., 15., 16., 17., 20., 21., 22., 23.]);
    }
}
