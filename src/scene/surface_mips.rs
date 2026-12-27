//! V01 materials. Each independent chain starts at an aligned combined
//! word address. Headers and integer offsets inside the chain have no padding.

use super::{SRGB_TO_LINEAR, fold, linear_to_srgb, next_record};
use anyhow::{Context, Result, ensure};

use super::surface_table::MAX_WORDS as LIMIT;
const MAX_SIDE: usize = 8192;

#[derive(Clone, Copy, PartialEq, Eq)]
pub(super) enum Chain {
    Opaque(u32),
    // No metal or transmission. Use the constant albedo alpha byte for
    // linear roughness and keep every component of the encoded normal.
    OpaquePair,
    // A pair for clothing. Smaller levels average the threads or grain to a
    // nearly flat normal. Keep the lost slopes as extra roughness.
    Woven,
    // TreeGen places four independent materials in a square atlas. Start
    // at quarter size and stop with one sample per cell, never a shared 1×1.
    Leaf,
}

impl Chain {
    pub(super) fn leaf_size(w: usize, h: usize) -> bool {
        w == h && w >= 8 && w.is_power_of_two()
    }

    pub(super) fn first(self) -> u32 {
        match self {
            Self::Opaque(level) => level,
            Self::OpaquePair | Self::Woven => 1,
            Self::Leaf => 2,
        }
    }

    pub(super) fn planes(self) -> usize {
        match self {
            Self::OpaquePair | Self::Woven => 2,
            _ => 3,
        }
    }

    pub(super) fn last(self, w: usize, h: usize) -> u32 {
        w.max(h).ilog2() - u32::from(self == Self::Leaf)
    }
}

#[derive(Clone, Copy)]
struct Level {
    w: usize,
    h: usize,
    at: usize,
    planes: usize,
    relief: bool,
}

impl Level {
    fn write(self, dest: &mut [u32], x: usize, y: usize, texel: [u32; 3]) {
        let start = self.at + 2 + y * self.w + x;
        if self.planes == 2 {
            dest[start] = (texel[0] & 0x00ff_ffff) | ((texel[2] & 0xff00) << 16);
            dest[start + self.w * self.h] = texel[1];
            return;
        }
        for (i, word) in texel.into_iter().enumerate() {
            dest[start + i * self.w * self.h] = word;
        }
    }
}

fn plan(w: usize, h: usize, chain: Chain) -> Result<(Vec<Level>, usize)> {
    ensure!(
        (1..=MAX_SIDE).contains(&w) && (1..=MAX_SIDE).contains(&h),
        "surface mip dimensions"
    );
    ensure!(
        chain != Chain::Leaf || Chain::leaf_size(w, h),
        "leaf mip atlas dimensions"
    );
    let first_level = chain.first();
    ensure!(
        matches!(first_level, 1 | 2) && w.max(h) >= 1 << first_level,
        "surface mip starting level"
    );
    let mut levels = Vec::new();
    let mut at = 0;
    for level in first_level..=chain.last(w, h) {
        let (w, h) = ((w >> level).max(1), (h >> level).max(1));
        levels.push(Level {
            w,
            h,
            at,
            planes: chain.planes(),
            relief: chain == Chain::Woven,
        });
        at += 2 + chain.planes() * w * h;
    }
    Ok((levels, at))
}

/// Size of one tail including headers, excluding the initial alignment.
pub(super) fn words(width: usize, height: usize, chain: Chain) -> Result<usize> {
    Ok(plan(width, height, chain)?.1)
}

fn start(prefix: usize, len: usize) -> Result<usize> {
    ensure!(
        prefix <= LIMIT,
        "surface mip prefix exceeds material budget"
    );
    let first = next_record(prefix, len);
    ensure!(
        len <= LIMIT - first,
        "surface mip tail exceeds material budget"
    );
    Ok(first)
}

// Linear RGB, encoded normal and auxiliary byte, then ORM with squared
// roughness. Never feed quantized output or a normalized intermediate
// normal back into the next reduction.
#[derive(Default, Clone, Copy)]
struct Sum([f64; 11]);

impl Sum {
    fn add(&mut self, other: Self, weight: f64) {
        for (a, b) in self.0.iter_mut().zip(other.0) {
            *a += b * weight;
        }
    }

