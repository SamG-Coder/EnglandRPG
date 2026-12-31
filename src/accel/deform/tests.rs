use super::{Driver, drivers};
use crate::{
    accel::{COMPUTE, Kinds, UploadOptions, World},
    gpu::{self, Buffer, Gpu, Queue, Usage},
    motion::Kind,
    scene::{Scene, Vertex},
};
use anyhow::Result;
use ash::vk::{AccessFlags as Access, PipelineStageFlags as Stage};
use glam::{DMat3, DVec3, Vec4};
use std::{collections::BTreeMap, path::Path};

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
    let mut seams = BTreeMap::new();
    let mut nearby = 0;
    for v in rig.iter().filter(|v| v.wind >> 24 == 0) {
        let same = seams
            .entry(super::WoodOrigins::key(v.rest))
            .or_insert(v.pivot);
        assert_eq!(*same, v.pivot);
        assert!(v.rest.distance(v.pivot) <= 0.00008);
        if v.rest.z == 0. {
            assert_eq!(v.rest, v.pivot);
        }
        nearby += usize::from(v.rest != v.pivot);
    }
    assert_eq!(nearby, 251);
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

#[test]
fn every_vertex_finds_the_hinge_of_its_shoot() -> Result<()> {
    let tree = elder()?;
    let rig = drivers(&tree)?;
    let (bound, hinges) = super::bind(&rig)?;
    let bits = |v: Vec4| v.to_array().map(f32::to_bits);
    let mut borrowed = 0;
    for (v, b) in rig.iter().zip(&bound) {
        assert!((b.rest, b.normal, b.vertex) == (v.rest, v.normal, v.vertex));
        let leaf = v.wind >> 24 != 0;
        assert_eq!(b.hinge & super::WOOD == 0, leaf);
        let hinge = hinges[(b.hinge & (super::FREE - 1)) as usize];
        let pivot = if b.hinge & super::FREE != 0 {
            b.rest
        } else {
            borrowed += u32::from(!leaf);
            hinge.pivot
        };
        assert_eq!(bits(pivot.extend(0.)), bits(v.pivot.extend(0.)));
        if leaf {
            assert_eq!(
                bits(hinge.axis.extend(hinge.phase)),
                bits(v.hinge.extend(v.phase))
            );
            assert_eq!(hinge.flex, v.flex);
        }
    }
    // 12,245 regular blades, 175 detailed shoots and some tiny caps.
    println!(
        "{} hinges for {} vertices, {borrowed} caps",
        hinges.len(),
        rig.len()
    );
    assert!((12_420..14_000).contains(&hinges.len()) && borrowed < 1000);
    Ok(())
}

#[allow(clippy::too_many_arguments)]
fn sample(
    kinds: &Kinds,
    world: &mut World,
    q: &mut Queue,
    corners: &Buffer,
    previous: &Buffer,
    pose: &mut crate::motion::Pose,
    times: [f32; 2],
    rebuild: bool,
) -> Result<(Vec<Vertex>, Vec<Vec4>)> {
    let cmd = q.begin()?;
    pose.wind = times[0];
    world.update(q, pose, times[1], rebuild)?;
    q.barrier(
        COMPUTE | Stage::TRANSFER,
        Stage::TRANSFER,
        Access::SHADER_WRITE | Access::TRANSFER_WRITE,
        Access::TRANSFER_READ,
    );
    world.vertices.copy_to(cmd, corners);
    let trees = world.history.as_ref().unwrap();
    unsafe {
        let (from, past) = (trees.positions.raw, trees.past(world.turn));
        (trees.positions.gpu.dev).cmd_copy_buffer(cmd, from, previous.raw, &[past]);
    }
    q.barrier(
        Stage::TRANSFER,
        Stage::HOST,
        Access::TRANSFER_WRITE,
        Access::HOST_READ,
    );
    q.stamp();
    q.finish(None)?;
    let live = corners.read()?;
    Ok((
        live.iter().map(|c| kinds.open(c)).collect(),
        previous.read()?,
    ))
}

