//! The mill pond as the living village has it. The prepared village has a
//! shallow bed, and boxes that nobody sees keep everybody out of the water.
//! Here the bed goes down towards the middle, far enough to swim over it, and
//! the boxes stay for all but the one who may wade in. No other mode reads any
//! of this, so their pond is as it was.
use crate::{motion::Kind, scene::Scene, site::Site};
use anyhow::{Context, Result, ensure};
use glam::{Vec2, Vec3, Vec4Swizzles};
use serde::Deserialize;
use std::{collections::HashSet, f32::consts::TAU};

mod basin;
pub use basin::Basin;
use basin::Chart;

const FILE: &str = include_str!("../assets/life/pond.json");
/// The boxes in the shallows are all as wide from south to north, in metres.
const BOX: f32 = 0.246;
/// What is so far below the water belongs to its bed. What grows at the edge
/// stays as it is.
const BELOW: f32 = 0.2;
/// Towards the rushes the bed comes up again over so many metres, on the mud
/// that the stream has left there.
const SILT: f32 = 7.;
/// Club-rush is made of the lower rushes of the banks: how far one clump
/// stands from the next, in metres, and how many times larger it is.
const RUSHES: [&str; 3] = [
    "Banks | Rush sprays 01",
    "Banks | Rush sprays 02",
    "Banks | Rush sprays 03",
];
const CLUMPS: f32 = 0.56;
const TALL: [f32; 2] = [1.5, 2.4];
/// No water lies on ground that is higher than this below its level.
const DRY: f32 = 0.004;
/// Beside the shore of any other water a hollow may still be full of it, so
/// many metres away. Where there is none round about, it is so far away.
const SEEPS: f32 = 0.3;
const FAR: f32 = -100.;

/// All the water of a place into which he can go.
#[derive(Clone, Debug)]
pub enum Waters {
    /// The mill pond of the village.
    Mill(Pond),
    /// What a scene brings with it, and the boxes that keep others out of it.
    Basins(Vec<Chart>, HashSet<[i32; 4]>),
}

/// The box to the nearest centimetre.
fn rounded(sides: [f32; 4]) -> [i32; 4] {
    sides.map(|it| (100. * it).round() as i32)
}

impl Waters {
    pub fn new(basins: Vec<Basin>, boxes: &[[f32; 4]]) -> Self {
        let charts = basins.into_iter().map(Chart::from).collect();
        Self::Basins(charts, boxes.iter().copied().map(rounded).collect())
    }

    /// The one in which this point lies, or the nearest one of those round
    /// about, and how far away its shore is.
    fn basin(all: &[Chart], p: Vec2) -> Option<(f32, &Chart)> {
        all.iter()
            .filter_map(|it| Some((it.shore(p)?, it)))
            .max_by(|a, b| a.0.total_cmp(&b.0))
    }

    /// Metres from the shore to this point in the water, and less than nothing
    /// outside of it.
    pub fn shore(&self, p: Vec2) -> f32 {
        match self {
            Self::Mill(it) => it.shore(p),
            Self::Basins(all, _) => Self::basin(all, p).map_or(FAR, |it| it.0),
        }
    }

    /// How high the water stands there, if there is any round about.
    pub fn level(&self, p: Vec2) -> Option<f32> {
        match self {
            Self::Mill(it) => Some(it.level),
            Self::Basins(all, _) => Self::basin(all, p).map(|it| it.1.level(p)),
        }
    }

    /// Metres of water over ground of this height.
    pub fn depth(&self, p: Vec2, ground: f32) -> f32 {
        match self {
            Self::Mill(it) => it.depth(p, ground),
            Self::Basins(all, _) => {
                let deep = |(shore, it): (f32, &Chart)| match shore > -SEEPS {
                    true => it.level(p) - ground,
                    false => 0.,
                };
                let deep = Self::basin(all, p).map_or(0., deep);
                if deep > DRY { deep } else { 0. }
            }
        }
    }

    /// How thick the rushes stand in the water there, up to one.
    pub fn reeds(&self, p: Vec2) -> f32 {
        match self {
            Self::Mill(it) => it.reeds(p),
            Self::Basins(..) => 0.,
        }
    }

    /// Nobody goes on where they are thickest, only along them.
    pub fn stops(&self, from: Vec2, to: Vec2) -> Vec2 {
        match self {
            Self::Mill(it) => it.stops(from, to),
            Self::Basins(..) => to,
        }
    }

