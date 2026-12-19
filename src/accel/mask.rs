//! Conservative VK_EXT_opacity_micromap data for a TreeGen cutout part.
//! A wind refit moves vertices, but each corner keeps its UV and index.
//! The intersection shader remains authoritative for every mixed cell.

use crate::{
    motion::{Kind, Part},
    scene::Scene,
};
use anyhow::{Result, ensure};
use glam::DVec2;
use std::collections::HashMap;

pub(super) struct Mask {
    /// One TYPE_4_STATE record per distinct packed mask.
    pub data: Vec<u8>,
    /// One record index per triangle in geometry order.
    pub indices: Vec<u32>,
    pub unique: u32,
    pub level: u32,
}

const CLEAR: u8 = 0;
const SOLID: u8 = 1;
const UNKNOWN: u8 = 2;

type Tri = [DVec2; 3];

// Iterate in Vulkan's recursive barycentric order. The middle and last
// child reverse the orientation. Each child owns a contiguous element run.
fn children([a, b, c]: Tri) -> [Tri; 4] {
    let ab = (a + b) * 0.5;
    let ac = (a + c) * 0.5;
    let bc = (b + c) * 0.5;
    [[a, ab, ac], [ac, bc, ab], [ab, b, bc], [bc, ac, c]]
}

/// Counts of texels whose alpha is on the solid side of 0.43. This table
/// is used only to prove unanimity among *all* possible bilinear taps.
struct Atlas {
    width: usize,
    height: usize,
    sums: Vec<u32>,
}

impl Atlas {
    fn new(width: usize, height: usize, rgba: &[u32]) -> Self {
        let stride = width + 1;
        let mut sums = vec![0; stride * (height + 1)];
        for (y, row) in rgba.chunks_exact(width).take(height).enumerate() {
            let mut count = 0;
            for (x, &pixel) in row.iter().enumerate() {
                count += u32::from(pixel >> 24 >= 110);
                let i = (y + 1) * stride + x + 1;
                sums[i] = sums[i - stride] + count;
            }
        }
        Self {
            width,
            height,
            sums,
        }
    }

    fn classify(&self, [a, b, c]: Tri) -> u8 {
        // Coordinates already include the -0.5 texel-centre correction.
        // Enclose the entire triangle, pad for float rounding and include
        // *both* taps on each clamped axis, including the far edge.
        const PAD: f64 = 1. / 32.;
        let low = (a.min(b).min(c) - PAD).floor();
        let high = (a.max(b).max(c) + PAD).floor() + 2.;
        let x = (low.x as usize).min(self.width - 1);
        let y = (low.y as usize).min(self.height - 1);
        let end_x = (high.x as usize).clamp(1, self.width);
        let end_y = (high.y as usize).clamp(1, self.height);
        let at = |i, j| self.sums[j * (self.width + 1) + i];
        let n = at(x, y) + at(end_x, end_y) - at(end_x, y) - at(x, end_y);
        match n {
            0 => CLEAR,
            count if count as usize == (end_x - x) * (end_y - y) => SOLID,
            _ => UNKNOWN,
        }
    }

    fn states(&self, tri: Tri, out: &mut [u8]) {
        let state = self.classify(tri);
        if state != UNKNOWN {
            out.fill(state);
        } else if out.len() == 1 {
            // A bounding rectangle can straddle a contour outside the
            // triangle. Four smaller rectangles give a tighter proof.
            let [first, others @ ..] = children(tri);
            let first = self.classify(first);
            out[0] = if first != UNKNOWN && others.iter().all(|&t| self.classify(t) == first) {
                first
            } else {
                UNKNOWN
            };
        } else {
            for (t, part) in children(tri)
                .into_iter()
                .zip(out.chunks_exact_mut(out.len() / 4))
            {
                self.states(t, part);
            }
        }
    }

    fn encode(&self, uv: Tri, work: &mut [u8]) -> Vec<u8> {
        let size = DVec2::new(self.width as f64, self.height as f64);
        self.states(uv.map(|p| p * size - 0.5), work);
        work.as_chunks::<4>()
            .0
            .iter()
            .map(|&[a, b, c, d]| a | (b << 2) | (c << 4) | (d << 6))
            .collect()
    }
}

