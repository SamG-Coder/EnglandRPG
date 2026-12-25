//! Verify the light proposal directly against the independent sum of
//! binary16 samples read from Vulkan. No readback in interactive play.
use super::*;
use glam::DVec3;

const CELLS: usize = 64 * 64 * 128;
const TABLE: usize = CELLS + 8192 + 128;
const SAMPLES: usize = 8192;

#[test]
fn heat_flags_are_independent_of_motion() {
    use crate::motion::Thermal;
    for (role, bits) in [
        (Thermal::Cold, 0),
        (Thermal::EmberCore, 2),
        (Thermal::HeatFissure, 4),
        (Thermal::Iron, 6),
        (Thermal::Room, 1 << 14),
        (Thermal::Horn, 2 | 1 << 14),
    ] {
        let mut part = Part::new("Renamed billet", 17, 4, Kind::Static);
        part.thermal = role;
        assert_eq!(
            Transform::from_part(&part, 7).flags,
            UVec4::new(0, 7, 34, bits)
        );
        part.kind = Kind::Rigid;
        assert_eq!(Transform::from_part(&part, 7).flags.w, bits | 1);
    }
    assert_eq!(FIRE_WORDS as usize, TABLE + SAMPLES);
}

fn readback(r: &mut Renderer) -> Result<Vec<[u32; 4]>> {
    let mut data = read_field(&r.g, &mut r.q, &r.place.fire_field)?;
    data.truncate(r.place.fires.len() * FIRE_WORDS as usize);
    Ok(data)
}

fn check_paused(previous: &[[u32; 4]], current: &[[u32; 4]]) {
    let words = FIRE_WORDS as usize;
    assert_eq!(previous.len(), current.len());
    for (before, after) in previous
        .chunks_exact(words)
        .zip(current.chunks_exact(words))
    {
        assert!(before[..TABLE] == after[..TABLE], "flame volume changed");
        assert!(before[TABLE..] != after[TABLE..], "stale light samples");
    }
}

fn positive_half(x: u32) -> f64 {
    let raw = x & 0xffff;
    assert!(raw < 0x7c00, "negative or non-finite channel");
    let e = raw >> 10;
    let f = (raw & 1023) as f64;
    if e == 0 {
        f / 16777216.
    } else {
        (1. + f / 1024.) * 2_f64.powi(e as i32 - 15)
    }
}
#[test]
fn half_channels_are_independent_of_the_upper_word() {
    assert_eq!(positive_half(0x3400_3c00), 1.);
    assert_eq!(positive_half(0x3c00_0000), 0.);
}

fn flux(v: [u32; 4]) -> DVec3 {
    DVec3::new(
        positive_half(v[0]),
        positive_half(v[0] >> 16),
        positive_half(v[1]),
    )
}
fn center(id: usize) -> DVec3 {
    let x = id % 8 + 8 * ((id / 64) % 8);
    let y = id / 8 % 8 + 8 * ((id / 512) % 8);
    let z = id / 4096;
    (DVec3::new(x as f64, y as f64, z as f64) + 0.5) / DVec3::new(128., 128., 160.)
        - DVec3::new(0.25, 0.25, 0.04)
}
fn check_field(data: &[[u32; 4]], source: Vec4) -> (f64, DVec3) {
    let mut total = DVec3::ZERO;
    let mut location = DVec3::ZERO;
    let mut prefix = 0.;
    for (id, &v) in data[..CELLS].iter().enumerate() {
        let e = flux(v);
        assert!(positive_half(v[1] >> 16) < 5.);
        total += e;
        location += center(id) * e.x;
        let c = f32::from_bits(v[2]);
        assert!(c.is_finite() && (id % 64 == 0 || c >= prefix));
        prefix = c;
    }
    let volume = 1. / (128. * 128. * 160.);
    let weight = DVec3::new(1., 0.55, 0.20);
    let mass = f32::from_bits(data[TABLE - 1][2]) as f64;
    assert!((mass - total.dot(weight)).abs() < mass * 1.0e-5);
    location /= total.x;
    let mut samples = DVec3::ZERO;
    let mut estimate = DVec3::ZERO;
    for rec in &data[TABLE..] {
        let [id, r, g, b] = *rec;
        let id = id as usize;
        assert!(id < CELLS);
        let e = flux(data[id]);
        assert!(e.x > 0.);
        let sampled = DVec3::from_array([r, g, b].map(|f| f32::from_bits(f) as f64));
        let expect = e * (mass * volume / e.dot(weight));
        assert!((sampled - expect).abs().max_element() < 1.0e-5 * expect.x);
        samples += sampled;
        estimate += center(id) * sampled.x;
    }
    estimate /= samples.x;
    samples /= SAMPLES as f64;
    let direct = total * volume;
    let distance = location.distance(estimate);
    assert!(distance < 0.002, "light centroid differs by {distance} m");
    let error = (samples - direct).abs() / direct;
    assert!(
        error.x < 0.003 && error.y < 0.03 && error.z < 0.08,
        "estimator error {error}"
    );
    let red = direct.x * f64::from(source.w);
    assert!(red > 0.001 && red < 2.);
    println!(
        "R {red:.4} height {:.4} m, centroid error {:.3} mm, RGB errors {:.3}%",
        location.z,
        distance * 1000.,
        error * 100.
    );
    (red, location)
}

