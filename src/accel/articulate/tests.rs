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
use glam::{Quat, Vec3, Vec4};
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

/// His arms lifted by so many degrees from where they hang, straight to the
/// side or half before him.
fn lifted(walk: &crate::people::Walk, degrees: f32, ahead: f32) -> Frame {
    use crate::people::joint::{ARM, HAND, finger, limb};
    let mut frame = walk.sample(0.);
    for i in [0, 1] {
        let k = limb(i);
        let side = if i == 1 { 1. } else { -1. };
        let shoulder = walk.right_arm()[0] * Vec3::new(-side, 1., 1.);
        let from = frame.joints[k + ARM].point(shoulder);
        let axis = Vec3::new(-ahead, -side * (1. - ahead), 0.).normalize();
        let turn = Quat::from_axis_angle(axis, degrees.to_radians());
        let by = Rigid {
            rotation: turn,
            offset: from - turn * from,
        };
        for j in (k + ARM..=k + HAND).chain(finger(i, 0)..finger(i + 1, 0)) {
            frame.joints[j] = by.then(frame.joints[j]);
        }
    }
    frame
}

/// Nobody sees on the bench (people/cloth/audit/studio.rs) whether the card does
/// the same. Here all of his bare skin and the hair on it lie on the card, with
/// his arms up to the side and before him.
#[test]
#[ignore = "requires a fitted resident with shoulders and synchronization validation"]
fn bare_skin_and_its_hair_are_on_the_card_where_the_bench_has_them() -> Result<()> {
    use crate::people::{Region, Weights, weights};
    let man = PathBuf::from(std::env::var("PEOPLE_WALK")?);
    let room = std::path::Path::new("fixtures/arms/showroom.json");
    let things = crate::scene::objects::list()?;
    let mut scene = Scene::load_for_view(room, None, None, &[&man], &[], &things[..1])?;
    let tail = scene.hair.clone().context("a man without hair")?;
    let g = Gpu::new(None, true, "")?;
    let mut q = Queue::new(&g)?;
    let options = UploadOptions {
        threads: g.swept,
        ..Default::default()
    };
    let mut world = World::upload(&g, &mut q, &scene, options)?;
    let bare = scene.actors[0].bare.take().context("no bare skin")?;
    let actor = &scene.actors[0];
    let walk = actor.walk.clone();
    let shoulders = bare.shoulders.as_ref().context("no shoulders.hgs")?;
    let piece = actor.pieces.iter().find(|it| it.has_skin()).unwrap();
    let corners = &scene.vertices[piece.range.start as usize..piece.range.end as usize];
    let rest: Vec<Vec3> = corners.iter().map(|v| v.position.truncate()).collect();
    let lids: std::collections::HashSet<u32> = piece.lids.iter().map(|(k, _)| *k).collect();
    // What moves each corner, how far it goes straight, and its row.
    let own: Vec<(Weights, f32, u32)> = (rest.iter().enumerate())
        .map(|(i, &p)| match bare.corner(i, p) {
            Some([joint, weight, _, more, row]) => (
                bytemuck::cast([joint, weight]),
                (more >> 24) as f32 / 255.,
                row,
            ),
            None => (weights(p, &walk, Region::Body, None), 0., 0),
        })
        .collect();
    let rows = own.iter().filter(|it| it.2 != 0).count();
    assert!(rows > 10_000, "{rows}");
    let start = world.bodies.as_ref().unwrap().own(&piece.range).start;
    let hair = world.hair.as_ref().context("no hair on the card")?;
    let strands: Vec<_> = (actor.pieces.iter())
        .filter_map(|it| Some((it.range.clone(), hair.rings(it)?)))
        .collect();
    let middle = |ring: u32| -> Vec3 {
        let from = (tail.vertex + ring * crate::scene::hair::RING as u32) as usize;
        let all = &scene.vertices[from..from + crate::scene::hair::RING];
        all.iter().map(|v| v.position.truncate()).sum::<Vec3>() / all.len() as f32
    };
    let roots: Vec<(u32, Vec<Vec3>)> = (strands.into_iter())
        .map(|(_, rings)| (rings.start, rings.map(middle).collect()))
        .collect();
    let read = |bytes: u64| Buffer::new(&g, bytes, Usage::TRANSFER_DST, true);
    let skin = read((rest.len() * size_of::<Vec4>()) as u64)?;
    let threads = read(hair.middles.both[0].size)?;
    let camera = scene.camera;
    let rig = scene.into_rig();
    for (degrees, ahead) in [
        (0., 0.),
        (60., 0.),
        (120., 0.),
        (150., 0.),
        (90., 1.),
        (140., 0.5),
    ] {
        let frame = lifted(&walk, degrees, ahead);
        let moved = Some(vec![frame.clone()]);
        let mut pose = rig.compose(Time::default(), 0., 0., camera, moved)?;
        pose.dress[0] = 0;
        let cmd = q.begin()?;
        world.update(&q, &pose, 0., false)?;
        q.barrier(
            COMPUTE,
            Stage::TRANSFER,
            Access::SHADER_WRITE,
            Access::TRANSFER_READ,
        );
        let from = &world.bodies.as_ref().unwrap().places.both[world.turn];
        let region = vk::BufferCopy::default()
            .src_offset(size_of::<Vec4>() as u64 * u64::from(start))
            .size(skin.size);
        unsafe { g.dev.cmd_copy_buffer(cmd, from.raw, skin.raw, &[region]) };
        world.hair.as_ref().unwrap().middles.both[world.turn].copy_to(cmd, &threads);
        q.barrier(
            Stage::TRANSFER,
            Stage::HOST,
            Access::TRANSFER_WRITE,
            Access::HOST_READ,
        );
        q.stamp();
        q.finish(None)?;
        let mut girded = frame.clone();
        walk.girds(&mut girded);
        let bones = girded.joints.map(Rigid::dual);
        let much = shoulders.rule.numbers(&girded.joints);
        let there = |p: Vec3, (own, sinks, row): (Weights, f32, u32)| {
            let [a, b] = own.weight.map(|w| f32::from(w) / 65535.);
            let straight: Vec3 = (own.joint.into_iter().zip([a, b, (1. - a - b).max(0.)]))
                .map(|(j, w)| w * girded.joints[usize::from(j)].point(p))
                .sum();
            let arc = own.resolve(&bones);
            arc.point(p).lerp(straight, sinks) + arc.rotation * shoulders.beyond(row, &much)
        };
        let now = skin.read::<Vec4>()?;
        let mut far: Vec<(f32, usize)> = (0..rest.len())
            .filter(|&i| !lids.contains(&(i as u32)))
            .map(|i| (now[i].truncate().distance(there(rest[i], own[i])), i))
            .collect();
        far.sort_by(|a, b| a.0.total_cmp(&b.0));
        let at = |share: f32| far[((far.len() - 1) as f32 * share) as usize];
        let most = at(1.);
        println!(
            "{degrees} degrees, {ahead} before him: skin half {:.3} mm, 99.9 percent {:.3}, all {:.3} at {}",
            1e3 * at(0.5).0,
            1e3 * at(0.999).0,
            1e3 * most.0,
            rest[most.1]
        );
        assert!(most.0 < 1e-3);
        // A hair goes with the skin at its root, which is one of its own rings.
        let now = threads.read::<Vec3>()?;
        let (mut own, mut other) = (0, vec![]);
        for (first, rings) in &roots {
            let mut root = None;
            for (k, &p) in rings.iter().enumerate() {
                let at = now[*first as usize + k];
                let goes = |it: Option<(Weights, f32, u32)>| {
                    it.is_some_and(|it| there(p, it).distance(at) < 4e-4)
                };
                let here = bare.at(p).map(|it| (it.own, it.sinks, it.row));
                if goes(root) {
                    own += 1;
                } else if goes(here) {
                    root = here;
                    own += 1;
                } else if p.z < 1.5 && here.is_some() {
                    other.push(p);
                }
            }
        }
        println!("    {own} rings of hair go with it, {} do not", other.len());
        assert!(own > 1000 && other.len() * 200 < own, "{:?}", &other[..9]);
    }
    drop((world, skin, threads, q, g));
    assert_eq!(gpu::validation_errors(), 0);
    Ok(())
}