fn check_previous(rig: &[Driver], current: &[Vertex], old: &[Vec4]) {
    let first = rig.first().unwrap().vertex as usize;
    assert!(old.len() > rig.last().unwrap().vertex as usize - first);
    for v in rig {
        let i = v.vertex as usize;
        assert!(
            current[i]
                .position
                .truncate()
                .abs_diff_eq(old[i - first].truncate(), 1e-5),
            "wrong previous position at vertex {i}"
        );
    }
}

/// Deliberately offset the wind origin from both the start of the slab and
/// a block boundary. A fixed triangle still references a prefix vertex.
fn shifted_elder() -> Result<Scene> {
    let mut s = elder()?;
    let corner = s
        .parts
        .iter()
        .find(|p| p.kind == Kind::Static)
        .unwrap()
        .first as usize
        * 3;
    let fixed = s.vertices[s.indices[corner] as usize];
    let pad = crate::accel::STREAM_BLOCK_VERTICES as usize + 7;
    s.vertices.splice(..0, std::iter::repeat_n(fixed, pad));
    s.wind.splice(..0, std::iter::repeat_n(0, pad));
    for index in &mut s.indices {
        *index += pad as u32;
    }
    s.indices[corner] = 0;
    s.validate()?;
    Ok(s)
}

#[test]
fn shifted_elder_keeps_the_same_wind_history() -> Result<()> {
    let scene = shifted_elder()?;
    let rig = drivers(&scene)?;
    let prefix = crate::accel::STREAM_BLOCK_VERTICES;
    let history = super::previous_span(&rig, 0)?;
    assert_eq!(super::previous_span(&rig, prefix)?, history);
    assert_eq!(history.start as usize, World::stream_limit(&scene, None));
    assert!(history.start > prefix && (history.end as usize) < scene.vertices.len());
    Ok(())
}

#[test]
#[ignore = "requires Vulkan ray queries and synchronization validation"]
fn split_wind_gpu() -> Result<()> {
    let s = shifted_elder()?;
    let rig = drivers(&s)?;
    let prefix = crate::accel::STREAM_BLOCK_VERTICES;
    let mut pose = s.pose(Default::default())?;
    let g = Gpu::new(None, true, "")?;
    let mut q = Queue::new(&g)?;
    let mut full = World::upload(&g, &mut q, &s, UploadOptions::default())?;
    let mut split = World::upload(
        &g,
        &mut q,
        &s,
        UploadOptions {
            stream_prefix: prefix,
            ..Default::default()
        },
    )?;
    assert_eq!(full.previous_base(), split.previous_base());
    assert_eq!(full.positions().size, split.positions().size);
    let base = full.history.as_ref().unwrap().base;
    let kinds = Kinds::of(&s.vertices)?;
    let read = |bytes| Buffer::new(&g, bytes, Usage::TRANSFER_DST, true);
    let global = read(full.vertices.size)?;
    let suffix = read(split.vertices.size)?;
    let past = read(full.positions().size / 2)?;
    for (times, rebuild) in [
        ([0., 0.], false),
        ([0.72, 0.], false),
        ([1.46, 0.72], false),
        ([0.31, 1.13], true),
    ] {
        let (a, old_a) = sample(
            &kinds, &mut full, &mut q, &global, &past, &mut pose, times, rebuild,
        )?;
        let (b, old_b) = sample(
            &kinds, &mut split, &mut q, &suffix, &past, &mut pose, times, rebuild,
        )?;
        assert!(
            bytemuck::cast_slice::<_, u8>(&a[prefix as usize..])
                == bytemuck::cast_slice::<_, u8>(&b)
        );
        for v in &rig {
            let i = (v.vertex - base) as usize;
            assert_eq!(old_a[i], old_b[i]);
        }
    }
    drop((global, suffix, past, full, split, q, g));
    assert_eq!(gpu::validation_errors(), 0);
    Ok(())
}

