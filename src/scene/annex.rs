//! A place that is added to the finished village: its meshes, its ground on
//! top of the old one, its walls and its rooms. tools/blender/stable.py writes
//! the yard of the stable in the form of the village, tools/city/annex.py what
//! was put into its rooms, and tools/way/make.py the lane that leads away to
//! York, which also cuts into the ground of the village and goes on beyond it.
//! tools/way/wharram.py adds holdings all over the village and what lies round it.
//! Only the living game has them, York among its places. Here "the village" is
//! whatever they are added to. Their surfaces take the maps of the village by
//! their names and can bring charts of their own, as a painted wall does.
use super::{
    Capacity, Kind, Scene, Vertex, map_address, map_words, next_map, read_geometry, resident,
    section::Section,
};
use crate::{
    bulk,
    nvidia::layers::Layer,
    people::Seat,
    site::{Interior, Placement, Plant, Site, drape},
};
use anyhow::{Context, Result, ensure};
use glam::{Vec2, Vec3};
use serde::Deserialize;
use std::{
    collections::BTreeMap,
    fs,
    path::{Path, PathBuf},
};

/// The most corners and faces that one of them may have.
const VERTICES: usize = 6_000_000;
const TRIANGLES: usize = 9_000_000;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Header {
    version: u32,
    vertices: usize,
    triangles: usize,
    parts: Vec<Section>,
    /// Name and digest of each map. A corner has the number in this list where
    /// a corner of the village has the address.
    maps: Vec<(String, String)>,
    /// Maps that lie beside it as files of these names. Their numbers follow
    /// those of the village's.
    #[serde(default)]
    charts: Vec<String>,
    ground: Field,
    /// More pieces of ground that lie apart.
    #[serde(default)]
    fields: Vec<Field>,
    barriers: Vec<[f32; 4]>,
    interiors: Vec<Interior>,
    /// Meshes that stand in several places, its own and those of the village.
    patches: BTreeMap<String, Vec<[f32; 7]>>,
    /// Outlines within which nothing of the village grows.
    bare: Vec<Vec<[f32; 2]>>,
    /// Trees and bushes of kinds that the village has.
    #[serde(default)]
    plants: Vec<Plant>,
    /// Outlines within which its ground takes the place of the old one, also
    /// where it lies lower.
    #[serde(default)]
    sunk: Vec<Vec<[f32; 2]>>,
    /// Boxes in which nothing of the old place stops him any more, for a road
    /// that leads out of it.
    #[serde(default)]
    open: Vec<[f32; 4]>,
    /// Lanterns that burn all night, as in `Site::lamps`.
    #[serde(default)]
    lamps: Vec<[f32; 4]>,
    /// Where people can sit and lie besides the seats that the village has.
    #[serde(default)]
    seats: Vec<Seat>,
    /// Hearths of the village that burn with another strength, as in
    /// `Site::fires`.
    #[serde(default)]
    fires: Vec<[f32; 4]>,
    /// Where smoke rises, and the walls of its own meshes that have copies, as in
    /// the site.
    #[serde(default)]
    smokes: Vec<[f32; 4]>,
    #[serde(default)]
    solids: BTreeMap<String, Vec<[f32; 6]>>,
    /// Pieces of the village that go out of sight, because something that can be
    /// moved stands for them: the part, and the lower and the upper corner of a
    /// box round each of them.
    #[serde(default)]
    gone: BTreeMap<String, Vec<[[f32; 3]; 2]>>,
}

/// So far below its place the old ground lies there, where nobody sees it.
const UNDER: f32 = 4.;
/// The leaf of a barn door is higher than that.
const DEEP: f32 = 9.;
/// Along the edge it goes only so far beneath the new one. Its faces there have
/// corners on both sides, and a deep one would leave a hole beside each of them.
const JUST: f32 = 0.03;

/// Heights at the points of the village's own field, which grows if it does not
/// reach so far. Where the village is higher it stays as it is.
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Field {
    lower: [f32; 2],
    shape: [usize; 2],
    height_mm: Vec<i32>,
    /// So many steps of the village's field lie between two of its points.
    #[serde(default = "one")]
    step: usize,
    /// It takes the place of the old one wherever it has ground, also where that
    /// lies higher.
    #[serde(default)]
    only: bool,
}

fn one() -> usize {
    1
}

/// The village's field has at most so many points on a side.
const SIDE: usize = 8192;
/// What lies lower than this many millimetres is no ground.
const NOTHING: i32 = -300_000;

impl Field {
    /// It has a height for each of its points, and at least one of them.
    fn is_whole(&self) -> bool {
        self.shape.iter().all(|n| (1..=SIDE).contains(n))
            && (1..=16).contains(&self.step)
            && self.height_mm.len() == self.shape[0] * self.shape[1]
    }

    /// How many points of the village's field it covers.
    fn reach(&self) -> [usize; 2] {
        self.shape.map(|n| n.saturating_sub(1) * self.step + 1)
    }

    /// The height at one of these, between its own points the mean of those round it.
    fn height(&self, column: usize, row: usize) -> i32 {
        let ([i, u], [j, v]) = (
            [column / self.step, column % self.step],
            [row / self.step, row % self.step],
        );
        let at = |i: usize, j: usize| self.height_mm[j * self.shape[0] + i];
        let ([k, l], [u, v, n]) = (
            [i + usize::from(u > 0), j + usize::from(v > 0)],
            [u, v, self.step].map(|n| n as f32),
        );
        let corners = [at(i, j), at(k, j), at(i, l), at(k, l)];
        if self.step == 1 {
            return corners[0];
        }
        if corners.iter().any(|z| *z < NOTHING) {
            return NOTHING;
        }
        let [a, b, c, d] = corners.map(|z| z as f32);
        let mean = (a * (n - u) + b * u) * (n - v) + (c * (n - u) + d * u) * v;
        (mean / (n * n)).round() as i32
    }

