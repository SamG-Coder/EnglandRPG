//! Optional layer audit for a complete fitting. Pose every item exactly as
//! articulate.comp does, then measure how much of an inner surface comes out
//! through the garment over it. No GPU, no pictures and no tolerance by eye.
//! "Seen" is what a player sees of it on the worst of 13 sides. That includes
//! a layer inside out, which is covered on the standing man and has the outside
//! of its cover close behind it. The rest lies under a further garment or
//! between two limbs. Skin that the game never draws under a whole shirt
//! (scene/resident/layers.rs) is left out, and the rest of it draws in as it does
//! there (people/under.rs). CLOTH_DEEP counts all of it where it is and moves the
//! cloth as on a man with a wound, where one sees all of it.
//!
//!     CLOTH_FIT=.../resident.json cargo test --release audit_layers -- --ignored --nocapture
//!
//! CLOTH_POSES and CLOTH_ACTOR replay one actor of a recorded fight. Without
//! them the fitted walk is used. CLOTH_DUMP writes selected posed meshes.
//! CLOTH_BASE is a fitting that supplies any mesh missing from a trial.
//! CLOTH_WHERE lists so many places with the most overlap for every pair.
//! CLOTH_UNEVEN drops frames, so 17 to 100 ms pass between the poses.
//! CLOTH_ONLY=body,shirt counts just these layers, which is much quicker.
//! CLOTH_EVERY takes one frame in so many.
//! CLOTH_SWINGS lets him strike twice with a sword instead of walking.
//! CLOTH_NODES writes what each node of a garment is to that folder.
//! CLOTH_REACHES lets him lift both arms to the side and over his head, before
//! him, across his chest and behind him instead.
//! CLOTH_STOOPS lets him take something from the ground and stand up again, and
//! trace_outfit says how far each hem has crept up over his hips by then.
//!
//! trace_outfit follows the solver without any mesh. CLOTH_HOLD keeps the man
//! still from that frame on. CLOTH_STAND lets him stand for so many seconds as
//! in play instead, and CLOTH_ON puts everything on him at that picture.
//! CLOTH_TRACE and CLOTH_BODY write the nodes and the places on the skin.
//! CLOTH_NECK holds the neckline as on the player of the living village.
//! CLOTH_FLOOR is the height of a level floor in place of the ground under him.
mod armpit;
mod studio;

use super::*;
use crate::people::{
    Frame, JOINTS, Locomotion, Rigid, Shoulders, Walk,
    skeleton::{ARM, FOREARM, HAND, PELVIS, finger, limb},
    under, weights,
};
use anyhow::{Context, Result, ensure};
use serde::Deserialize;
use std::{
    collections::{BTreeMap, HashMap, HashSet},
    fs::File,
    io::{BufRead, BufReader, Read, Write},
    path::{Path, PathBuf},
    sync::{Mutex, atomic},
    time::Instant,
};

#[derive(Deserialize)]
struct Fitting {
    yaw: f32,
    motion: Walk,
    items: Vec<Item>,
}

#[derive(Deserialize)]
struct Item {
    slot: String,
    asset: String,
    vertices: usize,
    triangles: usize,
    fabric: Option<Fabric>,
    spread: Option<f32>,
    sections: Vec<Section>,
}

#[derive(Deserialize)]
struct Section {
    layer: String,
    triangles: usize,
}

#[derive(Deserialize)]
struct Pose {
    time: f32,
    root: [f32; 3],
    facing: [f32; 4],
    joints: Vec<[f32; 7]>,
    bath: Option<f32>,
}

/// Which tube of the clothing a point belongs to. A sleeve lying against the
/// ribs is not a hole in the shirt body, so only like is compared with like.
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Debug)]
enum Tube {
    Arm(usize),
    Trunk,
    Leg(usize),
    Bare,
}

struct Mesh {
    slot: String,
    rest: Vec<Vec3>,
    normal: Vec<Vec3>,
    faces: Vec<[u32; 3]>,
    tube: Vec<Tube>,
    /// Area share of each vertex in square metres.
    area: Vec<f32>,
    /// Within a few millimetres of an open edge.
    rim: Vec<bool>,
    /// Close to the armhole, where a sleeve and its body panel must meet.
    joined: Vec<bool>,
    /// 1 where the corners of a face run anticlockwise seen from outside.
    winding: f32,
    skin: Vec<Weights>,
    /// How far his skin draws in under what he has on, if it does.
    ways: Vec<Vec3>,
    links: Option<(Vec<Attachment>, bool)>,
}

fn floats(file: &mut impl Read, n: usize) -> Result<Vec<f32>> {
    let mut v = vec![0f32; n];
    file.read_exact(bytemuck::cast_slice_mut(&mut v))?;
    Ok(v)
}

/// The file with the mesh of a piece.
fn mesh(root: &Path, item: &Item) -> PathBuf {
    let name = format!("{}.bin", item.asset);
    let path = root.join(&name);
    match std::env::var_os("CLOTH_BASE") {
        Some(base) if !path.exists() => Path::new(&base).join(name),
        _ => path,
    }
}

