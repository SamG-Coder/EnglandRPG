//! Filter the paired opaque V01 soil and turf records into a separate GPU table.
//! Only the combined base crosses a float interface. The shader walks the
//! tightly packed records with integer word offsets.

use anyhow::{Context, Result, ensure};

const SOURCE: usize = 2048;
const FIRST: usize = 256;
const LIMIT: usize = 128 * 1024 * 1024;

const fn record(side: usize) -> usize {
    2 + 3 * side * side
}

const WORDS: usize = {
    let mut size = FIRST;
    let mut total = 0;
    while size > 0 {
        total += 2 * record(size);
        size /= 2;
    }
    total
};

fn start(words: usize) -> Result<usize> {
    ensure!(
        words <= LIMIT,
        "ground table prefix exceeds material budget"
    );
    let first = words.next_multiple_of(16);
    ensure!(
        first + WORDS <= LIMIT,
        "ground mip tail exceeds material budget"
    );
    Ok(first)
}

fn linear(code: usize) -> f64 {
    let x = code as f64 / 255.;
    if x <= 0.04045 {
        x / 12.92
    } else {
        ((x + 0.055) / 1.055).powf(2.4)
    }
}

fn srgb(x: f64) -> u8 {
    let code = if x <= 0.0031308 {
        12.92 * x
    } else {
        1.055 * x.powf(1. / 2.4) - 0.055
    };
    (255. * code).round() as u8
}

// Retain unquantized sums at every level. Each linear channel fits in a
// u32 even for the final 2048² texel footprint (255 * 2^22 < 2^30).
#[derive(Clone, Copy, Default)]
struct Sum {
    rgb: [f64; 3],
    normal: [u32; 4],
    orm: [u32; 4],
}

impl Sum {
    fn add(&mut self, other: Self) {
        for i in 0..3 {
            self.rgb[i] += other.rgb[i];
        }
        for i in 0..4 {
            self.normal[i] += other.normal[i];
            self.orm[i] += other.orm[i];
        }
    }

    fn encode(&self, count: u32) -> [u32; 3] {
        let [r, g, b] = self.rgb.map(|s| srgb(s / count as f64));
        let average = |s: u32| ((s + count / 2) / count) as u8;
        // Unpack signed tangent components before normalizing their sum.
        // Flat is the limiting fallback for exactly cancelling normals.
        let xyz: [f64; 3] =
            std::array::from_fn(|i| 2. * self.normal[i] as f64 - 255. * count as f64);
        let length = xyz.iter().map(|v| v * v).sum::<f64>().sqrt();
        let [x, y, z] = if length == 0. {
            [128, 128, 255]
        } else {
            xyz.map(|v| (127.5 * (1. + v / length)).round() as u8)
        };
        [
            u32::from_le_bytes([r, g, b, 255]),
            u32::from_le_bytes([x, y, z, average(self.normal[3])]),
            u32::from_le_bytes(self.orm.map(average)),
        ]
    }
}

fn filter(planes: &[u32], layer: usize, lut: &[f64; 256], tail: &mut [u32]) -> Result<()> {
    let (albedo, rest) = planes.split_at(SOURCE * SOURCE);
    let (normals, orm) = rest.split_at(SOURCE * SOURCE);
    let mut sums = vec![Sum::default(); FIRST * FIRST];
    for (i, &pixel) in albedo.iter().enumerate() {
        let [r, g, b, alpha] = pixel.to_le_bytes();
        ensure!(
            alpha == 255,
            "ground mip source contains transparent albedo"
        );
        let x = (i % SOURCE) / (SOURCE / FIRST);
        let y = (i / SOURCE) / (SOURCE / FIRST);
        sums[y * FIRST + x].add(Sum {
            rgb: [lut[r as usize], lut[g as usize], lut[b as usize]],
            normal: normals[i].to_le_bytes().map(u32::from),
            orm: orm[i].to_le_bytes().map(u32::from),
        });
    }
    let mut offset = 0;
    let mut side = FIRST;
    while side > 0 {
        let count = (SOURCE / side).pow(2) as u32;
        let at = offset + layer * record(side);
        tail[at..at + 2].fill(side as u32);
        for (i, sum) in sums[..side * side].iter().enumerate() {
            let [rgb, n, packed] = sum.encode(count);
            let out = at + 2 + i;
            tail[out] = rgb;
            tail[out + side * side] = n;
            tail[out + 2 * side * side] = packed;
        }
        // Row-major compaction writes only to cells already consumed.
        let next = side / 2;
        for y in 0..next {
            for x in 0..next {
                let i = 2 * (y * side + x);
                let mut block = sums[i];
                block.add(sums[i + 1]);
                block.add(sums[i + side]);
                block.add(sums[i + side + 1]);
                sums[y * next + x] = block;
            }
        }
        offset += 2 * record(side);
        side = next;
    }
    Ok(())
}

