//! Read the interior that tools/combat/flesh.py baked for one man: signed
//! distances to his bones, muscles, vessels and organs on a 1 mm grid. Only
//! the 16 mm bricks around a wound are ever loaded.
use anyhow::{Context, Result, ensure};
use bytemuck::{Pod, Zeroable};
use flate2::read::ZlibDecoder;
use glam::{IVec2, IVec3, Vec2, Vec3};
use std::{
    collections::HashMap,
    fs::File,
    io::{Read, Seek, SeekFrom},
    path::Path,
};

const BRICK: i32 = 16;
const CELLS: usize = 4096;
const FIELDS: usize = 8;
const BYTES: usize = FIELDS * CELLS + 128;
/// Fibre directions have cells of this many millimetres.
const COARSE: i32 = 4;
/// Stored where there is no muscle.
const NO_THREAD: [u8; 2] = [128; 2];

/// One hair of the skin, by its place in the body's own file.
#[repr(C)]
#[derive(Clone, Copy, Zeroable, Pod)]
pub(super) struct Hair {
    pub first: u32,
    root: [i16; 3],
    pub count: u16,
}

impl Hair {
    pub fn root(&self) -> Vec3 {
        Vec3::from(self.root.map(f32::from)) / 16_000.
    }
}

pub(super) struct Field {
    pub hairs: Vec<Hair>,
    file: File,
    low: IVec3,
    bricks: IVec3,
    index: Vec<[u32; 2]>,
    loaded: HashMap<u32, Box<[u8]>>,
}

/// Millimetres, positive inside. `depth` counts down from the skin.
#[derive(Clone, Copy, Debug, Default)]
pub(super) struct Tissue {
    pub bone: f32,
    pub flesh: f32,
    pub tube: f32,
    pub organ: f32,
    pub depth: f32,
    /// 0 muscle belly, 1 tendon.
    pub tendon: f32,
    /// 1 on the thin sheet between two muscles. Only `packed` fills it.
    pub seam: f32,
    /// A tint per muscle. Inside bone, 50 times the wall thickness.
    pub name: u8,
    /// Tube type in bits 0 and 1, organ type in bits 2 to 4.
    pub kind: u8,
    /// Direction of the muscle fibres. The sign carries no meaning.
    pub grain: Vec3,
}

impl Tissue {
    pub const AIR: Self = Self {
        bone: -6.35,
        flesh: -6.35,
        tube: -6.35,
        organ: -6.35,
        depth: 0.,
        tendon: 0.,
        seam: 0.,
        name: 0,
        kind: 0,
        grain: Vec3::Z,
    };
}

fn word(bytes: &[u8], at: usize) -> u32 {
    u32::from_le_bytes(bytes[4 * at..][..4].try_into().unwrap())
}

impl Field {
    pub fn open(path: &Path, stature: f32, spread: f32) -> Result<Self> {
        let mut file = File::open(path).with_context(|| format!("opening {}", path.display()))?;
        let mut head = [0; 48];
        file.read_exact(&mut head)?;
        let real = |i| f32::from_bits(word(&head, i));
        ensure!(
            &head[..4] == b"HGF1" && word(&head, 1) == 2,
            "unknown tissue field. Bake it again with tools/combat/flesh.py"
        );
        ensure!(
            (real(2) - stature).abs() < 1e-4 && (real(3) - spread).abs() < 1e-4,
            "this tissue field belongs to a different fitting"
        );
        let triple = |i: usize| IVec3::from([i, i + 1, i + 2].map(|k| word(&head, k) as i32));
        let (low, bricks) = (triple(4), triple(7));
        ensure!(
            bricks.min_element() > 0
                && bricks.max_element() <= 256
                && low.rem_euclid(IVec3::splat(COARSE)) == IVec3::ZERO,
            "invalid tissue field"
        );
        let mut index = vec![[0; 2]; bricks.element_product() as usize];
        file.read_exact(bytemuck::cast_slice_mut(&mut index))?;
        let count = word(&head, 11) as usize;
        ensure!(count <= 1 << 22, "invalid hair table");
        let mut hairs = vec![Hair::zeroed(); count];
        file.seek(SeekFrom::Start(16 * u64::from(word(&head, 10))))?;
        file.read_exact(bytemuck::cast_slice_mut(&mut hairs))?;
        Ok(Self {
            hairs,
            file,
            low,
            bricks,
            index,
            loaded: HashMap::new(),
        })
    }