    /// One of the boxes that keep everybody on the bank.
    pub fn keeps_out(&self, sides: [f32; 4]) -> bool {
        match self {
            Self::Mill(it) => it.keeps_out(sides),
            Self::Basins(_, boxes) => boxes.contains(&rounded(sides)),
        }
    }
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Pond {
    version: u32,
    /// Where the outline and the depth come from.
    basis: String,
    pub level: f32,
    /// Northing, and how far west and east the water goes there. From north to
    /// south.
    shores: Vec<[f32; 3]>,
    /// How much deeper the middle is than in the prepared village, in metres,
    /// and between which distances from the shore that comes.
    deeper: f32,
    slope: [f32; 2],
    /// Going south, where club-rush begins to stand in the water, where nobody
    /// gets through it any more, and where it ends.
    reeds: [f32; 3],
}

impl Pond {
    pub fn read() -> Result<Self> {
        let it: Self = serde_json::from_str(FILE).context("assets/life/pond.json")?;
        let [near, far] = it.slope;
        let [from, thick, to] = it.reeds;
        ensure!(
            it.version == 1
                && !it.basis.is_empty()
                && it.level.is_finite()
                && it.shores.len() > 1
                && it.shores.is_sorted_by(|a, b| a[0] > b[0])
                && it.shores.iter().all(|[_, west, east]| west < east)
                && (0. ..3.).contains(&it.deeper)
                && 0. < near
                && near < far
                && from > thick
                && thick > to,
            "assets/life/pond.json is wrong"
        );
        Ok(it)
    }

    /// Metres from the shore to this point in the water, and less than nothing
    /// outside of it.
    pub fn shore(&self, p: Vec2) -> f32 {
        let last = self.shores.len() - 1;
        let at = (self.shores.partition_point(|row| row[0] > p.y)).clamp(1, last);
        let [north, south] = [self.shores[at - 1], self.shores[at]];
        let t = ((north[0] - p.y) / (north[0] - south[0])).clamp(0., 1.);
        let [west, east] = [1, 2].map(|i| north[i] + (south[i] - north[i]) * t);
        let ends = (self.shores[0][0] - p.y).min(p.y - self.shores[last][0]);
        (p.x - west).min(east - p.x).min(ends)
    }

    /// How far the bed goes down there.
    fn sinks(&self, p: Vec2) -> f32 {
        let [near, far] = self.slope;
        let ease = |t: f32| {
            let t = t.clamp(0., 1.);
            t * t * (3. - 2. * t)
        };
        let open = ease((p.y - self.reeds[0]) / SILT);
        self.deeper * open * ease((self.shore(p) - near) / (far - near))
    }

    /// How thick the rushes stand in the water there, up to one.
    pub fn reeds(&self, p: Vec2) -> f32 {
        let [from, thick, to] = self.reeds;
        if self.shore(p) < 0. || p.y < to {
            return 0.;
        }
        ((from - p.y) / (from - thick)).clamp(0., 1.)
    }

    /// Nobody goes on where they are thickest, only along them.
    pub fn stops(&self, from: Vec2, to: Vec2) -> Vec2 {
        if to.y < from.y && self.reeds(to) >= 1. {
            Vec2::new(to.x, from.y)
        } else {
            to
        }
    }

    /// The rushes that close the pond to the south.
    fn plants(&self, site: &mut Site) {
        let [from, _, to] = self.reeds;
        let [wide, high] = site.shape;
        let bed = |p: Vec2| {
            // The village ends among them. Its last row goes for all beyond.
            let at = ((p - Vec2::from(site.lower)) / site.pitch).round();
            let [x, y] = [(at.x, wide), (at.y, high)].map(|(at, n)| at.clamp(0., n as f32 - 1.));
            0.001 * site.height_mm[y as usize * wide + x as usize] as f32
        };
        let mut seed = 0x51f1_5e11u32;
        let mut chance = || {
            seed ^= seed << 13;
            seed ^= seed >> 17;
            seed ^= seed << 5;
            seed as f32 / u32::MAX as f32
        };
        let west = self.shores.iter().map(|row| row[1]).fold(0., f32::min);
        let east = self.shores.iter().map(|row| row[2]).fold(west, f32::max);
        let [rows, cols] = [from - to, east - west].map(|far| (far / CLUMPS) as usize);
        let mut clumps = RUSHES.map(|_| vec![]);
        for i in 0..rows * cols {
            let [aside, along, turn, size, kept] = std::array::from_fn(|_| chance());
            let cell = Vec2::new((i % cols) as f32 + aside, (i / cols) as f32 + along);
            let p = Vec2::new(west, to) + CLUMPS * cell;
            // They begin one by one.
            let thick = self.reeds(p);
            if self.shore(p) > 0.1 && kept < 0.10 * thick.sqrt() + 0.75 * thick {
                let scale = TALL[0] + (TALL[1] - TALL[0]) * size;
                clumps[i % 3].push([p.x, p.y, bed(p) - 0.03, TAU * turn, scale, 0., 0.]);
            }
        }
        for (name, clumps) in RUSHES.iter().zip(clumps) {
            if let Some(rows) = site.patches.get_mut(*name) {
                rows.extend(clumps);
            }
        }
    }

    /// Metres of water there, about as the prepared village and this file have
    /// it together. The bank is less than nothing.
    #[cfg(test)]
    pub fn bed(&self, p: Vec2) -> f32 {
        let shore = self.shore(p);
        match shore < 0. {
            true => (0.4 * shore).max(-0.5),
            false => 0.9 * (1. - (-0.6 * shore).exp()) + self.sinks(p),
        }
    }

