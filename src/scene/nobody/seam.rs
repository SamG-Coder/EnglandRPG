//! Join the fitted resident's shoulders to the cut edge of the native head.
//! Both sides of a chart boundary have the identical point and skin weights.
mod skin;

use crate::scene::Vertex;
use anyhow::{Context, Result, ensure};
use glam::{Vec2, Vec3, Vec4};
use std::collections::{BTreeSet, HashMap};

const ROWS: usize = 8;
const COLS: usize = 240;

// The original larynx turns back under the chin at the front, where the
// resident is wider than the native neck. Join below that turn. Preserve
// the short span to the back of the collar, where the shoulders rise.
fn base_height(top: f32, y: f32) -> f32 {
    let front = ((-y - 0.016) / 0.058).clamp(0., 1.);
    top - 0.010 + 0.080 * y - 0.022 * front * front * (3. - 2. * front)
}

fn mix(a: Vertex, b: Vertex, t: f32) -> Vertex {
    let n = a.normal.lerp(b.normal, t);
    // The map address can be hundreds of millions of words. Do not
    // multiply it by barycentric weights and risk rounding into a texel.
    let uv = a.uv.lerp(b.uv, t);
    Vertex {
        position: a.position.lerp(b.position, t),
        normal: n.truncate().normalize().extend(n.w),
        color: a.color.lerp(b.color, t),
        uv: Vec4::new(uv.x, uv.y, a.uv.z, a.uv.w),
    }
}

fn xy(v: Vertex) -> Vec2 {
    v.position.truncate().truncate()
}

/// The neck is star shaped about the vertical axis. Unwrap each cross
/// section once. A UV split gives duplicate points at a chart edge.
fn rim(mut vertices: Vec<Vertex>) -> Result<Vec<Vertex>> {
    let angle = |v: &Vertex| xy(*v).to_angle();
    vertices.sort_by(|a, b| angle(a).total_cmp(&angle(b)));
    vertices.dedup_by(|a, b| a.position.truncate() == b.position.truncate());
    ensure!(vertices.len() >= 3, "missing neck perimeter");
    for (i, a) in vertices.iter().enumerate() {
        let b = &vertices[(i + 1) % vertices.len()];
        ensure!(
            xy(*a).distance(xy(*b)) < 0.020 && xy(*a).dot(xy(*b)) > 0.,
            "disconnected neck perimeter at {:?} and {:?}",
            a.position,
            b.position
        );
    }
    Ok(vertices)
}

/// Find the intersection of a radial half-plane with a polygon edge.
fn sample(row: &[Vertex], angle: f32) -> Vertex {
    let i = row.partition_point(|v| xy(*v).to_angle() < angle);
    let mut b = row[i % row.len()];
    let a = row[(i + row.len() - 1) % row.len()];
    // The native neck chart opens at the nape. Interpolate across the
    // repeat boundary, never across the face in the middle of the atlas.
    if a.uv.z >= 0. {
        b.uv.x += (a.uv.x - b.uv.x).round();
    }
    let r = Vec2::from_angle(angle);
    let u = r.perp_dot(xy(a));
    let v = r.perp_dot(xy(b));
    mix(a, b, (u / (u - v)).clamp(0., 1.))
}

/// Hermite profile tangent to both original neck surfaces. Limiting the
/// tangent heights to half the span prevents a fold near the shoulders.
fn profile(a: Vertex, b: Vertex, t: f32) -> Vertex {
    let p = a.position.truncate();
    let q = b.position.truncate();
    let r = p.truncate().normalize().extend(0.);
    let tangent = |v: Vertex| {
        let n = v.normal.truncate();
        let d = Vec3::Z * n.dot(r).max(0.01) - r * n.z;
        d * (p.distance(q) / d.length()).min(1.5 * (q.z - p.z) / d.z)
    };
    let (d, e) = (tangent(a), tangent(b));
    let h = t * t * (3. - 2. * t);
    let point = p.lerp(q, h) + (d * (1. - t) - e * t) * t * (1. - t);
    let mut v = mix(a, b, h);
    v.position = point.extend(1.);
    v
}

