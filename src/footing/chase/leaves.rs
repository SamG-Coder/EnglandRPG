//! Where leaves hang. Nobody bumps into them, but a lens that stands among
//! them shows nothing else. Every kind of tree has one coarse crown, and each
//! tree near the walk stands in the list of the ground below it.
use super::{Kind, Rect, Scene, Vec2, Vec3};
use glam::{IVec2, IVec3, Mat4};
use std::collections::{HashMap, HashSet};

/// Metres of a cell of the crown, and the share of one of its sides that the
/// leaves in it must cover together before it hides something.
const CELL: f32 = 0.2;
const DENSE: f32 = 0.35;
/// Metres of a square of ground that knows its trees.
const SQUARE: f32 = 4.;
/// How far off the walk a tree can still reach over it.
const BEYOND: f32 = 7.;
/// Metres from one look along the arm to the next. Those next to the man
/// do not count, he brushes past them himself.
const STEP: f32 = 0.1;
const SKIN: f32 = 0.4;
/// The lens never comes closer for the sake of leaves.
const LEAST: f32 = 1.3;
/// Metres of leaves before the lens, and in how many metres before it, and
/// metres of leaves all the way to him, through which he can still be seen.
const BEFORE: f32 = 0.1;
const NEAR: f32 = 0.9;
const THROUGH: f32 = 0.3;
/// Beside the middle of the picture, as metres to the side at the lens.
const ASIDE: [[f32; 2]; 5] = [[0., 0.], [0.24, 0.], [-0.24, 0.], [0., 0.16], [0., -0.16]];

/// The leaves of one kind of tree, in its own measure.
struct Crown {
    cells: HashSet<IVec3>,
    lo: Vec3,
    hi: Vec3,
}

impl Crown {
    fn new(leaves: impl Iterator<Item = [Vec3; 3]>) -> Self {
        let mut areas = HashMap::<IVec3, f32>::new();
        for [a, b, c] in leaves {
            let cell = ((a + b + c) / (3. * CELL)).floor().as_ivec3();
            *areas.entry(cell).or_default() += 0.5 * (b - a).cross(c - a).length();
        }
        areas.retain(|_, area| *area > DENSE * CELL * CELL);
        let ends = |f: fn(IVec3, IVec3) -> IVec3| areas.keys().copied().reduce(f);
        let [lo, hi] = [ends(IVec3::min), ends(IVec3::max)].map(|p| p.unwrap_or_default());
        Self {
            lo: CELL * lo.as_vec3(),
            hi: CELL * (hi + 1).as_vec3(),
            cells: areas.into_keys().collect(),
        }
    }

    fn holds(&self, p: Vec3) -> bool {
        self.cells.contains(&(p / CELL).floor().as_ivec3())
    }
}

#[derive(Default)]
pub(super) struct Leaves {
    crowns: Vec<Crown>,
    /// Which crown a tree has, and the way from the world into it.
    trees: Vec<(usize, Mat4)>,
    squares: HashMap<IVec2, Vec<usize>>,
}

fn square(p: Vec2) -> IVec2 {
    (p / SQUARE).floor().as_ivec2()
}

impl Leaves {
    pub fn build(scene: &Scene, walk: Rect) -> Self {
        let mut all = Self::default();
        let mut kinds = HashMap::new();
        for (id, part) in scene.parts.iter().enumerate() {
            if part.kind != Kind::Foliage || part.name != "leaf" {
                continue;
            }
            let ids = &scene.indices[3 * part.first as usize..][..3 * part.count as usize];
            let point = |i: u32| scene.vertices[i as usize].position.truncate();
            let leaves = ids.as_chunks::<3>().0.iter().map(|ids| ids.map(point));
            let crown = all.crown(Crown::new(leaves));
            kinds.insert(id, crown);
            all.stand(crown, part.placement, walk);
        }
        for tree in scene.site.iter().flat_map(|site| &site.instances) {
            if let Some(&crown) = kinds.get(&tree.prototype) {
                all.stand(crown, tree.matrix, walk);
            }
        }
        all
    }

    fn crown(&mut self, crown: Crown) -> usize {
        self.crowns.push(crown);
        self.crowns.len() - 1
    }

    fn stand(&mut self, crown: usize, place: Mat4, walk: Rect) {
        let Crown { lo, hi, cells } = &self.crowns[crown];
        let corner = |n: usize| {
            let far = |axis: usize| {
                if n >> axis & 1 == 0 {
                    lo[axis]
                } else {
                    hi[axis]
                }
            };
            let p = Vec3::new(far(0), far(1), far(2));
            place.transform_point3(p).truncate()
        };
        let lo = (0..8).map(corner).fold(Vec2::INFINITY, Vec2::min);
        let hi = (0..8).map(corner).fold(Vec2::NEG_INFINITY, Vec2::max);
        let off = lo.cmpgt(walk.hi + BEYOND).any() || hi.cmplt(walk.lo - BEYOND).any();
        if cells.is_empty() || off {
            return;
        }
        let number = self.trees.len();
        self.trees.push((crown, place.inverse()));
        let (from, to) = (square(lo), square(hi));
        for y in from.y..=to.y {
            for x in from.x..=to.x {
                let there = self.squares.entry(IVec2::new(x, y));
                there.or_default().push(number);
            }
        }
    }

    fn hang(&self, p: Vec3) -> bool {
        let trees = self.squares.get(&square(p.truncate()));
        trees.into_iter().flatten().any(|&tree| {
            let (crown, inside) = &self.trees[tree];
            self.crowns[*crown].holds(inside.transform_point3(p))
        })
    }

