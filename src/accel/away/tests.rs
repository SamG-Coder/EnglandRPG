use super::*;
use crate::{
    accel::{UploadOptions, World, hair::Hair},
    gpu::{Queue, validation_errors},
    motion::Time,
};
use ash::vk;
use glam::{Vec3, Vec4};
use std::path::{Path, PathBuf};

#[test]
fn everybody_has_whole_pages_of_his_own() {
    let one = |it: Range<usize>| vec![it];
    assert_eq!(joined(vec![7..9, 0..3, 3..5]), [0..5, 7..9]);
    assert_eq!(joined(vec![0..4, 1..2]), one(0..4));
    let page = PAGE as usize;
    // Three words each, so no page begins with an item.
    let own = pages(&(10..50_000), 12);
    assert_eq!(own, page..9 * page);
    let items = inside(&own, 12);
    assert!(12 * items.start >= own.start && 12 * (items.start - 1) < own.start);
    assert!(12 * items.end <= own.end && 12 * (items.end + 1) > own.end);
    assert!(pages(&(10..20), 12).is_empty());
}

/// The second man goes and comes back in two worlds. In one of them all of him
/// stays on the card, in the other one he is away at first and gives back what
/// he can whenever he goes. In both he looks the same.
#[test]
#[ignore = "requires a fitted resident and synchronization validation"]
fn whoever_comes_back_is_what_he_would_have_been() -> Result<()> {
    let man = PathBuf::from(std::env::var("PEOPLE_WALK")?);
    let room = Path::new("fixtures/arms/showroom.json");
    let scene = Scene::load_for_view(room, None, None, &[&man, &man], &[], &[])?;
    let g = Gpu::new(None, true, "")?;
    assert!(g.has_pages(), "this card has no such buffers");
    let mut q = Queue::new(&g)?;
    let mut upload = |absent: Vec<usize>| {
        let options = UploadOptions {
            threads: g.swept,
            absent,
            ..Default::default()
        };
        World::upload(&g, &mut q, &scene, options)
    };
    let mut stays = upload(vec![])?;
    let before = g.committed_bytes();
    let mut goes = upload(vec![1])?;
    goes.away.as_mut().unwrap().plenty = u64::MAX;
    let all = scene.actors[1].dress;
    let bodies = stays.bodies.as_ref().unwrap();
    let hair = |piece: &Piece| stays.hair.as_ref().and_then(|hair| hair.rings(piece));
    let shown = scene.actors[1].pieces.iter().filter(|p| p.wear.shows(all));
    let (threads, skin): (Vec<_>, Vec<_>) = shown.partition(|piece| hair(piece).is_some());
    let skin: Vec<_> = skin.iter().map(|it| bodies.own(&it.range)).collect();
    let threads: Vec<_> = threads.into_iter().filter_map(hair).collect();
    let rig = scene.into_rig();
    let mut held = vec![];
    let mut time = 0.;
    for (dress, updates) in [(GONE, 4), (all, 12), (GONE, 4), (all, 12), (GONE, 4)] {
        for _ in 0..updates {
            time += 0.02;
            let mut pose = rig.pose_at(Time::default(), 0., time)?;
            for world in [&mut stays, &mut goes] {
                pose.dress[1] = dress;
                while world.gathers(&mut pose)? {
                    assert_eq!(pose.dress[1], GONE);
                    std::thread::sleep(Duration::from_millis(1));
                    pose.dress[1] = dress;
                }
                q.begin()?;
                world.update(&q, &pose, 0., false)?;
                q.stamp();
                q.finish(None)?;
            }
        }
        if dress == GONE {
            // So long nobody looks at the room on the card again.
            for _ in 0..3 {
                std::thread::sleep(PATIENCE);
                let mut pose = rig.pose_at(Time::default(), 0., time)?;
                pose.dress[1] = GONE;
                goes.gathers(&mut pose)?;
            }
            std::thread::sleep(PATIENCE);
            held.push(g.committed_bytes());
            continue;
        }
        assert!(g.committed_bytes() > held[0]);
        let mut both = vec![];
        for world in [&stays, &goes] {
            let turns = [world.turn, world.turn ^ 1];
            let places = &world.bodies.as_ref().unwrap().places.both;
            let middles = world.hair.as_ref().map(|hair: &Hair| &hair.middles.both);
            let mut read = |of: &Buffer| -> Result<Buffer> {
                let near = Buffer::new(&g, of.size, Usage::TRANSFER_DST, true)?;
                let cmd = q.begin()?;
                q.barrier(
                    vk::PipelineStageFlags::ALL_COMMANDS,
                    vk::PipelineStageFlags::TRANSFER,
                    vk::AccessFlags::MEMORY_WRITE,
                    vk::AccessFlags::TRANSFER_READ,
                );
                of.copy_to(cmd, &near);
                q.finish(None)?;
                Ok(near)
            };
            for turn in turns {
                let all = read(&places[turn])?.read::<Vec4>()?;
                let own = skin
                    .iter()
                    .flat_map(|it| &all[it.start as usize..it.end as usize]);
                let mut own: Vec<Vec3> = own.map(|p| p.truncate()).collect();
                if let Some(middles) = middles {
                    let all = read(&middles[turn])?.read::<Vec3>()?;
                    let rings = threads.iter();
                    own.extend(rings.flat_map(|it| &all[it.start as usize..it.end as usize]));
                }
                both.push(own);
            }
        }
        for (a, b) in both[..2].iter().zip(&both[2..]) {
            assert!(a.len() == b.len() && a.len() > 100_000);
            let far = a.iter().zip(b).map(|(a, b)| a.distance(*b));
            let far = far.fold(0f32, f32::max);
            assert!(far < 1e-4, "he comes back {far} m off");
        }
    }
    assert!(held.iter().all(|&it| it == held[0] && it > before));
    drop((stays, goes, q, g));
    assert_eq!(validation_errors(), 0);
    Ok(())
}