    fn slot(&self, brick: IVec3) -> Option<u32> {
        (brick.cmpge(IVec3::ZERO).all() && brick.cmplt(self.bricks).all())
            .then(|| (brick.x + self.bricks.x * (brick.y + self.bricks.y * brick.z)) as u32)
    }

    /// Copy the box between two points in metres out of the file.
    pub fn block(&mut self, lo: Vec3, hi: Vec3) -> Result<Block> {
        let low = (lo * 1000.).floor().as_ivec3() - 2;
        let size = (hi * 1000.).ceil().as_ivec3() + 3 - low;
        ensure!(
            size.min_element() > 0 && size.element_product() < 64 << 20,
            "wound too large to sample"
        );
        let first = (low - self.low).div_euclid(IVec3::splat(BRICK));
        let last = (low + size - 1 - self.low).div_euclid(IVec3::splat(BRICK));
        let mut wanted = vec![];
        for z in first.z..=last.z {
            for y in first.y..=last.y {
                for x in first.x..=last.x {
                    if let Some(slot) = self.slot(IVec3::new(x, y, z)) {
                        let [at, length] = self.index[slot as usize];
                        if length != 0 && !self.loaded.contains_key(&slot) {
                            wanted.push((at, length, slot));
                        }
                    }
                }
            }
        }
        // Bricks were written in this order, so one pass reads forwards.
        wanted.sort_unstable();
        let mut packed = Vec::with_capacity(wanted.len());
        for (at, length, slot) in wanted {
            ensure!(length < 1 << 20, "invalid tissue brick");
            let mut raw = vec![0; length as usize];
            self.file.seek(SeekFrom::Start(16 * u64::from(at)))?;
            self.file.read_exact(&mut raw)?;
            packed.push((slot, raw));
        }
        for (slot, data) in inflate(&packed)? {
            self.loaded.insert(slot, data);
        }
        let mut block = Block::empty(low, size);
        for z in first.z..=last.z {
            for y in first.y..=last.y {
                for x in first.x..=last.x {
                    let brick = IVec3::new(x, y, z);
                    let Some(data) = self.slot(brick).and_then(|s| self.loaded.get(&s)) else {
                        continue;
                    };
                    block.fill(self.low + brick * BRICK, data);
                }
            }
        }
        Ok(block)
    }
}

fn inflate(packed: &[(u32, Vec<u8>)]) -> Result<Vec<(u32, Box<[u8]>)>> {
    if packed.len() > 8 {
        let (a, b) = packed.split_at(packed.len() / 2);
        let (a, b) = rayon_core::join(|| inflate(a), || inflate(b));
        let mut all = a?;
        all.extend(b?);
        return Ok(all);
    }
    packed
        .iter()
        .map(|(slot, raw)| {
            let mut data = vec![0; BYTES];
            ZlibDecoder::new(&raw[..])
                .read_exact(&mut data)
                .context("damaged tissue brick")?;
            Ok((*slot, data.into_boxed_slice()))
        })
        .collect()
}

/// A dense copy of the cells around one wound.
pub(super) struct Block {
    low: IVec3,
    size: IVec3,
    cells: Vec<[u8; FIELDS]>,
    grain: Vec<[u8; 2]>,
}

/// One bone where a plane goes through it, in millimetres on that plane.
#[derive(Clone, Copy, Debug)]
pub(super) struct Slice {
    pub middle: Vec2,
    pub high: Vec2,
    /// Of a round shaft that covers as much.
    pub radius: f32,
}

