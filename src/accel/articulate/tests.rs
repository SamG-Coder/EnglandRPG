//! Optional full exterior check. Read only the animated body, lining and
//! garments. Omit eyes, scalp and individual hairs from the fitting data.
use crate::{
    accel::{COMPUTE, STREAM_BLOCK_VERTICES, UploadOptions, World},
    gpu::{self, Buffer, Gpu, Queue, Usage},
    motion::{Kind, Time},
    nvidia::layers::Layer,
    scene::{Scene, Vertex},
};
use anyhow::{Context, Result};
use ash::vk::{self, AccessFlags as Access, PipelineStageFlags as Stage};
use glam::{Vec3, Vec4};
use std::{
    fs::File,
    io::Write,
    path::{Path, PathBuf},
};

#[test]
#[ignore = "requires a fitted resident walk and Vulkan synchronization validation"]
fn posed_surface_history() -> Result<()> {
    let path = PathBuf::from(std::env::var("PEOPLE_WALK")?);
    let scene = Scene::load_for_view(
        Path::new("out/holding/village.json"),
        None,
        None,
        Some(&path),
    )?;
    let actor = scene.actor.as_ref().context("expected animated resident")?;
    let g = Gpu::new(None, true, "")?;
    let mut queue = Queue::new(&g)?;
    let prefix =
        (World::stream_limit(&scene) as u32 / STREAM_BLOCK_VERTICES) * STREAM_BLOCK_VERTICES;
    let mut world = World::upload(
        &g,
        &mut queue,
        &scene,
        UploadOptions {
            stream_prefix: prefix,
            ..Default::default()
        },
    )?;
    let mut current = vec![];
    let mut previous = vec![];
    let mut rest = vec![];
    let mut triangles = vec![];
    let mut pieces = vec![];
    let dump = std::env::var_os("PEOPLE_CHECK_DIR").map(PathBuf::from);
    let mut count = 0;
    let mut driver = actor.pieces.iter();
    for p in scene.parts.iter().filter(|p| p.kind == Kind::Skinned) {
        let piece = driver.next().unwrap();
        if matches!(p.layer, Some(Layer::Hair | Layer::Eyes)) {
            continue;
        }
        let first = piece.range.start;
        let n = piece.range.len() as u64;
        let copy = |base: u32, stride: u64| {
            vk::BufferCopy::default()
                .src_offset((first - base) as u64 * stride)
                .dst_offset(count * stride)
                .size(n * stride)
        };
        current.push(copy(prefix, size_of::<Vertex>() as u64));
        previous.push(copy(world.previous_base(), 16));
        rest.extend_from_slice(&scene.vertices[first as usize..piece.range.end as usize]);
        let f = triangles.len() / 3;
        triangles.extend(
            super::super::triangles(&scene, p)
                .iter()
                .map(|i| i - first + count as u32),
        );
        pieces.push(
            serde_json::json!({"part":p.name,"start":count,"length":n,"first":f,"count":p.count}),
        );
        count += n;
    }
    assert_eq!(count as usize, rest.len());
    let xyz = |v: &[Vertex]| v.iter().map(|u| u.position.truncate()).collect::<Vec<_>>();
    let mut last = xyz(&rest);
    let mut files = if let Some(dir) = dump {
        std::fs::create_dir(&dir)?;
        let write = |name: &str, bytes: &[u8]| File::create_new(dir.join(name))?.write_all(bytes);
        write("index.json", &serde_json::to_vec_pretty(&pieces)?)?;
        write("triangles.bin", bytemuck::cast_slice(&triangles))?;
        write("rest.bin", bytemuck::cast_slice(&last))?;
        Some(std::io::BufWriter::new(File::create_new(
            dir.join("posed.bin"),
        )?))
    } else {
        None
    };
    let pose_data = Buffer::new(
        &g,
        count * size_of::<Vertex>() as u64,
        Usage::TRANSFER_DST,
        true,
    )?;
    let history = Buffer::new(&g, count * 16, Usage::TRANSFER_DST, true)?;
    let rig = scene.into_rig();
    let mut held = None;
    // Fixed 60 Hz playback, including a held frame and a seek.
    for i in (0..=270).chain([270, 270, 0]) {
        let pose = rig.pose_at(Time::default(), 0., i as f32 / 60.)?;
        let cmd = queue.begin()?;
        world.update(
            &queue,
            cmd,
            &pose.transforms,
            [0.; 2],
            pose.actor.as_ref().map(|f| (f, pose.weather)),
            false,
        )?;
        queue.barrier(
            COMPUTE | Stage::TRANSFER,
            Stage::TRANSFER,
            Access::SHADER_WRITE | Access::TRANSFER_WRITE,
            Access::TRANSFER_READ,
        );
        unsafe {
            g.dev
                .cmd_copy_buffer(cmd, world.vertices.raw, pose_data.raw, &current);
            g.dev
                .cmd_copy_buffer(cmd, world.previous_positions().raw, history.raw, &previous);
        }
        queue.barrier(
            Stage::TRANSFER,
            Stage::HOST,
            Access::TRANSFER_WRITE,
            Access::HOST_READ,
        );
        queue.stamp();
        queue.finish(None)?;
        let v = pose_data.read::<Vertex>()?;
        let old = history.read::<Vec4>()?;
        for (index, ((a, b), (p, q))) in rest.iter().zip(&v).zip(last.iter().zip(old)).enumerate() {
            assert!(
                b.position.is_finite()
                    && b.normal.is_finite()
                    && a.position.w == b.position.w
                    && a.normal.w == b.normal.w
                    && a.uv == b.uv
                    && a.color == b.color,
                "surface changed at frame {i}, vertex {index}"
            );
            assert!(
                p.abs_diff_eq(q.truncate(), 1e-6),
                "history mismatch at frame {i}, vertex {index}"
            );
        }
        last = xyz(&v);
        if i == 270 {
            if let Some(prior) = &held {
                assert_eq!(prior, &last);
            } else {
                held = Some(last.clone());
            }
        }
        if i % 10 == 0
            && held.is_none()
            && let Some(file) = &mut files
        {
            file.write_all(bytemuck::cast_slice::<Vec3, u8>(&last))?;
        }
    }
    if let Some(mut f) = files {
        f.flush()?;
    }
    drop((history, pose_data, world, queue, g));
    assert_eq!(gpu::validation_errors(), 0);
    Ok(())
}

impl super::Skinner {
    pub(in crate::accel) fn item_times(&mut self, q: &mut Queue) -> Result<Vec<serde_json::Value>> {
        let mut cloth = self.cloth.item_times().into_iter();
        let mut items = vec![];
        for part in &self.parts {
            let gpu = crate::accel::item_cost::compute_cost(q, |cmd| {
                self.kernel.dispatch(cmd, part, part.count.div_ceil(128));
            })?;
            let cpu = if part.cloth == u32::MAX {
                None
            } else {
                Some(cloth.next().context("missing panel")?)
            };
            items.push(serde_json::json!({"vertices":part.count,"dispatch_ms":gpu,"cloth":cpu}));
        }
        assert!(cloth.next().is_none());
        Ok(items)
    }
}
