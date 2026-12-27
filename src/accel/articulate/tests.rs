//! Optional full exterior check. Read only the animated body, lining and
//! garments. Omit eyes, scalp and individual hairs from the fitting data.
use super::{lay_out, room};
use crate::{
    accel::{COMPUTE, STREAM_BLOCK_VERTICES, UploadOptions, World},
    footing::{EYE, Footing},
    gpu::{self, Buffer, Gpu, Queue, Usage},
    motion::{Kind, Part, Time},
    nvidia::layers::Layer,
    people::{Frame, JOINTS, Locomotion, Rigid},
    scene::Scene,
};
use anyhow::{Context, Result};
use ash::vk::{self, AccessFlags as Access, PipelineStageFlags as Stage};
use glam::{Vec3, Vec4};
use std::{fs::File, io::Write, path::PathBuf};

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
    let village = &crate::scene::prepared_village();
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
    let bodies = world.bodies.as_ref().context("nobody on the card")?;
    let place = size_of::<Vec4>() as u64;
    let mut regions = vec![];
    let mut rest = vec![];
    let mut triangles = vec![];
    let mut pieces = vec![];
    let dump = std::env::var_os("PEOPLE_CHECK_DIR").map(PathBuf::from);
    let mut count = 0;
    for piece in &actor.pieces {
        // What lies deep under other clothes is a part of its own, behind the
        // one that it was cut from. The parts for a wound are still empty.
        let own = |p: &&Part| {
            let corner = super::super::triangles(&scene, p).first();
            p.kind == Kind::Skinned && !p.spare && corner.is_some_and(|i| piece.range.contains(i))
        };
        let parts: Vec<_> = scene.parts.iter().filter(own).collect();
        let part = parts.first().context("a piece without a part")?;
        if matches!(part.layer, Some(Layer::Hair | Layer::Eyes)) {
            continue;
        }
        let first = piece.range.start;
        let n = piece.range.len() as u64;
        let from = bodies.own(&piece.range).start;
        let region = vk::BufferCopy::default().src_offset(u64::from(from) * place);
        regions.push(region.dst_offset(count * place).size(n * place));
        let own = &scene.vertices[first as usize..piece.range.end as usize];
        rest.extend(own.iter().map(|v| v.position.truncate()));
        let f = triangles.len() / 3;
        let faces = (parts.iter()).flat_map(|p| super::super::triangles(&scene, p));
        triangles.extend(faces.map(|i| i - first + count as u32));
        let faces = triangles.len() / 3 - f;
        pieces.push(
            serde_json::json!({"part":part.name,"start":count,"length":n,"first":f,"count":faces}),
        );
        count += n;
    }
    assert_eq!(count as usize, rest.len());
    // The first pose has no past. Its own positions stand in for one.
    let mut last = None;
    let mut files = if let Some(dir) = dump {
        std::fs::create_dir(&dir)?;
        let write = |name: &str, bytes: &[u8]| File::create_new(dir.join(name))?.write_all(bytes);
        write("index.json", &serde_json::to_vec_pretty(&pieces)?)?;
        write("triangles.bin", bytemuck::cast_slice(&triangles))?;
        write("rest.bin", bytemuck::cast_slice(&rest))?;
        Some(std::io::BufWriter::new(File::create_new(
            dir.join("posed.bin"),
        )?))
    } else {
        None
    };
    let read = || Buffer::new(&g, count * place, Usage::TRANSFER_DST, true);
    let drawn = [read()?, read()?];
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
        let places = &world.bodies.as_ref().unwrap().places;
        for (to, turn) in drawn.iter().zip([world.turn, world.turn ^ 1]) {
            unsafe {
                g.dev
                    .cmd_copy_buffer(cmd, places.both[turn].raw, to.raw, &regions)
            };
        }
        queue.barrier(
            Stage::TRANSFER,
            Stage::HOST,
            Access::TRANSFER_WRITE,
            Access::HOST_READ,
        );
        queue.stamp();
        queue.finish(None)?;
        let [now, old] = [drawn[0].read::<Vec4>()?, drawn[1].read::<Vec4>()?]
            .map(|v| v.into_iter().map(Vec4::truncate).collect::<Vec<_>>());
        let past = last.as_ref().unwrap_or(&now);
        for (index, (p, (q, r))) in now.iter().zip(past.iter().zip(&old)).enumerate() {
            assert!(p.is_finite(), "lost at frame {i}, vertex {index}");
            assert!(
                q.abs_diff_eq(*r, 1e-6),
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
    drop((drawn, world, queue, g));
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

#[test]
fn wounds_of_one_man_add_no_joints_to_a_crowd() {
    let joints = [Rigid::ID; JOINTS];
    let mut rows = vec![];
    for opened in [None, Some(&[][..])] {
        lay_out(&mut rows, &joints, opened, false);
        assert_eq!(rows.len(), room(false));
    }
    let hand = Rigid {
        offset: Vec3::X,
        ..Rigid::ID
    };
    let last = (room(true) - 1) as u8;
    lay_out(&mut rows, &joints, Some(&[(last, hand)]), true);
    assert_eq!(rows.len(), room(true));
    assert_eq!(rows[usize::from(last)], hand.dual());
    lay_out(&mut rows, &joints, None, true);
    assert_eq!(rows.len(), JOINTS);
}
