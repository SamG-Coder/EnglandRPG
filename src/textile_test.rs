//! A flat piece of worn cloth lit by a rectangle. Direct sampling and the
//! path that finds the light by chance must both give the documented law.
//! The renderer uses the ordinary garment path, with no special test shader.
use crate::{
    gpu::{self, Gpu},
    motion::{Kind, Part, Track},
    nvidia::layers::Layer,
    renderer::{Renderer, Settings},
    scene::{Camera, Scene, Vertex},
};
use anyhow::Result;
use glam::{DVec3, Vec3, Vec4};
use std::f64::consts::PI;

const SIDE: u32 = 32;
const P: Vec3 = Vec3::Z;
const DYE: Vec3 = Vec3::new(0.03, 0.12, 0.45);

fn viewpoint(z: f32, sign: f32) -> Result<Camera> {
    let outward = Vec3::new(sign * (1. - z * z).sqrt(), 0., z);
    Camera::new(P + 0.25 * outward, P, 1.)
}

/// `lamp` scales the rectangle that lights the piece.
fn cloth(layer: Layer, rough: f32, lamp: f32) -> Result<Scene> {
    let clean = if layer == Layer::Leather {
        0.039
    } else {
        0.028
    };
    let mut vertices = Vec::new();
    for (x, y) in [(-1., -1.), (1., -1.), (1., 1.), (-1., 1.)] {
        vertices.push(Vertex {
            position: Vec4::new(x, y, 1., rough),
            color: DYE.extend(0.),
            normal: Vec3::Z.extend(clean),
            // One chart point. The thread pattern has no size here.
            uv: Vec4::new(0.5, 0.5, 0., 0.),
        });
    }
    let center = P + Vec3::new(-0.6, 0.12, 1.);
    let (u, v) = (1.1 * lamp * Vec3::X, -0.84 * lamp * Vec3::Y);
    let light = [center, u, v, Vec3::ONE].map(|a| a.extend(0.));
    for p in [
        center - u - v,
        center + u - v,
        center + u + v,
        center - u + v,
    ] {
        vertices.push(Vertex {
            position: p.extend(1.),
            color: Vec4::ONE,
            normal: (-Vec3::Z).extend(0.),
            uv: Vec4::new(0., 0., -1., 0.),
        });
    }
    let camera = viewpoint(0.5, 1.)?;
    let mut piece = Part::new("cloth", 0, 2, Kind::Static);
    piece.layer = Some(layer);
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
        parts: vec![piece, Part::new("emitter", 2, 2, Kind::Emitter)],
        wind: vec![0; 8],
        light,
        portal: None,
        fill: None,
        fires: Vec::new(),
        site: None,
        vertices,
        indices: vec![0, 1, 2, 0, 2, 3, 4, 5, 6, 4, 6, 7],
        // White, level and fully rough. The vertices carry the rest.
        maps: vec![1, 1, u32::MAX, 0xffff_8080, 0xff00_ff00],
    };
    scene.validate()?;
    Ok(scene)
}

fn smooth(a: f64, b: f64, x: f64) -> f64 {
    let t = ((x - a) / (b - a)).clamp(0., 1.);
    t * t * (3. - 2. * t)
}

/// Lambert cloth and a GGX coat seen through a thin layer of loose fibres.
/// The fibres scatter once, with a Henyey-Greenstein lobe about the ray.
struct Law {
    rho: DVec3,
    spec: f64,
    alpha2: f64,
    depth: f64,
}

impl Law {
    fn new(layer: Layer, rough: f32) -> Self {
        let r = f64::from(rough);
        let depth = match layer {
            Layer::Wool => 0.075 * smooth(0.68, 0.97, r),
            Layer::Linen => 0.014,
            _ => 1.0e-5,
        };
        Self {
            rho: DVec3::from(DYE),
            spec: if layer == Layer::Leather {
                0.039
            } else {
                0.028
            },
            alpha2: r.powi(4),
            depth,
        }
    }

    /// Reflected radiance per unit irradiance on the plane, both unit
    /// vectors pointing away from it.
    fn at(&self, o: DVec3, i: DVec3, coat: f64) -> DVec3 {
        let lambda = |z: f64| 0.5 * ((1. + self.alpha2 * (1. / (z * z) - 1.)).sqrt() - 1.);
        let nh = (i + o).normalize().z;
        let d = self.alpha2 / (PI * (1. + (self.alpha2 - 1.) * nh * nh).powi(2));
        let gloss = d / (4. * o.z * i.z * (1. + lambda(i.z) + lambda(o.z)));
        let below = self.rho * ((1. - coat) / PI) + DVec3::splat(coat * gloss);
        if self.depth < 0.001 {
            return below;
        }
        // The far side of an endless stack of such fibres has the colour
        // of the piece. Solve its reflectance for one fibre.
        let rest = (DVec3::ONE - self.rho) / (DVec3::ONE + 2. * self.rho);
        let fibre = DVec3::ONE - rest * rest;
        let g: f64 = 0.25;
        let onward = -o.dot(i);
        let phase = (1. - g * g) / (4. * PI * (1. + g * g - 2. * g * onward).powf(1.5));
        let crossed = (-self.depth * (1. / o.z + 1. / i.z)).exp();
        // One scattering anywhere in the layer, on the way in and out.
        let nap = (fibre + DVec3::splat(0.045)) * (phase * (1. - crossed) / (o.z + i.z));
        below * crossed + nap
    }
}

