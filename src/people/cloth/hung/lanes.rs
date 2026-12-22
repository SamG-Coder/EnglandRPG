//! Eight numbers at a time. The compiler turns these short loops into the
//! vector instructions of the target it compiles the caller for.
use glam::Vec3;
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
                    self.0[i] = self.0[i] $op b.0[i];
                }
                self
            }
        }
    };
}
each!(Add, add, +);
each!(Sub, sub, -);
each!(Mul, mul, *);
each!(Div, div, /);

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

    #[inline(always)]
    pub fn largest(self) -> f32 {
        self.0.into_iter().fold(f32::NEG_INFINITY, f32::max)
    }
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
#[derive(Clone)]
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