fn load(root: &Path, item: &Item, walk: &Walk, pattern: Option<&Pattern>) -> Result<Option<Mesh>> {
    let mut file = BufReader::new(File::open(mesh(root, item))?);
    let raw = floats(&mut file, item.vertices * 16)?;
    let mut index = vec![0u32; item.triangles * 3];
    file.read_exact(bytemuck::cast_slice_mut(&mut index))?;
    // Only opaque skin matters on the body. Hair and eyes are separate.
    let mut faces = vec![];
    // Linen that came with the body moves with the hips, never with an arm.
    let mut lower = vec![item.slot != "body"; item.vertices];
    let mut at = 0;
    for s in &item.sections {
        let end = at + s.triangles;
        if s.layer == "cloth" {
            for &k in &index[at * 3..end * 3] {
                lower[k as usize] = true;
            }
        }
        if item.slot != "body" || matches!(s.layer.as_str(), "skin" | "cloth") {
            faces.extend(
                index[at * 3..end * 3]
                    .chunks_exact(3)
                    .map(|t| [t[0], t[1], t[2]]),
            );
        }
        at = end;
    }
    if faces.is_empty() {
        return Ok(None);
    }
    let mut ids = vec![u32::MAX; item.vertices];
    let mut used = vec![];
    for f in &mut faces {
        for k in f {
            let id = &mut ids[*k as usize];
            if *id == u32::MAX {
                *id = used.len() as u32;
                used.push(*k as usize);
            }
            *k = *id;
        }
    }
    let point = |i: usize| Vec3::from_slice(&raw[i * 16..]);
    let rest: Vec<_> = used.iter().map(|&i| point(i)).collect();
    let normal: Vec<_> = used
        .iter()
        .map(|&i| Vec3::from_slice(&raw[i * 16 + 4..]))
        .collect();
    let skin: Vec<_> = rest
        .iter()
        .zip(&used)
        .map(|(&p, &i)| {
            let region = if lower[i] {
                Region::Lower
            } else {
                Region::Body
            };
            weights(p, walk, region, None)
        })
        .collect();
    let links = pattern.map(|p| {
        let list: Vec<_> = used.iter().map(|&i| p.attachments[i]).collect();
        (list, !p.sleeves.is_empty())
    });
    let h = walk.stature;
    let tube = rest
        .iter()
        .enumerate()
        .map(|(i, p)| {
            let side = usize::from(p.x > 0.);
            if let Some(pattern) = pattern.filter(|p| !p.sleeves.is_empty()) {
                let a = pattern.attachments[used[i]];
                let on = a
                    .corner
                    .iter()
                    .filter(|&&k| pattern.sleeves[k as usize] > 127)
                    .count();
                return if on >= 3 {
                    Tube::Arm(side)
                } else {
                    Tube::Trunk
                };
            }
            let leg = p.z < 0.80 + 0.696 * h && p.x.abs() > 0.012;
            if item.slot != "body" {
                return match item.slot.as_str() {
                    "girdle" | "buckle" => Tube::Trunk,
                    "braies" if !leg => Tube::Trunk,
                    _ => Tube::Leg(side),
                };
            }
            // The wearer's own neck, hands and head are meant to be seen.
            let joint = skin[i].dominant();
            let part = (joint >= limb(0) && joint < finger(0, 0)).then(|| (joint - limb(0)) % 8);
            match part {
                Some(ARM | FOREARM) => Tube::Arm(side),
                Some(HAND) => Tube::Bare,
                None if joint >= finger(0, 0) => Tube::Bare,
                _ if p.z > 1.40 + 0.956 * h => Tube::Bare,
                _ if leg => Tube::Leg(side),
                _ => Tube::Trunk,
            }
        })
        .collect();
    let mut area = vec![0f32; rest.len()];
    let mut edges = HashMap::<(u32, u32), u32>::new();
    for f in &faces {
        let [a, b, c] = f.map(|k| rest[k as usize]);
        let s = (b - a).cross(c - a).length() / 6.;
        for &k in f {
            area[k as usize] += s;
        }
    }
    // Seams duplicate vertices. Weld by position before looking for an edge.
    let key = |p: Vec3| (p * 20000.).round().as_ivec3().to_array();
    let mut weld = HashMap::new();
    let same: Vec<u32> = rest
        .iter()
        .enumerate()
        .map(|(i, &p)| *weld.entry(key(p)).or_insert(i as u32))
        .collect();
    if item.slot != "body" {
        for f in &faces {
            for i in 0..3 {
                let (a, b) = (same[f[i] as usize], same[f[(i + 1) % 3] as usize]);
                *edges.entry((a.min(b), a.max(b))).or_default() += 1;
            }
        }
    }
    let open: Vec<Vec3> = edges
        .iter()
        .filter(|e| *e.1 == 1)
        .map(|((a, _), _)| rest[*a as usize])
        .collect();
    let grid = Grid::new(&open, 0.012);
    let rim = rest
        .iter()
        .map(|&p| grid.nearest(&open, p, 0.012, |_| true).is_some())
        .collect();
    let mut joined = vec![false; rest.len()];
    if let Some(p) = pattern.filter(|p| !p.sleeves.is_empty()) {
        let on = |k: usize| p.sleeves[k] > 127;
        let mut seam: Vec<Vec3> = p
            .cells
            .iter()
            .filter(|c| c.iter().any(|&k| on(k.into())) && !c.iter().all(|&k| on(k.into())))
            .flat_map(|c| c.map(|k| p.nodes[k as usize].point))
            .collect();
        // The pieces of a hanging garment meet at nodes in the same place.
        let sides = [false, true].map(|side| {
            let own = p.nodes.iter().enumerate().filter(|&(k, _)| on(k) == side);
            own.map(|(_, n)| key(n.point)).collect::<HashSet<_>>()
        });
        let shared = sides[0].intersection(&sides[1]);
        seam.extend(shared.map(|&k| glam::IVec3::from(k).as_vec3() / 20000.));
        let near = Grid::new(&seam, 0.02);
        for (j, &p) in joined.iter_mut().zip(&rest) {
            *j = near.nearest(&seam, p, 0.045, |_| true).is_some();
        }
    }
    let outward = |f: &[u32; 3]| {
        let [a, b, c] = f.map(|k| rest[k as usize]);
        let n = (b - a).cross(c - a);
        n.dot(f.iter().map(|&k| normal[k as usize]).sum::<Vec3>())
    };
    let winding = faces.iter().map(outward).sum::<f32>().signum();
    Ok(Some(Mesh {
        slot: item.slot.clone(),
        rest,
        normal,
        faces,
        tube,
        area,
        rim,
        joined,
        winding,
        skin,
        ways: vec![],
        links,
    }))
}

/// Uniform cells over a posed point set.
struct Grid {
    cell: f32,
    low: Vec3,
    size: [usize; 3],
    first: Vec<u32>,
    list: Vec<u32>,
}

impl Grid {
    fn new(points: &[Vec3], cell: f32) -> Self {
        let mut low = Vec3::INFINITY;
        let mut high = Vec3::NEG_INFINITY;
        for &p in points {
            low = low.min(p);
            high = high.max(p);
        }
        if points.is_empty() {
            (low, high) = (Vec3::ZERO, Vec3::ZERO);
        }
        let size = ((high - low) / cell)
            .as_uvec3()
            .to_array()
            .map(|k| k as usize + 1);
        let mut first = vec![0u32; size.iter().product::<usize>() + 1];
        let at = |p: Vec3| {
            let c = ((p - low) / cell).as_uvec3().to_array().map(|k| k as usize);
            c[0] + size[0] * (c[1] + size[1] * c[2])
        };
        for &p in points {
            first[at(p) + 1] += 1;
        }
        for i in 1..first.len() {
            first[i] += first[i - 1];
        }
        let mut fill = first.clone();
        let mut list = vec![0; points.len()];
        for (i, &p) in points.iter().enumerate() {
            let k = &mut fill[at(p)];
            list[*k as usize] = i as u32;
            *k += 1;
        }
        Self {
            cell,
            low,
            size,
            first,
            list,
        }
    }

    fn nearest(
        &self,
        points: &[Vec3],
        p: Vec3,
        reach: f32,
        keep: impl Fn(usize) -> bool,
    ) -> Option<(usize, f32)> {
        let lo = (p - reach - self.low) / self.cell;
        let hi = (p + reach - self.low) / self.cell;
        let mut best = None;
        let mut limit = reach * reach;
        let range = |k: usize| {
            let a = lo[k].floor().max(0.) as usize;
            let b = (hi[k].floor().max(-1.) as isize).min(self.size[k] as isize - 1);
            a..(b + 1).max(a as isize) as usize
        };
        for z in range(2) {
            for y in range(1) {
                for x in range(0) {
                    let c = x + self.size[0] * (y + self.size[1] * z);
                    for &i in &self.list[self.first[c] as usize..self.first[c + 1] as usize] {
                        let d = points[i as usize].distance_squared(p);
                        if d < limit && keep(i as usize) {
                            limit = d;
                            best = Some(i as usize);
                        }
                    }
                }
            }
        }
        best.map(|i| (i, limit.sqrt()))
    }
}

impl Mesh {
    fn places(&self) -> Vec<under::Place> {
        let all = self.rest.iter().zip(&self.normal);
        all.map(|(&p, &n)| [p, n]).collect()
    }

    /// Without the faces of which every corner is one of these.
    fn leave_out(&mut self, these: &[bool]) {
        let gone = |f: &[u32; 3]| f.iter().all(|&k| these[k as usize]);
        self.faces.retain(|f| !gone(f));
        let mut stays = vec![false; self.rest.len()];
        for &k in self.faces.iter().flatten() {
            stays[k as usize] = true;
        }
        for (area, _) in self.area.iter_mut().zip(stays).filter(|it| !it.1) {
            *area = 0.;
        }
    }

