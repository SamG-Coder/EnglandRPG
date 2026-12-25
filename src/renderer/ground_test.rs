//! Read the primary material before temporal reconstruction. The control
//! switches off ground filtering only on this test's own renderer.
use super::*;
use glam::{Quat, Vec3};

struct Samples {
    depth: Vec<Vec4>,
    diffuse: Vec<Vec4>,
    id: Vec<UVec4>,
}

fn capture(r: &mut Renderer, pose: Pose, source: f32) -> Result<Samples> {
    r.reset_history();
    r.place.world.ground_source = source;
    r.set_pose(pose);
    r.render(1, true, None)?;
    Ok(Samples {
        depth: read_field(&r.g, &mut r.q, &r.film.guide)?,
        diffuse: read_field(&r.g, &mut r.q, &r.film.albedo)?,
        id: read_field(&r.g, &mut r.q, &r.film.hits)?,
    })
}

fn on_ground(scene: &Scene, sample: &Samples, i: usize) -> bool {
    let tag = object_number(sample.id[i].z) as usize;
    tag != 0
        && scene
            .parts
            .get(tag - 1)
            .is_some_and(|p| p.name.starts_with("Ground |"))
}

fn luminance(a: &Samples, i: usize) -> f64 {
    let pigment = a.diffuse[i].truncate();
    assert!(pigment.is_finite() && pigment.min_element() >= 0.);
    pigment.dot(Vec3::new(0.2126, 0.7152, 0.0722)) as f64
}

// Keep the same jitter and geometry, then rotate the eye by 1/4 of one
// display pixel. Measure only hits that stay on the same roof material.
fn compare_thatch(r: &mut Renderer, scene: &Scene, mut base: Pose) -> Result<()> {
    let ground = r.place.world.ground_source;
    let surfaces = r.place.world.surface_tail;
    assert!(surfaces > ground.max(0.));
    base.camera = Camera::new(
        Vec3::new(3.394, 7.688, 0.721),
        Vec3::new(-5.76, 4.534, 2.364),
        63.,
    )?;
    let mut turn = base.clone();
    let angle = 0.5 * (0.5 * base.camera.fov.to_radians()).tan() / r.film.output[0] as f32;
    turn.camera.forward = Quat::from_rotation_z(angle) * base.camera.forward;
    r.place.world.surface_tail = 0.;
    let raw = capture(r, base.clone(), ground)?;
    let raw_step = capture(r, turn.clone(), ground)?;
    r.place.world.surface_tail = surfaces;
    let filtered = capture(r, base, ground)?;
    let filtered_step = capture(r, turn, ground)?;
    let mut count = 0;
    let mut shift = [0.; 2];
    let mut energy = [0.; 2];
    let mut tilt = [0.; 2];
    for (i, hit) in raw.id.iter().enumerate() {
        let tag = object_number(hit.z);
        if tag == 0 || object_number(raw_step.id[i].z) != tag {
            continue;
        }
        // Additional tree and meadow instances follow the authored parts.
        let Some(part) = scene.parts.get(tag as usize - 1) else {
            continue;
        };
        let name = &part.name;
        if !(name.ends_with("| Laid straw") || name.ends_with("| Cut straw")) {
            continue;
        }
        for (k, (a, b)) in [(&raw, &raw_step), (&filtered, &filtered_step)]
            .into_iter()
            .enumerate()
        {
            assert_eq!(object_number(a.id[i].z), tag);
            assert_eq!(object_number(b.id[i].z), tag);
            assert_eq!(raw.depth[i].w, a.depth[i].w);
            assert_eq!(raw_step.depth[i].w, b.depth[i].w);
            let y = luminance(a, i);
            shift[k] += (luminance(b, i) - y).powi(2);
            tilt[k] += (b.depth[i].truncate() - a.depth[i].truncate()).length_squared() as f64;
            energy[k] += y;
        }
        count += 1;
    }
    assert!(count > 5000 && energy[0] > 0.);
    let rms = shift.map(|e| 100. * (e * count as f64).sqrt() / energy[0]);
    let normal = tilt.map(|e| (e / count as f64).sqrt());
    let gain = energy[1] / energy[0];
    println!(
        "Thatch {count} stable hits. Quarter pixel luma RMS {rms:.3?}% and normal RMS {normal:.4?}, mean gain {gain:.4}"
    );
    assert!(rms[1] < 0.68 * rms[0], "lost straw filtering");
    assert!(normal[1] < normal[0], "lost normal filtering");
    assert!((0.94..1.06).contains(&gain), "changed mean straw colour");
    Ok(())
}

