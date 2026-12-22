//! Explicit, off-screen item audit. Time the actual Vulkan refits separately
//! from matched full/hidden path-trace pairs. No counters on the play path.
use super::*;
use crate::{Options, motion::Time, renderer::Renderer};
use anyhow::Context;
use serde_json::json;
use std::{
    fs::File,
    io::{BufWriter, Write},
    path::PathBuf,
};

struct Group {
    slots: Vec<usize>,
    refit: Vec<f64>,
}

// Re-record the exact refit of each deforming BLAS. A timestamp closes each
// command, so these are stand-alone costs, not shares of a batched dispatch.
fn refits(r: &mut Renderer, groups: &mut [Group]) -> Result<()> {
    let world = &r.world;
    let active: Vec<_> = world
        .kinds
        .iter()
        .enumerate()
        .filter_map(|(i, k)| k.deforms().then_some(i))
        .collect();
    for pass in 0..21 {
        for ids in active.chunks(10) {
            let cmd = r.q.begin()?;
            for &i in ids {
                r.q.barrier(
                    BUILD | COMPUTE,
                    BUILD,
                    AS_READ | AS_WRITE | Access::SHADER_WRITE,
                    AS_READ | AS_WRITE,
                );
                let b = world.bottom[i].as_ref().context("shared structure")?;
                b.record(cmd, world.scratch.address, Mode::UPDATE);
                r.q.stamp();
            }
            let times = r.q.finish(None)?;
            if pass > 2 {
                for (&i, ms) in ids.iter().zip(times) {
                    groups[i].refit.push(ms);
                }
            }
        }
    }
    Ok(())
}

// Only flip ray visibility, leaving all IDs, object transforms, sampling
// seeds, history slots, and all other meshes at the same addresses.
fn show(r: &mut Renderer, instances: &[Instance]) -> Result<()> {
    let w = &r.world;
    w.instances.write(instances)?;
    let cmd = r.q.begin()?;
    r.q.barrier(COMPUTE, BUILD, AS_READ, AS_READ | AS_WRITE);
    World::record_top(&r.q, cmd, &w.top, &w.scratch, Mode::UPDATE);
    r.q.finish(None)?;
    Ok(())
}

fn trace(r: &mut Renderer) -> Result<f64> {
    r.reset_history();
    let t = r.render(1, false, None)?;
    ensure!(
        r.update_ms == 0. && t.len() == 1,
        "pose changed during paired measurement"
    );
    Ok(t[0])
}

// Read the hit IDs *before* reconstruction. Keep individual placements,
// including those beyond the 16-bit boundary, separate in this file.
fn placements(
    r: &mut Renderer,
    instances: &[Instance],
    groups: &[Group],
    output: File,
) -> Result<Vec<u32>> {
    r.reset_history();
    r.render(1, true, None)?;
    let mut planes = vec![];
    r.write_analysis(&mut planes)?;
    let [w, h] = r.render_size();
    let n = (w * h) as usize;
    let mut visible = vec![0u32; instances.len() + 1];
    for pixel in planes[n * 16..n * 32].chunks_exact(16) {
        let tag = u32::from_le_bytes(pixel[8..12].try_into()?);
        let id = (tag & 65535) | ((tag >> 4) & 0xfff0000);
        visible[id as usize] += 1;
    }
    let mut table = BufWriter::new(output);
    writeln!(table, "slot,part,x,y,z,primary_pixels")?;
    for (i, g) in groups.iter().enumerate() {
        for &slot in &g.slots {
            let [x, y, z] = instances[slot].rows.map(|row| row[3]);
            writeln!(table, "{slot},{i},{x},{y},{z},{}", visible[slot + 1])?;
        }
    }
    table.flush()?;
    Ok(visible)
}