    fn encode(self, count: f64, relief: bool) -> [u32; 3] {
        let s = self.0;
        let mean = |i: usize| (s[i] / count).round() as u8;
        let xyz = [3, 4, 5].map(|i| 2. * s[i] - 255. * count);
        let len = xyz.iter().map(|v| v * v).sum::<f64>().sqrt();
        let [x, y, z] = if len == 0. {
            [128, 128, 255]
        } else {
            xyz.map(|v| (127.5 * (1. + v / len)).round() as u8)
        };
        let [r, g, b] = [0, 1, 2].map(|i| linear_to_srgb(s[i] / count));
        // Slopes with variance v per axis widen a GGX lobe to a² + 2v. The
        // mean of unit normals is shorter than one by about that variance.
        let width = s[8] / count / (255. * 255.);
        let mean_length = (len / (255. * count)).min(1.);
        let rough = if relief && mean_length > 0. {
            let lost = (1. - mean_length) / mean_length;
            255. * (width * width + 2. * lost).sqrt().sqrt()
        } else {
            (s[8] / count).sqrt()
        };
        let rough = rough.round() as u8;
        [
            u32::from_le_bytes([r, g, b, 255]),
            u32::from_le_bytes([x, y, z, mean(6)]),
            u32::from_le_bytes([mean(7), rough, mean(9), mean(10)]),
        ]
    }
}

struct Source<'a> {
    w: usize,
    h: usize,
    colour: &'a [u32],
    normal: &'a [u32],
    /// A folded record has none. Its colours carry the roughness.
    orm: Option<&'a [u32]>,
    rgb: &'a [f64; 256],
}

impl Source<'_> {
    fn get(&self, i: usize) -> Sum {
        let [r, g, b, _] = self.colour[i].to_le_bytes();
        let [x, y, z, v] = self.normal[i].to_le_bytes().map(f64::from);
        let orm = match self.orm {
            Some(orm) => orm[i],
            None => self.colour[i] >> 16 | 0xff00_00ff,
        };
        let [o, q, m, a] = orm.to_le_bytes().map(f64::from);
        Sum([
            self.rgb[r as usize],
            self.rgb[g as usize],
            self.rgb[b as usize],
            x,
            y,
            z,
            v,
            o,
            q * q,
            m,
            a,
        ])
    }

    // Within each aligned dyadic block visit the original pixels once.
    // Emit every nested level on the way out and return the exact sum.
    fn block<const LEAF: bool>(
        &self,
        dest: &mut [u32],
        levels: &[Level],
        x: usize,
        y: usize,
    ) -> (Sum, f64) {
        let (current, finer) = levels.split_last().unwrap();
        let side = self.w / current.w;
        let mut sum = Sum::default();
        let mut weight = if LEAF { 0. } else { (side * side) as f64 };
        if finer.is_empty() {
            for row in y * side..(y + 1) * side {
                let start = row * self.w + x * side;
                for i in start..start + side {
                    if LEAF {
                        let alpha = (self.colour[i] >> 24) as f64;
                        if alpha > 0. {
                            sum.add(self.get(i), alpha);
                            weight += alpha;
                        }
                    } else {
                        sum.add(self.get(i), 1.);
                    }
                }
            }
        } else {
            for j in 0..2 {
                for i in 0..2 {
                    let (child, child_weight) =
                        self.block::<LEAF>(dest, finer, 2 * x + i, 2 * y + j);
                    sum.add(child, 1.);
                    if LEAF {
                        weight += child_weight;
                    }
                }
            }
        }
        let mut texel = if weight > 0. {
            sum.encode(weight, current.relief)
        } else {
            [0; 3]
        };
        if LEAF && weight > 0. {
            // Only the interpolation weights use this channel. Visibility
            // and opacity micromaps always use the original full-size alpha.
            let alpha = (weight / (side * side) as f64).round().max(1.) as u32;
            texel[0] = (texel[0] & 0x00ff_ffff) | (alpha << 24);
        }
        current.write(dest, x, y, texel);
        (sum, weight)
    }

    fn filter(&self, dest: &mut [u32], levels: &[Level], chain: Chain) {
        for s in levels {
            dest[s.at..s.at + 2].copy_from_slice(&[s.w as u32, s.h as u32]);
        }
        if chain == Chain::Leaf {
            for y in 0..2 {
                for x in 0..2 {
                    self.block::<true>(dest, levels, x, y);
                }
            }
            return;
        }
        let dyadic = self.w.trailing_zeros().min(self.h.trailing_zeros());
        let n = (dyadic + 1).saturating_sub(chain.first()) as usize;
        // Keep the coarsest regular lattice for exact odd reductions.
        // For example the 1664-square plaster map leaves 13 × 13 cells.
        // With an arbitrary large odd source, stream from the original.
        if n > 0 {
            let root = levels[n - 1];
            let cache = n < levels.len() && root.w * root.h <= 65536;
            let mut bins = Vec::with_capacity(if cache { root.w * root.h } else { 0 });
            for y in 0..root.h {
                for x in 0..root.w {
                    let (value, _) = self.block::<false>(dest, &levels[..n], x, y);
                    if cache {
                        bins.push(value);
                    }
                }
            }
            if cache {
                area(dest, &levels[n..], root.w, root.h, self.w * self.h, |i| {
                    bins[i]
                });
                return;
            }
        }
        area(dest, &levels[n..], self.w, self.h, self.w * self.h, |i| {
            self.get(i)
        });
    }
}