/// Extra words for the live coverage pass. Offsets address u32s in the
/// combined GPU buffer. Keep all original map records and indices intact.
/// Zero disables the shortcut for a part, including any mixed atlas.
pub(super) fn prefixes(scene: &Scene, enabled: bool) -> Result<(Vec<u32>, Vec<u32>)> {
    let mut offsets = vec![0; scene.parts.len()];
    let mut tables = Vec::new();
    if !enabled {
        return Ok((offsets, tables));
    }
    let mut seen = HashMap::new();
    for (part, address) in scene.parts.iter().zip(&mut offsets) {
        if part.kind != Kind::Foliage {
            continue;
        }
        let indices = super::triangles(scene, part);
        let first = scene.vertices[indices[0] as usize].uv;
        if first.z < 0.
            || first.w <= 0.
            || indices.iter().any(|&index| {
                let uv = scene.vertices[index as usize].uv;
                uv.z != first.z
                    || uv.w <= 0.
                    || !(0.0..=1.).contains(&uv.x)
                    || !(0.0..=1.).contains(&uv.y)
            })
        {
            continue;
        }
        let key = first.z as usize;
        if let Some(offset) = seen.get(&key) {
            *address = *offset;
            continue;
        }
        let map = &scene.maps[key..];
        let atlas = Atlas::new(map[0] as usize, map[1] as usize, &map[2..]);
        *address = u32::try_from(scene.maps.len() + tables.len())?;
        tables.extend_from_slice(&atlas.sums);
        seen.insert(key, *address);
    }
    Ok((offsets, tables))
}

pub(super) fn prepare(s: &Scene, p: &Part, level: u32) -> Result<Option<Mask>> {
    if level == 0 || p.kind != Kind::Foliage || p.count == 0 {
        return Ok(None);
    }
    ensure!(level <= 6, "unsupported leaf subdivision level");
    // Scene validation already checked all triangle indices, texture
    // addresses, dimensions and extents. Only a single clamped atlas is
    // eligible. Leave bark, opaque meshes and repeat sampling unchanged.
    let tris = super::triangles(s, p).as_chunks::<3>().0;
    let first = s.vertices[tris[0][0] as usize].uv;
    if first.z < 0. || first.w <= 0. {
        return Ok(None);
    }
    let map = &s.maps[first.z as usize..];
    let atlas = Atlas::new(map[0] as usize, map[1] as usize, &map[2..]);
    let mut work = vec![0; 1 << (2 * level)];
    let mut layouts = HashMap::new();
    let mut records = HashMap::new();
    let mut data = Vec::new();
    let mut indices = Vec::with_capacity(tris.len());
    for tri in tris {
        let corners = tri.map(|i| s.vertices[i as usize].uv);
        if corners.iter().any(|t| {
            t.z != first.z
                || t.w <= 0.
                || !(0.0..=1.0).contains(&t.x)
                || !(0.0..=1.0).contains(&t.y)
        }) {
            return Ok(None);
        }
        let key = corners.map(|t| [t.x.to_bits(), t.y.to_bits()]);
        let index = layouts.entry(key).or_insert_with(|| {
            let uv = corners.map(|t| DVec2::new(t.x.into(), t.y.into()));
            let packed = atlas.encode(uv, &mut work);
            if let Some(&index) = records.get(&packed) {
                return index;
            }
            let index = records.len() as u32;
            data.extend_from_slice(&packed);
            records.insert(packed, index);
            index
        });
        indices.push(*index);
    }
    Ok(Some(Mask {
        data,
        indices,
        unique: records.len() as u32,
        level,
    }))
}

#[cfg(test)]
mod tests {
    use super::*;
    use glam::Vec2;
    use std::path::Path;

