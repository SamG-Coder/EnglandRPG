//! Apply a fitted garment's intervals only to the matching body. A change
//! of clothes starts from the complete source. Nothing is masked per ray.
use super::{Asset, Item, Layer, Vertex};
use anyhow::{Context, Result, ensure};
use std::{fs::File, io::Read, path::Path};

pub(super) fn read(folder: &Path, items: &[Asset]) -> Result<Vec<bool>> {
    let body = &items
        .iter()
        .find(|a| a.item.slot == "body")
        .context("missing body")?
        .item;
    let mut hidden = vec![];
    for piece in items {
        let item = &piece.item;
        let Some(name) = &item.covers else { continue };
        ensure!(
            (item.fabric.is_some() || item.slot == "helmet") && super::identifier(name),
            "invalid strand cover"
        );
        if &body.asset != name {
            continue;
        }
        hidden.resize(body.vertices, false);
        let mut f = File::open(folder.join(format!("{}.cover", item.asset)))?;
        let length = f.metadata()?.len();
        ensure!(
            length > 0 && length % 8 == 0 && length <= 8 * body.vertices as u64 / 6,
            "bad strand file size"
        );
        let mut bytes = vec![0; length as usize];
        f.read_exact(&mut bytes)?;
        let mut last = 0;
        for pair in bytes.chunks_exact(8) {
            let [first, end] = bytemuck::pod_read_unaligned::<[u32; 2]>(pair).map(|x| x as usize);
            ensure!(
                first >= last && end <= hidden.len() && end >= first + 6,
                "invalid strand interval"
            );
            hidden[first..end].fill(true);
            last = end;
        }
    }
    Ok(hidden)
}

pub(super) fn compact(
    body: &mut Item,
    hidden: &[bool],
    v: &mut [Vertex],
    indices: &mut [u32],
) -> Result<()> {
    ensure!(
        v.len() == hidden.len() && body.slot == "body",
        "wrong strand coverage"
    );
    let mut remap = Vec::with_capacity(v.len());
    let mut keep = 0;
    for (i, &skip) in hidden.iter().enumerate() {
        if !skip {
            v[keep] = v[i];
            remap.push(keep as u32);
            keep += 1;
        } else {
            remap.push(u32::MAX);
        }
    }
    let (mut src, mut dest) = (0, 0);
    for part in &mut body.sections {
        let start = dest;
        for _ in 0..part.triangles {
            let [a, b, c] = [indices[src], indices[src + 1], indices[src + 2]];
            src += 3;
            ensure!(a.max(b).max(c) < v.len() as u32, "invalid body vertex");
            let t = [a, b, c].map(|id| remap[id as usize]);
            if t.contains(&u32::MAX) {
                ensure!(
                    part.layer == Layer::Hair && t == [u32::MAX; 3],
                    "partial strand or non-hair coverage"
                );
                continue;
            }
            indices[dest..dest + 3].copy_from_slice(&t);
            dest += 3;
        }
        part.triangles = (dest - start) / 3;
    }
    body.sections.retain(|p| p.triangles != 0);
    ensure!(dest > 0, "empty covered body");
    body.vertices = keep;
    body.triangles = dest / 3;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use bytemuck::Zeroable;

    fn body() -> Item {
        serde_json::from_str(
            r#"{"slot":"body","asset":"model","vertices":9,"triangles":3,
            "sections":[{"layer":"skin","triangles":1},{"layer":"hair","triangles":1},
                {"layer":"cloth","triangles":1}]}"#,
        )
        .unwrap()
    }

    #[test]
    fn covered_fibre_can_only_remove_whole_hair_triangles() {
        let mut mesh = body();
        let mut v = [Vertex::zeroed(); 9];
        let mut ids = [0, 1, 2, 3, 4, 5, 6, 7, 8];
        let mut mask = [false; 9];
        mask[3..6].fill(true);
        compact(&mut mesh, &mask, &mut v, &mut ids).unwrap();
        assert_eq!(&ids[..6], &[0, 1, 2, 3, 4, 5]);
        assert_eq!(
            (mesh.vertices, mesh.triangles, mesh.sections.len()),
            (6, 2, 2)
        );
        assert_eq!(mesh.sections[1].layer, Layer::Cloth);
        for i in [0, 3, 6] {
            mask.fill(false);
            mask[i] = true;
            assert!(compact(&mut body(), &mask, &mut v, &mut [0, 1, 2, 3, 4, 5, 6, 7, 8]).is_err());
        }
    }
}
