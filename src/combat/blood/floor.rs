//! What blood falls on: the ground, and a block of wood that stands there.
use crate::{combat::Wood, footing::Footing};
use glam::{Vec2, Vec3};

/// How much of it an old block takes in, against bare earth. The end of the
/// grain drinks a little.
const OAK: f32 = 0.14;

#[derive(Clone)]
pub(super) struct Floor {
    pub ground: Footing,
    pub wood: Option<Wood>,
}

impl From<Footing> for Floor {
    fn from(ground: Footing) -> Self {
        Self { ground, wood: None }
    }
}

impl Floor {
    fn top(&self, p: Vec2) -> Option<f32> {
        self.wood.as_ref().and_then(|wood| wood.top(p))
    }

    pub fn ground_height(&self, p: Vec2) -> f32 {
        self.top(p).unwrap_or_else(|| self.ground.ground_height(p))
    }

    pub fn earthen(&self, p: Vec2) -> f32 {
        self.top(p).map_or_else(|| self.ground.earthen(p), |_| OAK)
    }

    pub fn solid_distance(&self, from: Vec3, to: Vec3, radius: f32) -> f32 {
        self.ground.solid_distance(from, to, radius)
    }
}