    /// The same arithmetic as articulate.comp.
    fn pose(
        &self,
        bones: &[[[f32; 4]; 2]; JOINTS],
        base: &[Vec3],
        moved: &[Correction],
    ) -> (Vec<Vec3>, Vec<Vec3>) {
        let mut points = Vec::with_capacity(self.rest.len());
        let mut normals = Vec::with_capacity(self.rest.len());
        for i in 0..self.rest.len() {
            let Some((links, fitted)) = &self.links else {
                let r = self.skin[i].resolve(bones);
                let way = self.ways.get(i).copied().unwrap_or_default();
                points.push(r.point(self.rest[i] + way));
                normals.push(r.rotation * self.normal[i]);
                continue;
            };
            let a = links[i];
            let [u, v] = a.uv.map(|t| f32::from(t) / 65535.);
            let mix = [(1. - u) * (1. - v), u * (1. - v), (1. - u) * v, u * v];
            let mut p = Vec3::ZERO;
            let mut n = self.normal[i];
            if !fitted {
                let r = self.skin[i].resolve(bones);
                p = r.point(self.rest[i]);
                n = r.rotation * n;
            }
            let mut turn = Vec4::ZERO;
            let mut anchor = Vec3::ZERO;
            for (k, w) in a.corner.into_iter().zip(mix) {
                let c = moved[k as usize];
                p += c.displacement.truncate() * w;
                turn += c.rotation * if turn.dot(c.rotation) < 0. { -w } else { w };
                anchor += base[k as usize] * w;
            }
            let turn = Quat::from_vec4(turn.normalize());
            if *fitted {
                p += turn * (self.rest[i] - anchor);
            }
            points.push(p);
            normals.push(turn * n);
        }
        (points, normals)
    }
}

/// Seen and whole overlap in cubes of 50 mm of the fitted pose.
type Places = HashMap<[i32; 3], [f64; 2]>;

fn place(p: Vec3) -> [i32; 3] {
    (p / 0.05).floor().as_ivec3().to_array()
}

/// A layer that lies over another one, and not only beside it.
fn covers(inner: Tube, outer: Tube) -> bool {
    match (inner, outer) {
        (Tube::Bare, _) => false,
        (Tube::Arm(x), Tube::Arm(y)) | (Tube::Leg(x), Tube::Leg(y)) => x == y,
        (Tube::Arm(_), _) | (_, Tube::Arm(_)) | (Tube::Trunk, Tube::Leg(_)) => false,
        _ => true,
    }
}

/// Every layer with those that belong over it. Boots stand under a skirt and
/// cloth hangs over a belt.
fn pairs(meshes: &[Mesh]) -> impl Iterator<Item = (usize, usize)> {
    (0..meshes.len()).flat_map(move |o| {
        let all = (0..o).filter(move |&i| {
            let [inner, outer] = [i, o].map(|k| meshes[k].slot.as_str());
            !inner.starts_with("boot")
                && inner != "girdle"
                && outer != "buckle"
                && (inner, outer) != ("cote", "girdle")
        });
        all.map(move |i| (i, o))
    })
}

#[derive(Clone, Copy)]
struct Hit {
    depth: f32,
    mesh: u32,
    point: u32,
}

/// The whole figure from one side.
struct Look {
    toward: Vec3,
    right: Vec3,
    up: Vec3,
    low: Vec2,
    size: [usize; 2],
    /// Nearest surface, whatever its side.
    first: Vec<Hit>,
    /// Nearest outside of each garment.
    outside: Vec<Vec<Hit>>,
}

const PIXEL: f32 = 0.002;

impl Look {
    /// So many level sides all round.
    fn level(n: usize, rise: f32) -> impl Iterator<Item = Vec3> {
        (0..n).map(move |k| {
            let a = k as f32 / n as f32 * std::f32::consts::TAU;
            Vec3::new(a.cos(), a.sin(), rise).normalize()
        })
    }

    /// From level to straight above, but not from under the ground.
    fn sides() -> impl Iterator<Item = Vec3> {
        let above = Self::level(4, 1.).chain([Vec3::Z]);
        Self::level(8, 0.).chain(above)
    }

    fn new(toward: Vec3, meshes: &[Mesh], posed: &[(Vec<Vec3>, Vec<Vec3>)]) -> Self {
        let right = toward.any_orthonormal_vector();
        let up = toward.cross(right);
        let flat = |p: Vec3| Vec2::new(p.dot(right), p.dot(up)) / PIXEL;
        let (mut low, mut high) = (Vec2::INFINITY, Vec2::NEG_INFINITY);
        for &p in posed.iter().flat_map(|(points, _)| points) {
            low = low.min(flat(p));
            high = high.max(flat(p));
        }
        let size = (high - low).as_uvec2().to_array().map(|k| k as usize + 2);
        let none = Hit {
            depth: f32::NEG_INFINITY,
            mesh: 0,
            point: 0,
        };
        let empty = vec![none; size[0] * size[1]];
        let mut first = empty.clone();
        let mut outside = vec![];
        for (n, (m, (points, _))) in meshes.iter().zip(posed).enumerate() {
            let mut out = if n == 0 { vec![] } else { empty.clone() };
            for f in &m.faces {
                let p = f.map(|k| points[k as usize]);
                let n3 = (p[1] - p[0]).cross(p[2] - p[0]);
                // A surface seen at a glancing angle proves nothing.
                let faces = n > 0 && n3.dot(toward) * m.winding > 0.25 * n3.length();
                let corners = p.map(|p| (flat(p) - low).extend(p.dot(toward)));
                Self::draw(corners, size, |at, depth, corner| {
                    let hit = Hit {
                        depth,
                        mesh: n as u32,
                        point: f[corner],
                    };
                    if depth > first[at].depth {
                        first[at] = hit;
                    }
                    if faces && depth > out[at].depth {
                        out[at] = hit;
                    }
                });
            }
            outside.push(out);
        }
        Self {
            toward,
            right,
            up,
            low,
            size,
            first,
            outside,
        }
    }

    /// Every pixel of a triangle with its depth and nearest corner.
    fn draw(corners: [Vec3; 3], size: [usize; 2], mut set: impl FnMut(usize, f32, usize)) {
        let [a, b, c] = corners;
        let first = a.min(b).min(c).ceil().max(Vec3::ZERO);
        let last = a.max(b).max(c).floor();
        let (u, v) = (b - a, c - a);
        let area = u.truncate().perp_dot(v.truncate());
        if area.abs() < 1e-9 || last.x < first.x || last.y < first.y {
            return;
        }
        for y in first.y as usize..=last.y as usize {
            for x in first.x as usize..=last.x as usize {
                let p = Vec2::new(x as f32, y as f32) - a.truncate();
                let s = p.perp_dot(v.truncate()) / area;
                let t = u.truncate().perp_dot(p) / area;
                let r = 1. - s - t;
                if s >= 0. && t >= 0. && r >= 0. {
                    let corner = if r >= s.max(t) {
                        0
                    } else {
                        1 + usize::from(t > s)
                    };
                    set(y * size[0] + x, a.z + s * u.z + t * v.z, corner);
                }
            }
        }
    }

    /// The outside of a garment lies in front of the point.
    fn behind(&self, garment: usize, p: Vec3) -> bool {
        let at = Vec2::new(p.dot(self.right), p.dot(self.up)) / PIXEL - self.low;
        let [x, y] = at.round().as_uvec2().to_array().map(|k| k as usize);
        self.outside[garment][y * self.size[0] + x].depth > p.dot(self.toward)
    }

