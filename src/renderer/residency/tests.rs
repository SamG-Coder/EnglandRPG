use super::*;
use std::path::Path;

#[test]
fn initial_selection_preserves_source_order_and_excludes_partial_tail() -> Result<()> {
    let mut plan = Plan::new(5 * 1024 + 700, 4, 1)?;
    assert_eq!(plan.prefix_vertices(), 5 * 1024);
    assert_eq!(plan.slots(), 4);
    assert_eq!(plan.feedback_words(), 1);
    assert!(plan.prime(&[1, 5]).is_err());
    assert_eq!(plan.mapping(), &[HOST; 5]);
    plan.prime(&[4, 2, 2, 0, 1, 3])?;
    assert_eq!(plan.mapping(), &[0, 1, 2, HOST, 3]);
    assert_eq!(
        plan.copies(),
        &[
            CopyRun {
                src_offset: 0,
                dst_offset: 0,
                size: 3 * BLOCK_BYTES
            },
            CopyRun {
                src_offset: 4 * BLOCK_BYTES,
                dst_offset: 3 * BLOCK_BYTES,
                size: BLOCK_BYTES
            },
        ]
    );
    assert!(plan.prime(&[3]).is_err());
    assert!(plan.advance(&[]).is_err());
    assert!(plan.dirty());
    plan.advance(&[!31])?;
    assert!(!plan.dirty());
    assert_eq!(plan.report()["requested_blocks"], 0);
    assert!(Plan::new(1023, 2, 1).is_err());
    assert!(Plan::new(1024, 0, 1).is_err());
    assert!(Plan::new(1024, 2, 0).is_err());
    Ok(())
}

#[test]
fn avoid_churn_on_shake_but_follow_a_camera_cut() -> Result<()> {
    let mut plan = Plan::new(4 * 1024, 2, 1)?;
    plan.prime(&[0, 1])?;
    for _ in 0..12 {
        plan.advance(&[0b0110])?;
        assert!(!plan.dirty());
        plan.advance(&[0b0011])?;
        assert!(!plan.dirty());
    }
    // The first frame of a cut is served exactly by the host backing.
    plan.advance(&[0b1100])?;
    assert!(!plan.dirty());
    for _ in 0..10 {
        plan.advance(&[0b1100])?;
        assert!(plan.copies().iter().map(|r| r.size).sum::<u64>() <= BLOCK_BYTES);
    }
    assert_eq!(&plan.mapping()[..2], &[HOST; 2]);
    assert!(plan.mapping()[2..].iter().all(|&slot| slot < 2));
    assert_eq!(plan.report()["evicted_blocks"], 2);
    assert!(!plan.dirty());
    Ok(())
}

#[test]
fn saturated_cache_favors_returning_demand_over_stray_rays() -> Result<()> {
    let mut plan = Plan::new(36 * 1024, 2, 2)?;
    assert_eq!(plan.feedback_words(), 2);
    plan.advance(&[0, 3])?;
    assert_eq!(&plan.mapping()[32..], &[0, 1, HOST, HOST]);
    // Alternate requests across a word boundary. Padding is always ignored.
    plan.advance(&[1 << 31, !3])?;
    assert!(!plan.dirty());
    plan.advance(&[1 << 31, 5])?;
    assert_eq!(plan.mapping()[31], 1);
    assert_eq!(plan.mapping()[32], 0);
    assert_eq!(plan.report()["requested_blocks"], 8);
    assert_eq!(plan.report()["missed_blocks"], 7);
    Ok(())
}

#[test]
fn every_published_mapping_resolves_to_the_exact_source_after_copies() -> Result<()> {
    const BLOCKS: usize = 67;
    let mut plan = Plan::new(BLOCKS * 1024, 9, 3)?;
    let mut slots = vec![HOST; plan.slots() as usize];
    let mut seed = 907u32;
    for frame in 0..800 {
        let base = (frame / 8) % BLOCKS;
        let mut feedback = [0u32; 3];
        for offset in 0..9 {
            let block = (base + offset) % BLOCKS;
            feedback[block / 32] |= 1 << (block % 32);
        }
        seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
        let stray = seed as usize % BLOCKS;
        feedback[stray / 32] |= 1 << (stray % 32);
        let before = plan.mapping().to_vec();
        plan.advance(&feedback)?;
        assert_eq!(plan.dirty(), before != plan.mapping());
        let mut uploads = 0;
        for &run in plan.copies() {
            assert!(run.src_offset.is_multiple_of(BLOCK_BYTES));
            assert!(run.dst_offset.is_multiple_of(BLOCK_BYTES));
            assert!(run.size > 0 && run.size.is_multiple_of(BLOCK_BYTES));
            for j in 0..run.size / BLOCK_BYTES {
                let id = run.src_offset / BLOCK_BYTES + j;
                let slot = run.dst_offset / BLOCK_BYTES + j;
                assert!(id < BLOCKS as u64);
                slots[slot as usize] = id as u32;
                uploads += 1;
            }
        }
        assert!(uploads <= 3);
        for (id, &slot) in plan.mapping().iter().enumerate() {
            if slot != HOST {
                assert_eq!(slots[slot as usize], id as u32);
            }
        }
    }
    assert!(plan.stats.evictions > BLOCKS as u64);
    Ok(())
}

#[test]
fn prefetch_uses_restored_bounds_and_prioritizes_shared_prototypes() -> Result<()> {
    let mut scene = Scene::load(Path::new("fixtures/room/room.json"))?;
    scene.vertices.resize(4 * 1024, scene.vertices[0]);
    for (i, block) in scene.vertices.chunks_mut(1024).enumerate() {
        let x = [50., 1000., 3., 0.][i];
        for vertex in block {
            vertex.position = Vec4::new(x, 0., 0., 1.);
        }
    }
    scene.vertices[1023].position.x = -1.;
    assert_eq!(prefetch(&scene, Vec3::ZERO, 3072)?, [0, 2, 1]);
    let mut site: crate::site::Site = serde_json::from_value(serde_json::json!({
        "lower":[0.,0.], "pitch":1., "shape":[2,2], "height_mm":[0,0,0,0], "barriers":[]
    }))?;
    site.instances.push(crate::site::Placement {
        prototype: 0,
        matrix: glam::Mat4::IDENTITY,
        look: 0,
    });
    scene.site = Some(site);
    scene.indices.fill(1024);
    assert_eq!(prefetch(&scene, Vec3::ZERO, 3072)?, [1, 0, 2]);
    assert!(prefetch(&scene, Vec3::ZERO, 3073).is_err());
    assert!(prefetch(&scene, Vec3::ZERO, 5120).is_err());
    Ok(())
}
