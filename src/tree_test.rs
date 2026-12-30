//! A textured wood or leaf plane lit by a rectangle. Direct sampling
//! and mixed sampling must integrate the same finite light at grazing angles.
//! The renderer uses the ordinary tree path, with no special test shader.
use crate::{
    gpu::{self, Gpu},
    motion::{Kind, Part, Track},
    renderer::{Renderer, Settings},
    scene::{Camera, Scene, Vertex},
};
use anyhow::Result;
use glam::{DVec3, Vec3, Vec4};
use std::f64::consts::PI;

const SIDE: u32 = 32;
const ROUGH: f32 = 0.60;
const P: Vec3 = Vec3::Z;
// The last texel exercises the transition between a restrained normal
// and a full-strength slope. Its original cosine is about 0.25.
const TEXELS: [[u8; 4]; 3] = [
    [154, 130, 252, 255],
    [235, 108, 194, 255],
    [8, 103, 159, 255],
];

fn viewpoint(z: f32, sign: f32) -> Result<Camera> {
    let outward = Vec3::new(sign * (1. - z * z).sqrt(), 0., z);
    Camera::new(P + 0.25 * outward, P, 1.)
}

fn plane(texel: [u8; 4], leaf: bool, backlit: bool) -> Result<Scene> {
    // The blue channel isolates GGX. Red contains both reflection terms.
    let spec = if leaf { 0.036 } else { 0.021 };
    let trans = if leaf { 0.26 } else { 0. };
    let side = if backlit { -1. } else { 1. };
    let mut vertices = Vec::new();
    for (x, y) in [(-1., -1.), (1., -1.), (1., 1.), (-1., 1.)] {
        vertices.push(Vertex {
            position: Vec4::new(x, y, 1., ROUGH),
            color: Vec4::new(1., 0.4, 0., 0.),
            normal: Vec3::Z.extend(spec),
            uv: Vec4::new(x, y, 0., trans),
        });
    }
    let camera = viewpoint(0.5, 1.)?;
    let center = P + side * Vec3::new(-0.6, 0.12, 1.);
    let u = 1.1 * Vec3::X;
    let v = (-0.84 * side) * Vec3::Y;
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
            Part::new(if leaf { "leaf" } else { "bark" }, 0, 2, Kind::Foliage),
            Part::new("emitter", 2, 2, Kind::Emitter),
        ],
        wind: vec![0; 8],
        light,
        portal: None,
        fill: None,
        fires: Vec::new(),
        site: None,
        vertices,
        indices: vec![0, 1, 2, 0, 2, 3, 4, 5, 6, 4, 6, 7],
        maps: vec![1, 1, u32::MAX, u32::from_le_bytes(texel), u32::MAX],
    };
    scene.validate()?;
    Ok(scene)
}

fn grid(size: u32) -> impl Iterator<Item = (f64, f64)> {
    let at = move |k| f64::from(2 * k + 1) / f64::from(size) - 1.;
    (0..size).flat_map(move |j| (0..size).map(move |i| (at(i), at(j))))
}

