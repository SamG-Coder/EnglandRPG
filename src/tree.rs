//! TreeGen Studio 2.19.1. The first supported TGE1 profile is one full
//! tree with bark and cutout foliage. No engine runtime dependency.
use crate::motion::{Kind, Part, Track};
use crate::scene::{Camera, Scene, Vertex};
use anyhow::{Context, Result, ensure};
use glam::{DVec3, Vec3, Vec4};
use serde::{Deserialize, Serialize};
use std::{fs, io::Read, path::Path};

// Version the transport convention independently of the supplied mesh.
pub const LEAF_RESPONSE: &str = "groove_v1";
pub const BARK_RESPONSE: &str = "groove_v1";

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum LeafNormals {
    Authored,
    Surface,
}

impl LeafNormals {
    /// Both the standalone studio and the placed elder retain local bind
    /// coordinates until the wind and instance transforms run on the GPU.
    pub fn apply(self, scene: &mut Scene) -> Result<()> {
        if self == Self::Authored {
            return Ok(());
        }
        let mut found = false;
        for part in scene
            .parts
            .iter()
            .filter(|p| p.kind == Kind::Foliage && p.name == "leaf")
        {
            let start = part.first as usize * 3;
            let indices = &scene.indices[start..start + part.count as usize * 3];
            surface_normals(&mut scene.vertices, indices);
            found = true;
        }
        ensure!(found, "--leaf-normals surface requires a TreeGen tree");
        Ok(())
    }
}

/// Sum signed face areas in the original winding. Each indexed corner
/// contributes only to its own vertex, preserving split UV seams.
fn surface_normals(vertices: &mut [Vertex], indices: &[u32]) {
    let (Some(&first), Some(&last)) = (indices.iter().min(), indices.iter().max()) else {
        return;
    };
    let vertices = &mut vertices[first as usize..=last as usize];
    let mut sums = vec![DVec3::ZERO; vertices.len()];
    for tri in indices.chunks_exact(3) {
        let corners = [tri[0], tri[1], tri[2]].map(|i| (i - first) as usize);
        let [a, b, c] = corners.map(|i| vertices[i].position.truncate().as_dvec3());
        let area = (b - a).cross(c - a);
        for i in corners {
            sums[i] += area;
        }
    }
    for (v, sum) in vertices.iter_mut().zip(sums) {
        // Unused, degenerate and cancelling faces keep their authored normal.
        if let Some(n) = sum.try_normalize() {
            v.normal = n.as_vec3().extend(v.normal.w);
        }
    }
}

#[derive(Deserialize)]
struct Manifest {
    profile: String,
    height: f32,
    materials: Vec<Material>,
    levels: Vec<Level>,
}

#[derive(Deserialize)]
struct Material {
    name: String,
    maps: [Size; 3],
    opacity: f32,
}

#[derive(Deserialize, PartialEq)]
struct Size {
    width: usize,
    height: usize,
}

#[derive(Deserialize)]
struct Level {
    parts: Vec<PackPart>,
}

#[derive(Deserialize)]
struct PackPart {
    name: String,
    n: usize,
    i: usize,
}

struct Cursor<'a>(&'a [u8]);

impl<'a> Cursor<'a> {
    fn take(&mut self, count: usize) -> Result<&'a [u8]> {
        let (chunk, remaining) = self
            .0
            .split_at_checked(count)
            .context("truncated TGE1 chunk")?;
        self.0 = remaining;
        Ok(chunk)
    }
}

fn vector(block: &[u8], i: usize) -> Vec3 {
    bytemuck::pod_read_unaligned(&block[i * 12..i * 12 + 12])
}

fn z_up(v: Vec3) -> Vec3 {
    Vec3::new(v.x, -v.z, v.y)
}

/// Full-detail mesh in local metres. The sweep and panel belong only to
/// the stand-alone studio, so a placed tree carries neither one.
pub struct Tree {
    pub parts: Vec<Part>,
    pub vertices: Vec<Vertex>,
    pub indices: Vec<u32>,
    pub wind: Vec<u32>,
    pub maps: Vec<u32>,
    height: f32,
}

const MAX_BYTES: u64 = 160 * 1024 * 1024;
/// TreeGen paints a leaf as the eye sees it from one side. What goes through it
/// comes on top of that, one part in three: 5 against 10 per cent of the visible
/// light. See docs/engineering/holding/dale.md for the source.
const LEAF_LIGHT: f32 = 1.6;
const LEAF_THROUGH: f32 = 0.33;
/// The leaves of one kind return no more of the green light than this together.
const LEAF_GREEN: f32 = 0.25;