    /// The lowest of its own points round a place, in millimetres.
    fn least(&self, p: Vec2, pitch: f32) -> Option<i32> {
        let at = (p - Vec2::from(self.lower)) / (pitch * self.step as f32);
        let end = Vec2::from(self.shape.map(|n| n as f32)) - 1.;
        if at.cmplt(Vec2::ZERO).any() || at.cmpge(end).any() {
            return None;
        }
        let [i, j] = at.to_array().map(|v| v as usize);
        let first = j * self.shape[0] + i;
        let corners = [0, 1, self.shape[0], self.shape[0] + 1];
        let heights = corners.map(|k| self.height_mm[first + k]);
        heights.into_iter().filter(|z| *z > NOTHING).min()
    }
}

/// What the village says about its maps, as far as it matters here.
#[derive(Deserialize)]
struct Surfaces {
    maps: BTreeMap<String, Record>,
}

#[derive(Deserialize)]
struct Record {
    address: usize,
    sha256: String,
}

pub(super) struct Annex {
    header: Header,
    vertices: Vec<Vertex>,
    indices: Vec<u32>,
    /// Where the village has the maps it takes from there.
    maps: Vec<f32>,
    /// Its own with their sizes.
    charts: Vec<(PathBuf, usize)>,
}

impl Annex {
    /// Read all of it and count it, before the village is loaded.
    pub fn open(file: &Path, village: &Path, capacity: &mut Capacity) -> Result<Self> {
        let name = file.display();
        let text = fs::read(file).with_context(|| format!("opening {name}"))?;
        let header: Header =
            serde_json::from_slice(&text).with_context(|| format!("reading {name}"))?;
        let [vertices, triangles] = [header.vertices, header.triangles];
        ensure!(
            header.version == 1
                && (3..=VERTICES).contains(&vertices)
                && (1..=TRIANGLES).contains(&triangles)
                && header.parts.iter().map(|p| p.triangles).sum::<usize>() == triangles,
            "bad version or counts in {name}"
        );
        let own = Capacity {
            vertices,
            indices: 3 * triangles,
            map_words: 0,
        };
        let (corners, indices) =
            read_geometry(&file.with_extension("bin"), vertices, triangles, own)?;
        ensure!(
            indices.iter().all(|&i| (i as usize) < vertices),
            "index outside {name}"
        );
        ensure!(
            (std::iter::once(&header.ground).chain(&header.fields)).all(Field::is_whole),
            "heights that do not fit their field in {name}"
        );
        let surfaces = village.with_extension("surfaces.json");
        let read = || -> Result<Surfaces> { Ok(serde_json::from_slice(&fs::read(&surfaces)?)?) };
        let known = read().with_context(|| format!("reading {}", surfaces.display()))?;
        let maps = (header.maps.iter())
            .map(|(map, digest)| {
                let record = (known.maps.get(map)).filter(|r| r.sha256 == *digest);
                let record = record.with_context(|| format!("another {map} in the village"))?;
                map_address(record.address)
            })
            .collect::<Result<Vec<_>>>()?;
        let charts = (header.charts.iter())
            .map(|chart| {
                ensure!(resident::identifier(chart), "invalid chart in {name}");
                let file = file.with_file_name(format!("{chart}.maps"));
                let words = map_words(&file)?;
                capacity.map_words = next_map(capacity.map_words) + words;
                Ok((file, words))
            })
            .collect::<Result<Vec<_>>>()?;
        let known = maps.len() + charts.len();
        ensure!(
            corners.iter().all(|v| v.uv.z < known as f32),
            "a map without a name in {name}"
        );
        capacity.vertices += vertices;
        capacity.indices += 3 * triangles;
        Ok(Self {
            header,
            vertices: corners,
            indices,
            maps,
            charts,
        })
    }

    /// Take away what grows where it will stand, and add what it plants of
    /// the village's own meshes. This goes before `Site::place`.
    pub fn clear(&mut self, site: &mut Site) -> Result<()> {
        let outlines = Outlines::new(&self.header.bare);
        let bare = |x: f32, y: f32| outlines.hold(Vec2::new(x, y));
        for (name, rows) in &mut site.patches {
            if let Some(looks) = site.looks.get_mut(name) {
                let mut rows = rows.iter();
                looks.retain(|_| rows.next().is_some_and(|row| !bare(row[0], row[1])));
            }
            let before = rows.len();
            rows.retain(|row| !bare(row[0], row[1]));
            // A door knows its leaf by the number of the copy.
            ensure!(
                rows.len() == before || site.doors.iter().all(|door| door.leaf != *name),
                "{name} would lose the leaf of a door"
            );
        }
        let mut stems = vec![];
        site.plants.retain(|plant| {
            let [x, y, _] = plant.root;
            let keep = !bare(x, y);
            if !keep {
                stems.push(Vec2::new(x, y));
            }
            keep
        });
        site.barriers.retain(|&[x0, y0, x1, y1]| {
            let middle = 0.5 * Vec2::new(x0 + x1, y0 + y1);
            !stems.iter().any(|stem| stem.abs_diff_eq(middle, 1e-3))
        });
        for &hole in &self.header.open {
            opens(&mut site.barriers, hole);
        }
        // Whatever stays in the list has a mesh that comes with the added places.
        self.header.patches.retain(|name, rows| {
            let Some(old) = site.patches.get_mut(name) else {
                return true;
            };
            old.append(rows);
            if let Some(looks) = site.looks.get_mut(name) {
                looks.resize(old.len(), 0);
            }
            false
        });
        site.plants.append(&mut self.header.plants);
        // A mesh without a place would lie where it was made.
        let gone = site.patches.iter().find(|(_, rows)| rows.is_empty());
        ensure!(gone.is_none(), "nothing left of {}", gone.unwrap().0);
        Ok(())
    }

