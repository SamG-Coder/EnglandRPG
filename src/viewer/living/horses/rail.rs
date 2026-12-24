//! The rail outside Monk Bar where somebody who comes to York can tie his horse
//! up. It stands across the edge of the road, so that a horse on each side of
//! it leaves the way free.
use super::*;
use glam::{Mat4, Quat};

/// The model that tools/blender/tie_rail.py makes. Its origin lies on the
/// ground below the middle, and the pole goes along X.
pub(super) const MODEL: &str = "tie-rail";
/// Where its middle is, and which way it goes from the edge of the road. C
const PLACE: Vec2 = Vec2::new(19.75, 34.2);
const ALONG: Vec2 = Vec2::new(0.73, -0.684);
/// Half of its length and of its breadth on the ground, and how high the rope
/// goes round the pole, a hand to each side of the middle.
const COVERS: Vec2 = Vec2::new(0.86, 0.09);
const HIGH: f32 = 0.99;
const ASIDE: f32 = 0.16;

pub(super) struct Rail {
    pub pose: Mat4,
    pub rings: [Vec3; 2],
}

impl Rail {
    /// Only York has one, for the village has le Stable. Nobody walks through
    /// it.
    pub fn at(place: Place, floor: &mut Footing) -> Option<Self> {
        if place != Place::York {
            return None;
        }
        let along = ALONG.normalize();
        floor.moving.push(Obstacle {
            centre: PLACE,
            along,
            half: COVERS,
        });
        let ground = |p: Vec2| p.extend(floor.ground_height(p));
        let ends = [-1., 1.].map(|side| ground(PLACE + side * COVERS.x * along));
        let lies = (ends[1] - ends[0]).normalize();
        let turn = Quat::from_rotation_z(along.to_angle());
        let turn = Quat::from_rotation_arc(turn * Vec3::X, lies) * turn;
        let middle = 0.5 * (ends[0] + ends[1]);
        Some(Self {
            pose: Mat4::from_rotation_translation(turn, middle),
            rings: [-ASIDE, ASIDE].map(|x| middle + turn * Vec3::new(x, 0., HIGH)),
        })
    }
}