// The exact horizontal overlap of source cell i with target cell x is
// an integer in units of 1/output_width source pixels. Use the product
// of both overlaps so 13 -> 6, 3 -> 1 and 1 -> 1 retain every texel.
// All levels here refer to the same unrounded base lattice.
fn area(
    dest: &mut [u32],
    levels: &[Level],
    w: usize,
    h: usize,
    count: usize,
    get: impl Fn(usize) -> Sum,
) {
    for &s in levels {
        for y in 0..s.h {
            let (top, bottom) = (y * h, (y + 1) * h);
            for x in 0..s.w {
                let (left, right) = (x * w, (x + 1) * w);
                let mut sum = Sum::default();
                for j in top / s.h..bottom.div_ceil(s.h) {
                    let dy = bottom.min((j + 1) * s.h) - top.max(j * s.h);
                    for i in left / s.w..right.div_ceil(s.w) {
                        let dx = right.min((i + 1) * s.w) - left.max(i * s.w);
                        sum.add(get(j * w + i), (dx * dy) as f64);
                    }
                }
                s.write(dest, x, y, sum.encode(count as f64, s.relief));
            }
        }
    }
}

/// Append the levels selected for opaque surfaces and TreeGen atlases.
/// Source words and earlier tables are untouched. The results index their
/// combined word buffer, aligned for an exact float32 address. The chains
/// need nothing from each other, so all cores work on them.
pub(super) fn append(
    data: &[u32],
    wanted: &[(usize, Chain)],
    tables: &mut Vec<u32>,
) -> Result<Vec<usize>> {
    let mut end = data
        .len()
        .checked_add(tables.len())
        .context("surface mip address")?;
    let mut at = Vec::with_capacity(wanted.len());
    let mut chains = Vec::with_capacity(wanted.len());
    for &(base, chain) in wanted {
        let (source, levels, size) = open(data, base, chain)?;
        let first = start(end, size)?;
        end = first + size;
        at.push(first);
        chains.push((source, levels, chain, first, size));
    }
    let mut done = data.len() + tables.len();
    tables.try_reserve_exact(end - done)?;
    let old = tables.len();
    tables.resize(end - data.len(), 0);
    let mut rest = &mut tables[old..];
    rayon_core::scope(|s| {
        for (source, levels, chain, first, size) in chains {
            let (_, own) = std::mem::take(&mut rest).split_at_mut(first - done);
            let (own, next) = own.split_at_mut(size);
            (rest, done) = (next, first + size);
            s.spawn(move |_| source.filter(own, &levels, chain));
        }
    });
    Ok(at)
}

fn open(data: &[u32], base: usize, chain: Chain) -> Result<(Source<'_>, Vec<Level>, usize)> {
    let src = data
        .get(base..)
        .filter(|s| s.len() >= 2)
        .context("surface mip header")?;
    let (w, h, planes) = fold::shape(src);
    let (levels, size) = plan(w, h, chain)?;
    let (colour, rest) = src
        .get(2..2 + planes * w * h)
        .context("truncated surface mip source")?
        .split_at(w * h);
    let (normal, orm) = rest.split_at(w * h);
    let folded = planes == 2;
    ensure!(
        chain == Chain::Leaf || folded || colour.iter().all(|c| c >> 24 == 255),
        "nonopaque surface mip source"
    );
    ensure!(
        chain.planes() != 2 || orm.iter().all(|v| v >> 16 == 0xff00),
        "metal or transmission in two-plane mip source"
    );
    let source = Source {
        w,
        h,
        colour,
        normal,
        orm: (!folded).then_some(orm),
        rgb: &SRGB_TO_LINEAR,
    };
    Ok((source, levels, size))
}

#[cfg(test)]
mod tests {
    use super::*;
    use Chain::{Leaf, Opaque};

