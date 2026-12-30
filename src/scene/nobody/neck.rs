//! Cut the bust under the jaw. The two sides of the skin chart meet at
//! the nape. Keep both sets of UVs on the head, but give the body a
//! single closed contour, in the same local metres as the resident.
use super::Vertex;
use anyhow::{Context, Result, ensure};
use glam::Vec3;
use std::collections::HashMap;

pub(super) fn ear(stature: f32) -> Vec3 {
    Vec3::new(0., -0.008, 1.612 + stature)
}

pub(super) fn cut(stature: f32) -> f32 {
    ear(stature).z - 0.120
}

fn intersect(a: Vertex, b: Vertex, z: f32) -> Vertex {
    let t = (a.position.z - z) / (a.position.z - b.position.z);
    let mut position = a.position.lerp(b.position, t);
    position.z = z;
    let n = a.normal.lerp(b.normal, t);
    let mut uv = a.uv.lerp(b.uv, t);
    uv.z = a.uv.z;
    uv.w = a.uv.w;
    Vertex {
        position,
        normal: n.truncate().normalize_or_zero().extend(n.w),
        color: a.color.lerp(b.color, t),
        uv,
    }
}

// Match by exact XY at the fixed height. Evaluate every crossing from
// the upper end of the edge, even on the other side of the chart.
fn key(v: Vertex) -> [u32; 2] {
    [v.position.x, v.position.y].map(|x| if x == 0. { 0 } else { x.to_bits() })
}

/// Clip local triangle indices, retaining source winding, then walk the
/// exposed edges in counterclockwise order as seen from above.
pub(super) fn clip(
    vertices: &mut Vec<Vertex>,
    indices: &mut Vec<u32>,
    z: f32,
) -> Result<Vec<Vertex>> {
    ensure!(
        z.is_finite()
            && indices.len().is_multiple_of(3)
            && indices.iter().all(|&i| (i as usize) < vertices.len()),
        "invalid Nobody head triangle range"
    );
    let mut crossings = HashMap::new();
    let mut edges = HashMap::new();
    let mut first = None;
    let mut kept = Vec::with_capacity(indices.len());
    for face in indices.chunks_exact(3) {
        let mut polygon = [0; 4];
        let mut count = 0;
        for k in 0..3 {
            let (i, j) = (face[k], face[(k + 1) % 3]);
            let (a, b) = (vertices[i as usize], vertices[j as usize]);
            if a.position.z >= z {
                polygon[count] = i;
                count += 1;
            }
            if (a.position.z > z && b.position.z < z) || (a.position.z < z && b.position.z > z) {
                let edge = if a.position.z > z { (i, j) } else { (j, i) };
                polygon[count] = *crossings.entry(edge).or_insert_with(|| {
                    let v = intersect(vertices[edge.0 as usize], vertices[edge.1 as usize], z);
                    vertices.push(v);
                    (vertices.len() - 1) as u32
                });
                count += 1;
            }
        }
        if count < 3 {
            continue;
        }
        kept.extend_from_slice(&polygon[..3]);
        if count == 4 {
            kept.extend([polygon[0], polygon[2], polygon[3]]);
        }
        for i in 0..count {
            let v = vertices[polygon[i] as usize];
            if v.position.z == z {
                let w = vertices[polygon[(i + 1) % count] as usize];
                if w.position.z == z && key(v) != key(w) {
                    first.get_or_insert(key(v));
                    ensure!(
                        edges.insert(key(v), (v, key(w))).is_none(),
                        "branch in Nobody neck contour"
                    );
                }
            }
        }
    }
    let first = first.context("Nobody head does not reach the neck seam")?;
    let mut current = first;
    let mut ring = Vec::with_capacity(edges.len());
    loop {
        let (v, next) = edges.remove(&current).context("open Nobody neck contour")?;
        ring.push(v);
        current = next;
        if current == first {
            break;
        }
    }
    ensure!(
        edges.is_empty() && ring.len() >= 3,
        "expected one Nobody neck contour"
    );
    let area = (0..ring.len())
        .map(|i| {
            let a = ring[i].position;
            let b = ring[(i + 1) % ring.len()].position;
            a.x * b.y - b.x * a.y
        })
        .sum::<f32>();
    if area < 0. {
        ring.reverse();
    }

    // Keep the original vertex order and omit unreferenced shoulders.
    let mut remap = vec![u32::MAX; vertices.len()];
    for &i in &kept {
        remap[i as usize] = 0;
    }
    let mut dst = 0;
    for (i, id) in remap.iter_mut().enumerate() {
        if *id != u32::MAX {
            vertices[dst] = vertices[i];
            *id = dst as u32;
            dst += 1;
        }
    }
    vertices.truncate(dst);
    for i in &mut kept {
        *i = remap[*i as usize];
    }
    *indices = kept;
    Ok(ring)
}

#[cfg(test)]
mod tests {
    use super::*;
    use glam::Vec4;

    // Four sides, with the nape duplicated at U=0 and U=1.
    fn tube() -> (Vec<Vertex>, Vec<u32>) {
        let mut points = Vec::new();
        let mut faces = Vec::new();
        for (i, (x, y)) in [(1., 0.), (0., 1.), (-1., 0.), (0., -1.), (1., 0.)]
            .into_iter()
            .enumerate()
        {
            for z in [0., 1.] {
                points.push(Vertex {
                    position: Vec4::new(x, y, z, 0.5),
                    normal: Vec4::new(x, y, 0., 0.02),
                    color: Vec4::splat(z),
                    uv: Vec4::new(i as f32 / 4., z, 73408., 0.),
                });
            }
            if i < 4 {
                let j = 2 * i as u32;
                faces.extend([j, j + 2, j + 3, j, j + 3, j + 1]);
            }
        }
        (points, faces)
    }

    #[test]
    fn keep_chart_split_and_return_one_seam_in_surface_order() {
        let (mut points, mut faces) = tube();
        let contour = clip(&mut points, &mut faces, 0.25).unwrap();
        assert_eq!(contour.len(), 8);
        assert_eq!(points.len(), 5 + 9);
        assert_eq!(faces.len(), 12 * 3);
        for (i, v) in contour.iter().enumerate() {
            let w = contour[(i + 1) % contour.len()];
            assert!(v.position.x * w.position.y > w.position.x * v.position.y);
            assert_eq!(v.position.z, 0.25);
            assert_eq!(v.uv.y, 0.25);
            assert_eq!(v.uv.z, 73408.);
            assert_eq!(v.color, Vec4::splat(0.25));
            assert!((v.normal.truncate().length() - 1.).abs() < 1e-6);
            assert_eq!(v.normal.w, 0.02);
        }
        for u in [0., 1.] {
            assert!(
                points
                    .iter()
                    .any(|p| p.position == Vec4::new(1., 0., 0.25, 0.5) && p.uv.x == u)
            );
        }
        for tri in faces.chunks_exact(3) {
            let at = |k: usize| points[tri[k] as usize].position.truncate();
            let n = (at(1) - at(0)).cross(at(2) - at(0));
            assert!(n.dot(at(0)) > 0.);
        }
    }

    #[test]
    fn on_plane_endpoints_stay_unique_and_open_contours_fail() {
        let (mut points, mut faces) = tube();
        let contour = clip(&mut points, &mut faces, 0.).unwrap();
        assert_eq!((points.len(), faces.len(), contour.len()), (10, 24, 4));
        faces.truncate(18);
        assert!(clip(&mut points, &mut faces, 0.5).is_err());
    }
}
