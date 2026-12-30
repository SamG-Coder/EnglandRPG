//! A tilted surface under a finite emitter. Independent angular
//! integration checks both direct illumination and mixed continuation.
//! A pigment with zero blue isolates the white coat and grazing Fresnel.
use crate::{
    gpu::{self, Gpu},
    motion::{Kind, Part, Time, Track},
    renderer::{Renderer, Settings},
    scene::{Camera, Scene, Vertex},
};
use anyhow::Result;
use glam::{DVec2, DVec3, Vec3, Vec4};
use std::f64::consts::PI;

const SIDE: u32 = 32;
const P: Vec3 = Vec3::Z;
const TEXEL: [u8; 4] = [208, 135, 224, 255];

fn viewpoint(z: f32, sign: f32) -> Result<Camera> {
    let outward = Vec3::new(sign * (1. - z * z).sqrt(), 0., z);
    Camera::new(P + 0.25 * outward, P, 1.)
}

fn plane(
    orm: Option<[u8; 2]>,
    roughness: f32,
    pigment: Vec3,
    spec: f32,
    side: f32,
) -> Result<Scene> {
    let mapped = orm.is_some();
    let n = if mapped {
        Vec3::Z
    } else {
        Vec3::new(0.6, 0., 0.8)
    };
    let mut vertices = Vec::new();
    for (x, y) in [(-1., -1.), (1., -1.), (1., 1.), (-1., 1.)] {
        vertices.push(Vertex {
            position: Vec4::new(x, y, 1., roughness),
            color: pigment.extend(0.),
            normal: n.extend(spec),
            uv: Vec4::new(x, y, if mapped { 0. } else { -1. }, 0.),
        });
    }
    let camera = viewpoint(0.5, 1.)?;
    let center = P + Vec3::new(-0.55, 0.12, side);
    let u = 1.33 * Vec3::X;
    let v = -0.95 * side * Vec3::Y;
    let light = [
        center.extend(0.),
        u.extend(0.),
        v.extend(0.),
        Vec3::ONE.extend(0.),
    ];
    for p in [
        center - u - v,
        center + u - v,
        center + u + v,
        center - u + v,
    ] {
        vertices.push(Vertex {
            position: p.extend(1.),
            color: Vec4::ONE,
            normal: (-side * Vec3::Z).extend(0.),
            uv: Vec4::new(0., 0., -1., 0.),
        });
    }
    let scene = Scene {
        actors: Vec::new(),
        layers: Default::default(),
        objects: vec![],
        rooms: vec![],
        store: 0..0,
        landscape: None,
        hair: None,
        crowd: None,
        camera,
        aim: P,
        track: Track::inspection(camera, P, light),
        parts: vec![
            Part::new("plane", 0, 2, Kind::Static),
            Part::new("emitter", 2, 2, Kind::Emitter),
        ],
        wind: vec![],
        light,
        vertices,
        indices: vec![0, 1, 2, 0, 2, 3, 4, 5, 6, 4, 6, 7],
        maps: if let Some([metal, retained]) = orm {
            let orm = u32::from_le_bytes([255, 255, metal, retained]);
            vec![1, 1, u32::MAX, u32::from_le_bytes(TEXEL), orm]
        } else {
            vec![0]
        },
        portal: None,
        fill: None,
        fires: Vec::new(),
        site: None,
    };
    scene.validate()?;
    Ok(scene)
}

fn midpoints(a: f64, b: f64, count: u32) -> impl Iterator<Item = f64> {
    (0..count).map(move |k| a + (b - a) * (f64::from(k) + 0.5) / f64::from(count))
}

