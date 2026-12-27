use super::*;
use crate::{
    accel::{COMPUTE, UploadOptions, World},
    gpu::{self, Gpu, Queue},
    motion::Time,
};
use anyhow::Context;
use ash::vk::{self, AccessFlags as Access, PipelineStageFlags as Stage};
use std::path::{Path, PathBuf};

#[test]
fn a_thread_is_as_wide_as_the_tube_that_it_replaces() {
    let way = |k: usize, of: usize| {
        let (y, x) = (std::f32::consts::TAU * k as f32 / of as f32).sin_cos();
        Vec3::new(x, y, 0.)
    };
    let ring: [Vec3; RING] = std::array::from_fn(|k| 0.00005 * way(k, RING));
    let ways = 720;
    let width = |k| {
        let across = ring.map(|p| p.dot(way(k, ways)));
        let far = across.into_iter().reduce(f32::max).unwrap();
        far - across.into_iter().reduce(f32::min).unwrap()
    };
    let mean = (0..ways).map(width).sum::<f32>() / ways as f32;
    let thread = middle(ring);
    assert!(thread.truncate().length() < 1e-9);
    assert!((2. * thread.w / mean - 1.).abs() < 1e-3);
}

#[test]
fn a_ring_keeps_its_colour_and_roughness() {
    for k in 0..=1000 {
        let shade = k as f32 / 1000.;
        let v = Vertex {
            position: Vec3::ZERO.extend(shade),
            color: Vec4::new(shade, 0.5 * shade, 0.1 * shade, 0.),
            ..Vertex::zeroed()
        };
        let [r, g, b, rough] = look(&[v; RING]).map(|x| f32::from(x) / 255.);
        // The steps are finer the darker it is.
        for (kept, was) in [(r, shade), (g, 0.5 * shade), (b, 0.1 * shade)] {
            assert!((kept * kept - was).abs() < 0.0040 * was.sqrt() + 1e-5);
        }
        assert!((rough - shade).abs() < 0.002);
    }
}

/// Both forms of one man in the same poses.
#[test]
#[ignore = "requires a fitted resident and a card with round threads"]
fn threads_run_through_the_middle_of_their_tubes() -> Result<()> {
    let man = PathBuf::from(std::env::var("PEOPLE_WALK")?);
    let room = Path::new("fixtures/arms/showroom.json");
    let scene = Scene::load_for_view(room, None, None, &[&man], &[], &[])?;
    let tail = scene.hair.clone().context("a man without hair")?;
    let g = Gpu::new(None, true, "")?;
    ensure!(g.swept, "this card has no round threads");
    let mut q = Queue::new(&g)?;
    let mut upload = |threads| {
        let options = UploadOptions {
            threads,
            ..Default::default()
        };
        World::upload(&g, &mut q, &scene, options)
    };
    let (mut tubes, mut threads) = (upload(false)?, upload(true)?);
    // Round threads need no faces.
    let more = tubes.faces().size - threads.faces().size;
    let own = scene.indices.len() as u64 / 3 - u64::from(tail.triangle);
    assert!((12 * own..13 * own).contains(&more));
    let rings = (scene.vertices.len() - tail.vertex as usize) / RING;
    let read = |bytes: usize| Buffer::new(&g, bytes as u64, Usage::TRANSFER_DST, true);
    let corners = read(rings * size_of::<[Vec4; RING]>())?;
    let own = tubes.bodies.as_ref().unwrap();
    let start = own.own(&(tail.vertex..tail.vertex)).start;
    let middles = [read(rings * 12)?, read(rings * 12)?];
    let rig = scene.into_rig();
    let mut last: Option<Vec<Vec3>> = None;
    for time in [0., 0.35, 0.7, 1.4, 1.4] {
        let pose = rig.pose_at(Time::default(), 0., time)?;
        let cmd = q.begin()?;
        tubes.update(&q, &pose, 0., false)?;
        threads.update(&q, &pose, 0., false)?;
        q.barrier(
            COMPUTE,
            Stage::TRANSFER,
            Access::SHADER_WRITE,
            Access::TRANSFER_READ,
        );
        let hair = threads.hair.as_ref().unwrap();
        let turn = threads.turn;
        let from = &tubes.bodies.as_ref().unwrap().places.both[tubes.turn];
        let region = vk::BufferCopy::default()
            .src_offset(size_of::<Vec4>() as u64 * u64::from(start))
            .size(corners.size);
        unsafe { g.dev.cmd_copy_buffer(cmd, from.raw, corners.raw, &[region]) };
        for (to, turn) in middles.iter().zip([turn, turn ^ 1]) {
            hair.middles.both[turn].copy_to(cmd, to);
        }
        q.barrier(
            Stage::TRANSFER,
            Stage::HOST,
            Access::TRANSFER_WRITE,
            Access::HOST_READ,
        );
        q.stamp();
        q.finish(None)?;
        let tubes = corners.read::<Vec4>()?;
        let tubes = tubes.as_chunks::<RING>().0;
        let [now, before] = [middles[0].read::<Vec3>()?, middles[1].read::<Vec3>()?];
        let off = |(ring, p): (&[Vec4; RING], &Vec3)| {
            let middle = middle(ring.map(Vec4::truncate));
            middle.truncate().distance(*p)
        };
        let mut far: Vec<_> = tubes.iter().zip(&now).map(off).collect();
        far.sort_by(f32::total_cmp);
        let at = |share: f32| 1e6 * far[(share * (rings - 1) as f32) as usize];
        println!(
            "at {time} s: half within {:.3} um, 99.9 percent {:.3}, all {:.3}",
            at(0.5),
            at(0.999),
            at(1.)
        );
        // At a few heights of an arm the weights jump. A ring that lies right
        // there has corners that follow different joints, and its tube is
        // torn. The thread holds such a ring together.
        let torn = far.iter().filter(|&&far| far > 1e-5).count();
        assert!(at(0.999) < 3. && torn < 10);
        assert_eq!(before, *last.as_ref().unwrap_or(&now));
        last = Some(now);
    }
    drop((tubes, threads, corners, middles, q, g));
    assert_eq!(gpu::validation_errors(), 0);
    Ok(())
}
