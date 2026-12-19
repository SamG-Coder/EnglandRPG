use anyhow::{Context, Result, ensure};
use bytemuck::{Pod, Zeroable};
use glam::{Vec3, Vec4};
use serde::Deserialize;
use std::{fs, path::Path};

#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct Vertex {
    pub position: Vec4, // w = roughness
    pub normal: Vec4,   // w = specular mixture weight
    pub color: Vec4,    // w = light membership
    pub uv: Vec4,       // z = map offset or -1, w = leaf transmission weight
}

#[derive(Deserialize)]
struct Header {
    version: u32,
    eye: [f32; 3],
    aim: [f32; 3],
    fov: f32,
    light: [[f32; 3]; 4],
    vertices: usize,
    triangles: usize,
}

pub struct Scene {
    pub camera: Camera,
    pub light: [Vec4; 4],
    pub vertices: Vec<Vertex>,
    pub indices: Vec<u32>,
    pub maps: Vec<u32>,
}

#[derive(Clone, Copy)]
pub struct Camera {
    pub eye: Vec3,
    pub forward: Vec3,
    pub fov: f32,
}

impl Camera {
    pub fn new(eye: Vec3, aim: Vec3, fov: f32) -> Result<Self> {
        let forward = (aim - eye).normalize_or_zero();
        ensure!(
            eye.is_finite() && (1.0..160.).contains(&fov) && forward.cross(Vec3::Z).length() > 1e-4,
            "invalid camera"
        );
        Ok(Self { eye, forward, fov })
    }
    pub fn vectors(&self, w: u32, h: u32) -> [Vec4; 4] {
        let d = (0.5 * self.fov.to_radians()).tan();
        let right = self.forward.cross(Vec3::Z).normalize();
        let up = right.cross(self.forward);
        [
            self.eye.extend(1.),
            self.forward.extend(0.),
            (right * d).extend(0.),
            (up * d * h as f32 / w as f32).extend(0.),
        ]
    }
}

impl Scene {
    pub fn load(path: &Path) -> Result<Self> {
        ensure!(
            cfg!(target_endian = "little"),
            "little endian data required"
        );
        if path.extension().is_some_and(|e| e == "treegen") {
            ensure!(
                fs::metadata(path)?.len() <= 160 * 1024 * 1024,
                "oversized TreeGen trial"
            );
            return crate::tree::read(&fs::read(path)?);
        }
        let desc: Header = serde_json::from_slice(&fs::read(path).context("read scene header")?)?;
        ensure!(
            desc.version == 1
                && (3..=8_000_000).contains(&desc.vertices)
                && (1..=8_000_000).contains(&desc.triangles),
            "bad scene version or counts"
        );
        let path = path.with_extension("bin");
        let split = desc.vertices * size_of::<Vertex>();
        let expected = split + desc.triangles * 12;
        ensure!(
            fs::metadata(&path)?.len() == expected as u64,
            "invalid scene payload size"
        );
        let bytes = fs::read(path)?;
        ensure!(bytes.len() == expected, "payload changed during read");
        let (v, i) = bytes.split_at(split);
        let scene = Self {
            camera: Camera::new(desc.eye.into(), desc.aim.into(), desc.fov)?,
            light: desc.light.map(|v| Vec3::from(v).extend(0.)),
            vertices: v
                .chunks_exact(size_of::<Vertex>())
                .map(bytemuck::pod_read_unaligned)
                .collect(),
            indices: i
                .chunks_exact(4)
                .map(bytemuck::pod_read_unaligned)
                .collect(),
            maps: vec![0],
        };
        scene.validate()?;
        Ok(scene)
    }