// Integrate solid angle directly. Longitude runs across the panel in X.
// At a fixed longitude the two Y edges bound a latitude interval. Its
// spherical area element is cos(latitude) d(latitude) d(longitude).
// The first two channels isolate the pigment-dependent part of red and
// green. Blue is black at normal incidence on bare metal. Its reflection
// measures the neutral part of the response independently at grazing.
fn integral(scene: &Scene, cam: Camera, light: [Vec4; 4], order: u32) -> DVec3 {
    let [center, u, v, _] = light.map(|x| x.truncate().as_dvec3());
    let [eye, d, dx, dy] = cam.vectors(SIDE, SIDE).map(|x| x.truncate().as_dvec3());
    let vertex = scene.vertices[0];
    let pigment = vertex.color.truncate().as_dvec3();
    let spec = f64::from(vertex.normal.w);
    let metal = if vertex.uv.z >= 0. {
        f64::from(scene.maps[4].to_le_bytes()[2]) / 255.
    } else {
        0.
    };
    let r = f64::from(vertex.position.w);
    let alpha2 = r.powi(4);
    let n = if vertex.uv.z < 0. {
        vertex.normal.truncate().as_dvec3().normalize()
    } else {
        let [x, y, z, _] = TEXEL.map(f64::from);
        (DVec3::new(x, y, z) - 127.5).normalize()
    };
    let t = ((r - 0.48) / 0.19).clamp(0., 1.);
    let m = n.lerp(DVec3::Z, t * t * (3. - 2. * t)).normalize();
    let amp = (1. / pigment.max_element() - 1.).clamp(0., 0.75);
    let odd = |w: DVec3| {
        if amp == 0. {
            return 1.;
        }
        let a = n.x * w.x + n.y * w.y;
        1. + a / ((a / amp).powi(2) + w.z * w.z + 0.16 * 0.16).sqrt()
    };
    let root = |z: f64| (alpha2 + (1. - alpha2) * z * z).sqrt();
    // A pure conductor's blue response is only the fifth-power Fresnel
    // tail. Sample the panel more densely to resolve that small term.
    let steps = order * if metal == 1. { 24 } else { 8 };
    let mut sum = DVec3::ZERO;
    for x in midpoints(-1., 1., order) {
        for y in midpoints(-1., 1., order) {
            let o = -(d + x * dx + y * dy).normalize();
            let hit = eye + o * ((1. - eye.z) / o.z);
            assert!(hit.abs().truncate().max_element() < 1.);
            // Express both directions on the authored +Z face. Keep the
            // actual camera footprint. This gives the unsplit pigment term
            // for either face, independent of the stored transmission.
            let o = o * o.z.signum();
            let co = m.dot(o);
            let p = (center - hit) * (center.z - 1.).signum();
            let lo = ((p.x - u.x) / p.z).atan();
            let hi = ((p.x + u.x) / p.z).atan();
            for longitude in midpoints(lo, hi, steps) {
                let (sx, cx) = longitude.sin_cos();
                let a = ((p.y - v.y.abs()) * cx / p.z).atan();
                let b = ((p.y + v.y.abs()) * cx / p.z).atan();
                for latitude in midpoints(a, b, steps) {
                    let (sy, cy) = latitude.sin_cos();
                    let i = DVec3::new(sx * cy, sy, cx * cy);
                    let ci = m.dot(i);
                    let matte = (1. - metal) * (1. - spec) * 0.5 * (1. + odd(i) * odd(o));
                    let mut f = pigment * matte;
                    if ci > 0. && co > 0. {
                        let halfway = (i + o).normalize();
                        let h = m.dot(halfway);
                        let dist = alpha2 / (1. - (1. - alpha2) * h * h).powi(2);
                        let smith = 0.5 / (ci * root(co) + co * root(ci));
                        let glossy = dist * smith * (ci / i.z).min(co / o.z);
                        let edge = (1. - halfway.dot(o).clamp(0., 1.)).powi(5);
                        f += pigment * (metal * (1. - edge) * glossy);
                        f.z = ((1. - metal) * spec + metal * edge) * glossy;
                    }
                    sum += f * (i.z * cy * (hi - lo) * (b - a));
                }
            }
        }
    }
    sum / (PI * f64::from(steps * order).powi(2))
}

