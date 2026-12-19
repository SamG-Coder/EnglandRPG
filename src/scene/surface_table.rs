//! Address the opaque Blender V01 records without changing their original
//! headers. Individual levels can lie beyond exact f32 integer range.
//! Keep all of their offsets in u32 words on both sides of the interface.
use super::{Kind, Scene, map_address, map_entries, surface_mips};
use anyhow::{Result, ensure};
use std::mem::size_of_val;

const SLOTS: usize = 1024;
const STRIDE: usize = 16;
const LIMIT: usize = 128 * 1024 * 1024;

fn slot(base: usize) -> usize {
    ((base as u32 >> 4).wrapping_mul(0x9e37_79b9) >> 22) as usize
}

pub(crate) fn append(s: &Scene, tables: &mut Vec<u32>) -> Result<(f32, usize, usize)> {
    if !s.paired_ground() {
        return Ok((0., 0, 0));
    }
    // The site loader appends the TreeGen records after the Blender maps.
    // Alpha and bark have their own ray and reconstruction contracts.
    let end = s
        .parts
        .iter()
        .filter(|p| p.kind == Kind::Foliage)
        .map(|p| s.vertices[s.indices[3 * p.first as usize] as usize].uv.z as usize)
        .min()
        .unwrap_or(s.maps.len());
    let data = &s.maps;
    let source = map_entries(data)?;
    let mut maps = Vec::new();
    for base in source.into_iter().skip(2).take_while(|&b| b < end) {
        let (w, h) = (data[base] as usize, data[base + 1] as usize);
        if w.max(h) < 2
            || !data[base + 2..base + 2 + w * h]
                .iter()
                .all(|p| p >> 24 == 255)
        {
            continue;
        }
        maps.push((base, w, h));
    }
    if maps.is_empty() {
        return Ok((0., 0, 0));
    }

    let start = data.len() + tables.len();
    let addr = start.next_multiple_of(16);
    let mut total = addr + SLOTS * STRIDE;
    for &(_, w, h) in &maps {
        total = total.next_multiple_of(16) + surface_mips::words(w, h, 1)?;
    }
    ensure!(
        total <= LIMIT,
        "surface mip table exceeds V01 storage budget"
    );
    tables.try_reserve_exact(total - start)?;
    let prefix = addr - data.len();
    tables.resize(prefix + SLOTS * STRIDE, 0);
    let before = size_of_val(tables.as_slice());
    for &(base, w, h) in &maps {
        // Match surfaceAt in ground.glsl. A zero key is an empty slot.
        // Each record holds [full address, last level, 1/2, 1/4, ...].
        let mut id = slot(base);
        let mut probes = 0;
        while tables[prefix + id * STRIDE] != 0 {
            probes += 1;
            ensure!(probes < 8, "excessive collisions in mip table");
            id = (id + 1) % SLOTS;
        }
        let head = prefix + id * STRIDE;
        tables[head] = base as u32;
        let last = w.max(h).ilog2();
        tables[head + 1] = last;
        let mut at = surface_mips::append(data, base, 1, tables)?;
        for level in 1..=last {
            tables[head + 1 + level as usize] = at as u32;
            at += 2 + 3 * (w >> level).max(1) * (h >> level).max(1);
        }
        ensure!(
            at == data.len() + tables.len(),
            "wrong filtered record length"
        );
    }
    ensure!(
        data.len() + tables.len() == total && size_of_val(tables.as_slice()) > before,
        "invalid material tail"
    );
    Ok((map_address(addr)?, maps.len(), (total - start) * 4))
}

#[test]
fn gpu_index_has_ten_bits_and_preserves_carries() {
    for addr in [0, 1, 32, 33_472_544, 47_726_704, 76_333_568, 127_123_456] {
        let product = (addr as u64 >> 4) * 0x9e37_79b9;
        assert_eq!(slot(addr), ((product >> 22) & 1023) as usize);
    }
    assert!(1 + 8192usize.ilog2() < STRIDE as u32);
}
