use super::{Driver, drivers};
use crate::{
    accel::{COMPUTE, World},
    gpu::{self, Buffer, Gpu, Queue, Usage},
    motion::Kind,
    scene::{Scene, Vertex},
};
use anyhow::Result;
use ash::vk::{AccessFlags as Access, PipelineStageFlags as Stage};
use glam::{DMat3, DVec3, Mat4, Vec4};
use std::path::Path;

fn elder() -> Result<Scene> {
    Scene::load(Path::new("fixtures/elder/V01.treegen"))
}

#[test]
fn blade_bindings() -> Result<()> {
    let mut s = elder()?;
    let rig = drivers(&s)?;
    // The full pack includes unreferenced wood points. Each referenced
    // vertex receives exactly one driver, even on shared triangle edges.
    let mut ids = Vec::new();
    for part in s.parts.iter().filter(|p| p.kind == Kind::Foliage) {
        ids.extend_from_slice(super::super::triangles(&s, part));
    }
    ids.sort_unstable();
    ids.dedup();
    assert!(ids.iter().copied().eq(rig.iter().map(|v| v.vertex)));
    let leaves: Vec<_> = rig.iter().filter(|v| v.wind >> 24 != 0).collect();
    assert_eq!(leaves.len(), 155_530);
    assert_eq!(leaves.iter().filter(|v| v.wind & 255 == 0).count(), 36_735);
    assert_eq!(leaves.iter().filter(|v| v.wind & 255 == 2).count(), 175 * 7);
    let mut compound = 0;
    for blade in leaves.chunk_by(|a, b| a.wind >> 8 == b.wind >> 8) {
        // Refined shoots contain disconnected islands. Their leaflets and
        // rachis must rotate together, even at nonzero attachment weights.
        assert!(matches!(blade.len(), 9 | 259));
        compound += usize::from(blade.len() == 259);
        let first = blade[0];
        assert!(first.hinge.is_normalized());
        assert!(
            blade
                .iter()
                .all(|v| v.hinge == first.hinge && v.pivot == first.pivot)
        );
        if blade.len() == 9 {
            // Central column in one of the two image tiles. The basal
            // corners are rolled upwards, so their mean misses the stem.
            let point = |w: u32| {
                blade
                    .iter()
                    .find(|v| {
                        let u = s.vertices[v.vertex as usize].uv.x;
                        v.wind & 255 == w && (2. * u).fract() == 0.5
                    })
                    .unwrap()
                    .rest
            };
            assert_eq!(first.pivot, point(0));
            assert!(first.hinge.dot((point(255) - point(0)).normalize()).abs() < 1e-4);
        } else {
            let ring: Vec<_> = blade.iter().filter(|v| v.wind & 255 == 2).collect();
            assert_eq!(ring.len(), 7);
            assert_eq!(ring[0].rest, ring[6].rest);
            for i in 0..3 {
                let centre = (ring[i].rest + ring[i + 3].rest) * 0.5;
                assert!(first.pivot.abs_diff_eq(centre, 1e-6));
            }
        }
    }
    assert_eq!(compound, 175);
    // No inconsistent phase or span on a connected blade. A static BLAS
    // sharing one of these vertices would retain stale bounds.
    let first = leaves[0].vertex as usize;
    s.wind[first] ^= 1 << 8;
    assert!(drivers(&s).is_err());
    s.wind[first] ^= 1 << 8;
    let fixed = s.parts.iter().find(|p| p.kind == Kind::Static).unwrap();
    s.indices[fixed.first as usize * 3] = first as u32;
    assert!(drivers(&s).is_err());
    Ok(())
}

fn sample(
    world: &mut World,
    q: &mut Queue,
    vertices: &Buffer,
    previous: &Buffer,
    transforms: &[Mat4],
    times: [f32; 2],
    rebuild: bool,
) -> Result<(Vec<Vertex>, Vec<Vec4>)> {
    let cmd = q.begin()?;
    world.update(q, cmd, transforms, times[0], times[1], rebuild)?;
    q.barrier(
        COMPUTE | Stage::TRANSFER,
        Stage::TRANSFER,
        Access::SHADER_WRITE | Access::TRANSFER_WRITE,
        Access::TRANSFER_READ,
    );
    world.vertices.copy_to(cmd, vertices);
    world.previous_positions().copy_to(cmd, previous);
    q.barrier(
        Stage::TRANSFER,
        Stage::HOST,
        Access::TRANSFER_WRITE,
        Access::HOST_READ,
    );
    q.stamp();
    q.finish(None)?;
    Ok((vertices.read()?, previous.read()?))
}

fn check_previous(rig: &[Driver], current: &[Vertex], old: &[Vec4]) {
    for v in rig {
        let i = v.vertex as usize;
        assert!(
            current[i]
                .position
                .truncate()
                .abs_diff_eq(old[i].truncate(), 1e-5),
            "wrong previous position at vertex {i}"
        );
    }
}

