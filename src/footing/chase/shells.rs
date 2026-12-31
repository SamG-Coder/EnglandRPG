//! What is solid about things that stand in many places. A house of the city
//! is one mesh with many copies, and its cells would take more room than all
//! of them are worth. So a scene says with a few boxes in the axes of the
//! thing itself where its walls and floors are (`site.solids`), and every copy
//! has them where it stands.

use super::solid::Arm;
use crate::{people::Wall, scene::Scene, site::Site};
use glam::{IVec2, IVec3, Mat4, Vec2, Vec3};
use std::collections::HashMap;

/// Metres along one side of a square of the map that says what stands near.
const SQUARE: f32 = 8.;
/// A slanting wall meets a falling body as a row of boxes no longer than this.
const SHORT: f32 = 0.12;
/// A cloth is taken as boxes that are no longer than this.
const PIECE: f32 = 0.3;

fn square(p: Vec2) -> IVec2 {
    (p / SQUARE).floor().as_ivec2()
}

/// One copy: its boxes, and where it stands.
struct Stand {
    kind: usize,
    there: Mat4,
    back: Mat4,
}

#[derive(Default)]
pub(super) struct Shells {
    kinds: Vec<Vec<[Vec3; 2]>>,
    stands: Vec<Stand>,
    near: HashMap<IVec2, Vec<u32>>,
}

impl Shells {
    pub fn build(site: &Site, names: &[&str]) -> Self {
        let ends = |b: &[f32; 6]| [Vec3::new(b[0], b[1], b[2]), Vec3::new(b[3], b[4], b[5])];
        let solids = site.solids.iter();
        let solids = solids.map(|(name, all)| (name.as_str(), all.iter().map(ends).collect()));
        Self::of(solids, site, names)
    }

    /// What hangs or lies over the stalls of the market. It stops nobody, but
    /// nothing is seen through it.
    pub fn cloths(scene: &Scene, site: &Site, names: &[&str]) -> Self {
        const CLOTHS: [&str; 3] = ["Stall cloth", "Awning", "Shop drape"];
        let all = scene.parts.iter().filter(|part| {
            let cloth = CLOTHS.iter().any(|it| part.name.starts_with(it));
            cloth && site.patches.contains_key(&part.name)
        });
        let all = all.map(|part| {
            // Small boxes round what there is of it.
            let mut boxes: HashMap<IVec3, [Vec3; 2]> = HashMap::new();
            for &i in scene.corners(part) {
                let at = scene.vertices[i as usize].position.truncate();
                let place = (at / PIECE).floor().as_ivec3();
                let [low, high] = boxes.entry(place).or_insert([at; 2]);
                (*low, *high) = (low.min(at), high.max(at));
            }
            let thick = Vec3::splat(0.01);
            let boxes = boxes.into_values();
            let boxes = boxes.map(|[low, high]| [low - thick, high + thick]);
            (part.name.as_str(), boxes.collect())
        });
        Self::of(all, site, names)
    }

    fn of<'a>(
        solids: impl Iterator<Item = (&'a str, Vec<[Vec3; 2]>)>,
        site: &Site,
        names: &[&str],
    ) -> Self {
        let mut all = Self::default();
        let mut kinds = HashMap::new();
        for (name, boxes) in solids {
            kinds.insert(name, all.kinds.len());
            all.kinds.push(boxes);
        }
        for it in &site.instances {
            if let Some(&kind) = names.get(it.prototype).and_then(|name| kinds.get(name)) {
                all.stand(kind, it.matrix);
            }
        }
        all
    }

    fn stand(&mut self, kind: usize, there: Mat4) {
        let mut ends = [Vec2::INFINITY, Vec2::NEG_INFINITY];
        for [low, high] in &self.kinds[kind] {
            for i in 0..8 {
                let pick = Vec3::from(std::array::from_fn(|k| (i >> k & 1) as f32));
                let p = there.transform_point3(*low + (*high - *low) * pick);
                ends = [ends[0].min(p.truncate()), ends[1].max(p.truncate())];
            }
        }
        let [from, to] = ends.map(square);
        for y in from.y..=to.y {
            for x in from.x..=to.x {
                let here = self.near.entry(IVec2::new(x, y)).or_default();
                here.push(self.stands.len() as u32);
            }
        }
        self.stands.push(Stand {
            kind,
            there,
            back: there.inverse(),
        });
    }

    /// Every copy that reaches into a square of this rectangle, each once.
    fn among(&self, low: Vec2, high: Vec2) -> impl Iterator<Item = &Stand> {
        let [from, to] = [square(low), square(high)];
        let mut ids: Vec<u32> = (from.y..=to.y)
            .flat_map(|y| (from.x..=to.x).map(move |x| IVec2::new(x, y)))
            .filter_map(|at| self.near.get(&at))
            .flatten()
            .copied()
            .collect();
        ids.sort_unstable();
        ids.dedup();
        ids.into_iter().map(|i| &self.stands[i as usize])
    }