fn control(scene: &Scene, cam: Camera, light: [Vec4; 4]) -> DVec3 {
    let coarse = integral(scene, cam, light, 8);
    let fine = integral(scene, cam, light, 16);
    assert!(fine.is_finite() && coarse.is_finite());
    let denom = fine.max(DVec3::splat(1.0e-12));
    assert!(
        ((coarse - fine) / denom).abs().max_element() < 0.002,
        "panel integral at {cam:?}, light {light:?}, {coarse} vs {fine}"
    );
    fine
}

pub(crate) fn settings() -> Settings {
    Settings {
        dlss: crate::dlss::Mode::REFERENCE,
        depth: 1,
        seed: 9831,
        filter: false,
        bgra: false,
        exposure: 0.,
        curve: crate::renderer::Curve::Linear,
        power: 1.,
        rebuild: false,
        regroup: true,
        join: true,
        threads: true,
        micromap: Some(0),
        uniform: true,
        nee: 1,
        coverage: 0,
        sky_coverage: 0,
        mesh_cache_mib: 0,
        bounce_nee: 1,
        temporal: false,
        debug_view: 0,
    }
}

fn measure(r: &mut Renderer, depth: u32) -> Result<DVec3> {
    r.settings.depth = depth;
    r.cut();
    for _ in 0..8 {
        r.render(128, false, None)?;
    }
    let raw = r.capture()?;
    assert_eq!(raw.rgb.len(), (SIDE * SIDE) as usize);
    assert!(raw.rgb.iter().flatten().all(|v| v.is_finite() && *v >= 0.));
    assert!(raw.counts[0] >= u64::from(SIDE * SIDE * 1024));
    let rgb = raw
        .rgb
        .into_iter()
        .map(|p| Vec4::from(p).truncate().as_dvec3())
        .sum::<DVec3>()
        / f64::from(SIDE * SIDE);
    Ok(DVec3::new(rgb.x - rgb.z, rgb.y - rgb.z, rgb.z))
}

#[test]
#[ignore = "requires Vulkan ray queries and validation"]
fn room_material_gpu() -> Result<()> {
    let device = Gpu::new(None, true, "")?;
    // Exercise sharp, blended and geometric gloss, a texture, an authored
    // tilt and three pigment headrooms. On the far side of the tilt a
    // rejected glossy trial must still leave matte energy in the film.
    for (metal, rough, red) in [
        (None, 0.4, 0.67),
        (Some(0), 0.565, 0.48),
        (Some(0), 0.72, 1.),
        (Some(128), 0.565, 0.48),
        (Some(255), 0.565, 0.48),
    ] {
        let pigment = Vec3::new(red, 0.4 * red, 0.);
        let scene = plane(metal.map(|m| [m, 255]), rough, pigment, 0.35, 1.)?;
        let mut r = Renderer::new(&device, &scene, SIDE, SIDE, settings())?;
        let mut peak = DVec3::ZERO;
        for (z, sign) in [
            (0.03, 1.),
            (0.03, -1.),
            (0.16, 1.),
            (0.48, -1.),
            (0.72, -1.),
            (0.92, 1.),
            (0.97, -1.),
        ] {
            r.camera = viewpoint(z, sign)?;
            let fine = control(&scene, r.camera, scene.light);
            let denom = fine.max(DVec3::splat(1.0e-12));
            for depth in [1, 2] {
                let actual = measure(&mut r, depth)?;
                if fine.z == 0. {
                    assert_eq!(actual.z, 0.);
                }
                let err = ((actual - fine) / denom).abs();
                peak = peak.max(err);
                assert!(
                    err.is_finite() && err.max_element() < 0.01,
                    "metal={metal:?} rough={rough} z={z} sign={sign} depth={depth}, {actual} vs {fine}, error {err}"
                );
            }
        }
        eprintln!(
            "metal {metal:?}, roughness {rough}, 14 cases, maximum relative split error {peak}"
        );
    }
    drop(device);
    assert_eq!(gpu::validation_errors(), 0);
    Ok(())
}