    /// Area on this side of every layer that has come out through its cover.
    fn shown(
        &self,
        meshes: &[Mesh],
        hidden: &Hidden,
        out: &Hidden,
    ) -> BTreeMap<(usize, usize), Shown> {
        let mut all = BTreeMap::<_, Shown>::new();
        for (at, hit) in self.first.iter().enumerate() {
            let (i, k) = (hit.mesh as usize, hit.point as usize);
            for o in i + 1..meshes.len() {
                let Some(hidden) = hidden.get(&(i, o)) else {
                    continue;
                };
                let over = &self.outside[o][at];
                let close = hit.depth - over.depth < 0.02
                    && covers(meshes[i].tube[k], meshes[o].tube[over.point as usize]);
                if hidden[k] && close || out[&(i, o)][k] {
                    let area = f64::from(PIXEL * PIXEL);
                    let sum = all.entry((i, o)).or_default();
                    sum.area += area;
                    sum.places.entry(place(meshes[i].rest[k])).or_default()[0] += area;
                }
            }
        }
        all
    }
}

#[derive(Default)]
struct Shown {
    area: f64,
    places: Places,
}

/// Points of each layer against a garment above it.
type Hidden = BTreeMap<(usize, usize), Vec<bool>>;

/// Those that the garment hides on the standing man.
fn hidden(meshes: &[Mesh]) -> Hidden {
    let rest = |m: &Mesh| (m.rest.clone(), m.normal.clone());
    let posed: Vec<_> = meshes.iter().map(rest).collect();
    let all = |(i, o): (usize, usize)| ((i, o), vec![true; meshes[i].rest.len()]);
    let mut hidden: Hidden = pairs(meshes).map(all).collect();
    for side in Look::sides() {
        let look = Look::new(side, meshes, &posed);
        for (&(i, o), list) in &mut hidden {
            let m = &meshes[i];
            for (k, h) in list.iter_mut().enumerate() {
                *h &= m.normal[k].dot(side) < 0.3 || look.behind(o, m.rest[k]);
            }
        }
    }
    hidden
}

#[derive(Default, Clone)]
struct Tally {
    covered: f64,
    through: f64,
    peak: f64,
    seen: f64,
    seen_peak: f64,
    worst: f32,
    worst_at: f32,
    frames: u32,
    places: Places,
    /// Seen overlap in every frame that has any.
    when: Vec<(f64, usize)>,
}

#[derive(Default)]
struct Overlap {
    covered: f64,
    area: f64,
    worst: f32,
    places: Places,
    /// Which points have come out.
    out: Vec<bool>,
}

impl Overlap {
    fn new(m: &Mesh) -> Self {
        Self {
            out: vec![false; m.rest.len()],
            ..Self::default()
        }
    }

    fn add(&mut self, m: &Mesh, i: usize, depth: f32) {
        // Half a millimetre is below the thickness of either cloth.
        if depth > 0.0005 {
            self.out[i] = true;
            let area = f64::from(m.area[i]);
            self.area += area;
            self.worst = self.worst.max(depth);
            self.places.entry(place(m.rest[i])).or_default()[1] += area;
        }
    }
}

/// Area of `inner` lying outside `outer` in square metres. Points near an
/// opening are not covered and points beyond reach have no partner. A calf
/// that is folded against the outside of a skirt faces it and has not come
/// through.
fn through(
    inner: (&Mesh, &[Vec3], &[Vec3]),
    outer: (&Mesh, &[Vec3], &[Vec3]),
    grid: &Grid,
) -> Overlap {
    let (a, points, facing) = inner;
    let mut sum = Overlap::new(a);
    let (b, over, normal) = outer;
    for i in 0..points.len() {
        if a.tube[i] == Tube::Bare || a.area[i] == 0. {
            continue;
        }
        let like = |k: usize| covers(a.tube[i], b.tube[k]);
        let near = |reach| grid.nearest(over, points[i], reach, like);
        let Some((k, _)) = near(0.007).or_else(|| near(0.03)) else {
            continue;
        };
        if b.rim[k] {
            continue;
        }
        sum.covered += f64::from(a.area[i]);
        if facing[i].dot(normal[k]) > 0. {
            sum.add(a, i, (points[i] - over[k]).dot(normal[k]));
        }
    }
    sum
}

/// Area of a sleeve that has sunk through the body panel of its own garment.
fn sunk(m: &Mesh, points: &[Vec3], normal: &[Vec3], grid: &Grid) -> Overlap {
    let mut sum = Overlap::new(m);
    for i in 0..points.len() {
        if !matches!(m.tube[i], Tube::Arm(_)) || m.joined[i] || m.area[i] == 0. {
            continue;
        }
        sum.covered += f64::from(m.area[i]);
        let body = |k: usize| m.tube[k] == Tube::Trunk;
        let near = |reach| grid.nearest(points, points[i], reach, body);
        let Some((k, _)) = near(0.007).or_else(|| near(0.03)) else {
            continue;
        };
        if !m.rim[k] {
            sum.add(m, i, (points[k] - points[i]).dot(normal[k]));
        }
    }
    sum
}

/// How far each cuff has slid from the wrist towards the fingers, in metres.
fn cuffs(m: &Mesh, points: &[Vec3], frame: &Frame, stature: f32) -> [f32; 2] {
    [0, 1].map(|side| {
        let hand = frame.joints[limb(side) + HAND];
        let back = hand.rotation.conjugate();
        let wrist = 0.854 + 0.478 * stature;
        let mut reach = f32::NEG_INFINITY;
        for (i, p) in points.iter().enumerate() {
            if m.tube[i] == Tube::Arm(side) && m.rim[i] {
                reach = reach.max(wrist - (back * (*p - hand.offset)).z);
            }
        }
        reach
    })
}

fn frames(fit: &Fitting) -> Result<Vec<Frame>> {
    if std::env::var_os("CLOTH_SWINGS").is_some() {
        return Ok(swings(&his_walk(Path::new(&std::env::var("CLOTH_FIT")?))?));
    }
    if std::env::var_os("CLOTH_REACHES").is_some() {
        let walk = his_walk(Path::new(&std::env::var("CLOTH_FIT")?))?;
        return Ok(reaches(&walk));
    }
    if std::env::var_os("CLOTH_STOOPS").is_some() {
        let walk = his_walk(Path::new(&std::env::var("CLOTH_FIT")?))?;
        return Ok(stoops(&walk));
    }
    let Ok(path) = std::env::var("CLOTH_POSES") else {
        // He has everything on, so his arms make room for the thickest piece.
        let own = fit.motion.spread();
        let wide = fit.items.iter().filter_map(|i| i.spread);
        fit.motion.make_room(wide.fold(own, f32::max) - own);
        // He stands for so many seconds as in play.
        if let Ok(seconds) = std::env::var("CLOTH_STAND") {
            let mut actor = Locomotion::new(Vec3::ZERO, 0.);
            let count = (60. * seconds.parse::<f32>()?) as usize;
            let next = |_| actor.step(&fit.motion, Vec3::ZERO, 1. / 60., |_| 0.);
            return Ok((0..count).map(next).map(|step| step.frame).collect());
        }
        let end = ((fit.motion.end() + 0.6) * 60.) as usize;
        let facing = Quat::from_rotation_z(fit.yaw);
        return Ok((0..end)
            .map(|i| {
                let mut f = fit.motion.sample(i as f32 / 60.);
                f.facing = Some(facing);
                f.root = facing * f.root;
                f
            })
            .collect());
    };
    let actor: usize = std::env::var("CLOTH_ACTOR")
        .unwrap_or_default()
        .parse()
        .unwrap_or(0);
    BufReader::new(File::open(path)?)
        .lines()
        .map(|line| {
            let mut poses: Vec<Pose> = serde_json::from_str(&line?)?;
            ensure!(actor < poses.len(), "no such actor");
            let p = poses.swap_remove(actor);
            ensure!(p.joints.len() == JOINTS, "wrong skeleton");
            Ok(Frame {
                time: p.time,
                root: p.root.into(),
                facing: Some(Quat::from_array(p.facing).normalize()),
                joints: std::array::from_fn(|i| {
                    let [x, y, z, w, a, b, c] = p.joints[i];
                    Rigid {
                        rotation: Quat::from_xyzw(x, y, z, w).normalize(),
                        offset: Vec3::new(a, b, c),
                    }
                }),
                press: None,
                bath: p.bath,
                again: false,
            })
        })
        .collect()
}

