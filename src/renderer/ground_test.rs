//! Read the primary material before temporal reconstruction. The control
//! switches off the filtered table only on this test's own renderer.
use super::*;
use glam::{Quat, Vec3};

struct Samples {
    depth: Vec<Vec4>,
    diffuse: Vec<Vec4>,
    id: Vec<UVec4>,
}

fn capture(r: &mut Renderer, pose: Pose, table: f32) -> Result<Samples> {
    r.reset_history();
    r.world.ground_tail = table;
    r.set_pose(pose);
    r.render(1, true, None)?;
    Ok(Samples {
        depth: read_field(&r.g, &mut r.q, &r.film.guide)?,
        diffuse: read_field(&r.g, &mut r.q, &r.film.albedo)?,
        id: read_field(&r.g, &mut r.q, &r.film.hits)?,
    })
}

fn on_ground(scene: &Scene, sample: &Samples, i: usize) -> bool {
    let tag = (sample.id[i].z & 65535) as usize;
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

pub(super) fn compare(r: &mut Renderer, scene: &Scene, mut base: Pose) -> Result<()> {
    let table = r.world.ground_tail;
    assert!(table > 0.);
    base.camera = Camera::new(
        Vec3::new(-3.06, 10.23, 0.57),
        Vec3::new(-3.97, 10.50, -0.55),
        83.,
    )?;
    let raw = capture(r, base.clone(), 0.)?;
    let filtered = capture(r, base.clone(), table)?;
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
    let raw = capture(r, base.clone(), 0.)?;
    let raw_step = capture(r, shifted.clone(), 0.)?;
    let filtered = capture(r, base, table)?;
    let filtered_step = capture(r, shifted, table)?;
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