fn pairs(
    r: &mut Renderer,
    scratch: &Buffer,
    baseline: &[Instance],
    mask: &[usize],
    repeat: usize,
) -> Result<serde_json::Value> {
    let mut off = baseline.to_vec();
    for &slot in mask {
        off[slot].triangle_and_mask &= 0x00ff_ffff;
    }
    let mut delta = Vec::with_capacity(repeat);
    let mut rays = [[0u64; 4]; 2];
    for k in 0..repeat {
        // Alternate order to cancel warm-cache and clock drift.
        let mut pair = [0.; 2];
        for side in [k % 2, 1 - k % 2] {
            show(r, if side == 1 { baseline } else { &off })?;
            pair[side] = trace(r)?;
            if k == 0 {
                rays[side] = r.counter_totals(scratch)?;
            }
        }
        delta.push(pair[1] - pair[0]);
    }
    let ray_delta: Vec<_> = rays[1]
        .iter()
        .zip(rays[0])
        .map(|(a, b)| *a as i64 - b as i64)
        .collect();
    Ok(json!({"samples_ms":delta,"rays_delta":ray_delta}))
}

#[test]
#[ignore = "requires a fitted scene, renderer and GPU profiling budget"]
fn profile_scene_items() -> Result<()> {
    let args: Vec<String> = serde_json::from_reader(File::open(std::env::var("ITEM_ARGS")?)?)?;
    let o = Options::parse(args.into_iter())?;
    let out = PathBuf::from(std::env::var("ITEM_DIR")?);
    std::fs::create_dir(&out)?;
    let repeat = std::env::var("ITEM_REPEATS")
        .unwrap_or_else(|_| "8".into())
        .parse::<usize>()?;
    ensure!((2..=200).contains(&repeat), "invalid repetition count");
    let mut scene = Scene::load_for_view(
        &o.path,
        o.mesh_stream.as_deref(),
        o.plantings.as_deref(),
        o.resident.as_deref().as_slice(),
        &[],
        &[],
    )?;
    o.leaf_normals.apply(&mut scene)?;
    let gpu = Gpu::new(None, o.validate, &o.adapter)?;
    // Every part needs a structure of its own to be hidden or refitted.
    let settings = crate::renderer::Settings {
        join: false,
        ..o.settings
    };
    let mut r = Renderer::new(&gpu, &scene, o.width, o.height, settings)?;
    let time = Time {
        wind: 1.62,
        ..Default::default()
    };
    let mut pose = scene.rig().pose_at(time, 0., time.wind)?;
    pose.camera = o.camera.context("supply the review camera")?;
    pose.weather = o.weather.sample(time.wind, true);
    r.set_pose(pose);
    let counters = r.counter_buffer()?;
    for _ in 0..20 {
        r.render(1, true, None)?;
    }
    let baseline = r.world.instances.read::<Instance>()?;
    let mut groups: Vec<_> = baseline[..scene.parts.len()]
        .iter()
        .enumerate()
        .map(|(i, v)| Group {
            slots: if v.triangle_and_mask >> 24 != 0 {
                vec![i]
            } else {
                vec![]
            },
            refit: vec![],
        })
        .collect();
    if let Some(site) = &scene.site {
        for (i, p) in site.instances.iter().enumerate() {
            groups[p.prototype].slots.push(scene.parts.len() + i);
        }
    }
    let visible = placements(
        &mut r,
        &baseline,
        &groups,
        File::create_new(out.join("placements.csv"))?,
    )?;
    refits(&mut r, &mut groups)?;
    show(&mut r, &baseline)?;
    let mut noise = vec![];
    for _ in 0..32 {
        noise.push(trace(&mut r)?);
    }
    let full_rays = r.counter_totals(&counters)?;
    let meta = json!({"world":r.world.report,"trace_ms":noise,"rays":full_rays,"sky_pixels":visible[0],
        "render_size":r.render_size(),"output":[o.width,o.height],"groups":groups.len(),
        "pose_seconds":time.wind,"repeats":repeat,"view":r.camera.eye.to_array()});
    serde_json::to_writer_pretty(File::create_new(out.join("summary.json"))?, &meta)?;
    let mut table = File::create_new(out.join("groups.jsonl"))?;
    let mut costs = File::create_new(out.join("costs.jsonl"))?;
    let mut order: Vec<_> = (0..groups.len()).collect();
    for (i, (g, p)) in groups.iter().zip(&scene.parts).enumerate() {
        let pixels: u32 = g.slots.iter().map(|&k| visible[k + 1]).sum();
        let blas = r.world.bottom[i].as_ref().context("shared structure")?;
        let info = json!({"id":i,"item":p.name,"kind":format!("{:?}",p.kind),
            "triangles":p.count,"copies":g.slots.len(),"primary_pixels":pixels,
            "blas_bytes":blas.bytes,"refits_ms":g.refit});
        writeln!(table, "{info}")?;
    }
    order.sort_by_key(|&id| {
        let pixels: u32 = groups[id].slots.iter().map(|&k| visible[k + 1]).sum();
        (
            usize::from(!scene.parts[id].name.starts_with("Resident |")),
            std::cmp::Reverse(pixels),
        )
    });
    if let Ok(ids) = std::env::var("ITEM_FOCUS") {
        let ids = ids
            .split(',')
            .map(str::parse::<usize>)
            .collect::<std::result::Result<Vec<_>, _>>()?;
        ensure!(ids.iter().all(|&i| i < groups.len()), "invalid item id");
        order.retain(|i| ids.contains(i));
    }
    let control = pairs(&mut r, &counters, &baseline, &[], repeat.max(32))?;
    serde_json::to_writer(File::create_new(out.join("control.json"))?, &control)?;
    for (n, id) in order.into_iter().enumerate() {
        let g = &groups[id];
        let p = &scene.parts[id];
        if n % 50 == 0 {
            eprintln!("{n}/{} groups", groups.len());
        }
        if g.slots.is_empty() {
            continue;
        }
        let data = pairs(&mut r, &counters, &baseline, &g.slots, repeat)?;
        writeln!(costs, "{}", json!({"id":id,"item":p.name,"trace":data}))?;
    }
    show(&mut r, &baseline)?;
    trace(&mut r)?;
    ensure!(
        r.counter_totals(&counters)? == full_rays,
        "rays changed after restoration"
    );
    deformation(
        &mut r,
        &scene,
        File::create_new(out.join("deformation.json"))?,
    )?;
    Ok(())
}