    /// Add it behind everything that the village itself has.
    pub fn append(mut self, scene: &mut Scene, site: &mut Site) -> Result<()> {
        self.sink(scene, site.pitch);
        self.bury(scene)?;
        let start = scene.vertices.len() as u32;
        let old = scene.indices.len() / 3;
        let mut face = old;
        let own = scene.parts.len();
        for section in self.header.parts {
            let mut part = section.into_part(face, false);
            ensure!(
                part.kind == Kind::Static && scene.parts.iter().all(|p| p.name != part.name),
                "{} is not fixed or is there twice",
                part.name
            );
            let corners = (self.indices[3 * (part.first as usize - old)..].iter())
                .take(3 * part.count as usize)
                .map(|&i| self.vertices[i as usize].uv.z);
            // A painted wall counts as the plaster round it. The table by
            // addresses has no room for one so far behind the village.
            if corners.fold(-1f32, f32::max) >= self.maps.len() as f32 {
                part.layer = Some(Layer::Plaster);
            }
            face += part.count as usize;
            scene.parts.push(part);
        }
        for (file, words) in self.charts {
            let read = |maps: &mut Vec<u32>| bulk::read(maps, words, &file, 0);
            let at = resident::place_with(&mut scene.maps, read)?;
            self.maps.push(map_address(at)?);
        }
        for v in self.vertices.iter_mut().filter(|v| v.uv.z >= 0.) {
            v.uv.z = self.maps[v.uv.z as usize];
        }
        scene.vertices.append(&mut self.vertices);
        (scene.indices).extend(self.indices.iter().map(|i| i + start));
        scene.new_ones_hold_still();
        for (name, mut rows) in self.header.patches {
            // Its own mesh, or one that another added place has brought.
            let mut parts = scene.parts.iter();
            let prototype = (parts.position(|p| p.name == name))
                .filter(|&at| at >= own || site.patches.contains_key(&name))
                .with_context(|| format!("no mesh for {name}"))?;
            // Copies of one mesh that two places bring lie apart. No door asks
            // for those of the second one.
            (site.first.entry(name.clone())).or_insert(site.instances.len());
            for &row in &rows {
                let matrix = drape(row)?;
                site.instances.push(Placement {
                    prototype,
                    matrix,
                    look: 0,
                });
            }
            site.patches.entry(name).or_default().append(&mut rows);
        }
        let sunk = Outlines::new(&self.header.sunk);
        for field in std::iter::once(&self.header.ground).chain(&self.header.fields) {
            widen(site, field)?;
            raise(site, field, &sunk)?;
        }
        site.smokes.append(&mut self.header.smokes);
        site.solids.append(&mut self.header.solids);
        site.barriers.append(&mut self.header.barriers);
        site.interiors.append(&mut self.header.interiors);
        site.lamps.append(&mut self.header.lamps);
        site.seats.append(&mut self.header.seats);
        for &[x, y, z, strength] in &self.header.fires {
            let near = |fire: &&mut [f32; 4]| Vec2::new(fire[0] - x, fire[1] - y).length() < 0.5;
            let fire = site.fires.iter_mut().find(near);
            fire.with_context(|| format!("no hearth at [{x}, {y}, {z}]"))?[3] = strength;
        }
        site.validate()
    }
}

impl Annex {
    /// The old ground goes out of sight where the new one replaces it.
    fn sink(&self, scene: &mut Scene, pitch: f32) {
        if self.header.sunk.is_empty() {
            return;
        }
        let sunk = Outlines::new(&self.header.sunk);
        for part in &scene.parts {
            if part.kind != Kind::Static || !part.name.starts_with("Ground |") {
                continue;
            }
            let corners = 3 * part.first as usize..3 * (part.first + part.count) as usize;
            let mut own = scene.indices[corners.clone()].to_vec();
            own.sort_unstable();
            own.dedup();
            let at = |id: u32| scene.vertices[id as usize].position.truncate();
            let goes: Vec<bool> = (own.iter())
                .map(|&id| sunk.hold(at(id).truncate()))
                .collect();
            let slot = |id: u32| own.binary_search(&id).unwrap();
            let mut edge = vec![false; own.len()];
            for face in scene.indices[corners].chunks_exact(3) {
                let face = [face[0], face[1], face[2]].map(slot);
                if face.iter().any(|&k| goes[k]) && !face.iter().all(|&k| goes[k]) {
                    face.iter().for_each(|&k| edge[k] = goes[k]);
                }
            }
            for (k, &id) in own.iter().enumerate().filter(|(k, _)| goes[*k]) {
                let at = &mut scene.vertices[id as usize].position;
                let new = self
                    .level(at.truncate().truncate(), pitch)
                    .filter(|_| edge[k]);
                at.z = new.map_or(at.z - UNDER, |new| at.z.min(new - JUST));
            }
        }
    }

