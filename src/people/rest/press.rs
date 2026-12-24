//! A seat presses the flesh above it flat, and the clothes with it. The
//! joints alone would carry his buttocks right through the wood.
//! articulate.comp moves every point after the joints have placed it.
use crate::people::{cloth::Saddle, ramp};
use glam::{Vec2, Vec3};

/// Where the flesh is free again: from the front edge of the seat on, in
/// metres, and near his knees, as shares of the way to them.
const EDGE: f32 = 0.15;
const KNEE: [f32; 2] = [0.8, 1.1];
/// How far his thighs fall for every metre ahead until the seat below them
/// counts for nothing.
const STEEP: [f32; 2] = [0.5, 0.8];
/// The line along his bones bends at the hips within this length.
const BEND: f32 = 0.05;
/// The least room between bones and seat.
const LEAST: f32 = 0.02;

/// The top of a seat in the frame of the actor, where his feet are at the
/// origin.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Top {
    pub height: f32,
    /// Which way its front looks, and how far out that way it ends.
    pub front: Vec2,
    pub edge: f32,
}

/// What is below him while he does not stand.
#[derive(Clone, Copy, Debug)]
pub(crate) enum Press {
    Flat(Flat),
    /// His clothes find their own way over a saddle, see cloth/saddle.rs.
    Saddle(Saddle),
}

impl Press {
    /// For the shader, as if they were two joints.
    pub(crate) fn rows(self) -> Option<[[[f32; 4]; 2]; 2]> {
        match self {
            Self::Flat(seat) => Some(seat.rows()),
            Self::Saddle(_) => None,
        }
    }
}

#[derive(Clone, Copy, Debug)]
pub(crate) struct Flat {
    top: Top,
    /// Middle between his hip joints, and the way from there to his knees as
    /// it is seen from above.
    hip: Vec3,
    ahead: Vec2,
    /// How much his thighs rise for every metre ahead. Behind the hips the
    /// line stays level.
    rise: f32,
    /// How much of this holds, and where on the way to his knees it ends.
    share: f32,
    ends: [f32; 2],
}

impl Flat {
    /// None as long as his thighs are too steep to sit.
    pub(super) fn new(hip: Vec3, knee: Vec3, top: Top) -> Option<Self> {
        let way = knee - hip;
        let far = way.truncate().length();
        let rise = way.z / far.max(1e-3);
        let share = 1. - ramp(STEEP[0], STEEP[1], -rise);
        (share > 0. && far > 1e-3).then(|| Self {
            top,
            hip,
            ahead: way.truncate() / far,
            rise,
            share,
            ends: KNEE.map(|k| k * far),
        })
    }

    fn rows(self) -> [[[f32; 4]; 2]; 2] {
        let Top {
            height,
            front,
            edge,
        } = self.top;
        let [from, to] = self.ends;
        [
            [
                self.hip.extend(height).to_array(),
                [self.ahead.x, self.ahead.y, self.rise, self.share],
            ],
            [
                [front.x, front.y, edge, EDGE],
                [from, to, BEND * BEND, LEAST],
            ],
        ]
    }

    /// Where a point of his skin or his clothes really is.
    #[cfg(test)]
    pub(crate) fn point(&self, p: Vec3) -> Vec3 {
        let x = (p - self.hip).truncate().dot(self.ahead);
        let bones = self.hip.z + 0.5 * self.rise * (x + x.hypot(BEND));
        let deep = bones - p.z;
        if deep <= 0. {
            return p;
        }
        let room = (bones - self.top.height).max(LEAST);
        let less = (1. + (deep / room).powi(6)).powf(-1. / 6.);
        let over = p.truncate().dot(self.top.front) - self.top.edge;
        let free = ramp(0., EDGE, over);
        let knee = ramp(self.ends[0], self.ends[1], x);
        let share = self.share * (1. - free) * (1. - knee);
        p + Vec3::Z * (share * deep * (1. - less))
    }
}