pub(super) fn compute_cost(
    q: &mut Queue,
    dispatch: impl Fn(vk::CommandBuffer),
) -> Result<serde_json::Value> {
    let mut samples = vec![];
    for i in 0..5 {
        let cmd = q.begin()?;
        for _ in 0..10 {
            q.barrier(
                COMPUTE | BUILD,
                COMPUTE,
                Access::SHADER_WRITE | Access::SHADER_READ | AS_READ,
                Access::SHADER_READ | Access::SHADER_WRITE,
            );
            dispatch(cmd);
            q.stamp();
        }
        let times = q.finish(None)?;
        if i > 0 {
            samples.extend_from_slice(&times[1..]);
        }
    }
    Ok(crate::stats(&samples))
}

fn deformation(r: &mut Renderer, s: &Scene, output: File) -> Result<()> {
    let mut items = Vec::new();
    for actor in &mut r.world.skin {
        items.extend(actor.item_times(&mut r.q)?);
    }
    // Threads come behind the rest of a body, and garments behind both.
    let mut skinned: Vec<_> = (0..s.parts.len())
        .filter(|&i| s.parts[i].kind == Kind::Skinned)
        .collect();
    skinned.sort_by_key(|&i| {
        let part = &s.parts[i];
        let hair = r.world.hair.is_some() && s.hair.as_ref().is_some_and(|t| t.has(part));
        (part.actor, r.world.worn[i], hair)
    });
    ensure!(skinned.len() == items.len(), "missing actor");
    let mut skin: std::collections::BTreeMap<_, _> = skinned.into_iter().zip(items).collect();
    let mut trees = if let Some(d) = &r.world.deform {
        d.item_times(&r.world, s, &mut r.q, &r.g)?
    } else {
        vec![]
    }
    .into_iter();
    let mut data = vec![];
    for (i, p) in s.parts.iter().enumerate() {
        let item = match p.kind {
            Kind::Skinned => skin.remove(&i).context("missing actor")?,
            Kind::Foliage => trees.next().context("missing plant")?,
            _ => continue,
        };
        data.push(json!({"id":i,"name":p.name,"cost":item}));
    }
    ensure!(trees.next().is_none(), "extra measurements");
    serde_json::to_writer_pretty(output, &data)?;
    Ok(())
}