    /// Whatever lies in one of the boxes goes below the ground.
    fn bury(&self, scene: &mut Scene) -> Result<()> {
        for (name, boxes) in &self.header.gone {
            let part = (scene.parts.iter())
                .find(|part| part.name == *name && part.kind == Kind::Static)
                .with_context(|| format!("nothing to take away from {name}"))?;
            let corners = 3 * part.first as usize..3 * (part.first + part.count) as usize;
            let mut own = scene.indices[corners].to_vec();
            own.sort_unstable();
            own.dedup();
            for &[low, high] in boxes {
                let (low, high) = (Vec3::from(low), Vec3::from(high));
                let mut found = false;
                for &id in &own {
                    let at = &mut scene.vertices[id as usize].position;
                    let p = at.truncate();
                    if p.cmpge(low).all() && p.cmple(high).all() {
                        at.z -= DEEP;
                        found = true;
                    }
                }
                ensure!(found, "nothing of {name} is at {low}");
            }
        }
        Ok(())
    }

    /// How high the new ground is near a point, if it has any there.
    fn level(&self, p: Vec2, pitch: f32) -> Option<f32> {
        let fields = std::iter::once(&self.header.ground).chain(&self.header.fields);
        let near = fields.filter_map(|field| field.least(p, pitch));
        near.min().map(|z| z as f32 * 1e-3)
    }
}

/// Cut a hole into the boxes that stop him: what is left of each one lies
/// before, behind and beside it.
fn opens(barriers: &mut Vec<[f32; 4]>, [x0, y0, x1, y1]: [f32; 4]) {
    let mut left = vec![];
    barriers.retain(|&[a, b, c, d]| {
        if a >= x1 || c <= x0 || b >= y1 || d <= y0 {
            return true;
        }
        let [low, high] = [b.max(y0), d.min(y1)];
        let parts = [
            [a, b, c, y0],
            [a, y1, c, d],
            [a, low, x0, high],
            [x1, low, c, high],
        ];
        left.extend(parts.into_iter().filter(|[a, b, c, d]| c > a && d > b));
        false
    });
    barriers.append(&mut left);
}

/// Closed outlines. Most points of the village lie in none of them, and some of
/// them go all round it.
struct Outlines(Vec<Outline>);

/// One of them, with the lower and the upper corner round it. Its sides are
/// sorted into bands from south to north, so that a point asks only a few.
struct Outline {
    low: Vec2,
    high: Vec2,
    bands: Vec<Vec<[Vec2; 2]>>,
}

/// Metres from one band to the next.
const BAND: f32 = 2.;

impl Outline {
    fn new(outline: &[[f32; 2]]) -> Self {
        let points = || outline.iter().copied().map(Vec2::from);
        let low = points().fold(Vec2::INFINITY, Vec2::min);
        let high = points().fold(Vec2::NEG_INFINITY, Vec2::max);
        let band = |y: f32| ((y - low.y) / BAND).max(0.) as usize;
        let mut bands = vec![vec![]; band(high.y) + 1];
        for (b, a) in points().zip(points().cycle().skip(outline.len().max(1) - 1)) {
            for own in &mut bands[band(a.y.min(b.y))..=band(a.y.max(b.y))] {
                own.push([a, b]);
            }
        }
        Self { low, high, bands }
    }

    fn holds(&self, p: Vec2) -> bool {
        if p.cmplt(self.low).any() || p.cmpgt(self.high).any() {
            return false;
        }
        let sides = &self.bands[((p.y - self.low.y) / BAND) as usize];
        let crossed = sides.iter().filter(|[a, b]| {
            (a.y > p.y) != (b.y > p.y) && p.x < a.x + (p.y - a.y) / (b.y - a.y) * (b.x - a.x)
        });
        crossed.count() % 2 == 1
    }
}

impl Outlines {
    fn new(all: &[Vec<[f32; 2]>]) -> Self {
        let some = all.iter().filter(|outline| !outline.is_empty());
        Self(some.map(|outline| Outline::new(outline)).collect())
    }

    /// Whether a point lies in one of them.
    fn hold(&self, p: Vec2) -> bool {
        self.0.iter().any(|outline| outline.holds(p))
    }
}

/// Make the village's field so wide that the added ground lies in it. The edge
/// goes on level.
fn widen(site: &mut Site, field: &Field) -> Result<()> {
    let at = (Vec2::from(field.lower) - Vec2::from(site.lower)) / site.pitch;
    let [low, high] = [
        at.round().min(Vec2::ZERO),
        (at.round() + Vec2::from(field.reach().map(|n| n as f32)))
            .max(Vec2::from(site.shape.map(|n| n as f32))),
    ];
    let [w, h] = (high - low).to_array().map(|n| n as usize);
    if [w, h] == site.shape {
        return Ok(());
    }
    ensure!(w.max(h) <= SIDE, "the added ground lies too far away");
    let near = |i: usize, low: f32, n: usize| (i as f32 + low).clamp(0., (n - 1) as f32) as usize;
    let mut wide = Vec::with_capacity(w * h);
    for y in 0..h {
        let row = near(y, low.y, site.shape[1]) * site.shape[0];
        wide.extend((0..w).map(|x| site.height_mm[row + near(x, low.x, site.shape[0])]));
    }
    site.lower = (Vec2::from(site.lower) + low * site.pitch).into();
    (site.shape, site.height_mm) = ([w, h], wide);
    Ok(())
}

