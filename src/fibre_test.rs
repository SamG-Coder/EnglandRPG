//! Light in one strand. The model in `fibre.glsl` is written out here a second
//! time and integrated on its own. One test holds it to the energy it receives.
//! The other compares it with rendered film, both for the connection to a lamp
//! and for paths that find the lamp by themselves.
//!
//! The film shows one long facet with the layout of a tube, so the direction
//! of the shaft and its radius come from the same three corners as in a groom.
//! Then it shows a whole tube as the round thread that a card makes of it.
use crate::{
    gpu::{self, Gpu},
    motion::{Kind, Part, Track},
    nvidia::layers::Layer,
    renderer::{Curve, Renderer, Settings},
    scene::{
        Camera, Scene, Vertex,
        hair::{RING, gather, groom},
    },
};
use anyhow::Result;
use glam::{DVec3, Vec3, Vec4};
use std::{f64::consts::PI, sync::Arc};

const SIDE: u32 = 32;
const P: Vec3 = Vec3::Z;
/// How far the corners of the whole tube lie from its axis, and the thread
/// that is as wide. A path begins behind the shaft it crosses, so the shaft
/// has to be thin against its distance from the lamp.
const TUBE: f32 = 0.024;
const THREAD: f32 = 0.827 * TUBE;

struct Fibre {
    axis: DVec3,
    rho: DVec3,
    body: f64,
    spec: f64,
    width: f64,
    through: f64,
    tilt: f64,
    glow: f64,
}

impl Fibre {
    /// The tuned constants come from the shader, so tuning keeps the tests.
    fn new(axis: DVec3, pigment: DVec3, spec: f64, roughness: f64) -> Self {
        let constant = |name: &str| -> f64 {
            let text = include_str!("../shaders/fibre.glsl");
            let (_, rest) = text.split_once(&format!("float {name}=")).unwrap();
            rest.split_once(';').unwrap().0.parse().unwrap()
        };
        Self {
            axis,
            rho: (pigment * constant("FIBRE_BODY")).min(DVec3::splat(0.9)),
            spec: spec * constant("FIBRE_SHEEN"),
            body: 1. - spec,
            width: (roughness * roughness).max(0.04),
            through: constant("FIBRE_THROUGH"),
            tilt: constant("SCALE_TILT"),
            glow: constant("FIBRE_GLOW"),
        }
    }

    /// Light returned for one direction, times the projected cosine, and the
    /// density with which a path chooses that direction.
    fn response(&self, o: DVec3, i: DVec3, lamp: bool) -> (DVec3, f64) {
        let ridge = |x: f64, w: f64| (-0.5 * (x / w).powi(2)).exp() / ((2. * PI).sqrt() * w);
        let [si, so] = [i, o].map(|v| self.axis.dot(v));
        let [ci, co] = [si, so].map(|s| (1. - s * s).max(1.0e-6).sqrt());
        let turn = ((o.dot(i) - si * so) / (ci * co)).clamp(-1., 1.);
        let half = (0.5 + 0.5 * turn).sqrt();
        let lean = (0.5 + 0.5 * (ci * co + si * so)).sqrt().max(0.25);
        let wrap = 0.25 + PI / 8. * turn * (1. - 2. * self.through) + 0.1427 * turn * turn;
        let density = ci * wrap / PI;
        let v = 1. - (0.5 + 0.5 * o.dot(i)).clamp(0., 1.).sqrt();
        let white = ridge(si + so + 2. * self.tilt * half * co, self.width)
            * 0.25
            * half
            * self.spec
            * (1. + 9. * v.powi(5));
        let mut inner = DVec3::splat(
            ridge(si + so - 4. * self.tilt, 2. * self.width) * 0.065 * (17. * turn - 16.78).exp(),
        );
        if lamp {
            inner += (DVec3::ONE - self.rho * self.rho)
                * ridge(si + so - self.tilt, self.width)
                * self.glow
                * (-3.65 * turn - 3.98).exp();
        }
        let gloss = (DVec3::splat(white) + inner * self.rho.powf(0.8 / lean)) * ci / lean;
        (self.rho * self.body * density + gloss, density)
    }
}

/// Sum over the sphere in heights along the shaft and turns around it.
fn sphere(mut f: impl FnMut(DVec3) -> DVec3) -> DVec3 {
    let (rows, columns) = (400, 360);
    let mut sum = DVec3::ZERO;
    for r in 0..rows {
        let z = 2. * (f64::from(r) + 0.5) / f64::from(rows) - 1.;
        let ring = (1. - z * z).sqrt();
        for c in 0..columns {
            let (s, k) = (2. * PI * (f64::from(c) + 0.5) / f64::from(columns)).sin_cos();
            sum += f(DVec3::new(ring * k, ring * s, z));
        }
    }
    sum * (4. * PI / f64::from(rows * columns))
}