// Resolve the two diffuse facets as a pair of exchanging areas. This is
// deliberately different from the factorised law in material.glsl.
fn integral(scene: &Scene, cam: Camera, texel: [u8; 4], order: u32) -> DVec3 {
    let [center, u, v, _] = scene.light.map(|x| x.truncate().as_dvec3());
    let [eye, d, dx, dy] = cam.vectors(SIDE, SIDE).map(|x| x.truncate().as_dvec3());
    let [red, green, blue, _] = texel.map(f64::from);
    let raw = (DVec3::new(red, green, blue) - 127.5).normalize();
    let blend = ((raw.z - 0.15) / 0.2).clamp(0., 1.);
    let n = DVec3::Z
        .lerp(raw, blend * blend * (3. - 2. * blend))
        .normalize();
    let c = n.z;
    let s = (1. - c * c).sqrt();
    let t = (DVec3::Z * c - n) / s;
    let fp = 0.5 * (1. + s - c);
    let ft = fp / s;
    let share = |w: DVec3| (s * w.dot(t) / (w.z * c)).clamp(0., 1.);
    let m = s / (1. + s + c);
    let bound = c * c / ((1. + c + s) * (1. - fp * ft)) * m.min(0.30 * 0.16 * 0.16 * (0.5 - m));
    let fade = |h: f64| {
        let a = (h / 0.16).clamp(0., 1.);
        a * a * (3. - 2. * a)
    };
    let alpha2 = f64::from(ROUGH).powi(4);
    let lambda = |z: f64| 0.5 * ((1. + alpha2 * (1. / (z * z) - 1.)).sqrt() - 1.);
    let spec = f64::from(scene.vertices[0].normal.w);
    let trans = f64::from(scene.vertices[0].uv.w);
    let backlit = center.z < 1.;
    let share_lobe = if backlit { trans } else { 1. - trans };
    let spec_lobe = if backlit { 0. } else { spec };
    let tint = DVec3::new(1., 0.4, 0.);
    let mut sum = DVec3::ZERO;
    let steps = order * 8;
    for (x, y) in grid(order) {
        let o = -(d + x * dx + y * dy).normalize();
        let hit = eye + o * ((1. - eye.z) / o.z);
        let a = share(o);
        for (h, j) in grid(steps) {
            let ray = center + u * h + v * j - hit;
            let i = if backlit { -ray } else { ray }.normalize();
            let b = share(i);
            let a0 = (1. - a) * (1. - b);
            let a1 = a * b;
            let cross = a * (1. - b) + b * (1. - a);
            let r = c * (a0 + a1 / s + ft * cross) / (1. - fp * ft);
            let diffuse = (1. + fade(o.z) * fade(i.z) * (r - 1.)) / (1. + bound);
            let nh = (i + o).normalize().z;
            let d = alpha2 / (1. + (alpha2 - 1.) * nh * nh).powi(2);
            let gloss = d / (4. * o.z * i.z * (1. + lambda(i.z) + lambda(o.z)));
            sum += (tint * ((1. - spec) * diffuse * share_lobe) + DVec3::splat(spec_lobe * gloss))
                * (i.z * i.z / ray.length_squared());
        }
    }
    sum * (4. * u.cross(v).length() / (PI * f64::from(order * steps).powi(2)))
}

#[test]
#[ignore = "requires Vulkan ray queries and validation"]
fn tree_material_gpu() -> Result<()> {
    let device = Gpu::new(None, true, "")?;
    let settings = Settings {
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
    };
    for (leaf, backlit) in [(false, false), (true, false), (true, true)] {
        let mut peak = DVec3::ZERO;
        for texel in TEXELS {
            let scene = plane(texel, leaf, backlit)?;
            let mut r = Renderer::new(&device, &scene, SIDE, SIDE, settings)?;
            for (z, sign) in [
                (0.02, 1.),
                (0.02, -1.),
                (0.08, -1.),
                (0.16, -1.),
                (0.5, -1.),
                (0.5, 1.),
                (0.97, 1.),
            ] {
                r.camera = viewpoint(z, sign)?;
                let base = integral(&scene, r.camera, texel, 8);
                let fine = integral(&scene, r.camera, texel, 16);
                // A transmitted sample cannot carry gloss. Check the
                // zero blue channel separately and exactly in both modes.
                assert!(fine.is_finite() && base.is_finite());
                let denominator = fine.max(DVec3::splat(1.0e-12));
                let difference = ((base - fine) / denominator).abs().max_element();
                assert!(
                    difference < 0.002,
                    "integral unstable {texel:?} {z} {sign} {difference}"
                );
                for depth in [1, 2] {
                    r.settings.depth = depth;
                    r.cut();
                    for _ in 0..8 {
                        r.render(128, false, None)?;
                    }
                    let raw = r.capture()?;
                    assert_eq!(raw.rgb.len(), (SIDE * SIDE) as usize);
                    assert!(raw.rgb.iter().flatten().all(|v| v.is_finite() && *v >= 0.));
                    assert!(raw.counts[0] >= u64::from(SIDE * SIDE * 1024));
                    let sum = raw
                        .rgb
                        .into_iter()
                        .map(|p| Vec4::from(p).truncate().as_dvec3())
                        .sum::<DVec3>();
                    let actual = sum / f64::from(SIDE * SIDE);
                    if backlit {
                        assert_eq!(actual.z, 0.);
                    }
                    let err = ((actual - fine) / denominator).abs();
                    peak = peak.max(err);
                    assert!(
                        err.is_finite() && err.max_element() < 0.01,
                        "leaf={leaf} backlit={backlit} {texel:?} {z} {sign} depth={depth} {actual} vs {fine}, error {err}"
                    );
                }
            }
        }
        eprintln!("leaf {leaf} backlit {backlit}, 42 cases, maximum relative RGB error {peak}");
    }
    drop(device);
    assert_eq!(gpu::validation_errors(), 0);
    Ok(())
}