// Continue the native UVs along the throat. Below the cut the original
// atlas covers about two UV units per metre. Traversing the chart by
// distance retains the pores and normal field instead of stretching a
// single row of samples into vertical stripes.
fn chart(mut v: Vertex, source: Vertex, shoulder: Vertex, t: f32) -> Vertex {
    let distance = v.position.truncate().distance(source.position.truncate());
    v.uv = source.uv;
    v.uv.y -= 2. * distance;
    // The native skin already carries roughness in its atlas. Use the
    // otherwise unit multiplier for its coverage and premultiply the
    // resident's linear colour for exact interpolation across triangles.
    let w = (t * 1.65).min(1.);
    let w = w * w * (3. - 2. * w);
    v.color = shoulder.color.lerp(source.color, w);
    v.position.w = w;
    v
}

// Match low-frequency reflectance on both sides of the join. Use uniform
// angular sampling so the density of cut triangles does not bias the mean.
// Keep the resident's own freckles, normal maps and material boundaries.
fn match_skin(
    vertices: &mut [Vertex],
    ids: &[u32],
    lower: &mut [Vertex],
    upper: &[Vertex],
    top: f32,
) {
    let mean = |ring: &[Vertex]| {
        (0..COLS)
            .map(|i| {
                let angle = (i as f32 / COLS as f32 - 0.5) * std::f32::consts::TAU;
                sample(ring, angle).color.truncate()
            })
            .sum::<Vec3>()
            / COLS as f32
    };
    let gain = (mean(upper) / mean(lower).max(Vec3::splat(0.001)))
        .clamp(Vec3::splat(0.4), Vec3::splat(1.6));
    for v in lower {
        v.color *= gain.extend(1.);
    }
    let mut seen = BTreeSet::new();
    for &id in ids {
        let v = &mut vertices[id as usize];
        let p = v.position.truncate();
        let depth = base_height(top, p.y) - p.z;
        if depth < 0.15 && seen.insert(id) {
            let t = ((depth - 0.012) / 0.138).clamp(0., 1.);
            v.color *= gain.lerp(Vec3::ONE, t * t * (3. - 2. * t)).extend(1.);
        }
    }
}

/// Zip rings of different lengths, using each original boundary edge once.
fn join(a: &[(f32, u32)], b: &[(f32, u32)], ids: &mut Vec<u32>) {
    let (mut i, mut j) = (0, 0);
    let mut left = a.last().unwrap().1;
    let mut right = b.last().unwrap().1;
    while i < a.len() || j < b.len() {
        if j == b.len() || i < a.len() && a[i].0 < b[j].0 {
            ids.extend([left, a[i].1, right]);
            left = a[i].1;
            i += 1;
        } else {
            ids.extend([left, b[j].1, right]);
            right = b[j].1;
            j += 1;
        }
    }
}