    /// One chain alone.
    fn append(data: &[u32], base: usize, chain: Chain, tables: &mut Vec<u32>) -> Result<usize> {
        Ok(super::append(data, &[(base, chain)], tables)?[0])
    }

    #[test]
    fn chains_made_together_lie_where_they_would_one_by_one() {
        let mut data = image(24, 20);
        let second = data.len().next_multiple_of(16);
        data.resize(second, 0);
        data.extend(image(16, 16));
        let wanted = [(0, Opaque(1)), (second, Chain::OpaquePair), (0, Opaque(2))];
        let mut alone = vec![7; 3];
        let at = wanted.map(|(base, chain)| append(&data, base, chain, &mut alone).unwrap());
        let mut together = vec![7; 3];
        assert_eq!(super::append(&data, &wanted, &mut together).unwrap(), at);
        assert_eq!(alone, together);
    }

    fn image(w: usize, h: usize) -> Vec<u32> {
        let mut data = vec![0xff00_0000; 2 + 3 * w * h];
        data[..2].copy_from_slice(&[w as u32, h as u32]);
        data[2 + w * h..2 + 2 * w * h].fill(u32::from_le_bytes([128, 128, 255, 255]));
        data
    }

    #[test]
    fn compact_levels_preserve_every_filtered_normal_colour_and_roughness_byte() {
        for (w, h) in [(24, 20), (15, 7), (16, 16), (1, 8)] {
            let n = w * h;
            let mut src = image(w, h);
            for i in 0..n {
                let hash = (i as u32).wrapping_mul(0x4875_7aad);
                src[2 + i] = hash | 0xff00_0000;
                src[2 + i + n] = hash;
                src[2 + i + 2 * n] = 0xff00_0000 | (hash & 0xffff);
            }
            let mut full = Vec::new();
            let mut pair = Vec::new();
            let mut a = append(&src, 0, Opaque(1), &mut full).unwrap() - src.len();
            let mut b = append(&src, 0, Chain::OpaquePair, &mut pair).unwrap() - src.len();
            while a < full.len() {
                assert_eq!(full[a..a + 2], pair[b..b + 2]);
                let pixels = (full[a] * full[a + 1]) as usize;
                for j in 2..2 + pixels {
                    assert_eq!(full[a + j] & 0x00ff_ffff, pair[b + j] & 0x00ff_ffff);
                    assert_eq!(full[a + j + pixels], pair[b + j + pixels]);
                    assert_eq!((full[a + j + 2 * pixels] >> 8) & 255, pair[b + j] >> 24);
                }
                a += 2 + 3 * pixels;
                b += 2 + 2 * pixels;
            }
            assert_eq!(pair.len(), b);
        }
    }

    #[test]
    fn a_folded_source_gives_the_same_levels() {
        for (w, h) in [(24, 20), (15, 7), (16, 16), (1, 8)] {
            let n = w * h;
            let mut full = image(w, h);
            let mut folded = vec![w as u32 | fold::FOLDED, h as u32];
            folded.resize(2 + 2 * n, 0);
            for i in 0..n {
                let hash = (i as u32).wrapping_mul(0x4875_7aad);
                full[2 + i] = hash | 0xff00_0000;
                full[2 + i + n] = hash;
                full[2 + i + 2 * n] = 0xff00_0000 | (hash & 0xff00);
                folded[2 + i] = hash & 0x00ff_ffff | (hash & 0xff00) << 16;
                folded[2 + i + n] = hash;
            }
            for chain in [Chain::OpaquePair, Chain::Woven] {
                let (mut a, mut b) = (Vec::new(), Vec::new());
                let from = append(&full, 0, chain, &mut a).unwrap() - full.len();
                let to = append(&folded, 0, chain, &mut b).unwrap() - folded.len();
                assert_eq!(a[from..], b[to..]);
            }
        }
    }