// On the eastern slope, the landscape map must change resolved materials
// without changing a single primary intersection or shifting the horizon.
fn compare_landscape(r: &mut Renderer, scene: &Scene, mut pose: Pose) -> Result<()> {
    let Some(land) = &scene.landscape else {
        return Ok(());
    };
    let transform = r.place.terrain.transform;
    assert_eq!(transform, land.transform);
    let source = r.place.world.ground_source;
    pose.camera = Camera::new(
        Vec3::new(1.219, -15.114, -0.16036),
        Vec3::new(41.08, -53.01, -0.98),
        78.,
    )?;
    r.place.terrain.transform = Vec4::ZERO;
    let control = capture(r, pose.clone(), source)?;
    r.place.terrain.transform = transform;
    let treated = capture(r, pose, source)?;
    let mut changed = 0;
    let mut unchanged = 0;
    for (i, hit) in control.depth.iter().enumerate() {
        if !on_ground(scene, &control, i) {
            continue;
        }
        assert_eq!(hit.w, treated.depth[i].w);
        let delta = (luminance(&control, i) - luminance(&treated, i)).abs();
        if hit.w > 100. && delta > 0.003 {
            changed += 1;
        }
        if hit.w < 30. {
            assert_eq!(delta, 0., "landscape reached the occupied frontage");
            unchanged += 1;
        }
    }
    println!("Landscape changed {changed} far ground samples, preserved {unchanged} near samples");
    assert!(changed > 1000 && unchanged > 100);
    Ok(())
}

pub(super) fn compare(r: &mut Renderer, scene: &Scene, mut base: Pose) -> Result<()> {
    compare_landscape(r, scene, base.clone())?;
    compare_thatch(r, scene, base.clone())?;
    let source = r.place.world.ground_source;
    assert!(source == -1. || source > 0.);
    // Hardware renders have no paired source records in the buffer. Force
    // exact base-level taps from the original bytes in the image views.
    let unfiltered = if r.place.terrain.active() { -2. } else { 0. };
    base.camera = Camera::new(
        Vec3::new(-3.06, 10.23, 0.57),
        Vec3::new(-3.97, 10.50, -0.55),
        83.,
    )?;
    let raw = capture(r, base.clone(), unfiltered)?;
    let filtered = capture(r, base.clone(), source)?;
    let mut near = 0usize;
    for (i, hit) in raw.depth.iter().enumerate() {
        if on_ground(scene, &raw, i) && hit.w < 4. {
            assert_eq!(*hit, filtered.depth[i]);
            assert_eq!(raw.diffuse[i].truncate(), filtered.diffuse[i].truncate());
            near += 1;
        }
    }
    println!("Terrain within 4 m, {near} unchanged pigments and normals");
    assert!(near > 1000);

    base.camera = Camera::new(Vec3::new(-58., 145., 6.17), Vec3::new(72., 190., 5.8), 72.)?;
    let mut shifted = base.clone();
    // Turn by a quarter of a display pixel at the optical axis.
    let angle = 0.5 * (0.5 * base.camera.fov.to_radians()).tan() / r.film.output[0] as f32;
    shifted.camera.forward = Quat::from_rotation_z(angle) * base.camera.forward;
    let raw = capture(r, base.clone(), unfiltered)?;
    let raw_step = capture(r, shifted.clone(), unfiltered)?;
    let filtered = capture(r, base, source)?;
    let filtered_step = capture(r, shifted, source)?;
    let mut far = 0usize;
    let mut energy = [0.; 2];
    let mut signal = 0.;
    for (i, hit) in raw.depth.iter().enumerate() {
        if hit.w <= 200.
            || !on_ground(scene, &raw, i)
            || raw_step.depth[i].w <= 200.
            || !on_ground(scene, &raw_step, i)
        {
            continue;
        }
        assert_eq!(hit.w, filtered.depth[i].w);
        assert_eq!(raw_step.depth[i].w, filtered_step.depth[i].w);
        let y = luminance(&raw, i);
        let z = luminance(&filtered, i);
        signal += y;
        energy[0] += (luminance(&raw_step, i) - y).powi(2);
        energy[1] += (luminance(&filtered_step, i) - z).powi(2);
        far += 1;
    }
    assert!(far > 1000 && signal > 0.);
    let rms = energy.map(|e| 100. * (e * far as f64).sqrt() / signal);
    println!(
        "Terrain beyond 200 m, {far} samples. Quarter pixel RMS change {:.3}% raw, {:.3}% filtered",
        rms[0], rms[1]
    );
    assert!(rms[1] < 0.5 * rms[0], "lost terrain filtering");
    r.reset_history();
    Ok(())
}