/// The returned prefix is the new index range, in the same skinned Piece.
/// Reuse slots from the discarded face so all other Pieces retain their
/// vertex ranges, including every fitted item of the resident's wardrobe.
pub(in crate::scene) fn trim(
    vertices: &mut [Vertex],
    indices: &mut [u32],
    neck: &[Vertex],
    maps: &[u32],
) -> Result<usize> {
    let top = neck.first().context("missing native neck")?.position.z;
    let height = |p: Vec4| p.z - base_height(top, p.y);
    let mut free = BTreeSet::new();
    for &i in indices.iter() {
        let v = vertices.get(i as usize).context("invalid skin index")?;
        if v.position.z > top + 0.050 {
            free.insert(i);
        }
    }
    let mut spare = free.into_iter();
    let mut lower = vec![];
    let mut output = Vec::with_capacity(indices.len());
    let mut cuts = HashMap::new();
    // Read the old mesh completely before reusing any of its slots.
    let mut intersections = Vec::new();
    let mut faces = vec![];
    for tri in indices.as_chunks::<3>().0 {
        let heights = tri.map(|i| height(vertices[i as usize].position));
        if heights.iter().all(|&z| z <= 0.) {
            output.extend(tri);
        } else if heights.iter().any(|&z| z <= 0.) {
            faces.push((*tri, heights));
        }
    }
    for (tri, heights) in faces {
        let mut face = Vec::with_capacity(4);
        for i in 0..3 {
            let j = (i + 1) % 3;
            let (d, e) = (heights[i], heights[j]);
            if d <= 0. {
                face.push(tri[i]);
                if d == 0. {
                    lower.push(vertices[tri[i] as usize]);
                }
            }
            if d * e >= 0. {
                continue;
            }
            let (a, b, u, v) = if d < 0. {
                (tri[i], tri[j], d, e)
            } else {
                (tri[j], tri[i], e, d)
            };
            let id = match cuts.get(&(a, b)) {
                Some(&id) => id,
                None => {
                    let mut p = mix(vertices[a as usize], vertices[b as usize], u / (u - v));
                    // Uncharted skin encodes integer rest coordinates.
                    if p.uv.z < 0. {
                        p = skin::plain(p, maps)?;
                    }
                    lower.push(p);
                    let id = spare.next().context("no space for neck intersections")?;
                    intersections.push((id, p));
                    cuts.insert((a, b), id);
                    id
                }
            };
            face.push(id);
        }
        for i in 2..face.len() {
            output.extend([face[0], face[i - 1], face[i]]);
        }
    }
    for (id, p) in intersections {
        vertices[id as usize] = p;
    }
    let plain = |points: Vec<Vertex>| -> Result<Vec<Vertex>> {
        rim(points)?
            .into_iter()
            .map(|v| skin::plain(v, maps))
            .collect()
    };
    let mut lower = plain(lower)?;
    let upper = rim(neck.to_vec())?;
    match_skin(vertices, &output, &mut lower, &plain(neck.to_vec())?, top);
    ensure!(
        lower.iter().all(|v| v.position.z < top),
        "overlapping neck rims"
    );
    let mut rows = vec![
        lower
            .iter()
            .map(|&a| chart(a, sample(&upper, xy(a).to_angle()), a, 0.))
            .collect(),
    ];
    for j in 1..ROWS {
        let mut row = Vec::with_capacity(COLS);
        for i in 0..COLS {
            let angle = (i as f32 / COLS as f32 - 0.5) * std::f32::consts::TAU;
            let a = sample(&lower, angle);
            let b = sample(&upper, angle);
            let mut p = profile(a, b, j as f32 / ROWS as f32);
            let delta = profile(a, b, (j + 1) as f32 / ROWS as f32).position
                - profile(a, b, (j - 1) as f32 / ROWS as f32).position;
            p.normal = delta.truncate().extend(p.normal.w);
            row.push(chart(p, b, a, j as f32 / ROWS as f32));
        }
        for i in 0..COLS {
            let around = row[(i + 1) % COLS].position - row[(i + COLS - 1) % COLS].position;
            let normal = around
                .truncate()
                .cross(row[i].normal.truncate())
                .normalize();
            row[i].normal = normal.extend(row[i].normal.w);
        }
        rows.push(rim(row)?);
    }
    rows.push(upper);
    let bridge = output.len();
    let mut last = Vec::new();
    for row in rows {
        let mut ids = Vec::with_capacity(row.len());
        for v in row {
            ensure!(
                v.position.is_finite() && v.normal.is_finite(),
                "invalid neck point"
            );
            let id = spare.next().context("no space for the neck in this body")?;
            vertices[id as usize] = v;
            ids.push((xy(v).to_angle(), id));
        }
        if !last.is_empty() {
            join(&last, &ids, &mut output);
        }
        last = ids;
    }
    // Duplicate only corners crossing the nape. Positions and skinning
    // stay identical on the two sides of the UV split.
    let mut split = HashMap::new();
    for face in output[bridge..].as_chunks_mut::<3>().0 {
        let anchor = vertices[face[0] as usize].uv.x;
        for id in &mut face[1..] {
            let mut v = vertices[*id as usize];
            let shift = (anchor - v.uv.x).round();
            if shift != 0. {
                let key = (*id, shift as i32);
                if let Some(&copy) = split.get(&key) {
                    *id = copy;
                } else {
                    v.uv.x += shift;
                    let copy = spare.next().context("no space for the nape UV split")?;
                    vertices[copy as usize] = v;
                    split.insert(key, copy);
                    *id = copy;
                }
            }
        }
    }
    ensure!(output.len() <= indices.len(), "neck outside skin budget");
    indices[..output.len()].copy_from_slice(&output);
    Ok(output.len())
}