/// How much brighter than its paint a kind is. Each corner has a tint and a
/// place in the map.
fn leaf_light(corners: impl ExactSizeIterator<Item = (Vec3, [f32; 2])>, map: &[u32]) -> f32 {
    let (width, height) = (map[0] as usize, map[1] as usize);
    let count = corners.len() as f32;
    let green: f32 = corners
        .map(|(tint, [u, v])| {
            let at = |x: f32, n: usize| ((x.rem_euclid(1.) * n as f32) as usize).min(n - 1);
            let texel = map[2 + at(v, height) * width + at(u, width)];
            tint.y * ((((texel >> 8) & 255) as f32 / 255. + 0.055) / 1.055).powf(2.4)
        })
        .sum();
    LEAF_LIGHT.min(LEAF_GREEN * count / green.max(1e-6))
}

/// Output sizes for a single, validated TGE1 manifest. Both V01 records
/// include their two size words. The site aligns each record separately.
#[derive(Debug, PartialEq)]
pub(crate) struct Layout {
    pub vertices: usize,
    pub indices: usize,
    pub records: [usize; 2],
}

fn manifest(mut input: impl Read, file_bytes: u64) -> Result<(Manifest, Layout)> {
    ensure!(file_bytes <= MAX_BYTES, "oversized TreeGen trial");
    let mut prefix = [0u8; 8];
    input
        .read_exact(&mut prefix)
        .context("truncated TGE1 prefix")?;
    ensure!(&prefix[..4] == b"TGE1", "unsupported TreeGen version");
    let length = u32::from_le_bytes(prefix[4..].try_into().unwrap()) as usize;
    ensure!(
        (1..=256 * 1024).contains(&length) && (length + prefix.len()) as u64 <= file_bytes,
        "invalid TGE1 header length"
    );
    let mut header = vec![0; length];
    input.read_exact(&mut header)?;
    let m: Manifest = serde_json::from_slice(&header)?;
    ensure!(
        m.profile == "full"
            && (0.1..=80.).contains(&m.height)
            && m.levels.len() == 1
            && m.materials.len() == 2
            && m.levels[0].parts.len() == 2,
        "expected a single full bark and leaf level"
    );
    let mut layout = Layout {
        vertices: 0,
        indices: 0,
        records: [0; 2],
    };
    let mut expected = prefix.len() + length;
    for (i, name) in ["bark", "leaf"].into_iter().enumerate() {
        let mat = &m.materials[i];
        let size = &mat.maps[0];
        ensure!(
            mat.name == name
                && mat.opacity == 1.
                && mat.maps.iter().all(|s| s == size)
                && (1..=1024).contains(&size.width)
                && (1..=1024).contains(&size.height),
            "incompatible colour, normal or ORM maps"
        );
        let part = &m.levels[0].parts[i];
        ensure!(
            part.name == mat.name
                && (3..=750_000).contains(&part.n)
                && (3..=4_500_000).contains(&part.i)
                && part.i.is_multiple_of(3),
            "bad part counts"
        );
        let words = 3 * size.width * size.height;
        layout.records[i] = 2 + words;
        layout.vertices += part.n;
        layout.indices += part.i;
        // Input has no map size words. Each point contributes position,
        // normal, tint, UV and one wind word before the triangle indices.
        expected += 4 * words + 48 * part.n + 4 * part.i;
    }
    ensure!(file_bytes == expected as u64, "wrong TGE1 payload size");
    Ok((m, layout))
}

/// Read only the bounded manifest. The full decoder independently rechecks
/// it and still validates every point, triangle, material and height.
pub(crate) fn layout(path: &Path) -> Result<Layout> {
    let file = fs::File::open(path)?;
    let len = file.metadata()?.len();
    Ok(manifest(file, len)?.1)
}

pub fn load(path: &Path) -> Result<Tree> {
    ensure!(
        fs::metadata(path)?.len() <= MAX_BYTES,
        "oversized TreeGen trial"
    );
    read(&fs::read(path)?)
}