/// He strikes twice with a sword, in 60 pictures a second.
fn swings(walk: &Arc<Walk>) -> Vec<Frame> {
    let all = crate::combat::tests::record::two_swings(walk);
    all.into_iter().step_by(2).collect()
}

/// He takes something from the ground before him: down in 0.85 seconds, one
/// second there, and up again. Then he stands for a second.
pub(super) fn stoops(walk: &Walk) -> Vec<Frame> {
    use crate::people::work::{DEEPEST, Grip, Hand, Trunk, part};
    let mut actor = Locomotion::new(Vec3::ZERO, 0.);
    (0..60 * 4)
        .map(|i| {
            let t = i as f32 / 60.;
            let mut frame = actor.step(walk, Vec3::ZERO, 1. / 60., |_| 0.).frame;
            let turned = frame.facing.unwrap_or(Quat::IDENTITY);
            let hand = Hand {
                at: frame.root + turned * Vec3::new(-0.12, -0.48, 0.06),
                along: turned * Vec3::NEG_X,
                palm: Vec3::NEG_Z,
                elbow: Vec3::new(-0.6, 0.6, 0.),
                grip: Grip::Full,
                share: part(0., 0.85, t) * (1. - part(1.85, 2.85, t)),
            };
            let trunk = Trunk {
                most: DEEPEST,
                ..Trunk::default()
            };
            walk.work(&mut frame, trunk, [Some(hand), None]);
            frame
        })
        .collect()
}

/// Both arms go through all that a shoulder can do, two seconds to each place and
/// back in two seconds after the last one.
fn reaches(walk: &Walk) -> Vec<Frame> {
    use crate::people::work::{Grip, Hand, Trunk, part};
    // Outward, before him, and up from the middle of his shoulders, in metres.
    let places = [
        [0.42, 0.10, -0.35],
        [0.62, 0.02, 0.02],
        [0.45, 0.02, 0.48],
        [0.22, 0.10, 0.55],
        [0.22, 0.42, 0.30],
        [0.20, 0.50, -0.02],
        [-0.12, 0.36, -0.04],
        [0.30, -0.18, -0.38],
    ]
    .map(Vec3::from_array);
    let last = places.len() as f32 * 2.;
    let mut actor = Locomotion::new(Vec3::ZERO, 0.);
    (0..(60. * (last + 3.)) as usize)
        .map(|i| {
            let t = i as f32 / 60.;
            let mut frame = actor.step(walk, Vec3::ZERO, 1. / 60., |_| 0.).frame;
            let turned = frame.facing.unwrap_or(Quat::IDENTITY);
            let to = (places.windows(2).enumerate()).fold(places[0], |p, (k, two)| {
                let from = 2. * (k + 1) as f32;
                p + (two[1] - two[0]) * part(from, from + 1.6, t)
            });
            let middle = Vec3::Z * walk.right_arm()[0].z;
            let hands = [-1f32, 1.].map(|side| {
                let at = middle + Vec3::new(to.x * side, -to.y, to.z);
                Some(Hand {
                    at: frame.root + turned * at,
                    along: turned * (Vec3::X * -side),
                    palm: turned * Vec3::NEG_Y,
                    elbow: Vec3::new(-0.6, 0.4, -0.7),
                    grip: Grip::Shaft,
                    share: part(0., 1.6, t) * (1. - part(last, last + 2., t)),
                })
            });
            walk.work(&mut frame, Trunk::default(), hands);
            frame
        })
        .collect()
}

/// With his shoulders going along with his arms, as he is shown in the game.
fn girded(path: &Path, fit: &Fitting) -> Result<Vec<Frame>> {
    let mut frames = frames(fit)?;
    let walk = his_walk(path)?;
    if Shoulders::read(path, &walk)?.is_some() {
        frames.iter_mut().for_each(|it| walk.girds(it));
    }
    Ok(frames)
}

fn his_walk(fitting: &Path) -> Result<Arc<Walk>> {
    let mut all: serde_json::Value = serde_json::from_reader(File::open(fitting)?)?;
    Ok(Arc::new(serde_json::from_value(all["motion"].take())?))
}

/// Even ground through the places where both men of a recording stood.
fn slope() -> Result<Option<impl Fn(Vec2) -> f32 + Send + 'static>> {
    let Ok(path) = std::env::var("CLOTH_POSES") else {
        return Ok(None);
    };
    let mut points = vec![];
    for line in BufReader::new(File::open(path)?).lines().step_by(20) {
        let poses: Vec<Pose> = serde_json::from_str(&line?)?;
        points.extend(poses.iter().map(|p| Vec3::from(p.root)));
    }
    let centre = points.iter().sum::<Vec3>() / points.len() as f32;
    let (mut a, mut b) = (glam::Mat2::from_diagonal(Vec2::splat(0.01)), Vec2::ZERO);
    for p in points {
        let d = p - centre;
        a += glam::Mat2::from_cols(d.truncate() * d.x, d.truncate() * d.y);
        b += d.truncate() * d.z;
    }
    let grade = a.inverse() * b;
    Ok(Some(move |p: Vec2| {
        centre.z + grade.dot(p - centre.truncate())
    }))
}

/// Every frame, or an uneven choice of them.
fn drawn(count: usize) -> Vec<usize> {
    if std::env::var_os("CLOTH_UNEVEN").is_none() {
        return (0..count).collect();
    }
    let gaps = [1, 4, 2, 6, 1, 3, 5, 2].into_iter().cycle();
    let all = gaps.scan(0, |n, gap| Some(std::mem::replace(n, *n + gap)));
    all.take_while(|&n| n < count).collect()
}

struct Dressed {
    sim: Simulation,
    meshes: Vec<Mesh>,
    base: Vec<Vec3>,
    /// Ends and length of every thread of the hanging garments.
    threads: Vec<([usize; 2], f32)>,
}

/// Taut length of each step of the cloth from one node to the next.
fn threads(p: &Pattern, start: usize) -> Vec<([usize; 2], f32)> {
    let Some(hang) = &p.hang else {
        return vec![];
    };
    let mut all = vec![];
    let mut node = 0;
    for &shape in &hang.pieces {
        let [h, w] = shape.map(usize::from);
        for i in 0..h * w {
            let [right, up] = hang.threads[node].taut;
            let sides = [
                (i % w + 1 < w, node + 1, right),
                (i / w + 1 < h, node + w, up),
            ];
            for (_, other, taut) in sides.into_iter().filter(|s| s.0) {
                let chord = p.nodes[node].point.distance(p.nodes[other].point);
                all.push(([start + node, start + other], taut.max(chord)));
            }
            node += 1;
        }
    }
    all
}