/// Trees that set out early, for the right clock or for a wrong one, end up
/// exactly where a frame that poses them itself has them.
#[test]
#[ignore = "requires Vulkan ray queries and synchronization validation"]
fn head_start_gpu() -> Result<()> {
    let s = elder()?;
    let rig = drivers(&s)?;
    let base = rig[0].vertex;
    let g = Gpu::new(None, true, "")?;
    let mut q = Queue::new(&g)?;
    let mut pose = s.pose(Default::default())?;
    let clocks = [0f32, 0.72, 0.74, 0.74, 0.76];
    let kinds = Kinds::of(&s.vertices)?;
    let mut run = |guesses: [Option<f32>; 4]| -> Result<Vec<_>> {
        let mut world = World::upload(&g, &mut q, &s, UploadOptions::default())?;
        let read = |bytes| Buffer::new(&g, bytes, Usage::TRANSFER_DST, true);
        let vertices = read(world.vertices.size)?;
        let previous = read(world.positions().size / 2)?;
        let mut frames = vec![];
        for (t, guess) in clocks.windows(2).zip(guesses) {
            if let Some(guess) = guess {
                world.head_start(&mut q, guess)?;
                assert!(world.trees_early());
            }
            let times = [t[1], t[0]];
            let (live, old) = sample(
                &kinds, &mut world, &mut q, &vertices, &previous, &mut pose, times, false,
            )?;
            assert!(!world.trees_early());
            // Nothing is ever written between the blades.
            let old = rig.iter().map(|v| old[(v.vertex - base) as usize]);
            let live = bytemuck::cast_slice::<_, u8>(&live).to_vec();
            frames.push((live, old.collect::<Vec<_>>()));
        }
        Ok(frames)
    };
    let posed = run([None; 4])?;
    assert!(posed[0].0 != posed[1].0 && posed[1].0 == posed[2].0);
    assert!(run([Some(0.72), Some(0.74), None, Some(0.76)])? == posed);
    // Late, early, during a pause and far away. The past is then evaluated
    // again instead of copied, which can round differently.
    let again = run([Some(0.6), Some(0.75), Some(0.76), Some(9.)])?;
    for (a, b) in again.iter().zip(&posed) {
        assert!(a.0 == b.0);
        assert!(a.1.iter().zip(&b.1).all(|(p, q)| p.abs_diff_eq(*q, 1e-5)));
    }
    drop((q, g));
    assert_eq!(gpu::validation_errors(), 0);
    Ok(())
}

impl super::Deformer {
    /// Replay each mesh's slice of the production wind job on its own.
    /// The normal single dispatch may be faster than their sum.
    pub(in crate::accel) fn item_times(
        &self,
        r: &World,
        s: &Scene,
        q: &mut Queue,
        g: &std::sync::Arc<Gpu>,
    ) -> Result<Vec<serde_json::Value>> {
        let data = drivers(s)?;
        let mut results = vec![];
        let shader = include_bytes!(concat!(env!("OUT_DIR"), "/deform.spv"));
        for p in s.parts.iter().filter(|p| p.kind == Kind::Foliage) {
            let mut indices = crate::accel::triangles(s, p).to_vec();
            indices.sort_unstable();
            indices.dedup();
            let subset: Vec<_> = indices
                .iter()
                .map(|&v| data[data.binary_search_by_key(&v, |d| d.vertex).unwrap()])
                .collect();
            let cmd = q.begin()?;
            let mut staging = crate::accel::Staging::new(g, cmd);
            let (bound, hinges) = super::bind(&subset)?;
            let rig = [
                staging.upload(&bound, Usage::empty())?,
                staging.upload(&hinges, Usage::empty())?,
            ];
            q.barrier(
                Stage::TRANSFER,
                COMPUTE,
                Access::TRANSFER_WRITE,
                Access::SHADER_READ,
            );
            q.finish(None)?;
            let history = r.history.as_ref().unwrap();
            let end = data.last().unwrap().vertex + 1;
            let (places, _) = history.runs(history.base..end);
            let [bound, hinges, live] = [&rig[0], &rig[1], &r.vertices].map(|b| b.desc()[0]);
            let bound = places.map(|new| [bound, live, new, new, hinges]);
            let single = Self {
                kernel: super::Kernel::new(&super::Program::new(g, shader, 5)?, bound)?,
                _rig: rig,
                position_base: self.position_base,
                stream_prefix: self.stream_prefix,
                count: subset.len() as u32,
                height: self.height,
                trunk_share: self.trunk_share,
                stand: Default::default(),
            };
            let gpu = crate::accel::item_cost::compute_cost(q, |cmd| {
                single.dispatch(cmd, 0, [1.62, 1.59], false)
            })?;
            results.push(serde_json::json!({"vertices":single.count,"dispatch_ms":gpu}));
        }
        Ok(results)
    }
}