    // An independent integer address check. The barycentric component at
    // each bit decides between a middle, a reflected or a side child.
    // Visiting vertex 2 exchanges the two sides for the remaining bits.
    fn address([a, b, c]: Tri, level: u32) -> usize {
        let n = 1 << level;
        let uv = (a + b + c) * (n as f64 / 3.);
        let u = uv.x as usize;
        let v = uv.y as usize;
        let w = (n as f64 - uv.x - uv.y) as usize;
        let mut flipped = false;
        let mut index = 0;
        for i in (0..level).rev() {
            let bit = 1 << i;
            let child = if u & bit != w & bit {
                if (u & bit != 0) ^ flipped { 2 } else { 0 }
            } else if u & bit == v & bit {
                1
            } else {
                flipped = !flipped;
                3
            };
            index = 4 * index + child;
        }
        index
    }

    #[test]
    fn recursive_order_and_four_state_packing() {
        let unit = [DVec2::ZERO, DVec2::X, DVec2::Y];
        let mut traversal = vec![unit];
        for level in 1..=6 {
            traversal = traversal.into_iter().flat_map(children).collect();
            assert_eq!(traversal.len(), 1 << (2 * level));
            for (i, t) in traversal.iter().enumerate() {
                assert_eq!(address(*t, level), i);
            }
        }
        // One opposite texel strictly inside a chosen child. The mixed
        // child's two bits must land at the expected location in the byte.
        for (x, y, expected) in [(0, 0, 2), (12, 12, 8), (31, 0, 32), (0, 31, 128)] {
            let mut rgba = [0u32; 32 * 32];
            rgba[x + 32 * y] = u32::MAX;
            let atlas = Atlas::new(32, 32, &rgba);
            assert_eq!(atlas.encode(unit, &mut [0; 4]), [expected]);
        }
        for (value, expected) in [(109, 0), (110, 0x55)] {
            let atlas = Atlas::new(1, 1, &[value << 24]);
            assert_eq!(atlas.encode(unit, &mut [0; 4]), [expected]);
        }
        let atlas = Atlas::new(2, 1, &[0, u32::MAX]);
        assert_eq!(atlas.classify([DVec2::splat(-0.5); 3]), CLEAR);
        assert_eq!(atlas.classify([DVec2::splat(1.5); 3]), SOLID);
        assert_eq!(atlas.classify([DVec2::splat(-0.01); 3]), UNKNOWN);
        assert_eq!(atlas.classify([DVec2::splat(1.01); 3]), UNKNOWN);
    }

    // Direct shader calculation at a single point. Independent of the
    // summed-area classification and its bounds.
    fn shader(uv: Vec2, atlas: &[u32]) -> u8 {
        let w = atlas[0] as i32;
        let h = atlas[1] as i32;
        let p = uv.clamp(Vec2::ZERO, Vec2::ONE) * Vec2::new(w as f32, h as f32) - 0.5;
        let x = p.x.floor() as i32;
        let y = p.y.floor() as i32;
        let f = p - p.floor();
        let tap = |x: i32, y: i32| {
            let i = x.clamp(0, w - 1) + w * y.clamp(0, h - 1);
            (atlas[2 + i as usize] >> 24) as f32 / 255.
        };
        let row = |y| (1. - f.x) * tap(x, y) + f.x * tap(x + 1, y);
        u8::from((1. - f.y) * row(y) + f.y * row(y + 1) >= 0.43)
    }

    #[test]
    fn elder_weighted_coverage() -> Result<()> {
        let s = Scene::load(Path::new("fixtures/elder/V01.treegen"))?;
        let p = &s.parts[1];
        let mut previous = u64::from(p.count);
        for level in 1..=6 {
            let begin = std::time::Instant::now();
            let mask = prepare(&s, p, level)?.unwrap();
            let ms = begin.elapsed().as_secs_f64() * 1e3;
            let mut uses = vec![0u64; mask.unique as usize];
            for &i in &mask.indices {
                uses[i as usize] += 1;
            }
            let stride = 1 << (2 * level - 2);
            let mut counts = [0u64; 4];
            for (n, row) in uses.into_iter().zip(mask.data.chunks_exact(stride)) {
                assert_ne!(n, 0);
                for &pixel in row {
                    for shift in [0, 2, 4, 6] {
                        counts[((pixel >> shift) & 3) as usize] += n;
                    }
                }
            }
            assert_eq!(
                counts.iter().sum::<u64>(),
                u64::from(p.count) << (2 * level)
            );
            // Refining a definite cell can only return the same verdict.
            let mixed = counts[2] + counts[3];
            assert!(mixed <= 4 * previous);
            previous = mixed;
            println!(
                "level {level}, {} rows, {} bytes, {ms:.4} ms, counts {counts:?}",
                mask.unique,
                mask.data.len()
            );
        }
        Ok(())
    }