fn dressed(path: &Path, fit: &Fitting) -> Result<Dressed> {
    let root = path.parent().context("fitting folder")?;
    let mut budget = Budget::default();
    let walk = his_walk(path)?;
    let mut sim = Simulation::new(walk.clone(), Quat::from_rotation_z(fit.yaw));
    if let Ok(height) = std::env::var("CLOTH_FLOOR") {
        let height: f32 = height.parse()?;
        sim.stand_on(move |_| height);
    } else if let Some(ground) = slope()? {
        sim.stand_on(ground);
    }
    let mut meshes = vec![];
    let mut base = vec![];
    let mut taut = vec![];
    let mut order = Order::default();
    let mut sleeves = vec![];
    let only = std::env::var("CLOTH_ONLY").unwrap_or_default();
    for item in &fit.items {
        let mut pattern = item
            .fabric
            .map(|f| {
                let name = root.join(format!("{}.cloth", item.asset));
                Pattern::load(&name, f, item.vertices, &mut budget)
            })
            .transpose()?;
        let mut start = base.len();
        if let Some(p) = &mut pattern {
            start = order.first(p);
            if p.rides {
                p.sleeves.clone_from(&sleeves);
            } else if p.hang.is_some() {
                sleeves.clone_from(&p.sleeves);
            }
        }
        let wanted = only.is_empty() || only.split(',').any(|s| s == item.slot);
        let mut mesh = if wanted {
            load(root, item, &walk, pattern.as_ref())?
        } else {
            None
        };
        if let Some(p) = &pattern {
            sim.add(p, Region::Lower, &mut vec![]);
            taut.extend(threads(p, base.len()));
            if start == base.len() {
                base.extend(p.nodes.iter().map(|n| n.point));
            }
            for (links, _) in mesh.iter_mut().filter_map(|m| m.links.as_mut()) {
                for a in links {
                    a.corner = a.corner.map(|k| k + start as u16);
                }
            }
        }
        meshes.extend(mesh);
    }
    let wound = std::env::var_os("CLOTH_DEEP").is_some();
    sim.bare(!wound);
    let shirt = meshes.iter().position(|m| m.slot == "shirt");
    if let Some(shirt) = shirt.filter(|_| !wound) {
        let over = meshes[shirt].places();
        for body in meshes.iter_mut().filter(|m| m.slot == "body") {
            let (own, over) = (body.places(), std::slice::from_ref(&over));
            body.leave_out(&under::deep(&own, over, false, &walk));
            body.ways = under::ways(&own, over, false, &walk);
        }
    }
    Ok(Dressed {
        sim,
        meshes,
        base,
        threads: taut,
    })
}

#[test]
#[ignore = "uses a complete local fitting"]
fn audit_layers() -> Result<()> {
    let path = PathBuf::from(std::env::var("CLOTH_FIT")?);
    let fit: Fitting = serde_json::from_reader(File::open(&path)?)?;
    fit.motion.validate()?;
    let Dressed {
        mut sim,
        meshes,
        base,
        threads,
    } = dressed(&path, &fit)?;
    let frames = girded(&path, &fit)?;
    let every: usize = std::env::var("CLOTH_EVERY")
        .ok()
        .and_then(|s| s.parse().ok())
        .unwrap_or(6);
    let dump = std::env::var_os("CLOTH_DUMP").map(PathBuf::from);
    let picks: Vec<usize> = std::env::var("CLOTH_FRAMES")
        .unwrap_or_default()
        .split(',')
        .filter_map(|s| s.trim().parse().ok())
        .collect();
    if let Some(folder) = &dump {
        std::fs::create_dir_all(folder)?;
        for m in &meshes {
            let mut f = File::create(folder.join(format!("{}.faces", m.slot)))?;
            f.write_all(bytemuck::cast_slice(&m.faces))?;
            let mut f = File::create(folder.join(format!("{}.rest", m.slot)))?;
            f.write_all(bytemuck::cast_slice(&m.rest))?;
        }
    }
    let mut shots = vec![];
    let mut counted = None;
    let mut longest = (0., 0., 0.);
    for n in drawn(frames.len()) {
        let frame = &frames[n];
        let moved = sim.pose(frame, Sample::default());
        let reach = threads
            .iter()
            .map(|&([a, b], taut)| moved[a].displacement.distance(moved[b].displacement) / taut);
        let mut reach: Vec<f32> = reach.collect();
        if !reach.is_empty() {
            let at = reach.len() * 999 / 1000;
            let most = reach.iter().copied().fold(0., f32::max);
            let high = *reach.select_nth_unstable_by(at, f32::total_cmp).1;
            if high > longest.0 {
                longest = (high, most, frame.time);
            }
        }
        // The first pose in each span of frames, whatever the frame rate.
        let count = counted.replace(n / every) != Some(n / every);
        let save = dump.is_some() && picks.contains(&n);
        if count || save {
            shots.push((n, count, save, moved.to_vec()));
        }
        if let (true, Some(folder)) = (save, &dump) {
            for nodes in sim.inspect(frame.root) {
                let mut f = File::create(folder.join(format!("nodes-{n:04}.bin")))?;
                f.write_all(bytemuck::cast_slice(&nodes))?;
            }
        }
    }
    let hidden = hidden(&meshes);
    let tally = Mutex::new(BTreeMap::<(usize, usize), Tally>::new());
    let reach = Mutex::new(BTreeMap::<usize, [Vec<f32>; 2]>::new());
    let next = atomic::AtomicUsize::new(0);
    let work = || -> Result<()> {
        while let Some((n, count, save, moved)) =
            shots.get(next.fetch_add(1, atomic::Ordering::Relaxed))
        {
            let frame = &frames[*n];
            let bones = frame.joints.map(Rigid::dual);
            let posed: Vec<_> = meshes
                .iter()
                .map(|m| m.pose(&bones, &base, moved))
                .collect();
            if *save {
                let folder = dump.as_ref().unwrap();
                for (m, (p, v)) in meshes.iter().zip(&posed) {
                    let mut f = File::create(folder.join(format!("{}-{n:04}.posed", m.slot)))?;
                    f.write_all(bytemuck::cast_slice(p))?;
                    f.write_all(bytemuck::cast_slice(v))?;
                }
            }
            if !count {
                continue;
            }
            let mut found = BTreeMap::new();
            for (o, outer) in meshes.iter().enumerate().skip(1) {
                let (points, normal) = &posed[o];
                let grid = Grid::new(points, 0.008);
                for (i, _) in pairs(&meshes).filter(|p| p.1 == o) {
                    let inner = (&meshes[i], &posed[i].0[..], &posed[i].1[..]);
                    found.insert((i, o), through(inner, (outer, points, normal), &grid));
                }
                if outer.tube.contains(&Tube::Arm(0)) {
                    found.insert((o, o), sunk(outer, points, normal, &grid));
                    let cuff = cuffs(outer, points, frame, fit.motion.stature);
                    let mut all = reach.lock().unwrap();
                    let list = all.entry(o).or_default();
                    for (l, c) in list.iter_mut().zip(cuff) {
                        l.push(c);
                    }
                }
            }
            let out = |f: &mut Overlap| std::mem::take(&mut f.out);
            let out: Hidden = found.iter_mut().map(|(&k, f)| (k, out(f))).collect();
            let mut worst = BTreeMap::<(usize, usize), Shown>::new();
            for side in Look::sides() {
                let look = Look::new(side, &meshes, &posed);
                for (pair, shown) in look.shown(&meshes, &hidden, &out) {
                    let most = worst.entry(pair).or_default();
                    if shown.area > most.area {
                        *most = shown;
                    }
                }
            }
            for (pair, found) in found {
                let shown = worst.remove(&pair).unwrap_or_default();
                let mut all = tally.lock().unwrap();
                let t = all.entry(pair).or_default();
                t.frames += 1;
                t.covered += found.covered;
                t.through += found.area;
                t.peak = t.peak.max(found.area);
                t.seen += shown.area;
                t.seen_peak = t.seen_peak.max(shown.area);
                if shown.area > 0. {
                    t.when.push((shown.area, *n));
                }
                if found.worst > t.worst {
                    t.worst = found.worst;
                    t.worst_at = frame.time;
                }
                for (place, [seen, area]) in shown.places.into_iter().chain(found.places) {
                    let sum = t.places.entry(place).or_default();
                    *sum = [sum[0] + seen, sum[1] + area];
                }
            }
        }
        Ok(())
    };
    let workers = match std::env::var("CLOTH_WORKERS") {
        Ok(n) => n.parse()?,
        Err(_) => std::thread::available_parallelism()?.get().div_ceil(4),
    };
    std::thread::scope(|s| {
        let all: Vec<_> = (0..workers).map(|_| s.spawn(work)).collect();
        all.into_iter()
            .try_for_each(|t| t.join().expect("audit worker"))
    })?;
    let spots = std::env::var("CLOTH_WHERE")
        .ok()
        .and_then(|s| s.parse().ok())
        .unwrap_or(0);
    println!(
        "{} frames, {} counted, {} nodes",
        frames.len(),
        shots.len(),
        sim.len()
    );
    println!(
        "{:<26}{:>10}{:>10}{:>10}{:>10}{:>10}{:>9}{:>9}",
        "through (inner > outer)",
        "seen cm2",
        "peak",
        "in all",
        "peak",
        "% of area",
        "deep mm",
        "at s"
    );
    for ((i, o), t) in tally.lock().unwrap().iter() {
        if t.covered + t.seen == 0. {
            continue;
        }
        let n = f64::from(t.frames);
        let name = if i == o {
            format!("{} sleeve in body", meshes[*o].slot)
        } else {
            format!("{} > {}", meshes[*i].slot, meshes[*o].slot)
        };
        println!(
            "{name:<26}{:>10.2}{:>10.2}{:>10.2}{:>10.2}{:>10.3}{:>9.1}{:>9.2}",
            t.seen / n * 1e4,
            t.seen_peak * 1e4,
            t.through / n * 1e4,
            t.peak * 1e4,
            t.through / t.covered.max(1e-9) * 100.,
            t.worst * 1000.,
            t.worst_at
        );
        let mut places: Vec<_> = t.places.iter().collect();
        let order = |[seen, area]: &[f64; 2]| seen + 0.001 * area;
        places.sort_unstable_by(|a, b| order(b.1).total_cmp(&order(a.1)));
        for (place, [seen, area]) in places.into_iter().take(spots) {
            let [x, y, z] = place.map(|k| k * 50 + 25);
            println!(
                "    at {x:>5}{y:>6}{z:>6} mm  seen {:.2} of {:.2} cm2",
                seen / n * 1e4,
                area / n * 1e4
            );
        }
        let mut when = t.when.clone();
        when.sort_unstable_by(|a, b| b.0.total_cmp(&a.0));
        for (seen, n) in when.into_iter().take(spots) {
            println!("    at frame {n}: seen {:.2} cm2", seen * 1e4);
        }
    }
    if !threads.is_empty() {
        println!(
            "longest threads at {:.2} s: 1 in 1000 above {:.3} of its length, most {:.3}",
            longest.2, longest.0, longest.1
        );
    }
    for (o, list) in reach.lock().unwrap().iter() {
        for (side, l) in ["right", "left"].iter().zip(list) {
            println!(
                "{} {side} cuff past the wrist: mean {:.1} mm, most {:.1} mm",
                meshes[*o].slot,
                l.iter().sum::<f32>() / l.len() as f32 * 1e3,
                l.iter().copied().fold(f32::NEG_INFINITY, f32::max) * 1e3
            );
        }
    }
    Ok(())
}