    /// How far from him on this arm a lens still sees him and not the leaves
    /// between them. All of it if there are none.
    pub fn view(&self, him: Vec3, lens: Vec3) -> f32 {
        let far = him.distance(lens);
        let steps = (far / STEP) as usize;
        let near = [him, lens, 0.5 * (him + lens)]
            .iter()
            .any(|p| self.squares.contains_key(&square(p.truncate())));
        if !near || steps == 0 {
            return far;
        }
        let way = (lens - him) / far;
        let side = way.cross(Vec3::Z).normalize_or(Vec3::X);
        let up = side.cross(way);
        // Metres of leaves up to each step, over all five lines together.
        let mut leaves = vec![0.; steps + 1];
        for i in 1..=steps {
            let t = STEP * i as f32;
            let hangs =
                |[x, z]: [f32; 2]| self.hang(him + way * t + (side * x + up * z) * (t / far));
            let share = if t > SKIN {
                ASIDE.into_iter().filter(|p| hangs(*p)).count() as f32 / ASIDE.len() as f32
            } else {
                0.
            };
            leaves[i] = leaves[i - 1] + STEP * share;
        }
        let sees = |i: &usize| {
            let before = i.saturating_sub((NEAR / STEP) as usize);
            leaves[*i] <= THROUGH && leaves[*i] - leaves[before] <= BEFORE
        };
        match (0..=steps).rev().find(sees) {
            Some(i) if i == steps => far,
            Some(i) => (STEP * i as f32).max(LEAST.min(far)),
            None => LEAST.min(far),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const WALK: Rect = Rect {
        lo: Vec2::splat(-50.),
        hi: Vec2::splat(50.),
    };

    /// Leaves as large as a hand all over a box, this many to a metre.
    fn bush(lo: Vec3, hi: Vec3, many: usize) -> Crown {
        let count = ((hi - lo) * many as f32).round().as_uvec3();
        let mut leaves = vec![];
        for n in 0..count.element_product() {
            let cell = Vec3::new(
                (n % count.x) as f32,
                (n / count.x % count.y) as f32,
                (n / count.x / count.y) as f32,
            );
            let p = lo + (cell + 0.5) / many as f32;
            let [a, b] = [Vec3::X * 0.09, Vec3::Z * 0.09];
            leaves.extend([[p, p + a, p + b], [p + a, p + a + b, p + b]]);
        }
        Crown::new(leaves.into_iter())
    }

    fn with(crown: Crown, places: &[Mat4]) -> Leaves {
        let mut all = Leaves::default();
        let crown = all.crown(crown);
        places.iter().for_each(|p| all.stand(crown, *p, WALK));
        all
    }

    const HIM: Vec3 = Vec3::new(0., 0., 1.1);
    const LENS: Vec3 = Vec3::new(0., -3.5, 1.9);

    #[test]
    fn the_lens_stops_before_a_bush_and_not_before_a_twig() {
        let far = HIM.distance(LENS);
        let bush = |many| bush(Vec3::new(-1., -4., 0.), Vec3::new(1., -2.2, 3.), many);
        let stops = with(bush(10), &[Mat4::IDENTITY]).view(HIM, LENS);
        assert!((1.9..2.4).contains(&stops), "{stops}");
        // One leaf here and there does not hide him.
        assert_eq!(with(bush(3), &[Mat4::IDENTITY]).view(HIM, LENS), far);
        assert_eq!(Leaves::default().view(HIM, LENS), far);
        // Nor does what he brushes past himself, or what hangs beside them.
        let there = bush_at_him();
        assert_eq!(with(there, &[Mat4::IDENTITY]).view(HIM, LENS), far);
        let beside = Mat4::from_translation(Vec3::X * 2.);
        assert_eq!(with(bush(10), &[beside]).view(HIM, LENS), far);
    }

    fn bush_at_him() -> Crown {
        bush(Vec3::new(-0.3, -0.3, 0.), Vec3::new(0.3, 0.3, 2.), 10)
    }

    #[test]
    fn a_twig_halfway_leaves_the_lens_behind_it_and_a_hedge_does_not() {
        let far = HIM.distance(LENS);
        let hedge = |deep: f32| {
            let lo = Vec3::new(-1., -1.8 - deep, 0.);
            with(bush(lo, Vec3::new(1., -1.8, 3.), 10), &[Mat4::IDENTITY])
        };
        assert_eq!(hedge(0.2).view(HIM, LENS), far);
        let before = hedge(1.).view(HIM, LENS);
        assert!((1.4..2.).contains(&before), "{before}");
    }

    #[test]
    fn in_a_thicket_it_comes_near_but_not_into_his_neck() {
        let thicket = bush(Vec3::splat(-5.), Vec3::splat(5.), 8);
        let trees = with(thicket, &[Mat4::IDENTITY]);
        assert_eq!(trees.view(HIM, LENS), LEAST);
        assert_eq!(trees.view(HIM, HIM + Vec3::Y * 0.8), 0.8);
    }

    #[test]
    fn every_tree_stands_turned_and_scaled_at_its_own_place() {
        let round = Mat4::from_scale_rotation_translation(
            Vec3::splat(1.5),
            glam::Quat::from_rotation_z(2.1),
            Vec3::new(-20., 13., 0.4),
        );
        let bush = bush(Vec3::new(1., -0.6, 0.5), Vec3::new(2.4, 0.6, 1.6), 10);
        let middle = 0.5 * (bush.lo + bush.hi);
        let trees = with(bush, &[Mat4::from_translation(Vec3::Y * 30.), round]);
        let there = round.transform_point3(middle);
        assert!(trees.hang(there));
        assert!(!trees.hang(there + Vec3::Z * 1.5) && !trees.hang(middle));
        // Far off the walk nobody asks.
        let far = with(bush_at_him(), &[Mat4::from_translation(Vec3::X * 90.)]);
        assert!(far.trees.is_empty() && far.squares.is_empty());
    }
}