    pub fn validate(&self) -> Result<()> {
        let [_, u, v, power] = self.light;
        ensure!(
            self.light.iter().all(|v| v.is_finite())
                && u.truncate().cross(v.truncate()).length() > 1e-8
                && power.min_element() >= 0.,
            "invalid light"
        );
        ensure!(
            self.indices.len().is_multiple_of(3)
                && !self.indices.is_empty()
                && self
                    .indices
                    .iter()
                    .all(|&i| (i as usize) < self.vertices.len()),
            "index outside vertex buffer"
        );
        for v in &self.vertices {
            ensure!(
                v.position.is_finite()
                    && v.normal.is_finite()
                    && v.color.is_finite()
                    && v.uv.is_finite()
                    && v.normal.truncate().length_squared() > 0.5
                    && v.color.min_element() >= 0.
                    && (v.color.w == 1.
                        || (v.color.w == 0.
                            && v.color.max_element() <= if v.uv.z >= 0. { 2. } else { 1. }))
                    && (0.0..=1.0).contains(&v.normal.w)
                    && (0.0..=1.0).contains(&v.position.w)
                    && (0.0..=1.0).contains(&v.uv.w),
                "bad vertex {v:?}"
            );
            if v.uv.z != -1. {
                let offset = v.uv.z as usize;
                ensure!(
                    (0.0..=16777216.0).contains(&v.uv.z)
                        && v.uv.z.fract() == 0.
                        && offset + 2 <= self.maps.len(),
                    "map offset"
                );
                let (w, h) = (self.maps[offset] as usize, self.maps[offset + 1] as usize);
                ensure!(
                    (1..=8192).contains(&w)
                        && (1..=8192).contains(&h)
                        && offset + 2 + 3 * w * h <= self.maps.len(),
                    "map range"
                );
            }
        }
        // A light hit and a sampled point must describe the same rectangle.
        let [center, u, v, _] = self.light.map(|v| v.truncate());
        let corners = [
            center - u - v,
            center + u - v,
            center + u + v,
            center - u + v,
        ];
        let mut panel = Vec::new();
        for tri in self.indices.chunks_exact(3) {
            let a = self.vertices[tri[0] as usize];
            let mut mask = 0u8;
            for &i in tri {
                let b = self.vertices[i as usize];
                ensure!(
                    a.color.w == b.color.w && a.uv.z == b.uv.z && a.uv.w == b.uv.w,
                    "mixed triangle material"
                );
                if a.color.w == 1. {
                    ensure!(a.uv.z < 0., "textured emitter");
                    let k = corners
                        .iter()
                        .position(|c| c.abs_diff_eq(b.position.truncate(), 1e-5))
                        .context("emitter geometry differs from sampled panel")?;
                    mask |= 1 << k;
                }
            }
            if a.color.w == 1. {
                panel.push(mask);
            }
        }
        panel.sort_unstable();
        ensure!(
            panel == [7, 13] || panel == [11, 14],
            "expected one rectangular emitter"
        );
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn pinhole_axes_and_aspect() {
        let c = Camera::new(Vec3::ZERO, Vec3::Y, 90.).unwrap();
        let [_, _, r, u] = c.vectors(800, 400);
        assert!(r.abs_diff_eq(Vec4::X, 1e-6));
        assert!(u.abs_diff_eq(Vec4::Z * 0.5, 1e-6));
        assert!(Camera::new(Vec3::ZERO, Vec3::Z, 30.).is_err());
    }

    #[test]
    fn panel_must_match_sampling() {
        let mut s = Scene::load(Path::new("fixtures/room/room.json")).unwrap();
        s.light[0].x += 0.01;
        assert!(s.validate().is_err());
    }

    #[test]
    fn fixture_invariants_and_validation() {
        let mut s = Scene::load(Path::new("fixtures/room/room.json")).unwrap();
        assert_eq!(s.indices.len(), 36 * 3);
        assert_eq!(s.vertices.len(), 72);
        let area = 4. * s.light[1].truncate().cross(s.light[2].truncate()).length();
        assert!((area - 0.3038).abs() < 1e-6);
        let i = s.indices[0];
        s.indices[0] = u32::MAX;
        assert!(s.validate().is_err());
        s.indices[0] = i;
        s.vertices[0].uv.z = 0.;
        assert!(s.validate().is_err());
        s.vertices[0].uv.z = -1.;
        s.vertices[0].normal.x = f32::NAN;
        assert!(s.validate().is_err());
    }
}