#[test]
fn a_strand_returns_no_more_light_than_it_receives() {
    // The dark sides, the brown curls and hair without any pigment.
    let pigments = [
        DVec3::new(0.10, 0.06, 0.035),
        DVec3::new(0.22, 0.14, 0.08),
        DVec3::ONE,
    ];
    for pigment in pigments {
        let fibre = Fibre::new(DVec3::Z, pigment, 0.036, 0.3);
        for lean in [0., 0.35, 0.7, 0.95] {
            let o = DVec3::new((1f64 - lean * lean).sqrt(), 0., lean);
            let mut last = DVec3::ZERO;
            for lamp in [false, true] {
                let kept = sphere(|i| fibre.response(o, i, lamp).0);
                assert!(kept.max_element() < 1., "{pigment} at {lean}: {kept}");
                assert!(kept.cmpge(last).all());
                last = kept;
            }
            let density = sphere(|i| DVec3::splat(fibre.response(o, i, false).1));
            assert!((density.x - 1.).abs() < 0.015, "density {}", density.x);
        }
    }
}

/// One long facet of a tube in the plane at one metre. Its first and last
/// corners run along the shaft. The narrow edge gives the radius.
fn facet(axis: Vec3) -> Vec<Vec3> {
    let across = axis.cross(Vec3::Z);
    let first = P - axis - 0.025 * across;
    vec![first, first + 0.1 * across, first + 2. * axis]
}

/// Two rings of a tube. The thread through them touches the same plane.
fn tube(axis: Vec3) -> Vec<Vec3> {
    let across = axis.cross(Vec3::Z);
    let corner = |k: usize| {
        let (up, out) = (std::f32::consts::TAU / 3. * k as f32).sin_cos();
        let end = if k < RING { -axis } else { axis };
        P - THREAD * Vec3::Z + end + TUBE * (out * across + up * Vec3::Z)
    };
    (0..2 * RING).map(corner).collect()
}

fn strand(
    corners: Vec<Vec3>,
    pigment: Vec3,
    roughness: f32,
    spec: f32,
    side: f32,
) -> Result<Scene> {
    let count = corners.len() as u32;
    let mut vertices: Vec<_> = corners
        .into_iter()
        .map(|p| Vertex {
            position: p.extend(roughness),
            color: pigment.extend(0.),
            normal: Vec3::Z.extend(spec),
            uv: Vec4::new(0., 0., -1., 0.),
        })
        .collect();
    let camera = viewpoint(0.5, 0.25)?;
    let (centre, u, v) = panel(side);
    let light = [centre, u, v, Vec3::ONE].map(|x| x.extend(0.));
    for p in [
        centre - u - v,
        centre + u - v,
        centre + u + v,
        centre - u + v,
    ] {
        vertices.push(Vertex {
            position: p.extend(1.),
            color: Vec4::ONE,
            normal: (-side * Vec3::Z).extend(0.),
            uv: Vec4::new(0., 0., -1., 0.),
        });
    }
    let mut indices = if count == 3 {
        vec![0, 1, 2]
    } else {
        groom(0, &[2])
    };
    let faces = indices.len() / 3;
    indices.extend([0, 1, 2, 0, 2, 3].map(|k| count + k));
    let mut hair = Part::new("strand", 0, faces, Kind::Static);
    hair.layer = Some(Layer::Hair);
    let mut scene = Scene {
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
        parts: vec![hair, Part::new("emitter", faces, 2, Kind::Emitter)],
        wind: vec![],
        light,
        vertices,
        indices,
        maps: vec![0],
        portal: None,
        fill: None,
        fires: Vec::new(),
        site: None,
    };
    gather(&mut scene);
    scene.validate()?;
    Ok(scene)
}

/// A negative distance looks from the other side.
fn viewpoint(z: f32, away: f32) -> Result<Camera> {
    let across = away.signum() * (1. - z * z).sqrt();
    Camera::new(P + away.abs() * Vec3::new(across, 0., z), P, 1.)
}

/// The panel stands in front of the facet or, for a negative side, behind it.
fn panel(side: f32) -> (Vec3, Vec3, Vec3) {
    let centre = P + Vec3::new(-0.35, 0.22, side);
    (centre, 0.9 * Vec3::X, -0.7 * side * Vec3::Y)
}