    #[test]
    fn elder_keeps_all_ambiguous_samples() -> Result<()> {
        let s = Scene::load(Path::new("fixtures/elder/V01.treegen"))?;
        let p = &s.parts[1];
        assert!(prepare(&s, p, 0)?.is_none());
        assert!(prepare(&s, &s.parts[0], 5)?.is_none());
        assert!(prepare(&s, &s.parts[2], 5)?.is_none());
        let mask = prepare(&s, p, 5)?.unwrap();
        assert_eq!(mask.indices.len(), 161660);
        let cells = 1 << (2 * mask.level);
        assert_eq!(mask.data.len(), mask.unique as usize * cells / 4);
        assert!(mask.unique <= 164);
        let mut traversal = vec![[DVec2::ZERO, DVec2::X, DVec2::Y]];
        for _ in 0..mask.level {
            traversal = traversal.into_iter().flat_map(children).collect();
        }
        let mut seen = HashMap::new();
        let mut tested = 0;
        for (&id, tri) in mask
            .indices
            .iter()
            .zip(super::super::triangles(&s, p).as_chunks::<3>().0)
        {
            assert!(id < mask.unique);
            let uv = tri.map(|i| s.vertices[i as usize].uv);
            let key = uv.map(|t| [t.x.to_bits(), t.y.to_bits()]);
            if let Some(previous) = seen.insert(key, id) {
                assert_eq!(previous, id);
                continue;
            }
            let [x, y, z] = uv.map(|q| Vec2::new(q.x, q.y));
            let atlas = &s.maps[uv[0].z as usize..];
            for &t in &traversal {
                let i = address(t, mask.level) + cells * id as usize;
                let state = mask.data[i / 4] >> (2 * (i % 4)) & 3;
                if state == UNKNOWN {
                    continue;
                }
                let [a, b, c] = t;
                for offset in [
                    a,
                    b,
                    c,
                    (a + b) * 0.5,
                    (b + c) * 0.5,
                    (c + a) * 0.5,
                    (a + b + c) / 3.,
                ] {
                    let v = offset.as_vec2();
                    let at = (1. - v.x - v.y) * x + v.x * y + v.y * z;
                    assert_eq!(state, shader(at, atlas), "{key:?}, {i} at {v:?}");
                    tested += 1;
                }
            }
        }
        assert_eq!(seen.len(), 164);
        assert!(tested > 900_000);
        println!(
            "{} leaf layouts, {} rows and {tested} verified UV samples",
            seen.len(),
            mask.unique
        );
        Ok(())
    }
    #[test]
    fn coverage_preserves_map_addresses_and_bounds_each_tap() -> Result<()> {
        let mut s = Scene::load(Path::new("fixtures/elder/V01.treegen"))?;
        let (idle, empty) = prefixes(&s, false)?;
        assert!(empty.is_empty() && idle.iter().all(|&p| p == 0));
        let (offsets, prefix) = prefixes(&s, true)?;
        assert_eq!(offsets.iter().filter(|&&p| p > 0).count(), 1);
        assert_eq!(offsets[1] as usize, s.maps.len());
        let vertex = super::super::triangles(&s, &s.parts[1])[0] as usize;
        let start = s.vertices[vertex].uv.z as usize;
        let map = &s.maps[start..];
        let (w, h) = (map[0] as usize, map[1] as usize);
        assert_eq!(prefix.len(), (w + 1) * (h + 1));
        for y in 0..h {
            for x in 0..w {
                let a = y * (w + 1) + x;
                let b = a + w + 1;
                let count = prefix[a] + prefix[b + 1] - prefix[a + 1] - prefix[b];
                assert_eq!(count, u32::from(map[2 + y * w + x] >> 24 >= 110));
            }
        }
        s.vertices[vertex].uv.w = 0.;
        assert!(prefixes(&s, true)?.1.is_empty());
        Ok(())
    }
}
