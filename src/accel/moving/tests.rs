use super::{
    super::{articulate::Edit, dress::BARE},
    *,
};
use crate::{
    gpu::{self, Queue},
    motion::Time,
    people::GONE,
};
use std::path::{Path, PathBuf};

/// He takes off one thing after the other, then everything, and dresses again.
/// Then he goes away with all that he has, and comes back.
#[test]
#[ignore = "requires a fitted resident and synchronization validation"]
fn whatever_shows_has_a_structure_and_nothing_else() -> Result<()> {
    let man = PathBuf::from(std::env::var("PEOPLE_WALK")?);
    let room = Path::new("fixtures/arms/showroom.json");
    let scene = Scene::load_for_view(room, None, None, &[&man], &[], &[])?;
    let all = scene.actors[0].dress;
    let g = Gpu::new(None, true, "")?;
    let mut q = Queue::new(&g)?;
    let options = UploadOptions {
        threads: g.swept,
        ..Default::default()
    };
    let mut world = World::upload(&g, &mut q, &scene, options)?;
    // Whoever is away at first has none before he comes, and all of it then.
    let options = UploadOptions {
        threads: g.swept,
        absent: vec![0],
        ..Default::default()
    };
    let mut late = World::upload(&g, &mut q, &scene, options)?;
    let rig = scene.into_rig();
    let worn: Vec<_> = (0..32).filter(|bit| all >> bit & 1 != 0).collect();
    let mut steps: Vec<_> = worn.iter().map(|bit| (all & !(1 << bit), 0, 9)).collect();
    // Long enough for hair to come back and for every structure to shrink.
    steps.extend([
        (0, 0, 9),
        (all, 0, 9),
        (all, 0, 4 * BARE),
        (0, 0, 90),
        (all, 0, 90),
        (GONE, 0, 9),
        (all, 0, 4 * BARE),
    ]);
    // At last he is cut through everything that he wears.
    steps.push((all, all, 90));
    let mut time = 0.;
    let stands = |it: &World| -> Vec<_> {
        let rigid = |&i: &usize| !it.kinds[i].deforms() && it.wear[i] == Default::default();
        let poses = (0..it.bottom.len()).filter(rigid).map(|i| it.poses[i]);
        poses.map(|it| (it.blas, it.triangle_and_mask)).collect()
    };
    let before = stands(&world);
    for (k, (dress, open, updates)) in steps.into_iter().enumerate() {
        world.skin[0].tear(open);
        for _ in 0..updates {
            // Hair comes back even while he holds still.
            time += if updates == 4 * BARE { 0. } else { 0.02 };
            let mut pose = rig.pose_at(Time::default(), 0., time)?;
            pose.dress[0] = dress;
            q.begin()?;
            world.update(&q, &pose, 0., false)?;
            q.stamp();
            q.finish(None)?;
            for i in (0..world.bottom.len()).filter(|&i| world.kinds[i].deforms()) {
                let late = world.moving.late.iter().any(|l| l.0 == i);
                let own = world.bottom[i].as_ref();
                let mut wear = world.wear[i];
                wear.under &= !open;
                assert_eq!(own.is_some(), wear.shows(dress) && !late);
                assert_eq!(world.poses[i].blas, own.map_or(0, Structure::address));
            }
        }
        // So do his eyes and all else that is his.
        if dress == GONE {
            assert!(stands(&world).iter().all(|it| it.0 == 0 && it.1 >> 24 == 0));
            continue;
        }
        assert!(stands(&world) == before);
        let own = world.bottom.iter().flatten();
        let moving = own.filter(|b| b.flags.contains(Flags::ALLOW_UPDATE));
        let full = moving.clone().filter(|b| !b.shrunk()).count();
        let bytes = moving.map(|b| b.bytes).sum::<u64>();
        println!("{k}: wears {dress:b}, {full} at full size, {bytes} bytes");
        if updates >= 4 * BARE {
            assert!(world.moving.late.is_empty());
        }
        if updates == 90 {
            assert!(full == 0 && world.moving.full.is_empty());
            assert!(world.moving.builds.is_none());
        }
    }
    for (dress, updates) in [(GONE, 3), (all, 4 * BARE)] {
        let here = dress != GONE;
        for _ in 0..updates {
            time += 0.02;
            let mut pose = rig.pose_at(Time::default(), 0., time)?;
            pose.dress[0] = dress;
            q.begin()?;
            late.update(&q, &pose, 0., false)?;
            q.stamp();
            q.finish(None)?;
        }
        for i in (0..late.bottom.len()).filter(|&i| late.kinds[i].deforms()) {
            assert_eq!(late.bottom[i].is_some(), late.wear[i].shows(dress));
        }
        let mine = stands(&late);
        assert!(mine.iter().all(|it| (it.0 != 0) == here));
        assert!(!here || mine.iter().zip(&before).all(|(a, b)| a.1 == b.1));
    }
    drop((world, late, q, g));
    assert_eq!(gpu::validation_errors(), 0);
    Ok(())
}