fn branch(p: DVec3, height: f64, t: f64) -> DVec3 {
    let u = (t / 0.28).clamp(0., 1.);
    let ramp = u * u * (3. - 2. * u);
    let h = (p.z / height).clamp(0., 1.);
    let wave = 0.29
        + 0.68 * (1.72 * t + p.dot(DVec3::new(0.35, -0.22, 0.06))).sin()
        + 0.31 * (2.45 * t + p.dot(DVec3::new(-0.15, 0.17, 0.91))).sin();
    p + DVec3::new(0.96, -0.28, 0.) * (h * h * wave * (0.024 * height).min(0.14) * ramp)
}

// Independent double-precision reference. Recover the deformation gradient
// by finite differences, then its polar rotation by Newton iteration.
fn check_leaves(rig: &[Driver], live: &[Vertex], height: f64, t: f64) {
    let at = |p| branch(p, height, t);
    for blade in rig.chunk_by(|a, b| a.wind >> 8 == b.wind >> 8) {
        let v = blade[0];
        if v.wind >> 24 == 0 {
            continue;
        }
        let base = v.pivot.as_dvec3();
        let derivative = |d: DVec3| (at(base + d * 1e-5) - at(base - d * 1e-5)) / 2e-5;
        let mut r = DMat3::from_cols(
            derivative(DVec3::X),
            derivative(DVec3::Y),
            derivative(DVec3::Z),
        );
        for _ in 0..4 {
            r = (r + r.inverse().transpose()) * 0.5;
        }
        let flex = f64::from((v.wind >> 16) & 255) / 255.;
        let phase = f64::from((v.wind >> 8) & 255) * std::f64::consts::TAU / 255.;
        let x = (8. + 7. * flex) * t;
        let u = (t / 0.28).clamp(0., 1.);
        let wave = (x + phase).sin() + 0.31 * (1.71 * x + 2.71 * phase).sin();
        let angle = (0.042 + 0.065 * flex) * wave * u * u * (3. - 2. * u);
        let rotation = r * DMat3::from_axis_angle(v.hinge.as_dvec3().normalize(), angle);
        let moved = at(base);
        for v in blade {
            let p = moved + rotation * (v.rest.as_dvec3() - base);
            let n = rotation * v.normal.as_dvec3().normalize();
            let a = live[v.vertex as usize];
            assert!(a.position.truncate().abs_diff_eq(p.as_vec3(), 1e-5));
            assert!(a.normal.truncate().abs_diff_eq(n.as_vec3(), 1e-4));
        }
    }
}

#[derive(Default)]
struct Distortion {
    mean: f64,
    peak: f32,
    stretch: f32,
    area: f64,
    displacement: f32,
}

impl Distortion {
    // Measure all three edges per triangle, including the interior edges
    // shared between triangles. Compare against bind pose, never a prior
    // frame, so small per-step errors cannot hide cumulative drift.
    fn measure(&mut self, indices: &[u32], rest: &[Vertex], live: &[Vertex], t: f32) {
        let mut rest_area = 0.;
        let mut live_area = 0.;
        let mut sum = 0.;
        for (i, tri) in indices.chunks_exact(3).enumerate() {
            let ids = [tri[0] as usize, tri[1] as usize, tri[2] as usize];
            let a = ids.map(|id| rest[id].position.truncate());
            let b = ids.map(|id| live[id].position.truncate());
            let n0 = (a[1] - a[0]).cross(a[2] - a[0]);
            let n1 = (b[1] - b[0]).cross(b[2] - b[0]);
            assert!(
                n0.dot(n1) > 0.,
                "invalid or folded leaf triangle {i} at {t} s"
            );
            rest_area += f64::from(n0.length());
            live_area += f64::from(n1.length());
            for j in 0..3 {
                let k = (j + 1) % 3;
                let length = a[j].distance(a[k]);
                let delta = (b[j].distance(b[k]) - length).abs();
                self.stretch = self.stretch.max(delta);
                self.peak = self.peak.max(delta / length);
                self.displacement = self.displacement.max(b[j].distance(a[j]));
                sum += f64::from(delta / length);
            }
        }
        self.area = self.area.max((live_area / rest_area - 1.).abs());
        self.mean += sum / indices.len() as f64;
    }
}