fn integral(scene: &Scene, cam: Camera, law: &Law, leather: bool, order: u32) -> DVec3 {
    let [center, u, v, _] = scene.light.map(|x| x.truncate().as_dvec3());
    let [eye, d, dx, dy] = cam.vectors(SIDE, SIDE).map(|x| x.truncate().as_dvec3());
    let grid = |size: u32| {
        let at = move |k| f64::from(2 * k + 1) / f64::from(size) - 1.;
        (0..size).flat_map(move |j| (0..size).map(move |i| (at(i), at(j))))
    };
    let rough = law.alpha2.powf(0.25);
    let steps = order * 8;
    let mut sum = DVec3::ZERO;
    for (x, y) in grid(order) {
        let o = -(d + x * dx + y * dy).normalize();
        let hit = eye + o * ((1. - eye.z) / o.z);
        // A finished hide shines more toward grazing view.
        let coat = if leather {
            let edge = law.spec.max(0.75 * (1. - rough)).min(0.5);
            law.spec + (edge - law.spec) * (1. - o.z).powi(5)
        } else {
            law.spec
        };
        for (h, j) in grid(steps) {
            let ray = center + u * h + v * j - hit;
            let i = ray.normalize();
            sum += law.at(o, i, coat) * (i.z * i.z / ray.length_squared());
        }
    }
    sum * (4. * u.cross(v).length() / f64::from(order * steps).powi(2))
}

#[test]
fn cloth_returns_no_more_than_it_receives() {
    // Integrate the law over every incoming direction. A white piece shows
    // any gain first. No garment comes near that white.
    for (layer, rough) in [(Layer::Wool, 0.97), (Layer::Wool, 0.8), (Layer::Linen, 0.8)] {
        let mut law = Law::new(layer, rough);
        for shade in [0.02, 0.2, 0.6, 1.0] {
            law.rho = DVec3::splat(shade);
            for z in [0.05, 0.2, 0.5, 0.8, 1.0_f64] {
                let o = DVec3::new((1. - z * z).sqrt(), 0., z);
                let (rows, columns) = (400, 64);
                let mut total = 0.;
                for a in 0..rows {
                    let c = ((f64::from(a) + 0.5) / f64::from(rows)).sqrt();
                    for b in 0..columns {
                        let turn = 2. * PI * (f64::from(b) + 0.5) / f64::from(columns);
                        let s = (1. - c * c).sqrt();
                        let i = DVec3::new(s * turn.cos(), s * turn.sin(), c);
                        total += law.at(o, i, law.spec).x;
                    }
                }
                total *= PI / f64::from(rows * columns);
                assert!(total <= 1., "{layer:?} {rough} {shade} {z} returns {total}");
            }
        }
    }
}

/// One unfiltered bounce of light, seen as it is.
fn direct() -> Result<Settings> {
    let line = ["cloth", "--view"].into_iter().map(str::to_string);
    Ok(Settings {
        dlss: crate::dlss::Mode::REFERENCE,
        depth: 1,
        seed: 1368,
        filter: false,
        exposure: 0.,
        curve: crate::renderer::Curve::Linear,
        power: 1.,
        micromap: Some(0),
        uniform: true,
        nee: 1,
        coverage: 0,
        sky_coverage: 0,
        mesh_cache_mib: 0,
        bounce_nee: 1,
        temporal: false,
        debug_view: 0,
        ..crate::Options::parse(line)?.settings
    })
}

