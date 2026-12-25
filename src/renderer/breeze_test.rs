//! Wind is part of the world pose, not an image warp. Check all submitted
//! instance rows against the motion guides through stops and rigid edits.
use super::*;
use glam::Vec3;

fn step(r: &mut Renderer, pose: &Pose, history: bool) -> Result<Vec<Transform>> {
    let previous = r.place.loaded.clone();
    r.set_pose(pose.clone());
    r.render(1, true, None)?;
    r.check_present("wind across pasture", &previous, pose, history)?;
    r.place.transforms.read()
}

pub(super) fn compare(r: &mut Renderer, scene: &Scene, mut pose: Pose) -> Result<()> {
    r.reset_history();
    pose.camera = Camera::new(
        Vec3::new(-65., -298.94, -13.663),
        Vec3::new(-63.77, -298.79, -15.20),
        48.,
    )?;
    let first = scene.parts.len();
    let bind = step(r, &pose, false)?;
    assert!(r.place.world.stem_count() > 0);
    pose.wind = 1.26;
    let gust = step(r, &pose, true)?;
    let n = gust[first..]
        .iter()
        .zip(&bind[first..])
        .filter(|(a, b)| a.current != b.current)
        .count();
    assert_eq!(n, r.place.world.stem_count() as usize);
    assert!(gust.iter().zip(&bind).all(|(a, b)| a.previous == b.current));
    let tags: Vec<UVec4> = read_field(&r.g, &mut r.q, &r.film.hits)?;
    let mut visible = 0usize;
    let mut moving = 0usize;
    for hit in tags {
        let id = super::object_number(hit.z) as usize;
        if id > first && gust[id - 1].current != bind[id - 1].current {
            visible += 1;
            // Jitter can account for at most one pixel per component.
            // 0x3c00 is binary16 1.0. Ignore signs in the packed pair.
            let x = hit.x & 0x7fff;
            let y = (hit.x >> 16) & 0x7fff;
            assert!(x < 0x7c00 && y < 0x7c00);
            moving += usize::from(x.max(y) > 0x3c00);
        }
    }
    println!("Breeze, {n} moved patches, {visible} visible samples, {moving} beyond one pixel");
    assert!(visible > 1000 && moving > 100);

    let held = step(r, &pose, true)?;
    assert!(
        held.iter()
            .zip(&gust)
            .all(|(a, b)| a.current == b.current && a.previous == b.current)
    );
    assert_eq!(r.place.world.updates, [0, 0]);
    let rigid = scene
        .parts
        .iter()
        .position(|p| p.kind == Kind::Interactive)
        .unwrap();
    let rest = pose.transforms[rigid];
    pose.transforms[rigid] = Mat4::from_translation(Vec3::Y * 0.02) * rest;
    let edited = step(r, &pose, true)?;
    assert_eq!(r.place.world.updates, [0, 1]);
    assert!(
        edited[first..]
            .iter()
            .zip(&held[first..])
            .all(|(a, b)| a.current == b.current && a.previous == b.previous)
    );
    pose.transforms[rigid] = rest;
    pose.wind = 1.27;
    let both = step(r, &pose, true)?;
    assert!(
        both.iter()
            .zip(&edited)
            .all(|(a, b)| a.previous == b.current)
    );
    assert_eq!(r.place.world.updates[1], 1);
    pose.wind = 0.;
    let rewind = step(r, &pose, true)?;
    assert!(
        rewind
            .iter()
            .zip(&bind)
            .all(|(a, b)| a.current == b.current)
    );
    pose.wind = 1.26;
    let repeat = step(r, &pose, true)?;
    assert!(
        repeat
            .iter()
            .zip(&gust)
            .all(|(a, b)| a.current == b.current)
    );
    Ok(())
}