/// Feet stand on whichever ground is higher, and within the outlines on the new
/// one.
fn raise(site: &mut Site, field: &Field, sunk: &Outlines) -> Result<()> {
    let at = (Vec2::from(field.lower) - Vec2::from(site.lower)) / site.pitch;
    let [w, h] = field.reach();
    let [x, y] = at.round().to_array().map(|v| v as usize);
    ensure!(
        at.min_element() >= 0.
            && at.abs_diff_eq(at.round(), 1e-3)
            && x + w <= site.shape[0]
            && y + h <= site.shape[1],
        "the added ground does not fit the village's field of heights"
    );
    for row in 0..h {
        let first = (y + row) * site.shape[0] + x;
        for (column, old) in site.height_mm[first..first + w].iter_mut().enumerate() {
            let new = field.height(column, row);
            let at = Vec2::new(column as f32, row as f32) * site.pitch + Vec2::from(field.lower);
            // Two holdings can lie so close that the box of one reaches into the
            // house of the other. What it does not name stays as it is.
            let only = new > NOTHING && (field.only || sunk.hold(at));
            *old = if only { new } else { new.max(*old) };
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use glam::Vec4;
    use serde_json::json;

    #[test]
    fn a_hole_leaves_the_rest_of_each_box() {
        let area = |all: &[[f32; 4]]| {
            all.iter()
                .map(|[a, b, c, d]| (c - a) * (d - b))
                .sum::<f32>()
        };
        let mut all = vec![[0., 0., 10., 4.], [20., 0., 21., 1.]];
        opens(&mut all, [2., 1., 5., 3.]);
        assert_eq!(all.len(), 5);
        assert!((area(&all) - 35.).abs() < 1e-4);
        let inside = |x: f32, y: f32| {
            all.iter()
                .any(|[a, b, c, d]| x > *a && x < *c && y > *b && y < *d)
        };
        assert!(
            !inside(3., 2.)
                && inside(1., 2.)
                && inside(6., 2.)
                && inside(3., 0.5)
                && inside(3., 3.5)
        );
        // One that covers a box takes it away.
        opens(&mut all, [19., -1., 22., 2.]);
        assert_eq!(all.len(), 4);
    }

    /// A village of 5 by 4 m with a herb and a bush, and a slab beside them.
    fn files(folder: &Path, change: impl Fn(&mut serde_json::Value)) -> (Site, Result<Annex>) {
        fs::create_dir_all(folder).unwrap();
        let maps = json!({"maps": {"chalk": {"address": 48, "sha256": "ab"}}, "parts": {}});
        fs::write(folder.join("village.surfaces.json"), maps.to_string()).unwrap();
        let site = json!({
            "lower": [-1, -2], "pitch": 1, "shape": [6, 5], "height_mm": vec![0; 30],
            "barriers": [[0.9, 0.9, 1.1, 1.1], [3, 0, 4, 1]],
            "plants": [{"species": "sloe", "root": [1, 1, 0], "angle": 0, "scale": 1},
                       {"species": "sloe", "root": [3, 2, 0], "angle": 0, "scale": 1}],
            "patches": {"Herb": [[0.5, 0.5, 0, 0, 1, 0, 0], [3, 1, 0, 0, 1, 0, 0]]},
            "fires": [[1, 1, 0.1, 0.86]]});
        let corner = |x: f32, y: f32| Vertex {
            position: Vec4::new(x, y, 0.1, 0.8),
            normal: Vec4::Z,
            color: Vec4::new(0.5, 0.5, 0.5, 0.),
            uv: Vec4::ZERO,
        };
        let corners = [corner(0., 0.), corner(2., 0.), corner(2., 2.)];
        let mut bytes = bytemuck::cast_slice(&corners).to_vec();
        bytes.extend_from_slice(bytemuck::cast_slice(&[0u32, 1, 2]));
        fs::write(folder.join("yard.bin"), bytes).unwrap();
        let mut yard = json!({
            "version": 1, "vertices": 3, "triangles": 1, "maps": [["chalk", "ab"]],
            "parts": [{"name": "Hurdle", "triangles": 1, "role": "surface"}],
            "ground": {"lower": [0, -1], "shape": [2, 2], "height_mm": [100, -50, 70, 0]},
            "barriers": [[0, 0, 1, 0.1]], "interiors": [],
            "patches": {"Herb": [[4, 2, 0, 0, 1, 0, 0]], "Hurdle": [[4, 1, 0, 0, 1, 0, 0]]},
            "bare": [[[0, 0], [2, 0], [2, 2], [0, 2]]], "lamps": [[1, 1, 2, 0]], "fires": [[1.2, 1, 0, 0.28]],
            "seats": [{"id": "bench", "house": "west-5", "part": "Hurdle", "sort": "stool",
                       "at": [2, 0, 0.4], "front": [0, 1], "edge": 0.14, "feet": [2, 0.375],
                       "sword": [[2.42, 0.6], [2.42, 1.4]]}]});
        change(&mut yard);
        let file = folder.join("yard.json");
        fs::write(&file, yard.to_string()).unwrap();
        let mut capacity = Capacity {
            vertices: 0,
            indices: 0,
            map_words: 0,
        };
        let annex = Annex::open(&file, &folder.join("village.json"), &mut capacity);
        (serde_json::from_value(site).unwrap(), annex)
    }

    #[test]
    fn a_yard_clears_its_ground_and_stands_on_that_of_the_village() {
        let folder = std::env::temp_dir().join(format!("englandrpg-annex-{}", std::process::id()));
        let (mut site, annex) = files(&folder, |_| {});
        let mut annex = annex.unwrap();
        annex.clear(&mut site).unwrap();
        // The bush within the outline is gone and so is its stem.
        assert_eq!(site.plants.len(), 1);
        assert_eq!(site.barriers, [[3., 0., 4., 1.]]);
        let herbs: Vec<_> = site.patches["Herb"].iter().map(|r| r[0]).collect();
        assert_eq!(herbs, [3., 4.]);
        let mut scene = Scene::load(Path::new("fixtures/room/room.json")).unwrap();
        let (parts, corners) = (scene.parts.len(), scene.vertices.len());
        annex.append(&mut scene, &mut site).unwrap();
        let part = scene.parts.last().unwrap();
        assert_eq!((part.name.as_str(), part.count), ("Hurdle", 1));
        assert!(part.layer.is_none(), "it goes by the map of the village");
        assert_eq!(scene.vertices.last().unwrap().uv.z, 48.);
        assert_eq!(*scene.indices.last().unwrap() as usize, corners + 2);
        assert_eq!(site.instances.len(), 1);
        assert_eq!(site.instances[0].prototype, parts);
        assert_eq!(site.barriers.len(), 2);
        assert_eq!(site.lamps, [[1., 1., 2., 0.]]);
        assert_eq!(site.fires, [[1., 1., 0.1, 0.28]]);
        assert_eq!(site.seats[0].id, "bench");
        // The second and the last point of its field lie no higher.
        let up: Vec<_> = (site.height_mm.iter().enumerate())
            .filter(|(_, z)| **z != 0)
            .collect();
        assert_eq!(up, [(7, &100), (13, &70)]);
        let refused = [
            ("/maps/0/1", json!("cd")),
            ("/triangles", json!(2)),
            ("/ground/shape", json!([0, 0])),
            ("/ground/height_mm", json!([100, -50, 70])),
            ("/version", json!(2)),
            ("/seats/0/sort", json!("throne")),
        ];
        for (at, value) in refused {
            let change =
                |yard: &mut serde_json::Value| *yard.pointer_mut(at).unwrap() = value.clone();
            assert!(files(&folder, change).1.is_err(), "{at}");
        }
        let (mut site, annex) = files(&folder, |yard| {
            yard["bare"] = json!([[[-1, -2], [4, -2], [4, 2], [-1, 2]]]);
            yard["patches"] = json!({});
        });
        assert!(annex.unwrap().clear(&mut site).is_err());
        // Nor may the leaf of a door go with the ground.
        let (mut site, annex) = files(&folder, |_| {});
        let door = json!({"leaf": "Herb", "copy": 1, "at": [0, 0, 0], "yaw": 0,
            "size": 1, "wide": 1, "high": 2, "house": 1, "barred": false, "tended": false});
        site.doors = vec![serde_json::from_value(door).unwrap()];
        let told = annex.unwrap().clear(&mut site).unwrap_err().to_string();
        assert!(told.contains("leaf of a door"), "{told}");
        fs::remove_dir_all(&folder).unwrap();
    }

    #[test]
    fn a_leaf_that_can_be_moved_takes_the_place_of_the_old_one() {
        let name = format!("englandrpg-annex-gone-{}", std::process::id());
        let folder = std::env::temp_dir().join(name);
        let bare = Scene::load(Path::new("fixtures/room/room.json")).unwrap();
        let part = bare.parts.iter().find(|p| p.kind == Kind::Static).unwrap();
        let first = bare.vertices[bare.indices[3 * part.first as usize] as usize].position;
        let [low, high] = [-0.01, 0.01].map(|by| (first.truncate() + by).to_array());
        let taken = |boxes: serde_json::Value| {
            let (mut site, annex) = files(&folder, |yard| yard["gone"] = boxes.clone());
            let mut annex = annex.unwrap();
            annex.clear(&mut site).unwrap();
            let mut scene = Scene::load(Path::new("fixtures/room/room.json")).unwrap();
            annex.append(&mut scene, &mut site).map(|()| scene)
        };
        let scene = taken(json!({ &part.name: [[low, high]] })).unwrap();
        let lower = (bare.vertices.iter().zip(&scene.vertices))
            .filter(|(old, new)| new.position.z == old.position.z - DEEP)
            .count();
        let moved = (bare.vertices.iter().zip(&scene.vertices))
            .filter(|(old, new)| new.position != old.position)
            .count();
        assert!(lower > 0 && lower == moved && moved < bare.vertices.len());
        assert!(taken(json!({ "No such part": [[low, high]] })).is_err());
        let far = [[900., 900., 900.], [901., 901., 901.]];
        assert!(taken(json!({ &part.name: [far] })).is_err());
        fs::remove_dir_all(&folder).unwrap();
    }

    #[test]
    fn a_place_can_use_the_mesh_that_another_one_brings() {
        let folder = std::env::temp_dir().join(format!("englandrpg-pair-{}", std::process::id()));
        let (mut site, first) = files(&folder, |_| {});
        let (_, second) = files(&folder, |yard| {
            yard["parts"][0]["name"] = json!("Trough");
            yard["seats"] = json!([]);
            yard["patches"] = json!({"Hurdle": [[5, 1, 0, 0, 1, 0, 0]]});
            yard["bare"] = json!([]);
        });
        let mut both = [first.unwrap(), second.unwrap()];
        for annex in &mut both {
            annex.clear(&mut site).unwrap();
        }
        let mut scene = Scene::load(Path::new("fixtures/room/room.json")).unwrap();
        let hurdle = scene.parts.len();
        for annex in both {
            annex.append(&mut scene, &mut site).unwrap();
        }
        assert_eq!(site.patches["Hurdle"].len(), 2);
        assert!(site.instances.iter().all(|it| it.prototype == hurdle));
        assert_eq!(site.instances.len(), 2);
        assert_eq!(site.first.get("Hurdle"), Some(&0));
        fs::remove_dir_all(&folder).unwrap();
    }

    #[test]
    fn ground_with_a_corner_that_is_not_there_is_an_error_that_names_the_file() {
        let folder = std::env::temp_dir().join(format!("englandrpg-harm-{}", std::process::id()));
        let _ = files(&folder, |yard| {
            yard["maps"] = json!([]);
            yard["patches"] = json!({});
            yard["fires"] = json!([]);
            yard["sunk"] = json!([[[-9, -9], [9, -9], [9, 9], [-9, 9]]]);
        });
        let maps = json!({"maps": {}, "parts": {}});
        fs::write(folder.join("village.surfaces.json"), maps.to_string()).unwrap();
        // The slab of the yard has no map.
        let yard = folder.join("yard.bin");
        let mut slab = fs::read(&yard).unwrap();
        for corner in 0..3 {
            let map = 64 * corner + 56;
            slab[map..map + 4].copy_from_slice(&(-1f32).to_le_bytes());
        }
        fs::write(&yard, slab).unwrap();
        let room = Path::new("fixtures/room/room.json");
        let mut village: serde_json::Value =
            serde_json::from_slice(&fs::read(room).unwrap()).unwrap();
        village["parts"][0]["name"] = json!("Ground | floor");
        village["site"] = json!({"lower": [-1, -2], "pitch": 1, "shape": [6, 5],
            "height_mm": vec![0; 30], "barriers": []});
        fs::write(folder.join("village.json"), village.to_string()).unwrap();
        let whole = fs::read(room.with_extension("bin")).unwrap();
        let load = |mesh: &[u8]| {
            fs::write(folder.join("village.bin"), mesh).unwrap();
            let wanted = crate::scene::Wanted {
                added: &[&folder.join("yard.json")],
                ..Default::default()
            };
            Scene::load_with(&folder.join("village.json"), wanted)
        };
        load(&whole).unwrap();
        let mut harmed = whole.clone();
        let first = 72 * size_of::<Vertex>();
        harmed[first..first + 4].copy_from_slice(&u32::MAX.to_le_bytes());
        let told = format!("{:#}", load(&harmed).err().unwrap());
        assert!(
            told.contains("village.json") && told.contains("index"),
            "{told}"
        );
        // A list of surfaces from another build is no better than a broken one.
        let maps = json!({"maps": {"oak": {"address": 0, "texels": [4, 4]}}, "parts": {}});
        fs::write(folder.join("village.surfaces.json"), maps.to_string()).unwrap();
        assert!(load(&whole).is_err());
        fs::remove_dir_all(&folder).unwrap();
    }

    #[test]
    fn a_lane_cuts_into_the_ground_and_goes_on_beyond_it() {
        let folder = std::env::temp_dir().join(format!("englandrpg-lane-{}", std::process::id()));
        let (mut site, annex) = files(&folder, |lane| {
            lane["ground"] = json!({"lower": [-3, 0], "shape": [4, 2],
                "height_mm": [-500, -500, -500, 40, -500, -500, -500, -40]});
            lane["sunk"] = json!([[[-9, -1], [0.5, -1], [0.5, 9], [-9, 9]]]);
            lane["bare"] = json!([]);
            lane["plants"] =
                json!([{"species": "sloe", "root": [-2, 1, 0], "angle": 0, "scale": 1}]);
        });
        let mut annex = annex.unwrap();
        annex.clear(&mut site).unwrap();
        assert_eq!(site.plants.len(), 3);
        let mut scene = Scene::load(Path::new("fixtures/room/room.json")).unwrap();
        scene.parts[0].name = "Ground | field".into();
        let old = scene.vertices.clone();
        annex.append(&mut scene, &mut site).unwrap();
        // The field is two metres wider and begins further west.
        assert_eq!((site.lower, site.shape), ([-3., -2.], [8, 5]));
        let row = |y: usize| &site.height_mm[8 * y..8 * (y + 1)];
        assert_eq!(row(0), [0; 8]);
        assert_eq!(row(2), [-500, -500, -500, 40, 0, 0, 0, 0]);
        assert_eq!(row(3), [-500, -500, -500, -40, 0, 0, 0, 0]);
        // Only the old ground within the outline has gone down.
        let part = &scene.parts[0];
        let own = 3 * part.first as usize..3 * (part.first + part.count) as usize;
        for (id, (new, old)) in scene.vertices.iter().zip(&old).enumerate() {
            let ground = scene.indices[own.clone()].contains(&(id as u32));
            let outline = Outline::new(&[[-9., -1.], [0.5, -1.], [0.5, 9.], [-9., 9.]]);
            let within = outline.holds(old.position.truncate().truncate());
            assert_eq!(new.position.z < old.position.z, ground && within);
        }
        fs::remove_dir_all(&folder).unwrap();
    }

    /// Where the old ground ends in the middle of its faces nobody looks down
    /// between them.
    #[test]
    fn the_old_ground_leaves_no_hole_at_the_edge_of_the_new_one() {
        let folder = std::env::temp_dir().join(format!("englandrpg-edge-{}", std::process::id()));
        let (mut site, annex) = files(&folder, |lane| {
            lane["ground"] = json!({"lower": [0, 0], "shape": [6, 3], "height_mm": vec![200; 18]});
            lane["sunk"] = json!([[[1.5, -1], [9, -1], [9, 9], [1.5, 9]]]);
        });
        let mut scene = Scene::load(Path::new("fixtures/room/room.json")).unwrap();
        scene.parts.truncate(1);
        let part = &mut scene.parts[0];
        (part.name, part.first, part.count) = ("Ground | field".into(), 0, 8);
        scene.vertices = (0..10)
            .map(|i| Vertex {
                position: Vec4::new((i / 2) as f32, (i % 2) as f32, 0.5, 0.8),
                normal: Vec4::Z,
                color: Vec4::ZERO,
                uv: Vec4::ZERO,
            })
            .collect();
        scene.wind.clear();
        let strip = (0..8).flat_map(|i| [i, i + 1, i + 2]);
        scene.indices = strip.collect();
        let mut annex = annex.unwrap();
        annex.clear(&mut site).unwrap();
        annex.append(&mut scene, &mut site).unwrap();
        let heights: Vec<_> = (0..10).map(|i| scene.vertices[i].position.z).collect();
        assert_eq!(heights[..4], [0.5; 4]);
        for z in &heights[4..6] {
            assert!((z - (0.2 - JUST)).abs() < 1e-6, "{z}");
        }
        assert_eq!(heights[6..], [0.5 - UNDER; 4]);
        fs::remove_dir_all(&folder).unwrap();
    }

    #[test]
    fn ground_with_few_points_goes_on_between_them() {
        let field = |heights: [i32; 4]| Field {
            lower: [0., 0.],
            shape: [2, 2],
            height_mm: heights.to_vec(),
            step: 4,
            only: false,
        };
        let whole = field([0, 400, 800, 1200]);
        assert_eq!(whole.reach(), [5, 5]);
        assert_eq!([whole.height(4, 0), whole.height(0, 4)], [400, 800]);
        assert_eq!([whole.height(1, 0), whole.height(2, 2)], [100, 600]);
        // Next to a point without ground there is none, but its own neighbours keep theirs.
        let rim = field([0, 400, -400_000, 1200]);
        assert_eq!([rim.height(2, 0), rim.height(4, 2)], [200, 800]);
        assert!(rim.height(1, 1) <= NOTHING);
    }

    #[test]
    fn a_painted_wall_brings_its_own_chart() {
        let folder = std::env::temp_dir().join(format!("englandrpg-chart-{}", std::process::id()));
        let paint = |yard: &mut serde_json::Value| {
            yard["maps"] = json!([]);
            yard["charts"] = json!(["paint"]);
        };
        assert!(files(&folder, paint).1.is_err(), "there is no such file");
        let record = [
            2u32,
            1,
            0xff00_0001,
            0xff00_0002,
            3,
            4,
            0xff00_0500,
            0xff00_0600,
        ];
        fs::write(folder.join("paint.maps"), bytemuck::cast_slice(&record)).unwrap();
        let (mut site, annex) = files(&folder, paint);
        let mut scene = Scene::load(Path::new("fixtures/room/room.json")).unwrap();
        let mut annex = annex.unwrap();
        annex.clear(&mut site).unwrap();
        annex.append(&mut scene, &mut site).unwrap();
        let at = scene.vertices.last().unwrap().uv.z as usize;
        assert_eq!(scene.maps[at..], record);
        assert!(scene.parts.last().unwrap().layer == Some(Layer::Plaster));
        fs::remove_dir_all(&folder).unwrap();
    }

    #[test]
    fn a_point_is_found_within_an_outline_that_turns_back() {
        let l = [[0., 0.], [3., 0.], [3., 1.], [1., 1.], [1., 3.], [0., 3.]];
        for (p, within) in [
            ([0.5, 2.5], true),
            ([2.5, 0.5], true),
            ([2., 2.], false),
            ([-1., 0.5], false),
        ] {
            assert_eq!(Outline::new(&l).holds(p.into()), within, "{p:?}");
        }
        assert!(!Outlines::new(&[vec![]]).hold(Vec2::ZERO));
    }

    #[test]
    fn a_long_outline_with_a_hole_is_the_same_in_bands() {
        // A ring of land, cut open along a slit, round a village.
        let mut line: Vec<[f32; 2]> = vec![[-20., -31.], [25., -30.], [22., 27.], [-19., 33.]];
        line.extend([
            [-20., -31.],
            [-6., -5.],
            [-7., 8.],
            [5., 9.],
            [6., -4.],
            [-6., -5.],
        ]);
        let ring = Outline::new(&line);
        let slow = |p: Vec2| {
            let sides = (0..line.len()).map(|i| [line[(i + line.len() - 1) % line.len()], line[i]]);
            let crossed = sides.filter(|&[a, b]| {
                (a[1] > p.y) != (b[1] > p.y)
                    && p.x < a[0] + (p.y - a[1]) / (b[1] - a[1]) * (b[0] - a[0])
            });
            crossed.count() % 2 == 1
        };
        for i in 0..4900 {
            let p = Vec2::new((i % 70) as f32, (i / 70) as f32) * 1.03 - 35.7;
            assert_eq!(ring.holds(p), slow(p), "{p}");
        }
        assert!(ring.holds(Vec2::new(-12., 0.)) && !ring.holds(Vec2::ZERO));
    }

    #[test]
    fn new_heights_count_alone_where_they_say_so() {
        let mut site: Site = serde_json::from_value(json!({
            "lower": [0, 0], "pitch": 1, "shape": [3, 2], "height_mm": [500, 500, 500, 500, 500, 500],
            "barriers": [], "plants": [], "patches": {}, "fires": []}))
        .unwrap();
        let mut field = Field {
            lower: [1., 0.],
            shape: [2, 2],
            height_mm: vec![100, -400_000, 700, 200],
            step: 1,
            only: true,
        };
        let none = Outlines::new(&[]);
        raise(&mut site, &field, &none).unwrap();
        assert_eq!(site.height_mm, [500, 100, 500, 500, 700, 200]);
        field.only = false;
        site.height_mm = vec![500; 6];
        raise(&mut site, &field, &none).unwrap();
        assert_eq!(site.height_mm, [500, 500, 500, 500, 700, 500]);
        // Within the outline of a house next door it is silent as well.
        let house = Outlines::new(&[vec![[-1., -1.], [9., -1.], [9., 9.], [-1., 9.]]]);
        site.height_mm = vec![500; 6];
        raise(&mut site, &field, &house).unwrap();
        assert_eq!(site.height_mm, [500, 100, 500, 500, 700, 200]);
    }
}