/// Verify the actual joined model, including both UV splits. The two skins
/// and the bridge use independent indices. Compare the bits of their XYZ
/// positions to find even a one-ULP split between the moving surfaces.
#[cfg(test)]
pub(super) fn verify(scene: &crate::scene::Scene, actor: usize) -> Result<()> {
    use crate::{motion::Kind, nvidia::layers::Layer};
    let top = super::neck::cut(scene.actors[actor].walk.stature);
    let in_band = |p: Vec3| p.z >= base_height(top, p.y) - 0.000001 && p.z <= top;
    let key = |v: Vec3| v.to_array().map(f32::to_bits);
    let mut edges = HashMap::new();
    let mut faces = 0;
    let mut head = 0;
    for part in &scene.parts {
        if part.actor != actor || part.kind != Kind::Skinned || part.layer != Some(Layer::Skin) {
            continue;
        }
        let native = part.name.starts_with("Nobody | ");
        let start = 3 * part.first as usize;
        let ids = &scene.indices[start..start + 3 * part.count as usize];
        for tri in ids.as_chunks::<3>().0 {
            let v = tri.map(|i| scene.vertices[i as usize]);
            let p = v.map(|v| v.position.truncate());
            if native {
                ensure!(p.iter().all(|p| p.z >= top), "native shoulders remain");
                head += 1;
            } else {
                ensure!(p.iter().all(|p| p.z <= top), "resident face remains");
            }
            if p.into_iter().all(in_band) {
                let area = (p[1] - p[0]).cross(p[2] - p[0]);
                let normal = v.iter().map(|v| v.normal.truncate()).sum::<Vec3>();
                ensure!(area.dot(normal) > 0., "folded or degenerate neck triangle");
                faces += 1;
            }
            for k in 0..3 {
                let (a, b) = (p[k], p[(k + 1) % 3]);
                if in_band(a) && in_band(b) {
                    let (a, b) = (key(a), key(b));
                    let e = edges.entry((a.min(b), a.max(b))).or_insert((0, 0));
                    e.0 += 1;
                    e.1 += if a < b { 1 } else { -1 };
                }
            }
        }
    }
    ensure!(head > 0 && faces > 2 * (ROWS - 1) * COLS, "missing seam");
    ensure!(
        edges.values().all(|&e| e == (2, 0)),
        "exposed or reversed neck edge"
    );
    eprintln!(
        "Nobody neck: {faces} triangles, {} paired edges, {head} head triangles",
        edges.len()
    );
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn stitching_uses_each_boundary_edge_once_with_opposite_winding() {
        let a = [(-2., 0), (0., 1), (2., 2)];
        let b = [(-3., 3), (-1., 4), (0., 5), (1., 6), (2.5, 7)];
        let mut ids = vec![];
        join(&a, &b, &mut ids);
        assert_eq!(ids.len(), 3 * (a.len() + b.len()));
        let mut edges = BTreeSet::new();
        for face in ids.as_chunks::<3>().0 {
            for i in 0..3 {
                let (u, v) = (face[i], face[(i + 1) % 3]);
                if !edges.remove(&(v, u)) {
                    assert!(edges.insert((u, v)));
                }
            }
        }
        assert_eq!(
            edges,
            BTreeSet::from([
                (0, 1),
                (1, 2),
                (2, 0),
                (4, 3),
                (5, 4),
                (6, 5),
                (7, 6),
                (3, 7)
            ])
        );
    }

    #[test]
    fn both_skin_charts_are_filtered_in_linear_light() -> Result<()> {
        // Two texels, one black and one white. One map holds roughness
        // in colour alpha and the other in the green channel of ORM.
        let maps = [
            0x80000002, 1, 0x40000000, 0xc0ffffff, 0, 0, 2, 1, 0xff000000, 0xffffffff, 0, 0,
            0x4000, 0xc000,
        ];
        for at in [0., 6.] {
            let v = Vertex {
                position: Vec4::new(0., 0., 1.45, 1.),
                normal: Vec4::new(0., -1., 0., 0.026),
                color: Vec3::ONE.extend(0.),
                uv: Vec4::new(0.5, 0.5, at, 0.),
            };
            let baked = skin::plain(v, &maps)?;
            assert_eq!(baked.color, Vec3::splat(0.5).extend(0.));
            assert!((baked.position.w - 128. / 255.).abs() < 1e-6);
            assert_eq!(baked.normal, v.normal);
            assert_eq!(baked.uv.z, -1.);
        }
        Ok(())
    }
}