/// Return the first filtered soil record in the combined GPU address space.
/// No part of the original maps or already appended tables is overwritten.
pub(crate) fn append(data: &[u32], base: usize, tables: &mut Vec<u32>) -> Result<usize> {
    let words = data
        .len()
        .checked_add(tables.len())
        .context("ground table address")?;
    let first = start(words)?;
    let source = data
        .get(base..)
        .and_then(|s| s.get(..2 * record(SOURCE)))
        .context("truncated ground map pair")?;
    let mut tail = vec![0; WORDS];
    let lut = std::array::from_fn(linear);
    for (layer, map) in source.chunks_exact(record(SOURCE)).enumerate() {
        ensure!(
            map[..2] == [SOURCE as u32; 2],
            "expected two 2048² ground maps"
        );
        filter(&map[2..], layer, &lut, &mut tail)?;
    }
    tables.try_reserve_exact(first - words + WORDS)?;
    tables.resize(first - data.len(), 0);
    tables.extend_from_slice(&tail);
    Ok(first)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn alignment_includes_prefix_and_limit() {
        assert_eq!(WORDS, 524_322);
        assert_eq!(start(16).unwrap(), 16);
        assert_eq!(start(17).unwrap(), 32);
        let last = (LIMIT - WORDS) & !15;
        assert_eq!(start(last).unwrap(), last);
        assert!(start(last + 1).is_err());
        assert!(start(usize::MAX).is_err());
        let mut tables = vec![42];
        assert!(append(&[2048, 2048], usize::MAX, &mut tables).is_err());
        assert!(append(&[2048, 2048], 0, &mut tables).is_err());
        assert_eq!(tables, [42]);
    }

    #[test]
    fn sum_normalizes_after_combining_and_keeps_channels_linear() {
        let sum = Sum {
            rgb: [1., 2., 0.],
            normal: [255, 255, 255, 255],
            orm: [0, 255, 124, 510],
        };
        let [paint, normal, orm] = sum.encode(2);
        assert_eq!(paint.to_le_bytes(), [188, 255, 0, 255]);
        assert_eq!(normal.to_le_bytes(), [128, 128, 255, 128]);
        assert_eq!(orm.to_le_bytes(), [0, 128, 62, 255]);
        for i in 0..256 {
            assert_eq!(srgb(linear(i)), i as u8);
        }
    }

    #[test]
    fn full_pair_offsets_corners_and_averages() {
        let base = 5;
        let len = record(SOURCE);
        let cells = SOURCE * SOURCE;
        let mut data = vec![0xffff_ffff; base + 2 * len + 3];
        let mut tables = vec![7, 17, 19];
        assert!(append(&data, base, &mut tables).is_err());
        for layer in 0..2 {
            let off = base + layer * len;
            data[off..off + 2].fill(SOURCE as u32);
            let (rgb, rest) = data[off + 2..off + len].split_at_mut(cells);
            let (n, orm) = rest.split_at_mut(cells);
            if layer == 0 {
                for (i, row) in rgb.chunks_exact_mut(SOURCE).enumerate() {
                    row.fill(if i % 2 == 0 { 0xff00_0000 } else { 0xffff_ffff });
                }
                n.fill(u32::from_le_bytes([204, 128, 230, 255]));
                orm.fill(u32::from_le_bytes([13, 37, 42, 255]));
            } else {
                for row in rgb.chunks_exact_mut(SOURCE).take(SOURCE / 2) {
                    row[..SOURCE / 2].fill(0xff00_0000);
                }
            }
        }
        data[base + 2] = 0;
        assert!(append(&data, base, &mut tables).is_err());
        assert_eq!(tables, [7, 17, 19]);
        data[base + 2] = 0xff00_0000;
        let first = append(&data, base, &mut tables).unwrap();
        assert_eq!(first, (data.len() + 3).next_multiple_of(16));
        assert_eq!(&tables[..3], [7, 17, 19]);
        let mut offset = first - data.len();
        assert!(tables[3..offset].iter().all(|&v| v == 0));
        for side in [256, 128, 64, 32, 16, 8, 4, 2, 1] {
            let count = side * side;
            let end = offset + 2 + 3 * count;
            let soil = &tables[offset..end];
            let turf = &tables[end..end + 2 + 3 * count];
            assert_eq!(&soil[..2], [side as u32; 2]);
            assert_eq!(&turf[..2], [side as u32; 2]);
            assert_eq!(soil[2], 0xffbc_bcbc);
            assert_eq!(soil[2 + count].to_le_bytes(), [204, 128, 230, 255]);
            assert_eq!(soil[2 + 2 * count].to_le_bytes(), [13, 37, 42, 255]);
            if side > 1 {
                assert_eq!(turf[2], 0xff00_0000);
                assert_eq!(turf[2 + count - 1], 0xffff_ffff);
            } else {
                assert_eq!(turf[2], 0xffe1_e1e1);
            }
            offset = end + 2 + 3 * count;
        }
        assert_eq!(offset, tables.len());
    }
}