    /// Metres of water over ground of this height.
    pub fn depth(&self, p: Vec2, ground: f32) -> f32 {
        let deep = self.level - ground;
        if deep > DRY && self.shore(p) > -1. {
            deep
        } else {
            0.
        }
    }

    /// One of the boxes that keep everybody on the bank.
    pub fn keeps_out(&self, [x0, y0, x1, y1]: [f32; 4]) -> bool {
        let middle = 0.5 * Vec2::new(x0 + x1, y0 + y1);
        ((y1 - y0) - BOX).abs() < 0.002 && self.shore(middle) > -1.
    }

    /// Lower the bed and what lies on it, and the ground under his feet with
    /// it. This goes before the meshes of the site are placed.
    pub fn dig(&self, scene: &mut Scene, site: &mut Site) {
        let bed = self.level - BELOW;
        for part in &scene.parts {
            if part.kind != Kind::Static || !part.name.starts_with("Ground |") {
                continue;
            }
            let corners = 3 * part.first as usize..3 * (part.first + part.count) as usize;
            let mut own = scene.indices[corners].to_vec();
            own.sort_unstable();
            own.dedup();
            for id in own {
                let v = &mut scene.vertices[id as usize];
                let p = v.position.xy();
                if v.position.z > bed || self.shore(p) < self.slope[0] {
                    continue;
                }
                let sinks = |by: Vec2| self.sinks(p + 0.05 * by) - self.sinks(p - 0.05 * by);
                let lean = Vec3::new(sinks(Vec2::X), sinks(Vec2::Y), 0.) * 10.;
                let normal = v.normal.xyz();
                v.normal = (normal + lean * normal.z).normalize().extend(v.normal.w);
                v.position.z -= self.sinks(p);
            }
        }
        for row in site.patches.values_mut().flatten() {
            if row[2] < self.level {
                row[2] -= self.sinks(Vec2::new(row[0], row[1]));
            }
        }
        let [wide, _] = site.shape;
        for (i, height) in site.height_mm.iter_mut().enumerate() {
            if *height as f32 * 0.001 > bed {
                continue;
            }
            let at = Vec2::new((i % wide) as f32, (i / wide) as f32);
            let p = Vec2::from(site.lower) + site.pitch * at;
            *height -= (1000. * self.sinks(p)).round() as i32;
        }
        self.plants(site);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_bed_goes_down_from_the_shore_without_a_step() {
        let pond = Pond::read().unwrap();
        let west = |d: f32| Vec2::new(-62.2 + d, -299.4);
        assert!(pond.shore(west(-0.5)) < 0. && (pond.shore(west(2.)) - 2.).abs() < 1e-3);
        assert!(pond.shore(Vec2::new(-51., -280.)) < -5.);
        assert_eq!(pond.sinks(west(1.)), 0.);
        let mut last = 0.;
        for i in 0..260 {
            let now = pond.sinks(west(0.05 * i as f32));
            // Nowhere steeper than one in four of what is added here.
            assert!((0. ..0.0135).contains(&(now - last)), "{i} {now}");
            last = now;
        }
        assert!((last - 1.3).abs() < 1e-3);
    }

    #[test]
    fn the_bed_comes_up_to_the_rushes_and_nobody_gets_through_them() {
        let pond = Pond::read().unwrap();
        let south = |d: f32| Vec2::new(-54., pond.reeds[0] + d);
        assert!(pond.sinks(south(SILT)) > 0.8 && pond.sinks(south(0.)) == 0.);
        assert!(pond.reeds(south(0.5)) == 0. && pond.reeds(south(-1.)) > 0.);
        assert_eq!(pond.reeds(Vec2::new(-80., -326.)), 0.);
        // The ground of the village goes on for a metre and more behind the
        // place where he is stopped.
        let mut at = south(4.);
        for _ in 0..4000 {
            at = pond.stops(at, at + Vec2::new(0.0005, -0.01));
        }
        assert!((at.y - pond.reeds[1]).abs() < 0.02 && at.y > -326. && at.x > -52.1);
        assert_eq!(pond.stops(at, at + Vec2::Y), at + Vec2::Y);
    }

    #[test]
    fn only_the_boxes_in_the_water_are_the_ponds() {
        let pond = Pond::read().unwrap();
        assert!(pond.keeps_out([-61.5, -300.1, -34.6, -299.854]));
        assert!(!pond.keeps_out([-61.5, -300.1, -34.6, -299.5]));
        assert!(!pond.keeps_out([10., 5., 12., 5.246]));
        let at = Vec2::new(-50., -302.);
        assert!((pond.depth(at, -17.) - 0.76).abs() < 1e-4);
        assert_eq!(pond.depth(at, -16.), 0.);
        assert_eq!(pond.depth(Vec2::new(20., 0.), -17.), 0.);
    }
}