/// Time only the solver, once with every worker and once on a single thread.
#[test]
#[ignore = "uses a complete local fitting"]
fn time_outfit() -> Result<()> {
    let path = PathBuf::from(std::env::var("CLOTH_FIT")?);
    let fit: Fitting = serde_json::from_reader(File::open(&path)?)?;
    let frames = frames(&fit)?;
    let root = path.parent().context("fitting folder")?;
    let build = || -> Result<Simulation> {
        let mut budget = Budget::default();
        let mut sim = Simulation::new(his_walk(&path)?, Quat::from_rotation_z(fit.yaw));
        for item in &fit.items {
            if let Some(f) = item.fabric {
                let name = root.join(format!("{}.cloth", item.asset));
                let p = Pattern::load(&name, f, item.vertices, &mut budget)?;
                sim.add(&p, Region::Lower, &mut vec![]);
            }
        }
        Ok(sim)
    };
    let steps = ((frames.last().unwrap().time - frames[0].time) * RATE)
        .round()
        .max(1.);
    let run = |sim: &mut Simulation| {
        let mut each = Vec::with_capacity(frames.len());
        for f in &frames {
            let start = Instant::now();
            std::hint::black_box(sim.pose(f, Sample::default()).len());
            each.push(start.elapsed().as_secs_f64() * 1e3);
        }
        each.sort_unstable_by(f64::total_cmp);
        let total: f64 = each.iter().sum();
        (total, each[each.len() / 2], each[each.len() * 99 / 100])
    };
    let one = rayon_core::ThreadPoolBuilder::new()
        .num_threads(1)
        .build()?;
    for round in 0..3 {
        let mut sim = build()?;
        let (wall, mid, high) = run(&mut sim);
        let mut sim = build()?;
        let (cpu, _, _) = one.install(|| run(&mut sim));
        println!(
            "round {round}: {} nodes, {} frames. All workers {:.3} ms per frame (median {mid:.3}, 99% {high:.3}), {:.3} per 120 Hz step. One thread {:.3} ms per frame, {:.3} per step",
            sim.len(),
            frames.len(),
            wall / frames.len() as f64,
            wall / f64::from(steps),
            cpu / frames.len() as f64,
            cpu / f64::from(steps),
        );
    }
    Ok(())
}

/// How many nodes lie inside the skin, judged by the nearest of all places.
fn under(nodes: &[[f32; 8]], places: &[[f32; 8]]) -> usize {
    let split = |k: usize| places.iter().map(|q| q[k]).collect::<Vec<f32>>();
    let [x, y, z] = [0, 1, 2].map(split);
    let mut d = vec![0f32; places.len()];
    nodes
        .iter()
        .filter(|p| {
            for (k, d) in d.iter_mut().enumerate() {
                let [a, b, c] = [x[k] - p[0], y[k] - p[1], z[k] - p[2]];
                *d = a * a + b * b + c * c;
            }
            let least = d.iter().copied().fold(f32::INFINITY, f32::min);
            let q = &places[d.iter().position(|&v| v == least).unwrap()];
            let over: f32 = (0..3).map(|k| (p[k] - q[k]) * q[k + 4]).sum();
            over < -0.003 && least < 0.0049
        })
        .count()
}

