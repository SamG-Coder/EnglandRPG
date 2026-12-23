//! Walls, as somebody minds them who carries fire. A flame inside of one would
//! light nothing.
use crate::site::Interior;
use glam::{Vec2, Vec3};

/// How thick the walls of a house are, outwards from its room. A wall that
/// stands in a room is thinner and longer than any chest or bench.
const THICK: f32 = 0.32;
const SCREEN: [f32; 2] = [0.2, 0.8];

#[derive(Default)]
pub(super) struct Walls {
    rooms: Vec<Interior>,
    /// Two corners of every wall that stands in a room.
    screens: Vec<[Vec2; 2]>,
}

impl Walls {
    /// `solids` are two corners of everything that never moves.
    pub fn new(rooms: Vec<Interior>, solids: impl Iterator<Item = [Vec2; 2]>) -> Self {
        let mut it = Self {
            rooms,
            screens: vec![],
        };
        let screen = |[a, b]: &[Vec2; 2]| {
            let size = *b - *a;
            let middle = (*a + *b) / 2.;
            size.min_element() < SCREEN[0]
                && size.max_element() > SCREEN[1]
                && it.rooms.iter().any(|room| depth(room, middle) > 0.)
        };
        it.screens = solids.filter(screen).collect();
        it
    }

    pub fn roofed(&self, at: Vec3) -> bool {
        self.rooms.iter().any(|room| room.margin(at) > 0.)
    }

    /// Whether something so wide would touch a wall there. Doors are free.
    pub fn touch(&self, at: Vec3, wide: f32) -> bool {
        let flat = at.truncate();
        if (self.screens.iter()).any(|[a, b]| flat.distance(flat.clamp(*a, *b)) < wide) {
            return true;
        }
        // Two rooms may be open towards each other.
        let free = (self.rooms.iter()).any(|room| depth(room, flat) > wide);
        let near = |room: &&Interior| depth(room, flat) > -THICK - wide;
        !free && (self.rooms.iter().filter(near)).any(|room| !through(room, at, wide))
    }
}

/// How far this place is inside of a room, as seen from above.
fn depth(room: &Interior, at: Vec2) -> f32 {
    room.margin(at.extend(room.center[2]))
}

/// Whether it is in a door or a window of this room, with room on all sides.
fn through(room: &Interior, at: Vec3, wide: f32) -> bool {
    room.openings.iter().any(|&[x, y, z, dx, dy, high]| {
        let (way, edge) = (at - Vec3::new(x, y, z), Vec2::new(dx, dy));
        let along = way.truncate().dot(edge.normalize()).abs();
        let across = way.truncate().perp_dot(edge.normalize()).abs();
        along < edge.length() - wide && across < THICK + wide && way.z.abs() < high - wide
    })
}

/// A room of six by four metres around this place, with a door in the middle
/// of its south wall and a screen beside the door.
#[cfg(test)]
pub(super) fn house(x: f32, y: f32) -> Walls {
    let room = Interior {
        center: [x, y, 1.7],
        half: [3., 2., 2.1],
        angle: 0.,
        stops: 2.,
        ends: [0.; 2],
        openings: vec![[x, y - 2.13, 1.015, 0.55, 0., 1.015]],
    };
    let screen = [[0.525, -2.04], [0.675, -0.75]];
    let chest = [[-2., 1.], [-1., 1.5]];
    let at = |ends: [[f32; 2]; 2]| ends.map(|p| Vec2::new(x, y) + Vec2::from(p));
    Walls::new(vec![room], [screen, chest].into_iter().map(at))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn walls_and_screens_are_in_the_way_and_doors_are_not() {
        let house = house(0., 0.);
        assert_eq!(house.screens.len(), 1);
        for (at, wide, touches) in [
            ([0., 0., 1.7], 0.1, false),
            ([2.95, 0., 1.7], 0.1, true),
            ([3.2, 0., 1.7], 0.1, true),
            ([3.5, 0., 1.7], 0.1, false),
            ([0., -2.1, 1.5], 0.1, false),
            // The lintel, a post, and the wall on the other side of the room.
            ([0., -2.1, 2.], 0.1, true),
            ([0.5, -2.1, 1.5], 0.1, true),
            ([0., 2.1, 1.5], 0.1, true),
            // The screen.
            ([0.45, -1.5, 1.5], 0.1, true),
            ([0.3, -1.5, 1.5], 0.1, false),
            ([0., -9., 1.5], 0.1, false),
        ] {
            assert_eq!(house.touch(at.into(), wide), touches, "{at:?}");
        }
        assert!(house.roofed(Vec3::Z) && !house.roofed(Vec3::new(0., -4., 1.)));
    }
}