    #[test]
    fn woven_levels_turn_lost_relief_into_roughness() {
        // Threads lean 30 degrees each way along x, then the cloth is flat.
        let mut data = image(8, 4);
        let n = 8 * 4;
        for i in 0..n {
            let lean = [64, 191][i % 2];
            let normal = if i % 8 < 4 {
                [lean, 128, 238, 255]
            } else {
                [128, 128, 255, 255]
            };
            data[2 + n + i] = u32::from_le_bytes(normal);
            data[2 + 2 * n + i] = u32::from_le_bytes([255, 153, 0, 255]);
        }
        let mut plain = vec![];
        let mut woven = vec![];
        append(&data, 0, Chain::OpaquePair, &mut plain).unwrap();
        let at = append(&data, 0, Chain::Woven, &mut woven).unwrap() - data.len();
        assert_eq!(plain.len(), woven.len());
        let rough = |table: &[u32], x: usize| (table[at + 2 + x] >> 24) as f64 / 255.;
        // Both keep the same colour and mean normal.
        for x in 0..4 {
            assert_eq!(plain[at + 2 + x] & 0xff_ffff, woven[at + 2 + x] & 0xff_ffff);
            assert_eq!(plain[at + 2 + 8 + x], woven[at + 2 + 8 + x]);
            assert_eq!(rough(&plain, x), 0.6);
        }
        let length = 30_f64.to_radians().cos();
        let wide = (0.6_f64.powi(4) + 2. * (1. - length) / length).powf(0.25);
        assert!((rough(&woven, 0) - wide).abs() < 0.004);
        assert_eq!(rough(&woven, 3), 0.6);
    }

    #[test]
    fn leaf_cells_keep_materials_separate_and_ignore_transparent_texels() {
        let mut data = image(16, 16);
        let n = 16 * 16;
        data[2..2 + n].fill(0x00ff_ffff);
        for y in 0..16 {
            for x in 0..16 {
                let i = 2 + 16 * y + x;
                // First cell has a fractional red/blue edge and fully
                // transparent white padding with opposing normals.
                match (x / 8, y / 8) {
                    (0, 0) if x < 2 => {
                        let bright = x == 0;
                        data[i] = u32::from_le_bytes(if bright {
                            [255, 0, 0, 192]
                        } else {
                            [0, 0, 255, 64]
                        });
                        data[i + 2 * n] = if bright { 0 } else { 0xffff_ffff };
                    }
                    (1, 0) => data[i] = u32::from_le_bytes([0, 255, 0, 255]),
                    (0, 1) => data[i] = u32::from_le_bytes([7, 19, 34, 128]),
                    _ => data[i + n] = 0,
                }
            }
        }
        let original = data.clone();
        let mut tables = vec![17, 29];
        let first = append(&data, 0, Leaf, &mut tables).unwrap() - data.len();
        assert_eq!(data, original);
        assert_eq!(tables[..2], [17, 29]);
        assert_eq!(tables[first..first + 2], [4, 4]);
        assert_eq!(tables.len() - first, words(16, 16, Leaf).unwrap());
        let last = first + 2 + 3 * 16;
        assert_eq!(tables.len(), last + 2 + 3 * 4);
        assert_eq!(tables[last..last + 2], [2, 2]);
        let pixel = |i: usize| tables[last + 2 + i].to_le_bytes();
        assert_eq!(pixel(0), [225, 0, 137, 32]);
        assert_eq!(pixel(1), [0, 255, 0, 255]);
        assert_eq!(pixel(2), [7, 19, 34, 128]);
        assert_eq!(pixel(3), [0; 4]);
        assert_eq!(pixel(4), [128, 128, 255, 255]);
        assert_eq!(pixel(8), [64, 128, 64, 64]);
    }

    #[test]
    fn leaf_atlas_ends_at_four_cells() {
        assert_eq!(words(8, 8, Leaf).unwrap(), 14);
        assert_eq!(words(512, 512, Leaf).unwrap(), 65_546);
        for (w, h) in [(4, 4), (8, 16), (12, 12)] {
            assert!(words(w, h, Leaf).is_err());
        }
    }