#[test]
#[ignore = "requires Vulkan ray queries and synchronization validation"]
fn wind_gpu() -> Result<()> {
    let s = elder()?;
    let rig = drivers(&s)?;
    let g = Gpu::new(None, true, "")?;
    let mut q = Queue::new(&g)?;
    let mut world = World::upload(&g, &mut q, &s)?;
    let transforms = vec![Mat4::IDENTITY; s.parts.len()];
    let readback = |stride: u64| {
        Buffer::new(
            &g,
            stride * s.vertices.len() as u64,
            Usage::TRANSFER_DST,
            true,
        )
    };
    let vertices = readback(size_of::<Vertex>() as u64)?;
    let previous = readback(16)?;
    let mut frame = |now, old, rebuild| {
        sample(
            &mut world,
            &mut q,
            &vertices,
            &previous,
            &transforms,
            [now, old],
            rebuild,
        )
    };

    let (rest, prev) = frame(0., 0., false)?;
    check_previous(&rig, &s.vertices, &prev);
    assert!(bytemuck::cast_slice::<_, u8>(&rest) == bytemuck::cast_slice::<_, u8>(&s.vertices));
    let (a, prev) = frame(0.72, 0., false)?;
    check_previous(&rig, &rest, &prev);
    let height = f64::from(rig.iter().map(|v| v.rest.z).fold(0f32, f32::max));
    check_leaves(&rig, &a, height, 0.72);
    let mut peak = 0f32;
    let mut tip_change = 0f32;
    let mut ring_change = 0f32;
    for v in &rig {
        let i = v.vertex as usize;
        let p = a[i].position.truncate();
        assert!(p.is_finite() && a[i].normal.truncate().is_normalized());
        assert_eq!(a[i].position.w, rest[i].position.w);
        assert_eq!(a[i].normal.w, rest[i].normal.w);
        assert_eq!(a[i].color, rest[i].color);
        assert_eq!(a[i].uv, rest[i].uv);
        peak = peak.max(p.distance(v.rest));
        // Every petiole centre must follow the wood at the same point.
        let wood = branch(v.rest.as_dvec3(), height, 0.72).as_vec3();
        if v.wind >> 24 == 0 || v.pivot == v.rest {
            assert!(p.abs_diff_eq(wood, 1e-5), "detached root {i}");
        } else if v.wind & 255 == 2 {
            ring_change = ring_change.max(p.distance(wood));
        } else if v.wind & 255 == 255 {
            tip_change = tip_change.max(p.distance(wood));
        }
    }
    assert!((0.10..0.12).contains(&peak) && (0.030..0.040).contains(&tip_change));
    assert!(ring_change < 0.0004);
    println!("Peak elder displacement {peak:.6} m, peak flutter at tips {tip_change:.6} m");
    println!("Peak flutter at the detailed attachment rings {ring_change:.6} m");
    let (b, prev) = frame(1.46, 0.72, false)?;
    check_previous(&rig, &a, &prev);
    let (_, prev) = frame(1.46, 1.46, false)?;
    check_previous(&rig, &b, &prev);
    let (rewound, prev) = frame(0., 1.46, false)?;
    check_previous(&rig, &b, &prev);
    assert!(bytemuck::cast_slice::<_, u8>(&rewound) == bytemuck::cast_slice::<_, u8>(&rest));
    // Deliberately seek past 0.72 seconds. The required history is pose A.
    let (rebuilt, prev) = frame(1.46, 0.72, true)?;
    check_previous(&rig, &a, &prev);
    assert!(bytemuck::cast_slice::<_, u8>(&rebuilt) == bytemuck::cast_slice::<_, u8>(&b));

    // Sweep the whole authored wind interval, including the gust onset.
    const FRAMES: u32 = 120;
    let leaf = s.parts.iter().find(|p| p.name == "leaf").unwrap();
    let indices = super::super::triangles(&s, leaf);
    let mut stats = Distortion::default();
    let mut step = 0f32;
    let (mut last_t, mut last) = (1.46, rebuilt);
    for i in 0..FRAMES {
        let t = 4. * i as f32 / (FRAMES - 1) as f32;
        let (live, prev) = frame(t, last_t, false)?;
        check_previous(&rig, &last, &prev);
        if i > 0 {
            for v in &rig {
                let id = v.vertex as usize;
                step = step.max(live[id].position.distance(last[id].position));
            }
        }
        check_leaves(&rig, &live, height, f64::from(t));
        stats.measure(indices, &rest, &live, t);
        (last_t, last) = (t, live);
    }
    let mean = stats.mean / f64::from(FRAMES);
    println!(
        "{FRAMES} GPU poses, {} leaf triangles per pose. Edge strain {:.6}% mean, {:.6}% peak. \
        Peak edge change {:.6} mm, area change {:.7}%, displacement {:.6} m, step {step:.6} m",
        indices.len() / 3,
        100. * mean,
        100. * stats.peak,
        1000. * stats.stretch,
        100. * stats.area,
        stats.displacement
    );
    // Rigid shoots keep lengths to within a few float ulps at tree scale.
    // The smallest detailed edges are fractions of a millimetre long.
    assert!(mean < 5e-5 && stats.peak < 0.01 && stats.stretch < 2e-6);
    assert!(stats.area < 2e-5 && (0.13..0.15).contains(&stats.displacement));
    assert!((0.018..0.030).contains(&step));
    drop(world);
    drop(q);
    drop(vertices);
    drop(previous);
    drop(g);
    assert_eq!(gpu::validation_errors(), 0);
    Ok(())
}