const DIRECTION: DVec3 = DVec3::new(0.96, -0.28, 0.);

fn gust(p: DVec3, height: f64, t: f64) -> f64 {
    let u = (t.min(86400. - t) / 0.28).clamp(0., 1.);
    let ramp = u * u * (3. - 2. * u);
    let h = (p.z / height).clamp(0., 1.);
    let wave = 0.29
        + 0.68 * (1.72 * t + p.dot(DVec3::new(0.35, -0.22, 0.06))).sin()
        + 0.31 * (2.45 * t + p.dot(DVec3::new(-0.15, 0.17, 0.91))).sin();
    h * h * wave * (0.024 * height).min(0.14) * ramp
}

// Integrate the tangent independently of the polynomial antiderivatives
// used on the GPU. Four Gauss-Legendre nodes integrate through degree 7.
fn beam(p: DVec3, height: f64, t: f64) -> (DVec3, DMat3) {
    let span = height / 6.;
    let q = 0.8 * gust(DVec3::Z * height, height, t) / (height - 0.5 * span);
    let tangent = |z: f64| {
        let u = (z / span).clamp(0., 1.);
        let x = q * u * u * (3. - 2. * u);
        DIRECTION * x + DVec3::Z * (1. - 0.5 * x * x)
    };
    let half = p.z.clamp(0., span) * 0.5;
    let mut centre = DVec3::ZERO;
    for (node, weight) in [
        (0.3399810435848563, 0.6521451548625461),
        (0.8611363115940526, 0.3478548451374538),
    ] {
        centre += (tangent(half - half * node) + tangent(half + half * node)) * (half * weight);
    }
    let dir = tangent(p.z);
    centre += dir * (p.z - 2. * half);
    let turn = DMat3::from_axis_angle(DVec3::Z.cross(DIRECTION), dir.dot(DIRECTION).atan2(dir.z));
    (centre + turn * (p - DVec3::Z * p.z), turn)
}

fn branch(p: DVec3, height: f64, t: f64) -> DVec3 {
    beam(p + DIRECTION * (0.2 * gust(p, height, t)), height, t).0
}

fn jacobian(at: impl Fn(DVec3) -> DVec3, point: DVec3) -> DMat3 {
    let column = |d: DVec3| (at(point + d * 1e-5) - at(point - d * 1e-5)) / 2e-5;
    DMat3::from_cols(column(DVec3::X), column(DVec3::Y), column(DVec3::Z))
}