    pub fn cast(&self, arm: &mut Arm) {
        if self.stands.is_empty() {
            return;
        }
        let (low, high) = arm.bounds();
        for it in self.among(low.truncate(), high.truncate()) {
            let size = it.there.z_axis.z;
            let ends = [0., arm.length].map(|t| it.back.transform_point3(arm.at(t)));
            let mut own = Arm::new(ends[0], ends[1], arm.radius() / size);
            let whole = own.length;
            for &[low, high] in &self.kinds[it.kind] {
                own.stop(low, high);
            }
            if own.length < whole {
                arm.length *= own.length / whole;
            }
        }
    }

    /// The same boxes for a falling body, cut short where they stand askew.
    pub fn walls(&self, low: Vec3, high: Vec3, found: &mut Vec<Wall>) {
        for it in self.among(low.truncate(), high.truncate()) {
            for &[from, to] in &self.kinds[it.kind] {
                let half = 0.5 * (to - from);
                // The longer side is cut into pieces as long as the other one.
                let long = usize::from(half.y > half.x);
                let wide = half[1 - long].max(0.5 * SHORT);
                let many = (half[long] / wide).ceil().max(1.) as usize;
                let mut piece = half;
                piece[long] /= many as f32;
                for k in 0..many {
                    let mut middle = from + half;
                    middle[long] = from[long] + piece[long] * (2 * k + 1) as f32;
                    let at = it.there.transform_point3(middle);
                    let [x, y, z] = [it.there.x_axis, it.there.y_axis, it.there.z_axis]
                        .map(|axis| axis.truncate().abs());
                    let reach = x * piece.x + y * piece.y + z * piece.z;
                    let (a, b) = (at - reach, at + reach);
                    if a.cmple(high).all() && b.cmpge(low).all() {
                        found.push(Wall { low: a, high: b });
                    }
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use glam::Quat;

    /// A wall four metres long with a doorway in its middle, twice.
    fn walls() -> Shells {
        let mut all = Shells {
            kinds: vec![vec![
                [Vec3::ZERO, Vec3::new(1.5, 0.2, 3.)],
                [Vec3::new(2.5, 0., 0.), Vec3::new(4., 0.2, 3.)],
                [Vec3::new(1.5, 0., 2.), Vec3::new(2.5, 0.2, 3.)],
            ]],
            ..Shells::default()
        };
        all.stand(0, Mat4::from_translation(Vec3::new(10., 10., 1.)));
        all.stand(
            0,
            Mat4::from_scale_rotation_translation(
                Vec3::splat(1.1),
                Quat::from_rotation_z(0.7),
                Vec3::new(-20., 3., 0.),
            ),
        );
        all
    }

    #[test]
    fn a_lens_goes_through_the_doorway_of_a_copy_and_not_through_its_wall() {
        let all = walls();
        for it in &all.stands {
            let at = |x: f32, y: f32, z: f32| it.there.transform_point3(Vec3::new(x, y, z));
            let far = |a: Vec3, b: Vec3| {
                let mut arm = Arm::new(a, b, 0.1);
                all.cast(&mut arm);
                arm.length / a.distance(b)
            };
            assert_eq!(far(at(2., -1., 1.), at(2., 1., 1.)), 1.);
            let size = it.there.z_axis.z;
            let stopped = far(at(0.7, -1., 1.), at(0.7, 1., 1.));
            assert!((stopped - (1. - 0.1 / size) / 2.).abs() < 1e-3, "{stopped}");
            // Below the lintel it does not pass either.
            assert!(far(at(2., -1., 2.5), at(2., 1., 2.5)) < 0.5);
            // And over the wall it does.
            assert_eq!(far(at(0.7, -1., 3.5), at(0.7, 1., 3.5)), 1.);
        }
    }

    #[test]
    fn a_falling_body_meets_a_slanting_wall_as_short_boxes() {
        let all = walls();
        let it = &all.stands[1];
        let at = it.there.transform_point3(Vec3::new(0.7, 0.1, 0.5));
        let mut found = vec![];
        all.walls(at - 0.5, at + 0.5, &mut found);
        let inside = |p: Vec3| {
            let within = |w: &Wall| p.cmpge(w.low).all() && p.cmple(w.high).all();
            found.iter().any(within)
        };
        assert!(inside(at));
        assert!(!inside(
            it.there.transform_point3(Vec3::new(0.7, -0.5, 0.5))
        ));
        assert!(
            found
                .iter()
                .all(|w| (w.high - w.low).truncate().max_element() < 0.4)
        );
    }
}
