use super::{Driver, drivers};
use crate::{
    accel::{COMPUTE, World},
    gpu::{self, Buffer, Gpu, Queue, Usage},
    motion::Kind,
    scene::{Scene, Vertex},
};
use anyhow::Result;
use ash::vk::{AccessFlags as Access, PipelineStageFlags as Stage};
use glam::{Mat4, Vec3, Vec4};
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
    for v in &leaves {
        assert!(v.bend.truncate().is_normalized() && v.stem.truncate().is_normalized());
        assert!(v.bend.truncate().dot(v.stem.truncate()).abs() < 1e-4);
    }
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
    let height = rig.iter().map(|v| v.rest.z).fold(0f32, f32::max);
    let mut peak = 0f32;
    let mut tip_change = 0f32;
    for v in &rig {
        let i = v.vertex as usize;
        let p = a[i].position.truncate();
        assert!(p.is_finite() && a[i].normal.truncate().is_normalized());
        assert_eq!(a[i].position.w, rest[i].position.w);
        assert_eq!(a[i].normal.w, rest[i].normal.w);
        assert_eq!(a[i].color, rest[i].color);
        assert_eq!(a[i].uv, rest[i].uv);
        peak = peak.max(p.distance(v.rest));
        // Independent evaluation of the common branch field. A pinned leaf
        // base must move exactly as a wood point at the same rest location.
        let h = (v.rest.z / height).clamp(0., 1.);
        let wave = 0.29
            + 0.68 * (1.72 * 0.72 + v.rest.dot(Vec3::new(0.35, -0.22, 0.06))).sin()
            + 0.31 * (2.45 * 0.72 + v.rest.dot(Vec3::new(-0.15, 0.17, 0.91))).sin();
        let branch =
            v.rest + Vec3::new(0.96, -0.28, 0.) * (h * h * wave * (0.024 * height).min(0.14));
        if v.wind & 255 == 0 {
            assert!(p.abs_diff_eq(branch, 1e-5), "detached root {i}");
        } else if v.wind & 255 == 255 {
            tip_change = tip_change.max(p.distance(branch));
        }
    }
    assert!(peak > 0.01 && tip_change > 0.001);
    println!("Peak elder displacement {peak:.6} m, peak flutter at tips {tip_change:.6} m");
    let (b, prev) = frame(1.46, 0.72, false)?;
    check_previous(&rig, &a, &prev);
    let (_, prev) = frame(1.46, 1.46, false)?;
    check_previous(&rig, &b, &prev);
    let (rewound, prev) = frame(0., 1.46, false)?;
    check_previous(&rig, &b, &prev);
    assert!(bytemuck::cast_slice::<_, u8>(&rewound) == bytemuck::cast_slice::<_, u8>(&rest));
    // Deliberately seek past 0.72 seconds. The history must be evaluated
    // for the requested time rather than copied from the last submission.
    let (rebuilt, prev) = frame(1.46, 0.72, true)?;
    check_previous(&rig, &a, &prev);
    assert!(bytemuck::cast_slice::<_, u8>(&rebuilt) == bytemuck::cast_slice::<_, u8>(&b));
    drop(world);
    drop(q);
    drop(vertices);
    drop(previous);
    drop(g);
    assert_eq!(gpu::validation_errors(), 0);
    Ok(())
}