#[test]
#[ignore = "needs a prepared village, Vulkan validation, NVIDIA NGX and a ray-query adapter"]
fn check_village_hearth_volume() -> Result<()> {
    let name = std::env::var("ENGLANDRPG_SITE")?;
    let args = [
        name.as_str(),
        "--view",
        "--animate",
        "--dlss",
        "quality",
        "--leaf-normals",
        "surface",
        "--micromap",
        "auto",
    ];
    let o = crate::Options::parse(args.into_iter().map(str::to_string))?;
    let mut scene = Scene::load(&o.path)?;
    o.leaf_normals.apply(&mut scene)?;
    let gpu = Gpu::new(None, true, &o.adapter)?;
    let mut renderer = Renderer::new(&gpu, &scene, 960, 540, o.settings)?;
    assert_eq!(renderer.mode(), crate::dlss::Mode::QUALITY);
    assert_eq!(renderer.place.fires.len(), 2);
    for kind in 1..=2 {
        assert_eq!(
            renderer
                .place
                .objects
                .iter()
                .filter(|item| item.flags.w >> 1 == kind)
                .count(),
            2
        );
    }
    let mut paused: Option<Vec<[u32; 4]>> = None;
    let mut prior = None;
    let mut different = false;
    for t in [0., 0., 0.17, 0.53, 0.92, 1.27, 1.87, 4.14, 9.4, 107.67] {
        let mut pose = scene.pose(Time::default())?;
        pose.fire = t;
        renderer.set_pose(pose);
        renderer.render(1, true, None)?;
        let data = readback(&mut renderer)?;
        for (j, field) in data.chunks_exact(FIRE_WORDS as usize).enumerate() {
            print!("{t}s hearth {j} ");
            let result = check_field(field, renderer.place.fires[j]);
            if j == 0 {
                if let Some(last) = prior {
                    different |= result != last;
                }
                prior = Some(result);
            }
        }
        if t == 0. {
            if let Some(old) = &paused {
                check_paused(old, &data);
            }
            paused = Some(data);
        }
    }
    assert!(different);
    let paused = paused.unwrap();
    let mut pose = scene.pose(Time::default())?;
    pose.fire = 0.;
    pose.fire_power = 0.25;
    renderer.set_pose(pose.clone());
    renderer.render(1, true, None)?;
    let dim = readback(&mut renderer)?;
    check_paused(&paused, &dim);
    pose.fire_power = 1.;
    renderer.set_pose(pose.clone());
    renderer.render(1, true, None)?;
    check_paused(&dim, &readback(&mut renderer)?);
    let power = renderer.settings.power;
    renderer.settings.power = 0.;
    renderer.render(1, true, None)?;
    assert!(readback(&mut renderer)?.iter().all(|rec| *rec == [0; 4]));
    renderer.settings.power = power;
    pose.fire = 0.17;
    pose.fire_power = 0.;
    renderer.set_pose(pose.clone());
    renderer.render(1, true, None)?;
    assert!(readback(&mut renderer)?.iter().all(|rec| *rec == [0; 4]));
    pose.fire = 0.;
    pose.fire_power = 1.;
    renderer.set_pose(pose);
    renderer.render(1, true, None)?;
    let relit = readback(&mut renderer)?;
    check_paused(&paused, &relit);
    for (source, field) in renderer
        .place
        .fires
        .iter()
        .zip(relit.chunks_exact(FIRE_WORDS as usize))
    {
        check_field(field, *source);
    }
    drop(renderer);
    drop(gpu);
    assert_eq!(crate::gpu::validation_errors(), 0);
    Ok(())
}