fn read(mut bytes: &[u8]) -> Result<Tree> {
    let len = bytes.len() as u64;
    let (m, layout) = manifest(&mut bytes, len)?;
    let mut cursor = Cursor(bytes);
    let mut maps = Vec::with_capacity(layout.records.iter().sum());
    let mut offsets = Vec::with_capacity(2);
    for mat in &m.materials {
        let size = &mat.maps[0];
        let data = cursor.take(size.width * size.height * 12)?;
        offsets.push(maps.len() as f32);
        maps.extend([size.width as u32, size.height as u32]);
        maps.extend(
            data.chunks_exact(4)
                .map(bytemuck::pod_read_unaligned::<u32>),
        );
    }

    let mut vertices = Vec::with_capacity(layout.vertices);
    let mut indices = Vec::with_capacity(layout.indices);
    let mut wind = Vec::with_capacity(layout.vertices);
    let mut parts = Vec::with_capacity(2);
    let mut low = f32::INFINITY;
    let mut high = f32::NEG_INFINITY;
    for ((part, mat), offset) in m.levels[0].parts.iter().zip(&m.materials).zip(offsets) {
        let leaf = mat.name == "leaf";
        let count = part.n;
        let position = cursor.take(count * 12)?;
        let normal = cursor.take(count * 12)?;
        let tint = cursor.take(count * 12)?;
        let uv = cursor.take(count * 8)?;
        wind.extend(
            cursor
                .take(count * 4)?
                .chunks_exact(4)
                .map(bytemuck::pod_read_unaligned::<u32>),
        );
        parts.push(Part::new(
            &part.name,
            indices.len() / 3,
            part.i / 3,
            Kind::Foliage,
        ));
        let triangles = cursor.take(part.i * 4)?;
        let first = vertices.len() as u32;
        let place = |i: usize| -> [f32; 2] { bytemuck::pod_read_unaligned(&uv[i * 8..i * 8 + 8]) };
        let light = if leaf {
            let corners = (0..count).map(|i| (vector(tint, i), place(i)));
            leaf_light(corners, &maps[offset as usize..])
        } else {
            1.
        };
        for i in 0..count {
            let p = z_up(vector(position, i));
            let n = z_up(vector(normal, i));
            let [u, v] = place(i);
            // A map is nowhere brighter than one, so no leaf returns more than
            // it gets if its tint is not either.
            let color = if leaf {
                (vector(tint, i) * light).min(Vec3::ONE)
            } else {
                vector(tint, i)
            };
            ensure!(
                p.abs().max_element() < 200. && u.abs() < 1e4 && v.abs() < 1e4,
                "bad coordinates"
            );
            low = low.min(p.z);
            high = high.max(p.z);
            vertices.push(Vertex {
                position: p.extend(1.),
                normal: n.extend(if leaf { 0.036 } else { 0.021 }),
                color: color.extend(0.),
                uv: Vec4::new(u, v, offset, if leaf { LEAF_THROUGH } else { 0. }),
            });
        }
        for i in triangles
            .chunks_exact(4)
            .map(bytemuck::pod_read_unaligned::<u32>)
        {
            ensure!((i as usize) < count, "invalid local index");
            indices.push(first + i);
        }
    }
    // On a spreading shrub the bottom edge of a sloping root collar can
    // extend below the centre of the trunk. Preserve that seating geometry.
    ensure!(
        cursor.0.is_empty()
            && (-0.025..0.001).contains(&low)
            && (high - low - m.height).abs() < 0.001,
        "unexpected tree bounds or trailing bytes"
    );
    Ok(Tree {
        vertices,
        indices,
        wind,
        maps,
        parts,
        height: m.height,
    })
}

pub fn studio(tree: Tree) -> Result<Scene> {
    // A controlled, metre-scale sweep. The light is present in the BLAS,
    // including when a reflection hits the sampled panel.
    let Tree {
        vertices,
        indices,
        wind,
        maps,
        parts,
        height: h,
    } = tree;
    let centre = Vec3::new(-0.69, -0.62, 1.39) * h;
    let u = Vec3::new(0.39, -0.44, 0.) * h;
    let v = Vec3::new(-0.31, -0.28, -0.44) * h;
    let power = Vec3::new(9.2, 9.1, 8.9);
    let aim = Vec3::Z * h * 0.49;
    let camera = Camera::new(Vec3::new(0., -2.3, 0.55) * h, aim, 29.5)?;
    let light = [centre, u, v, power].map(|v| v.extend(0.));
    let mut scene = Scene {
        actors: Vec::new(),
        layers: Default::default(),
        landscape: None,
        hair: None,
        crowd: None,
        camera,
        aim,
        light,
        fill: None,
        fires: Vec::new(),
        portal: None,
        site: None,
        parts,
        wind,
        track: Track::inspection(camera, aim, light),
        vertices,
        indices,
        maps,
        objects: Vec::new(),
        rooms: Vec::new(),
        store: 0..0,
    };
    let floor = Vec3::new(0.32, 0.315, 0.30);
    let mut y = -1.8;
    let mut z = 0.;
    let start = scene.indices.len() / 3;
    for i in 0..=49 {
        let angle = (i.min(48) as f32) * std::f32::consts::FRAC_PI_2 / 48.;
        let next_y = 0.71 + 0.64 * angle.sin();
        let next_z = if i == 49 {
            3.
        } else {
            0.64 * (1. - angle.cos())
        };
        quad(
            &mut scene,
            Vec3::new(0., y + next_y, z + next_z) * (0.5 * h),
            Vec3::X * (3. * h),
            Vec3::new(0., next_y - y, next_z - z) * (0.5 * h),
            floor,
            false,
        );
        y = next_y;
        z = next_z;
    }
    let end = scene.indices.len() / 3;
    scene
        .parts
        .push(Part::new("Sweep", start, end - start, Kind::Static));
    quad(&mut scene, centre, u, v, power, true);
    scene
        .parts
        .push(Part::new("Emitter", end, 2, Kind::Emitter));
    scene.wind.resize(scene.vertices.len(), 0);
    scene.validate()?;
    Ok(scene)
}