/// Threads and contacts of the solver alone over time, without any mesh.
#[test]
#[ignore = "uses a complete local fitting"]
fn trace_outfit() -> Result<()> {
    let path = PathBuf::from(std::env::var("CLOTH_FIT")?);
    let fit: Fitting = serde_json::from_reader(File::open(&path)?)?;
    let mut frames = frames(&fit)?;
    // Hold one pose to see whether the cloth comes to rest in it.
    if let Ok(n) = std::env::var("CLOTH_HOLD") {
        frames.truncate(n.parse::<usize>()? + 1);
        let mut last = frames[frames.len() - 1].clone();
        for _ in 0..180 {
            last.time += 1. / 60.;
            frames.push(last.clone());
        }
    }
    let root = path.parent().context("fitting folder")?;
    let mut budget = Budget::default();
    let mut sim = Simulation::new(his_walk(&path)?, Quat::from_rotation_z(fit.yaw));
    if let Some(ground) = slope()? {
        sim.stand_on(ground);
    }
    let mut all = vec![];
    let mut cuffs = [vec![], vec![]];
    let mut hems = vec![];
    for item in &fit.items {
        if let Some(f) = item.fabric {
            let name = root.join(format!("{}.cloth", item.asset));
            let p = Pattern::load(&name, f, item.vertices, &mut budget)?;
            if let Some(hang) = &p.hang {
                let skirt = |k: &usize| hang.threads[*k].kind as u32 == 1;
                let z = |k: usize| p.nodes[k].point.z;
                let low = (0..p.nodes.len()).filter(skirt).map(z);
                let low = low.fold(f32::INFINITY, f32::min);
                let hem = (0..p.nodes.len()).filter(skirt);
                hems.push((
                    item.asset.clone(),
                    hem.filter(|&k| z(k) < low + 0.03).collect::<Vec<_>>(),
                ));
                for (left, cuff) in cuffs.iter_mut().enumerate() {
                    let sleeve = |&k: &usize| {
                        hang.threads[k].sleeve == 1 && (p.nodes[k].point.x > 0.) == (left == 1)
                    };
                    let z = |k: usize| p.nodes[k].point.z;
                    let end = (0..p.nodes.len()).filter(sleeve).map(z);
                    let end = end.fold(f32::INFINITY, f32::min) + 0.012;
                    *cuff = (0..p.nodes.len())
                        .filter(sleeve)
                        .filter(|&k| z(k) < end)
                        .collect();
                }
                if let Ok(folder) = std::env::var("CLOTH_NODES") {
                    let rows = p.nodes.iter().zip(&hang.threads).map(|(n, t)| {
                        let [x, y, z] = n.point.to_array();
                        [
                            x,
                            y,
                            z,
                            t.kind,
                            t.sleeve as f32,
                            n.travel,
                            n.clearance,
                            t.near as f32,
                        ]
                    });
                    let rows: Vec<[f32; 8]> = rows.collect();
                    let to = Path::new(&folder).join(format!("{}.nodes", item.asset));
                    std::fs::write(to, bytemuck::cast_slice(&rows))?;
                }
                sim.add(&p, Region::Lower, &mut vec![]);
                all.extend(threads(&p, 0));
            }
        }
    }
    if std::env::var_os("CLOTH_NECK").is_some() {
        sim.hold_necks();
    }
    // He puts everything on at this picture.
    let on: usize = std::env::var("CLOTH_ON").map_or(Ok(0), |n| n.parse())?;
    let mut body = std::env::var("CLOTH_BODY")
        .ok()
        .map(File::create)
        .transpose()?;
    let mut trace = std::env::var("CLOTH_TRACE")
        .ok()
        .map(File::create)
        .transpose()?;
    let every: usize = std::env::var("CLOTH_EVERY").map_or(Ok(5), |n| n.parse())?;
    let mut sum = [0.; 4];
    let mut line = String::new();
    let (mut bare, mut most) = (0, (0, 0));
    let drawn = drawn(frames.len());
    for (k, &n) in drawn.iter().enumerate() {
        let frame = &frames[n];
        if on > 0 {
            sim.wear(fit.items.iter().map(|_| n >= on));
        }
        let moved = sim.pose(frame, Sample::default());
        let long = |&([a, b], taut): &([usize; 2], f32)| {
            moved[a].displacement.distance(moved[b].displacement) / taut
        };
        let reach: Vec<f32> = all.iter().map(long).collect();
        let over = |limit: f32| reach.iter().filter(|&&r| r > limit).count() as f32;
        let hung = sim.inspect(frame.root);
        if let Some(to) = trace.as_mut().filter(|_| n % every == 0) {
            for nodes in &hung {
                to.write_all(bytemuck::cast_slice(nodes))?;
            }
            if let Some(to) = &mut body {
                to.write_all(bytemuck::cast_slice(&sim.places(frame.root)))?;
            }
        }
        if std::env::var_os("CLOTH_STOOPS").is_some() && n % 12 == 0 {
            let up = frame.joints[PELVIS].rotation * Vec3::Z;
            let up = frame.facing.unwrap_or(Quat::IDENTITY) * up;
            let mut line = format!("{:.1} s:", n as f32 / 60.);
            for ((name, hem), nodes) in hems.iter().zip(&hung).filter(|h| !h.0.1.is_empty()) {
                let climbs = hem.iter().map(|&k| {
                    let [at, goal] = [0, 5].map(|i| Vec3::from_slice(&nodes[k][i..]));
                    100. * (at - goal).dot(up)
                });
                let mean = climbs.clone().sum::<f32>() / hem.len() as f32;
                let most = climbs.fold(f32::NEG_INFINITY, f32::max);
                line += &format!(" {name} {mean:.0} cm, at most {most:.0};");
            }
            println!("{line}");
        }
        let nodes = &hung[0];
        if n % 4 == 0 {
            let k = under(nodes, &sim.places(frame.root));
            bare += k;
            most = most.max((k, n));
        }
        let deep = nodes.iter().filter(|x| x[3] < -0.01).count() as f32;
        let now = [
            100. * over(1.1) / reach.len() as f32,
            over(1.5),
            reach.iter().copied().fold(0., f32::max),
            deep,
        ];
        for (s, v) in sum.iter_mut().zip(now) {
            *s += v;
        }
        // How far each cuff is from its fitted place, in centimetres.
        let slid = cuffs.each_ref().map(|c| {
            let off =
                |&k: &usize| Vec3::from_slice(&nodes[k]).distance(Vec3::from_slice(&nodes[k][5..]));
            100. * c.iter().map(off).sum::<f32>() / c.len().max(1) as f32
        });
        if k % (drawn.len() / 18).max(1) == 0 {
            line += &format!(
                " {n}:{:.1}/{:.0}/{:.1}/{:.0}/{:.1}/{:.1}",
                now[0], now[1], now[2], now[3], slid[0], slid[1]
            );
        }
    }
    let n = drawn.len() as f32;
    println!(
        "mean: {:.2} % of threads above 1.1, {:.1} above 1.5, longest {:.2}, {:.1} nodes 10 mm deep, {:.1} in the skin, most {} at {} |{line}",
        sum[0] / n,
        sum[1] / n,
        sum[2] / n,
        sum[3] / n,
        bare as f32 / drawn.iter().filter(|n| *n % 4 == 0).count() as f32,
        most.0,
        most.1,
    );
    Ok(())
}