    #[test]
    fn aligned_prefix_and_atomic_errors() {
        assert_eq!(words(768, 1024, Opaque(1)).unwrap(), 786_449);
        assert_eq!(words(768, 1024, Opaque(2)).unwrap(), 196_623);
        assert_eq!(words(1664, 1664, Opaque(1)).unwrap(), 2_768_885);
        assert_eq!(words(1280, 2048, Opaque(2)).unwrap(), 655_373);
        assert!(words(8193, 2, Opaque(1)).is_err());
        assert!(words(1, 1, Opaque(1)).is_err());
        assert!(words(4, 4, Opaque(3)).is_err());
        assert_eq!(start(LIMIT - 64, 64).unwrap(), LIMIT - 64);
        assert!(start(LIMIT - 63, 1).is_err());
        assert!(start(usize::MAX, usize::MAX).is_err());
        let mut data = image(4, 8);
        let mut tables = vec![11, 21];
        assert!(append(&data, usize::MAX, Opaque(1), &mut tables).is_err());
        assert!(append(&data[..data.len() - 1], 0, Opaque(1), &mut tables).is_err());
        assert!(append(&data, 0, Opaque(0), &mut tables).is_err());
        data[11] = 0x7fff_ffff;
        assert!(append(&data, 0, Opaque(1), &mut tables).is_err());
        assert_eq!(tables, [11, 21]);
        data[11] = 0xffff_ffff;
        let first = append(&data, 0, Opaque(1), &mut tables).unwrap();
        assert_eq!(first, (data.len() + 2).next_multiple_of(16));
        let at = first - data.len();
        assert!(tables[2..at].iter().all(|&x| x == 0));
        let mut k = at;
        for (w, h) in [(2, 4), (1, 2), (1, 1)] {
            assert_eq!(tables[k..k + 2], [w, h]);
            k += (2 + 3 * w * h) as usize;
        }
        assert_eq!(tables.len(), k);
        let original = tables.clone();
        let second = append(&data, 0, Opaque(2), &mut tables).unwrap();
        assert_eq!(second, (data.len() + k).next_multiple_of(16));
        assert_eq!(tables[..k], original);
        assert_eq!(
            tables.len() + data.len(),
            second + words(4, 8, Opaque(2)).unwrap()
        );
    }

    #[test]
    fn colour_normal_and_rms_roughness() {
        let mut data = image(2, 2);
        for i in 0..4 {
            let high = i % 2 == 1;
            let a = if high { 255 } else { 0 };
            data[2 + i] = u32::from_le_bytes([a, 128, 7, 255]);
            data[6 + i] = u32::from_le_bytes([a, 255 - a, a, a]);
            data[10 + i] = u32::from_le_bytes([a, a, 13 + a / 3, 97]);
        }
        let mut tables = vec![];
        let i = append(&data, 0, Opaque(1), &mut tables).unwrap() - data.len();
        assert_eq!(tables[i + 2].to_le_bytes(), [188, 128, 7, 255]);
        assert_eq!(tables[i + 3].to_le_bytes(), [128, 128, 255, 128]);
        assert_eq!(tables[i + 4].to_le_bytes(), [128, 180, 56, 97]);
    }

    #[test]
    fn one_dimensional_odd_input_uses_the_entire_strip() {
        for (w, h) in [(7, 1), (1, 7)] {
            let mut data = image(w, h);
            data[2 + 3] = u32::MAX;
            let mut tables = vec![];
            let a = append(&data, 0, Opaque(1), &mut tables).unwrap() - data.len();
            assert_eq!(
                tables[a..a + 2],
                [(w / 2).max(1) as u32, (h / 2).max(1) as u32]
            );
            assert_eq!(tables[a + 2].to_le_bytes()[0], 0);
            assert_eq!(tables[a + 3].to_le_bytes()[0], linear_to_srgb(3. / 7.));
            assert_eq!(tables[a + 4].to_le_bytes()[0], 0);
            let b = a + 2 + 3 * 3;
            assert_eq!(tables[b..b + 2], [1, 1]);
            assert_eq!(tables[b + 2].to_le_bytes()[0], linear_to_srgb(1. / 7.));
        }
    }

    #[test]
    fn odd_reductions_share_the_centre_cell() {
        // An impulse in a 13 × 2 lattice straddles two of the six output
        // columns. Both halves must survive to the final average.
        let mut data = image(26, 4);
        for y in 0..4 {
            for x in 12..14 {
                data[2 + y * 26 + x] = u32::MAX;
                data[2 + 208 + y * 26 + x] = u32::MAX;
            }
        }
        let mut tables = vec![];
        let a = append(&data, 0, Opaque(1), &mut tables).unwrap() - data.len();
        let b = a + 2 + 3 * 13 * 2;
        assert_eq!(tables[b..b + 2], [6, 1]);
        for i in 0..6 {
            let ratio: f64 = if i == 2 || i == 3 { 3. / 13. } else { 0. };
            assert_eq!(tables[b + 2 + i].to_le_bytes()[0], linear_to_srgb(ratio));
            assert_eq!(
                tables[b + 14 + i].to_le_bytes()[1],
                (255. * ratio.sqrt()).round() as u8
            );
        }
        let last = tables.len() - 5;
        assert_eq!(tables[last + 2].to_le_bytes()[0], linear_to_srgb(1. / 13.));
        let mut other = vec![];
        let c = append(&data, 0, Opaque(2), &mut other).unwrap() - data.len();
        assert_eq!(tables[b..], other[c..]);
    }
}