impl Block {
    /// Every bone between two corners of a plane, which `place` puts in the
    /// body.
    pub fn shafts(&self, low: Vec2, high: Vec2, place: impl Fn(Vec2) -> Vec3) -> Vec<Slice> {
        let size = (high - low).ceil().max(Vec2::ONE).as_ivec2() + 1;
        let at = |i: i32| low + IVec2::new(i % size.x, i / size.x).as_vec2();
        let mut free: Vec<bool> = (0..size.element_product())
            .map(|i| self.bone(place(at(i))) > 0.)
            .collect();
        let mut shafts = vec![];
        for start in 0..size.element_product() {
            if !std::mem::take(&mut free[start as usize]) {
                continue;
            }
            let mut cells = vec![start];
            let mut next = 0;
            while let Some(&i) = cells.get(next) {
                next += 1;
                let p = IVec2::new(i % size.x, i / size.x);
                for step in [IVec2::X, IVec2::Y, IVec2::NEG_X, IVec2::NEG_Y] {
                    let q = p + step;
                    let k = q.x + size.x * q.y;
                    let inside = q.cmpge(IVec2::ZERO).all() && q.cmplt(size).all();
                    if inside && std::mem::take(&mut free[k as usize]) {
                        cells.push(k);
                    }
                }
            }
            // Smaller specks are the rim of a bone just below the plane.
            if cells.len() < 20 {
                continue;
            }
            let points = || cells.iter().map(|&i| at(i));
            shafts.push(Slice {
                middle: points().sum::<Vec2>() / cells.len() as f32,
                high: points().fold(Vec2::NEG_INFINITY, Vec2::max),
                radius: (cells.len() as f32 / std::f32::consts::PI).sqrt(),
            });
        }
        shafts
    }

    fn empty(low: IVec3, size: IVec3) -> Self {
        let n = size.element_product() as usize;
        Self {
            low,
            size,
            cells: vec![[1, 1, 1, 1, 0, 0, 0, 0]; n],
            grain: vec![NO_THREAD; n],
        }
    }

    fn at(&self, p: IVec3) -> usize {
        (p.x + self.size.x * (p.y + self.size.y * p.z)) as usize
    }

    fn fill(&mut self, corner: IVec3, data: &[u8]) {
        let from = (self.low - corner).max(IVec3::ZERO);
        let to = (self.low + self.size - corner).min(IVec3::splat(BRICK));
        for z in from.z..to.z {
            for y in from.y..to.y {
                for x in from.x..to.x {
                    let source = (x + BRICK * (y + BRICK * z)) as usize;
                    let side = BRICK / COARSE;
                    let axis = (x / COARSE + side * (y / COARSE + side * (z / COARSE))) as usize;
                    let i = self.at(corner + IVec3::new(x, y, z) - self.low);
                    self.cells[i] = std::array::from_fn(|k| data[k * CELLS + source]);
                    let axis = FIELDS * CELLS + 2 * axis;
                    self.grain[i] = [data[axis], data[axis + 1]];
                }
            }
        }
    }

    /// `sample` with a thin sheet between two muscles in place of the wide
    /// seam that the field keeps there.
    pub fn packed(&self, p: Vec3) -> Tissue {
        const REACH: f32 = 0.7;
        let mut t = self.sample(p);
        let inner = super::look::step(3.2, 6.5, t.depth);
        if inner > 0. && (-2.6..0.4).contains(&t.flesh) {
            // Distances stop growing half way between two of them.
            let slope = Vec3::AXES.map(|axis| {
                let step = axis * (REACH / 1000.);
                self.one(p + step, 1) - self.one(p - step, 1)
            });
            let slope = Vec3::from(slope).length() / (2. * REACH);
            let middle = 1. - super::look::step(0.30, 0.75, slope);
            t.seam = inner * middle * super::look::step(0.35, 0., t.flesh);
        }
        t.flesh += 1.15 * inner;
        t
    }

    /// The eight cells around a point in metres, and the share of each.
    fn around(&self, p: Vec3) -> Option<[(usize, f32); 8]> {
        let q = p * 1000. - self.low.as_vec3() - 0.5;
        let base = q.floor();
        let f = q - base;
        let base = base.as_ivec3();
        if base.cmplt(IVec3::ZERO).any() || (base + 1).cmpge(self.size).any() {
            return None;
        }
        Some(std::array::from_fn(|k| {
            let k = k as i32;
            let step = IVec3::new(k & 1, (k >> 1) & 1, k >> 2);
            let w = Vec3::select(step.cmpeq(IVec3::ONE), f, 1. - f).element_product();
            (self.at(base + step), w)
        }))
    }

