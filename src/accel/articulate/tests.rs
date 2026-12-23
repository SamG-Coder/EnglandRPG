//! Optional full exterior check. Read only the animated body, lining and
//! garments. Omit eyes, scalp and individual hairs from the fitting data.
use crate::{
    accel::{COMPUTE, STREAM_BLOCK_VERTICES, UploadOptions, World},
    footing::{EYE, Footing},
    gpu::{self, Buffer, Gpu, Queue, Usage},
    motion::{Kind, Time},
    nvidia::layers::Layer,
    people::{Frame, Locomotion},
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

/// Optional actual player trajectory from the swapchain review. Keep this
/// separate from the authored walk so both deformation paths can be checked.
fn driven_frames(scene: &Scene, path: PathBuf) -> Result<Vec<Frame>> {
    #[derive(serde::Deserialize)]
    struct Travel {
        step_hz: u32,
        eye_xyz_speed: Vec<[f32; 4]>,
    }
    let travel: Travel = serde_json::from_reader(File::open(path)?)?;
    assert_eq!(travel.step_hz, 60);
    assert!((2..=3600).contains(&travel.eye_xyz_speed.len()));
    let mut floor = Footing::new(scene).context("player route needs Village terrain")?;
    floor.prepare_camera(scene);
    let walk = &scene
        .actors
        .first()
        .context("expected animated resident")?
        .walk;
    let start = floor.step(scene.camera.eye, Vec3::ZERO);
    let f = scene.camera.forward;
    let mut gait = Locomotion::new(start - Vec3::Z * EYE, f.x.atan2(-f.y));
    let mut frames = Vec::with_capacity(travel.eye_xyz_speed.len());
    for [x, y, z, speed] in travel.eye_xyz_speed {
        let feet = Vec3::new(x, y, z - EYE);
        assert!(feet.is_finite() && (0.0..=4.1).contains(&speed));
        let step = gait.step(walk, feet, 1. / 60., |p| floor.ground_height(p));
        frames.push(step.frame);
    }
    Ok(frames)
}

#[test]
#[ignore = "requires a fitted resident walk and Vulkan synchronization validation"]
fn posed_surface_history() -> Result<()> {
    let path = PathBuf::from(std::env::var("PEOPLE_WALK")?);
    let village = Path::new("out/holding/village.json");
    let scene = Scene::load_for_view(village, None, None, &[&path], &[], &[])?;
    let actor = scene.actors.first().context("expected animated resident")?;
    let g = Gpu::new(None, true, "")?;
    let mut queue = Queue::new(&g)?;
    let prefix =
        (World::stream_limit(&scene, None) as u32 / STREAM_BLOCK_VERTICES) * STREAM_BLOCK_VERTICES;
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
        previous.push(copy(world.history.as_ref().unwrap().base, 16));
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
    // The first pose has no past. Its own positions stand in for one.
    let mut last = None;
    let mut files = if let Some(dir) = dump {
        std::fs::create_dir(&dir)?;
        let write = |name: &str, bytes: &[u8]| File::create_new(dir.join(name))?.write_all(bytes);
        write("index.json", &serde_json::to_vec_pretty(&pieces)?)?;
        write("triangles.bin", bytemuck::cast_slice(&triangles))?;
        write("rest.bin", bytemuck::cast_slice(&xyz(&rest)))?;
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
    let route = std::env::var_os("PEOPLE_TRAVEL")
        .map(|p| driven_frames(&scene, p.into()))
        .transpose()?;
    let end = route.as_ref().map_or(270, |poses| poses.len() - 1);
    let camera = scene.camera;
    let rig = scene.into_rig();
    let mut held = None;
    // Fixed 60 Hz playback, including a held frame and a seek.
    for i in (0..=end).chain([end, end, 0]) {
        let pose = match &route {
            Some(frames) => rig.compose(
                Time::default(),
                0.,
                0.,
                camera,
                Some(vec![frames[i].clone()]),
            )?,
            None => rig.pose_at(Time::default(), 0., i as f32 / 60.)?,
        };
        let cmd = queue.begin()?;
        world.update(&queue, &pose, 0., false)?;
        queue.barrier(
            COMPUTE | Stage::TRANSFER,
            Stage::TRANSFER,
            Access::SHADER_WRITE | Access::TRANSFER_WRITE,
            Access::TRANSFER_READ,
        );
        let past = world.history.as_ref().unwrap().past().src_offset;
        let previous: Vec<_> = (previous.iter())
            .map(|run: &vk::BufferCopy| run.src_offset(run.src_offset + past))
            .collect();
        unsafe {
            g.dev
                .cmd_copy_buffer(cmd, world.vertices.raw, pose_data.raw, &current);
            g.dev
                .cmd_copy_buffer(cmd, world.positions().raw, history.raw, &previous);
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
        let now = xyz(&v);
        let past = last.as_ref().unwrap_or(&now);
        for (index, ((a, b), (p, q))) in rest.iter().zip(&v).zip(past.iter().zip(old)).enumerate() {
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
        if i == end {
            if let Some(prior) = &held {
                assert_eq!(prior, &now);
            } else {
                held = Some(now.clone());
            }
        }
        if (i % 10 == 0 || (route.is_some() && matches!(i, 204..=209 | 217 | 228 | 235 | 321)))
            && held.is_none()
            && let Some(file) = &mut files
        {
            file.write_all(bytemuck::cast_slice::<Vec3, u8>(&now))?;
        }
        last = Some(now);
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
        let (cloth, _) = self.cloth.as_mut().context("a solve is running")?;
        let mut cloth = cloth.item_times().into_iter();
        let mut items = vec![];
        let groups = [&self.body, &self.hair, &self.garments];
        let groups = groups.into_iter().flatten();
        for (kernel, part) in groups.flat_map(|g| g.parts.iter().map(|p| (&g.kernel, p))) {
            let gpu = crate::accel::item_cost::compute_cost(q, |cmd| {
                kernel.dispatch(cmd, 0, part, part.count.div_ceil(128));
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