fn quad(scene: &mut Scene, c: Vec3, u: Vec3, v: Vec3, rgb: Vec3, emits: bool) {
    let first = scene.vertices.len() as u32;
    for p in [c - u - v, c + u - v, c + u + v, c - u + v] {
        scene.vertices.push(Vertex {
            position: p.extend(0.5),
            normal: u.cross(v).normalize().extend(0.),
            color: rgb.extend(if emits { 1. } else { 0. }),
            uv: Vec4::new(0., 0., -1., 0.),
        });
    }
    scene.indices.extend([0, 1, 2, 0, 2, 3].map(|x| x + first));
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn signed_area_preserves_splits_and_degenerate_fallback() {
        let mut vertices = [
            Vec3::ZERO,
            Vec3::X,
            Vec3::Y,
            2. * Vec3::Z,
            Vec3::ZERO,
            Vec3::Y,
        ]
        .map(|p| Vertex {
            position: p.extend(1.),
            normal: Vec3::Y.extend(0.036),
            color: Vec4::ONE,
            uv: Vec4::ZERO,
        });
        // Corner 4 occupies the same point as 0 across a UV seam. Faces
        // cancel at 3. The last face has no area.
        vertices[4].uv.x = 1.;
        surface_normals(&mut vertices, &[0, 1, 2, 0, 2, 3, 4, 3, 2, 5, 5, 5]);
        let expected = Vec3::new(2., 0., 1.).normalize();
        assert!(vertices[0].normal.truncate().abs_diff_eq(expected, 1e-6));
        assert_eq!(vertices[4].normal.truncate(), -Vec3::X);
        assert_eq!(vertices[3].normal.truncate(), Vec3::Y);
        assert_eq!(vertices[5].normal.truncate(), Vec3::Y);
        assert!(vertices.iter().all(|v| v.normal.w == 0.036));
    }

    #[test]
    fn studio_and_placed_elder_share_only_the_leaf_normal_change() -> Result<()> {
        let path = Path::new("fixtures/elder/V01.treegen");
        let mut studio = Scene::load(path)?;
        let room = Scene::load(Path::new("fixtures/aperture/aperture.json"))?;
        let start = room.vertices.len();
        let mut placed = crate::combined::with_elder(room, path)?;
        let count = placed.vertices.len() - start;
        let original = studio.vertices[..count].to_vec();
        LeafNormals::Authored.apply(&mut studio)?;
        assert_eq!(
            bytemuck::cast_slice::<_, u8>(&studio.vertices[..count]),
            bytemuck::cast_slice::<_, u8>(&original)
        );
        LeafNormals::Surface.apply(&mut studio)?;
        LeafNormals::Surface.apply(&mut placed)?;
        assert_eq!(
            bytemuck::cast_slice::<_, u8>(&studio.vertices[..count]),
            bytemuck::cast_slice::<_, u8>(&placed.vertices[start..])
        );
        let mut changed = 0;
        for (mut before, after) in original.into_iter().zip(&studio.vertices) {
            if before.normal != after.normal {
                assert!(before.uv.w > 0.);
                assert!((after.normal.truncate().length() - 1.).abs() < 1e-6);
                before.normal = after.normal.truncate().extend(before.normal.w);
                changed += 1;
            }
            assert_eq!(bytemuck::bytes_of(&before), bytemuck::bytes_of(after));
        }
        assert!(changed > 0);
        Ok(())
    }

    #[test]
    fn manifest_requires_supported_counts_and_exact_file_length() {
        let bytes = fs::read("fixtures/elder/V01.treegen").unwrap();
        let len = bytes.len() as u64;
        let prefix = 8 + u32::from_le_bytes(bytes[4..8].try_into().unwrap()) as usize;
        let header = &bytes[..prefix];
        let (_, plan) = manifest(header, len).unwrap();
        assert_eq!(plan.vertices, 202_521);
        assert_eq!(plan.indices, 234_359 * 3);
        assert_eq!(plan.records, [2 + 3 * 512 * 512; 2]);
        for wrong in [len - 1, len + 1, MAX_BYTES + 1] {
            assert!(manifest(header, wrong).is_err());
        }
        assert!(manifest(&header[..prefix - 1], len).is_err());

        // Oversized metadata must fail before allocating a typed payload.
        let mut value: serde_json::Value = serde_json::from_slice(&header[8..]).unwrap();
        for key in [
            "/levels/0/parts/1/n",
            "/levels/0/parts/1/i",
            "/materials/0/maps/0/width",
        ] {
            let old = value.pointer(key).unwrap().clone();
            *value.pointer_mut(key).unwrap() = serde_json::json!(u64::MAX);
            let text = serde_json::to_vec(&value).unwrap();
            let mut invalid = b"TGE1".to_vec();
            invalid.extend_from_slice(&(text.len() as u32).to_le_bytes());
            invalid.extend_from_slice(&text);
            assert!(manifest(&invalid[..], len).is_err());
            *value.pointer_mut(key).unwrap() = old;
        }
    }

    /// The most that a corner returns of each colour, and the green of all of
    /// them on average.
    fn returned(tree: &Tree) -> (f32, f32) {
        let (mut most, mut green, mut count) = (0f32, 0., 0.);
        for v in tree.vertices.iter().filter(|v| v.uv.w > 0.) {
            let map = &tree.maps[v.uv.z as usize..];
            let at = |x: f32, n: u32| ((x.rem_euclid(1.) * n as f32) as u32).min(n - 1);
            let texel = map[(2 + at(v.uv.y, map[1]) * map[0] + at(v.uv.x, map[0])) as usize];
            let linear =
                |shift: u32| ((((texel >> shift) & 255) as f32 / 255. + 0.055) / 1.055).powf(2.4);
            let light = v.color.truncate() * Vec3::new(linear(0), linear(8), linear(16));
            most = most.max(light.max_element());
            green += light.y;
            count += 1.;
        }
        (most, green / count)
    }

    #[test]
    fn a_leaf_returns_no_more_light_than_it_gets() {
        let white = [1, 1, 0xffff_ffff];
        let kind = |tint: f32| leaf_light([(Vec3::splat(tint), [0.5, 0.5])].into_iter(), &white);
        assert_eq!(kind(0.1), LEAF_LIGHT);
        assert!(
            (kind(0.5) * 0.5 - LEAF_GREEN).abs() < 1e-6,
            "a pale kind is held back"
        );
        let (most, green) = returned(&load(Path::new("fixtures/elder/V01.treegen")).unwrap());
        assert!(most <= 1. && green <= LEAF_GREEN + 1e-3, "{most} {green}");
    }

    #[test]
    #[ignore = "needs the trees of the village, or those of the folder in TREES"]
    fn no_kind_that_grows_here_returns_more_light_than_it_gets() {
        let folder = std::env::var("TREES").unwrap_or("out/holding/trees".into());
        for file in fs::read_dir(folder).unwrap() {
            let path = file.unwrap().path();
            // Grass and harebells have no wood and are not loaded here.
            let Ok(tree) = load(&path) else { continue };
            let (most, green) = returned(&tree);
            println!("{} {most:.3} {green:.3}", path.display());
            assert!(most <= 1. && green <= LEAF_GREEN + 1e-3);
        }
    }

    #[test]
    fn full_elder_and_invalid_input() {
        let mut b = std::fs::read("fixtures/elder/V01.treegen").unwrap();
        let s = studio(read(&b).unwrap()).unwrap();
        let pose = s.pose(crate::motion::Time::at(0.5)).unwrap();
        assert_ne!(pose.camera, s.camera);
        assert_eq!(pose.wind, 2.);
        assert_eq!(s.wind.len(), s.vertices.len());
        assert!(s.wind.iter().any(|v| *v != 0));
        assert_eq!(s.indices.len() / 3, 234_359 + 102);
        assert_eq!(s.vertices.len(), 202_521 + 204);
        assert_eq!(s.maps.len(), 2 * (2 + 3 * 512 * 512));
        assert!(s.vertices[46_991].uv.w > 0.);
        assert!(read(&b[..b.len() - 1]).is_err());
        b[0] = 0;
        assert!(read(&b).is_err());
        b[0] = b'T';
        let end = b.len();
        b[end - 4..].fill(255);
        assert!(read(&b).is_err());
        b[4..8].fill(255);
        assert!(read(&b).is_err());
    }
}