// Independent double-precision reference. Recover the deformation gradient
// by finite differences, then its polar rotation by Newton iteration.
fn check_leaves(rig: &[Driver], live: &[Vertex], height: f64, t: f64) {
    let at = |p| p + DIRECTION * (0.2 * gust(p, height, t));
    for blade in rig.chunk_by(|a, b| a.wind >> 8 == b.wind >> 8) {
        let v = blade[0];
        if v.wind >> 24 == 0 {
            continue;
        }
        let base = v.pivot.as_dvec3();
        let mut r = jacobian(at, base);
        for _ in 0..4 {
            r = (r + r.inverse().transpose()) * 0.5;
        }
        let flex = f64::from((v.wind >> 16) & 255) / 255.;
        let phase = f64::from((v.wind >> 8) & 255) * std::f64::consts::TAU / 255.;
        let x = (8. + 7. * flex) * t;
        let u = (t.min(86400. - t) / 0.28).clamp(0., 1.);
        let wave = (x + phase).sin() + 0.31 * (1.71 * x + 2.71 * phase).sin();
        let angle = (0.042 + 0.065 * flex) * wave * u * u * (3. - 2. * u);
        let (moved, turn) = beam(at(base), height, t);
        let rotation = turn * r * DMat3::from_axis_angle(v.hinge.as_dvec3().normalize(), angle);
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
            assert!(n0.dot(n1) > 0., "invalid or folded triangle {i} at {t} s");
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

    fn report(&self, part: &str, indices: &[u32], frames: u32) -> f64 {
        let mean = self.mean / f64::from(frames);
        println!(
            "{frames} poses, {} {part} triangles per pose. Edge strain {:.6}% mean, {:.6}% peak. \
            Peak edge change {:.6} mm, area change {:.7}%, displacement {:.6} m",
            indices.len() / 3,
            100. * mean,
            100. * self.peak,
            1000. * self.stretch,
            100. * self.area,
            self.displacement
        );
        mean
    }
}

#[test]
#[ignore = "requires Vulkan ray queries and synchronization validation"]
fn wind_gpu() -> Result<()> {
    let s = elder()?;
    let rig = drivers(&s)?;
    let g = Gpu::new(None, true, "")?;
    let mut q = Queue::new(&g)?;
    let mut world = World::upload(&g, &mut q, &s, UploadOptions::default())?;
    let mut pose = s.pose(Default::default())?;
    let base = world.history.as_ref().unwrap().base;
    assert_eq!(base, rig.first().unwrap().vertex);
    let readback = |bytes| Buffer::new(&g, bytes, Usage::TRANSFER_DST, true);
    let vertices = readback(world.vertices.size)?;
    let previous = readback(world.positions().size / 2)?;
    let kinds = Kinds::of(&s.vertices)?;
    let mut frame = |now, old, rebuild| {
        sample(
            &kinds,
            &mut world,
            &mut q,
            &vertices,
            &previous,
            &mut pose,
            [now, old],
            rebuild,
        )
    };

    let (rest, prev) = frame(0., 0., false)?;
    check_previous(&rig, &s.vertices, &prev);
    for (live, own) in rest.iter().zip(&s.vertices) {
        // Places and maps are exact. The rest is as close as it is kept.
        let kept = kinds.open(&kinds.corner(own));
        assert_eq!(live.position.truncate(), own.position.truncate());
        assert_eq!(live.uv, own.uv);
        assert_eq!(
            (live.position.w, live.normal.w),
            (kept.position.w, kept.normal.w)
        );
        assert_eq!(live.color, kept.color);
        assert!(live.normal.truncate().dot(own.normal.truncate()) > 0.999_999);
    }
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
        if v.wind >> 24 == 0 {
            assert!(p.abs_diff_eq(wood, 1e-5), "bad wood motion {i}");
            let grad = jacobian(|x| branch(x, height, 0.72), v.pivot.as_dvec3());
            let n = (grad.inverse().transpose() * v.normal.as_dvec3()).normalize();
            assert!(a[i].normal.truncate().abs_diff_eq(n.as_vec3(), 1e-4));
            if v.rest.z == 0. {
                assert_eq!(p, v.rest);
            }
        } else if v.pivot == v.rest {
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
    // Then back and forth between the same two moments.
    for (now, old, t) in [(&a, &b, [0.72, 1.46]), (&b, &a, [1.46, 0.72])] {
        let (live, prev) = frame(t[0], t[1], false)?;
        check_previous(&rig, old, &prev);
        assert!(bytemuck::cast_slice::<_, u8>(&live) == bytemuck::cast_slice::<_, u8>(now));
    }

    // Sweep the whole authored wind interval, including the gust onset.
    const FRAMES: u32 = 120;
    let triangles = |name: &str| {
        let part = s.parts.iter().find(|p| p.name == name).unwrap();
        super::super::triangles(&s, part)
    };
    let indices = triangles("leaf");
    let wood = triangles("bark");
    let mut stats = Distortion::default();
    let mut bark = Distortion::default();
    // Control for the old shear-only motion. Evaluate in double precision,
    // then store positions in the same metre-scale floats used for the GPU.
    let mut shear = Distortion::default();
    let mut control = rest.clone();
    let mut seen = BTreeMap::new();
    let mut seams = Vec::new();
    let mut supports = Vec::new();
    let mut points = Vec::new();
    for v in rig.iter().filter(|v| v.wind >> 24 == 0) {
        let id = v.vertex as usize;
        points.push(id);
        if v.rest.z == 0. {
            supports.push(id);
        }
        if let Some(other) = seen.insert(super::WoodOrigins::key(v.rest), id) {
            seams.push((other, id));
        }
    }
    assert_eq!(supports.len(), 637);
    println!("Verifying {} exact wood seam pairs per pose", seams.len());
    let mut step = 0f32;
    let (mut last_t, mut last) = (1.46, rebuilt);
    for i in 0..FRAMES {
        let t = 4. * i as f32 / (FRAMES - 1) as f32;
        let (live, prev) = frame(t, last_t, false)?;
        check_previous(&rig, &last, &prev);
        for &id in &supports {
            assert_eq!(live[id].position, rest[id].position);
        }
        for &(a, b) in &seams {
            assert_eq!(live[a].position, live[b].position);
        }
        for &id in &points {
            let p = rest[id].position.truncate().as_dvec3();
            let old = p + DIRECTION * gust(p, height, f64::from(t));
            control[id].position = old.as_vec3().extend(rest[id].position.w);
        }
        if i > 0 {
            for v in &rig {
                let id = v.vertex as usize;
                step = step.max(live[id].position.distance(last[id].position));
            }
        }
        check_leaves(&rig, &live, height, f64::from(t));
        stats.measure(indices, &rest, &live, t);
        bark.measure(wood, &rest, &live, t);
        shear.measure(wood, &rest, &control, t);
        (last_t, last) = (t, live);
    }
    let mean = stats.report("GPU leaf", indices, FRAMES);
    let wood_mean = bark.report("GPU bark", wood, FRAMES);
    let reference_mean = shear.report("CPU shear control bark", wood, FRAMES);
    println!("Maximum step {step:.6} m");
    // Rigid shoots keep lengths to within a few float ulps at tree scale.
    // The smallest detailed edges are fractions of a millimetre long.
    assert!(mean < 5e-5 && stats.peak < 0.01 && stats.stretch < 2e-6);
    assert!(stats.area < 2e-5 && (0.13..0.15).contains(&stats.displacement));
    assert!(wood_mean < 0.002 && bark.peak < 0.04 && bark.stretch < 0.0025);
    assert!(bark.area < 0.003 && (0.11..0.14).contains(&bark.displacement));
    assert!(wood_mean < reference_mean && bark.peak < shear.peak && bark.stretch < shear.stretch);
    assert!((0.018..0.030).contains(&step));

    // The last step of a day returns smoothly to the exact bind pose.
    let t = 86400. - 1. / 60.;
    let (final_pose, prev) = frame(t, last_t, false)?;
    check_previous(&rig, &last, &prev);
    let (wrapped, prev) = frame(0., t, false)?;
    check_previous(&rig, &final_pose, &prev);
    for v in &rig {
        let id = v.vertex as usize;
        assert!(final_pose[id].position.distance(wrapped[id].position) < 0.002);
    }
    let (end, prev) = frame(86400., 0., false)?;
    check_previous(&rig, &wrapped, &prev);
    for pose in [&wrapped, &end] {
        assert!(bytemuck::cast_slice::<_, u8>(pose) == bytemuck::cast_slice::<_, u8>(&rest));
    }
    drop(world);
    drop(q);
    drop(vertices);
    drop(previous);
    drop(g);
    assert_eq!(gpu::validation_errors(), 0);
    Ok(())
}