#[test]
#[ignore = "requires Vulkan ray queries and validation"]
fn room_grass_gpu() -> Result<()> {
    let device = Gpu::new(None, true, "")?;
    // Field blade roughness and coat, with blue reserved for gloss. The
    // low retained fraction also catches treating ORM alpha as a cutout.
    let pigment = Vec3::new(0.043, 0.119, 0.);
    for (side, retained) in [(1., 192), (-1., 72), (1., 255)] {
        let mut scene = plane(Some([0, retained]), 0.804, pigment, 0.012, side)?;
        scene.track.power_end = 1.;
        let mut r = Renderer::new(&device, &scene, SIDE, SIDE, settings())?;
        let reflect = f64::from(retained) / 255.;
        let mut peak = DVec3::ZERO;
        for light in [0., 1.] {
            let mut budget = [DVec2::ZERO; 2];
            for (view, fraction) in [(side, reflect), (-side, 1. - reflect)] {
                let mut pose = scene.pose(Time {
                    light,
                    ..Time::default()
                })?;
                pose.camera = viewpoint(0.32 * view, view)?;
                let base = control(&scene, pose.camera, pose.light);
                r.set_pose(pose);
                let gloss = if view == side { base.z } else { 0. };
                let expected = (base.truncate() * fraction).extend(gloss);
                for (depth, total) in [1, 2].into_iter().zip(&mut budget) {
                    let actual = measure(&mut r, depth)?;
                    if view != side {
                        assert_eq!(actual.z, 0., "transmitted gloss");
                    }
                    let err = ((actual - expected) / expected.max(DVec3::splat(1.0e-12))).abs();
                    assert!(
                        err.is_finite() && err.max_element() < 0.01,
                        "retained={retained} view={view} light={light} depth={depth}, {actual} vs {expected}, error {err}"
                    );
                    peak = peak.max(err);
                    // Remove each camera's finite footprint before adding
                    // the opposing views. The two share one pigment budget.
                    *total += actual.truncate() / base.truncate();
                }
            }
            for total in budget {
                assert!((total - DVec2::ONE).abs().max_element() < 0.01, "{total}");
            }
        }
        eprintln!("grass retained={retained}, 8 cases, maximum relative split error {peak}");
    }
    drop(device);
    assert_eq!(gpu::validation_errors(), 0);
    Ok(())
}

/// The compute form and the regrouped ray generation form share one source
/// and the same random numbers.
#[test]
#[ignore = "requires Vulkan ray queries and validation"]
fn regrouped_paths_gpu() -> Result<()> {
    let device = Gpu::new(None, true, "")?;
    if device.rays.is_none() {
        eprintln!("this card does not regroup paths");
        return Ok(());
    }
    let pigment = Vec3::new(0.48, 0.19, 0.);
    for (mapped, roughness) in [(None, 0.4), (Some([128, 255]), 0.565)] {
        let scene = plane(mapped, roughness, pigment, 0.35, 1.)?;
        let mut energy = [DVec3::ZERO; 2];
        for (regroup, total) in [false, true].into_iter().zip(&mut energy) {
            let s = Settings {
                regroup,
                ..settings()
            };
            let mut r = Renderer::new(&device, &scene, SIDE, SIDE, s)?;
            r.camera = viewpoint(0.48, 1.)?;
            *total = measure(&mut r, 4)?;
        }
        let err = ((energy[1] - energy[0]) / energy[0]).abs();
        eprintln!("roughness {roughness}, relative difference {err}");
        assert!(err.is_finite() && err.max_element() < 1.0e-4, "{energy:?}");
    }
    drop(device);
    assert_eq!(gpu::validation_errors(), 0);
    Ok(())
}