/// Direct light as the film should show it. With `paths` the connection and
/// the scattered path share the work by the engine's own rule. A path carries
/// no light straight through the shaft, so that share is a little smaller.
/// An averaged still shades a strand by its mean. Only the live camera draws
/// it round, with a factor that averages to one over the width.
fn expected(
    fibre: &Fibre,
    cam: Camera,
    side: f32,
    paths: bool,
    meet: &dyn Fn(DVec3, DVec3) -> DVec3,
) -> DVec3 {
    let (centre, u, v) = panel(side);
    let [centre, u, v] = [centre, u, v].map(|x| x.as_dvec3());
    let [eye, d, dx, dy] = cam.vectors(SIDE, SIDE).map(|x| x.truncate().as_dvec3());
    let area = 4. * u.cross(v).length();
    let mut sum = DVec3::ZERO;
    let (film, steps) = (4, 200);
    let at = |k: u32, n: u32| 2. * (f64::from(k) + 0.5) / f64::from(n) - 1.;
    for (x, y) in (0..film * film).map(|k| (at(k % film, film), at(k / film, film))) {
        let o = -(d + x * dx + y * dy).normalize();
        let hit = meet(eye, -o);
        for (a, b) in (0..steps * steps).map(|k| (at(k % steps, steps), at(k / steps, steps))) {
            let to = centre + a * u + b * v - hit;
            let r2 = to.length_squared();
            let i = to / r2.sqrt();
            let connect = r2 / (area * i.z.abs());
            let (lamp, density) = fibre.response(o, i, true);
            let share = if paths {
                1. / (1. + (density / connect).powi(2))
            } else {
                1.
            };
            let path = fibre.response(o, i, false).0;
            sum += (lamp * share + path * (1. - share)) / connect;
        }
    }
    sum / f64::from(film * film * steps * steps)
}

fn measure(r: &mut Renderer, depth: u32) -> Result<DVec3> {
    r.settings.depth = depth;
    r.cut();
    for _ in 0..8 {
        r.render(128, false, None)?;
    }
    let raw = r.capture()?;
    assert!(raw.rgb.iter().flatten().all(|v| v.is_finite() && *v >= 0.));
    let sum: DVec3 = raw
        .rgb
        .into_iter()
        .map(|p| Vec4::from(p).truncate().as_dvec3())
        .sum();
    Ok(sum / f64::from(SIDE * SIDE))
}

#[test]
#[ignore = "requires Vulkan ray queries and validation"]
fn strand_light_gpu() -> Result<()> {
    let device = Gpu::new(None, true, "")?;
    light_on(&device, false)?;
    if device.swept {
        light_on(&device, true)?;
    } else {
        eprintln!("this card has no round threads");
    }
    drop(device);
    assert_eq!(gpu::validation_errors(), 0);
    Ok(())
}

fn light_on(device: &Arc<Gpu>, threads: bool) -> Result<()> {
    let settings = Settings {
        dlss: crate::dlss::Mode::REFERENCE,
        depth: 1,
        seed: 9831,
        filter: false,
        bgra: false,
        exposure: 0.,
        curve: Curve::Linear,
        power: 1.,
        rebuild: false,
        regroup: true,
        join: true,
        threads,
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
    // Without blue pigment that channel holds the white reflection alone.
    let pigment = Vec3::new(0.42, 0.19, 0.);
    let (spec, roughness) = (0.036, 0.42);
    // Seen from low down, the edge of the round one is close to the middle.
    let away = if threads { 0.05 } else { 0.25 };
    let mut peak = DVec3::ZERO;
    for (angle, side) in [(0f32, 1.), (0.6, 1.), (-1.1, 1.), (0.3, -1.)] {
        let axis = Vec3::new(angle.sin(), angle.cos(), 0.);
        let corners = if threads { tube(axis) } else { facet(axis) };
        let scene = strand(corners, pigment, roughness, spec, side)?;
        assert_eq!(scene.hair.is_some(), threads);
        let flat = |v: DVec3| v - axis.as_dvec3() * axis.as_dvec3().dot(v);
        let meet = |eye: DVec3, d: DVec3| {
            let (w, v) = (
                flat(eye - P.as_dvec3() + f64::from(THREAD) * DVec3::Z),
                flat(d),
            );
            let (b, a) = (w.dot(v), v.length_squared());
            let past = b * b - a * (w.length_squared() - f64::from(THREAD).powi(2));
            let far = if threads {
                (-b - past.sqrt()) / a
            } else {
                (1. - eye.z) / d.z
            };
            eye + far * d
        };
        let fibre = Fibre::new(
            axis.as_dvec3(),
            pigment.as_dvec3(),
            f64::from(spec),
            f64::from(roughness),
        );
        let mut r = Renderer::new(device, &scene, SIDE, SIDE, settings)?;
        for (z, sign) in [(0.25, 1.), (0.5, -1.), (0.8, 1.), (0.96, -1.)] {
            r.camera = viewpoint(z, sign * away)?;
            for depth in [1, 2] {
                let actual = measure(&mut r, depth)?;
                let wanted = expected(&fibre, r.camera, side, depth == 2, &meet);
                let error = ((actual - wanted) / wanted).abs();
                assert!(
                    error.is_finite() && error.max_element() < 0.02,
                    "angle {angle}, side {side}, z {z}, depth {depth}: {actual} vs {wanted}"
                );
                peak = peak.max(error);
            }
        }
    }
    eprintln!("threads {threads}, 32 cases, largest relative error {peak}");
    Ok(())
}