    fn one(&self, p: Vec3, field: usize) -> f32 {
        let Some(cells) = self.around(p) else {
            return Tissue::AIR.bone;
        };
        let value = |&(i, w): &(usize, f32)| w * f32::from(self.cells[i][field]);
        (cells.iter().map(value).sum::<f32>() - 128.) / 20.
    }

    /// Depth inside the nearest bone, without the rest of `sample`.
    pub fn bone(&self, p: Vec3) -> f32 {
        self.one(p, 0)
    }

    /// Smooth distances, and the names of the nearest cell. In metres.
    pub fn sample(&self, p: Vec3) -> Tissue {
        let Some(cells) = self.around(p) else {
            return Tissue::AIR;
        };
        let mut sum = [0f32; 6];
        let mut nearest = (0., 0);
        for (i, w) in cells {
            let cell = self.cells[i];
            for (s, v) in sum.iter_mut().zip(cell) {
                *s += w * f32::from(v);
            }
            if w > nearest.0 {
                nearest = (w, i);
            }
        }
        let distance = |v: f32| (v - 128.) / 20.;
        let cell = self.cells[nearest.1];
        Tissue {
            bone: distance(sum[0]),
            flesh: distance(sum[1]),
            tube: distance(sum[2]),
            organ: distance(sum[3]),
            depth: sum[4] / 4.,
            tendon: sum[5] / 255.,
            seam: 0.,
            name: cell[6],
            kind: cell[7],
            grain: self.thread(p),
        }
    }

    /// The way the fibres run, blended between the middles of its coarse
    /// cells. Without that a cut face would step from one to the next.
    fn thread(&self, p: Vec3) -> Vec3 {
        let q = p * 1000. / COARSE as f32 - 0.5;
        let base = q.floor();
        let f = q - base;
        let mut sum = Vec3::ZERO;
        for k in 0..8 {
            let step = IVec3::new(k & 1, (k >> 1) & 1, k >> 2);
            let w = Vec3::select(step.cmpeq(IVec3::ONE), f, 1. - f).element_product();
            let middle = (base.as_ivec3() + step) * COARSE + COARSE / 2 - self.low;
            let grain = self.grain[self.at(middle.clamp(IVec3::ZERO, self.size - 1))];
            if grain != NO_THREAD {
                let axis = unfold(grain);
                sum += axis * if axis.dot(sum) < 0. { -w } else { w };
            }
        }
        sum.normalize_or(Vec3::Z)
    }
}

/// Octahedral direction with z at least zero.
fn unfold(v: [u8; 2]) -> Vec3 {
    let [x, y] = v.map(|v| f32::from(v) / 127.5 - 1.);
    Vec3::new(x, y, 1. - x.abs() - y.abs()).normalize_or(Vec3::Z)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn fibres_turn_smoothly_from_one_cell_to_the_next() {
        // Upright fibres beside level ones, and no muscle at all beyond.
        let mut block = Block::empty(IVec3::new(-7, 3, 5), IVec3::new(24, 12, 12));
        for i in 0..block.grain.len() {
            let x = i as i32 % 24 - 7;
            block.grain[i] = match x.div_euclid(COARSE) {
                ..0 => [127; 2],
                0 | 1 => [255, 128],
                _ => NO_THREAD,
            };
        }
        let at = |x: f32| block.sample(Vec3::new(x, 9.3, 11.1) / 1000.).grain;
        assert!(at(-5.).z > 0.99 && at(4.).x > 0.99 && at(9.5).x > 0.99);
        for i in -50..95 {
            let (a, b) = (at(0.1 * i as f32), at(0.1 * (i + 1) as f32));
            // Forwards or backwards makes no difference to a fibre.
            assert!(a.dot(b).abs() > 0.99, "{a} {b}");
        }
    }
}