#[test]
#[ignore = "requires Vulkan ray queries and validation"]
fn fabric_material_gpu() -> Result<()> {
    let device = Gpu::new(None, true, "")?;
    let settings = direct()?;
    let mut peak = DVec3::ZERO;
    for (layer, rough) in [
        (Layer::Linen, 0.76),
        (Layer::Wool, 0.95),
        (Layer::Wool, 0.72),
        (Layer::Leather, 0.55),
    ] {
        let scene = cloth(layer, rough, 1.)?;
        let law = Law::new(layer, rough);
        let mut r = Renderer::new(&device, &scene, SIDE, SIDE, settings)?;
        for (z, sign) in [(0.1, 1.), (0.1, -1.), (0.3, -1.), (0.6, 1.), (0.97, 1.)] {
            r.camera = viewpoint(z, sign)?;
            let leather = layer == Layer::Leather;
            let base = integral(&scene, r.camera, &law, leather, 8);
            let fine = integral(&scene, r.camera, &law, leather, 16);
            let difference = ((base - fine) / fine).abs().max_element();
            assert!(difference < 0.002, "integral unstable {layer:?} {z}");
            for depth in [1, 2] {
                r.settings.depth = depth;
                r.cut();
                for _ in 0..8 {
                    r.render(128, false, None)?;
                }
                let raw = r.capture()?;
                let sum = raw
                    .rgb
                    .into_iter()
                    .map(|p| Vec4::from(p).truncate().as_dvec3())
                    .sum::<DVec3>();
                let actual = sum / f64::from(SIDE * SIDE);
                let error = ((actual - fine) / fine).abs();
                peak = peak.max(error);
                assert!(
                    error.is_finite() && error.max_element() < 0.012,
                    "{layer:?} {rough} {z} {sign} depth {depth}: {actual} vs {fine}"
                );
            }
        }
    }
    eprintln!("40 cloth cases, maximum relative RGB error {peak}");
    drop(device);
    assert_eq!(gpu::validation_errors(), 0);
    Ok(())
}

/// Tilt each of eight by eight small patches of the piece at random.
fn grained(mut scene: Scene) -> Scene {
    let patch = |k: u32| {
        let tilt = |salt: u32| {
            let h = (k + salt).wrapping_mul(0x9e37_79b9);
            let h = (h ^ (h >> 15)).wrapping_mul(0x2c1b_3c6d);
            108 + (h ^ (h >> 13)) % 41
        };
        0xffff_0000 | (tilt(977) << 8) | tilt(0)
    };
    scene.maps = vec![8, 8];
    scene.maps.extend([u32::MAX; 64]);
    scene.maps.extend((0..64).map(patch));
    scene.maps.extend([0xff00_ff00; 64]);
    for v in &mut scene.vertices[..4] {
        // The camera sees 4.4 mm of a repeat of 1.5 mm.
        let at = v.position / 0.0015;
        v.uv = Vec4::new(at.x, at.y, 0., 0.);
        v.color = Vec3::splat(0.12).extend(0.);
    }
    scene
}

/// Each pixel against the mean of the picture.
fn contrast(luma: impl Iterator<Item = f64>) -> (f64, Vec<f64>) {
    let luma: Vec<_> = luma.collect();
    let mean = luma.iter().sum::<f64>() / luma.len() as f64;
    (mean, luma.iter().map(|y| y / mean - 1.).collect())
}

#[test]
#[ignore = "requires Vulkan ray queries and validation"]
fn grain_survives_the_filter_gpu() -> Result<()> {
    let weigh = |c: [f64; 3]| 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
    let device = Gpu::new(None, true, "")?;
    let scene = grained(cloth(Layer::Leather, 0.58, 0.25)?);
    let still = Settings {
        exposure: 5.,
        ..direct()?
    };
    let mut long = Renderer::new(&device, &scene, 96, 96, still)?;
    long.camera = viewpoint(0.6, 1.)?;
    for _ in 0..16 {
        long.render(128, false, None)?;
    }
    let raw = long.capture()?.rgb;
    let (light, truth) = contrast(
        raw.iter()
            .map(|p| 32. * weigh([p[0], p[1], p[2]].map(f64::from))),
    );
    drop(long);
    let live = Settings {
        filter: true,
        temporal: true,
        ..still
    };
    let mut live = Renderer::new(&device, &scene, 96, 96, live)?;
    live.camera = viewpoint(0.6, 1.)?;
    let linear = |b: u8| {
        let c = f64::from(b) / 255.;
        if c <= 0.04045 {
            c / 12.92
        } else {
            ((c + 0.055) / 1.055).powf(2.4)
        }
    };
    // Each frame sees the grain from another place inside its pixels. DLSS
    // joins them, and so does this mean.
    let mut shown = vec![0.; 96 * 96];
    for frame in 0..64 {
        live.samples = 0;
        live.render(1, true, None)?;
        if frame >= 48 {
            for (sum, p) in shown.iter_mut().zip(live.capture()?.pixels) {
                *sum += weigh([p[0], p[1], p[2]].map(linear)) / 16.;
            }
        }
    }
    let (seen, relief) = contrast(shown.into_iter());
    let dot = |a: &[f64], b: &[f64]| a.iter().zip(b).map(|(x, y)| x * y).sum::<f64>();
    let kept = (dot(&relief, &relief) / dot(&truth, &truth)).sqrt();
    let alike = dot(&relief, &truth) / (dot(&relief, &relief) * dot(&truth, &truth)).sqrt();
    eprintln!(
        "light {:.3}, relief kept {kept:.3}, agreement {alike:.3}",
        seen / light
    );
    assert!((seen / light - 1.).abs() < 0.04);
    assert!((0.8..1.2).contains(&kept) && alike > 0.9);
    drop(live);
    drop(device);
    assert_eq!(gpu::validation_errors(), 0);
    Ok(())
}