/// Somebody is cut, goes away and comes back, and is cut once more while he is
/// away. A drop of blood has the same number as he and flies all the time.
#[test]
#[ignore = "requires two fitted residents with flesh and synchronization validation"]
fn whoever_comes_back_has_his_wounds() -> Result<()> {
    let men = ["ENGLANDRPG_PLAYER", "ENGLANDRPG_OPPONENT"].map(std::env::var_os);
    let men = men.map(|it| PathBuf::from(it.expect("two residents")));
    let room = Path::new("fixtures/arms/showroom.json");
    let scene = Scene::load_for_view(room, None, None, &[&men[0], &men[1]], &[], &[])?;
    const HE: usize = 1;
    let all = scene.actors[HE].dress;
    let own = scene.actors[HE].pieces[0].range.start;
    let parts = scene.rooms.get(HE).context("no flesh")?.parts.clone();
    let drop_of_blood = (scene.parts.iter())
        .position(|it| it.kind == Kind::Droplet && it.actor == HE)
        .context("no blood")?;
    let g = Gpu::new(None, true, "")?;
    let mut q = Queue::new(&g)?;
    let options = UploadOptions {
        threads: g.swept,
        ..Default::default()
    };
    let mut world = World::upload(&g, &mut q, &scene, options)?;
    let rig = scene.into_rig();
    let mut time = 0.;
    let cut = |part: usize| Edit {
        actor: HE,
        room: HE,
        faces: vec![(part, 0, vec![[own, own + 1, own + 2]])],
        ..Default::default()
    };
    let [first, second] = [parts.start, parts.start + 1];
    for (dress, new, open) in [
        (all, Some(first), vec![first]),
        (GONE, None, vec![]),
        (all, None, vec![first]),
        (GONE, Some(second), vec![]),
        (all, None, vec![first, second]),
    ] {
        let mut edits: Vec<_> = new.into_iter().map(cut).collect();
        for _ in 0..3 {
            time += 0.02;
            let mut pose = rig.pose_at(Time::default(), 0., time)?;
            pose.dress[HE] = dress;
            let flesh = Opened {
                rows: vec![vec![]; pose.actors.len()],
                ..Default::default()
            };
            flesh.edits.lock().unwrap().append(&mut edits);
            pose.flesh = Some(flesh);
            q.begin()?;
            world.update(&q, &pose, 0., false)?;
            q.stamp();
            q.finish(None)?;
            let shown = |&i: &usize| world.poses[i].blas != 0;
            assert_eq!(parts.clone().filter(shown).collect::<Vec<_>>(), open);
            let rays = |i: usize| world.poses[i].triangle_and_mask & RAYS;
            assert!(open.iter().all(|&i| rays(i) == LOOSE));
            assert!(shown(&drop_of_blood));
        }
    }
    drop((world, q, g));
    assert_eq!(gpu::validation_errors(), 0);
    Ok(())
}
