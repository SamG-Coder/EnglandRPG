//! Headless replay of the same pose changes and render calls as the viewer.
//! Each film in a reference replay accumulates at a frozen instant. Real-time
//! replays only submit one new sample, with a new sequence index, per frame.
use crate::{
    Options, clock,
    gpu::{self, Gpu},
    motion::Time,
    renderer::Renderer,
    scene::{Camera, Scene},
    stats,
};
use anyhow::{Context, Result, ensure};
use serde::{Deserialize, Serialize};
use serde_json::json;
use std::{
    collections::BTreeMap,
    fs,
    io::{BufWriter, Write},
    path::{Path, PathBuf},
    time::Instant,
};

#[derive(PartialEq, Debug, Clone, Copy, Default)]
pub enum Record {
    /// Timing only. Read back once after the final frame.
    #[default]
    Timing,
    /// Measure the exact total ray workload at each pose in a separate replay.
    Counters,
    /// Top-down RGBA8 for ffmpeg, or selected final PNGs with --keyframes.
    Movie,
    /// Per-part hit counts and bounds, plus material and path counts when layered.
    Surfaces,
    /// Live shading buffers at the render extent and the matching RGBA8 output.
    Layers,
    /// Unfiltered linear mean, filtered linear frame, hit data, guide and display.
    Analysis,
    /// Unfiltered scene-linear RGB and second moment only.
    Reference,
}

#[derive(Clone, Default)]
pub struct Sequence {
    pub output: Option<PathBuf>,
    pub path: Option<PathBuf>,
    pub count: Option<u32>,
    pub record: Record,
    pub keyframes: Option<Vec<usize>>,
}

pub fn keyframes(input: &str) -> Result<Vec<usize>> {
    let indices = input
        .split(',')
        .map(str::parse::<u16>)
        .map(|result| result.map(usize::from))
        .collect::<Result<Vec<_>, _>>()
        .context("--keyframes expects comma-separated frame indices from 0 to 65535")?;
    ensure!(
        indices.windows(2).all(|pair| pair[0] < pair[1]),
        "list --keyframes in increasing order without duplicates"
    );
    Ok(indices)
}

#[derive(Deserialize, Serialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct Step {
    pub time: Time,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub weather: Option<crate::weather::Weather>,
    #[serde(default)]
    pub eye: Option<[f32; 3]>,
    #[serde(default)]
    pub aim: Option<[f32; 3]>,
    #[serde(default)]
    pub fov: Option<f32>,
    #[serde(default)]
    pub gain: Option<f32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub lamps: Option<[f32; 2]>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub prop: Option<f32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub fire_power: Option<f32>,
    #[serde(default)]
    pub cut: bool,
    /// Recorded poses in place of the authored walk, one for each resident.
    #[serde(default, skip_serializing)]
    pub actors: Option<Vec<crate::people::Recorded>>,
}

impl Step {
    pub fn motion(time: Time) -> Self {
        Self {
            time,
            weather: None,
            eye: None,
            aim: None,
            fov: None,
            gain: None,
            lamps: None,
            prop: None,
            fire_power: None,
            cut: false,
            actors: None,
        }
    }
    pub fn extract<P: AsRef<[crate::motion::Part]>>(
        &self,
        scene: &crate::motion::Rig<P>,
        override_camera: Option<Camera>,
    ) -> Result<crate::motion::Pose> {
        let prop = self.prop.unwrap_or_default();
        let mut pose = if let Some(actors) = &self.actors {
            let frames = actors.iter().map(|a| a.frame()).collect::<Result<_>>()?;
            let camera = scene.camera_at(self.time.camera)?;
            scene.compose(self.time, prop, self.time.wind, camera, Some(frames))?
        } else {
            scene.pose_with_prop(self.time, prop)?
        };
        if let Some(weather) = self.weather {
            pose.weather = weather.sample(self.time.wind, true);
        }
        if let Some(factor) = self.fire_power {
            ensure!(
                scene.has_fires && (0.0..=16.).contains(&factor),
                "invalid hearth control"
            );
            pose.fire_power = factor;
        }
        if let Some(c) = override_camera {
            pose.camera = c;
        }
        let camera = pose.camera;
        if self.eye.is_some() || self.aim.is_some() || self.fov.is_some() {
            let eye = self.eye.map(Into::into).unwrap_or(camera.eye);
            let aim = self.aim.map(Into::into).unwrap_or(eye + camera.forward);
            pose.camera = Camera::new(eye, aim, self.fov.unwrap_or(camera.fov))?;
        }
        if let Some(factor) = self.gain {
            ensure!((0.0..=10000.).contains(&factor), "invalid gain");
            pose.gain = factor;
        }
        if let Some([key, fill]) = self.lamps {
            pose.scale_lamps(key, fill)?;
        }
        Ok(pose)
    }
}

impl Sequence {
    fn steps(&self) -> Result<Vec<Step>> {
        let steps = if let Some(path) = &self.path {
            ensure!(
                fs::metadata(path)?.len() <= 64 * 1024 * 1024,
                "oversized route"
            );
            let steps: Vec<Step> = serde_json::from_slice(&fs::read(path)?)?;
            if let Some(n) = self.count {
                ensure!(n as usize == steps.len(), "frame count differs from route");
            }
            steps
        } else {
            let n = self.count.unwrap_or(120);
            ensure!((1..=65536).contains(&n), "bad number of frames");
            (0..n)
                .map(|i| Step::motion(Time::at(i as f32 / (n - 1).max(1) as f32)))
                .collect()
        };
        ensure!(
            (1..=65536).contains(&steps.len()),
            "empty or oversized route"
        );
        if let Some(keep) = &self.keyframes {
            ensure!(
                keep.last().is_some_and(|&i| i < steps.len()),
                "--keyframes index outside the recorded route"
            );
        }
        Ok(steps)
    }
}

fn new_file(dir: &Path, name: &str) -> Result<BufWriter<fs::File>> {
    Ok(BufWriter::new(fs::File::create_new(dir.join(name))?))
}

pub fn run(o: &Options, scene: Scene, dir: &Path) -> Result<()> {
    let mut steps = o.sequence.steps()?;
    for step in &mut steps {
        if o.weather != crate::weather::Weather::Fair {
            step.weather.get_or_insert(o.weather);
        }
        let weather = step.weather.unwrap_or_default();
        ensure!(
            scene.site.is_some() || weather == crate::weather::Weather::Fair,
            "weather requires an outdoor site"
        );
    }
    let record = o.sequence.record;
    let play = o.settings.temporal;
    let work = o.samples;
    ensure!(
        !play || work == 1,
        "reprojection expects one camera sample per pixel per frame"
    );
    ensure!(
        record != Record::Analysis || play,
        "use --temporal for analysis"
    );
    ensure!(
        record != Record::Reference || !play,
        "disable temporal for reference"
    );
    ensure!(
        record != Record::Counters || (o.width * o.height >= 4 && work <= 8),
        "counter reduction expects at least four pixels and at most eight paths per pixel"
    );
    for step in &steps {
        step.extract(&scene.rig(), o.camera)?;
    }
    fs::create_dir_all(dir)?;
    ensure!(
        dir.read_dir()?.next().is_none(),
        "use a new directory for each recording"
    );
    let g = Gpu::new(None, o.validate, &o.adapter)?;
    let start = Instant::now();
    let mut r = Renderer::new(&g, &scene, o.width, o.height, o.settings)?;
    let mut audio = if o.soundtrack {
        r.listen()?;
        let place = crate::sound::Place::beside(&o.path)?;
        Some(crate::sound::Recorder::new(
            new_file(dir, "sound.wav")?,
            place,
        )?)
    } else {
        None
    };
    let init_ms = start.elapsed().as_secs_f64() * 1e3;
    let survey = (record == Record::Surfaces).then(|| crate::renderer::Survey::new(&scene));
    let rig = scene.into_rig();
    let mut frames = Vec::new();
    let mut stages: [Vec<f64>; 11] = std::array::from_fn(|_| Vec::with_capacity(steps.len()));
    let mut video = if record == Record::Movie && o.sequence.keyframes.is_none() {
        Some(new_file(dir, "preview.rgba")?)
    } else {
        None
    };
    let counters = if record == Record::Counters {
        Some(r.counter_buffer()?)
    } else {
        None
    };
    if record == Record::Layers
        || (counters.is_some() && play && r.mode() == crate::dlss::Mode::REFERENCE)
    {
        r.filter_ms = Some([0.; 8]);
    }
    if o.passes {
        r.q.enable_probes()?;
        clock::start();
    }
    let first = steps[0].extract(&rig, o.camera)?;
    r.set_pose(first);
    for _ in 0..o.warmup {
        r.samples = 0;
        r.render(1, true, None)?;
    }
    r.reset_history();
    clock::take();
    let begin = Instant::now();
    let mut ray_totals = [0u64; 4];
    for (index, step) in steps.iter().enumerate() {
        let now = Instant::now();
        if step.cut {
            r.cut();
        }
        let pose = step.extract(&rig, o.camera)?;
        let extracted = now.elapsed().as_secs_f64() * 1e3;
        let axes = pose.camera.vectors(o.width, o.height).map(|v| v.to_array());
        let mut light = pose.light;
        light[3] *= pose.gain;
        let light = light.map(|v| v.to_array());
        let fill = pose.fill.map(|mut panel| {
            panel[3] *= pose.gain;
            panel.map(|v| v.to_array())
        });
        r.set_pose(pose);
        // Do not let the raw mean absorb a second frame, even on a hold.
        r.samples = 0;
        let mut cost = [0.; 11];
        let mut updates = [0; 2];
        cost[6] = extracted;
        while r.samples < work {
            let count = (work - r.samples).min(o.batch);
            let t = r.render(count, r.samples + count == work, None)?;
            cost[7] += r.q.submit_ms;
            cost[8] += r.q.wait_ms;
            for (n, extra) in updates.iter_mut().zip(r.place.world.updates) {
                *n += extra;
            }
            cost[0] += r.update_ms;
            cost[1] += t[0];
            cost[2] += r.reconstruct_ms;
            if let Some(ms) = t.get(1) {
                cost[3] += ms;
            }
        }
        cost[4] = cost[..4].iter().sum();
        cost[5] = now.elapsed().as_secs_f64() * 1e3;
        // The active estimate includes extraction and submission. Driver
        // work outside the explicit fence wait is charged to the host.
        cost[9] = (cost[5] - cost[8]).max(0.);
        cost[10] = (cost[9] - cost[6] - cost[7]).max(0.);
        for (s, &v) in stages.iter_mut().zip(&cost) {
            s.push(v);
        }
        let mut rays = None;
        let mut layers = None;
        let mut surfaces = None;
        // Retention affects the readback only. The full sequence drives
        // the pose, BVH updates, accumulation and reconstruction history.
        let retain = o
            .sequence
            .keyframes
            .as_ref()
            .is_none_or(|keep| keep.binary_search(&index).is_ok());
        if let Some(buf) = &counters {
            rays = Some(r.counter_totals(buf)?);
        } else if let Some(s) = &survey {
            if retain {
                surfaces = Some(s.frame(&mut r)?);
            }
        } else if record == Record::Layers && retain {
            let mut stream = new_file(dir, &format!("{index:05}.layers"))?;
            layers = Some(r.write_layers(&mut stream)?);
            stream.flush()?;
        } else if record == Record::Movie && retain {
            let rgba = r.preview_bytes()?;
            if let Some(stream) = &mut video {
                stream.write_all(&rgba)?;
            } else {
                let file = new_file(dir, &format!("{index:05}.png"))?;
                let mut encoder = png::Encoder::new(file, o.width, o.height);
                encoder.set_color(png::ColorType::Rgba);
                encoder.set_depth(png::BitDepth::Eight);
                let mut writer = encoder.write_header()?;
                writer.write_image_data(&rgba)?;
                writer.finish()?;
            }
        } else if retain && (record != Record::Timing || index == steps.len() - 1) {
            let c = r.capture()?;
            ensure!(
                c.rgb.iter().flatten().all(|x| x.is_finite() && *x >= 0.),
                "bad raw radiance at {index}"
            );
            rays = Some(c.counts);
            if record != Record::Timing {
                let mut stream = new_file(dir, &format!("{index:05}.bin"))?;
                stream.write_all(bytemuck::cast_slice(&c.rgb))?;
                if record == Record::Analysis {
                    r.write_analysis(&mut stream)?;
                    stream.write_all(bytemuck::cast_slice(&c.pixels))?;
                }
                stream.flush()?;
            }
        }
        if let Some(values) = rays {
            for (sum, n) in ray_totals.iter_mut().zip(values) {
                *sum += n;
            }
        }
        let mut frame =
            json!({"step":step,"axes":axes,"light":light,"ms":cost,"rays":rays,"updates":updates});
        if let Some(fill) = fill {
            frame["fill"] = json!(fill);
        }
        if o.passes {
            let by_name = |row: clock::Row| row.into_iter().collect::<BTreeMap<_, _>>();
            frame["passes"] = json!(by_name(r.q.passes.clone()));
            frame["cpu"] = json!(by_name(clock::take()));
        }
        if let Some(metadata) = surfaces {
            frame["surfaces"] = metadata;
        }
        if let Some(metadata) = layers {
            frame["layers"] = metadata;
        }
        if let Some(profile) = r.filter_ms {
            frame["filter_ms"] = json!(profile);
        }
        if let Some(recorder) = &mut audio {
            let field = r.sound_field()?;
            frame["sound"] = json!(field);
            if let Some(hit) = recorder.frame(field, r.camera, step.cut)? {
                frame["footfall"] = json!(hit);
            }
        }
        frames.push(frame);
    }
    if let Some(recorder) = audio {
        recorder.finish()?;
    }
    if let Some(mut v) = video {
        v.flush()?;
    }
    let mut report = json!({
        "version":1, "device":g.name,"driver_raw":g.driver,"validation":o.validate,
        "leaf_normals":o.leaf_normals,"leaf_response":crate::tree::LEAF_RESPONSE,
        "bark_response":crate::tree::BARK_RESPONSE,
        "opaque_response":crate::renderer::OPAQUE_RESPONSE,
        "width":o.width,"height":o.height,"mode":format!("{record:?}"),"scene":o.path,"elder":o.elder,
        "samples":o.samples,"seed":o.settings.seed,"depth":o.settings.depth,
        "portal":rig.has_portal&&!o.settings.uniform,"primary_nee":o.settings.nee,
        "bounce_nee":o.settings.bounce_nee,
        "temporal":play,"display":o.settings.debug_view,"filter":o.settings.filter,"power":o.settings.power,
        "exposure":o.settings.exposure,"rebuild":o.settings.rebuild,
        "warmup":o.warmup,"setup_ms":init_ms,"elapsed_ms_including_io":begin.elapsed().as_secs_f64()*1e3,
        "as":r.place.world.report,"memory":g.memory_stats(),
        "reconstruction":r.mode().label(),"render_size":r.render_size(),
        "neural": r.mode().neural(),
        "coverage": if play && r.mode() == crate::dlss::Mode::REFERENCE {o.settings.coverage} else {0},
        "ray_order":["path","shadow","reflection_guide","coverage"],
        "ray_totals_for_captured_frames":ray_totals,
        "stage_order":["update","trace","reconstruct","display","gpu_total","host_including_wait",
            "extract","submit","fence_wait","host_excluding_fence","record_and_other"],
        "update_order":["blas","tlas"],
        "stats":stages.iter().map(|v|stats(v)).collect::<Vec<_>>(),
        "parts":rig.parts.iter().map(|p|&p.name).collect::<Vec<_>>(),
        "frames":frames
    });
    report["plantings"] = json!(o.plantings);
    report["batch"] = json!(o.batch);
    report["sky_coverage"] = json!(o.settings.sky_coverage);
    report["mesh_cache_mib"] = json!(o.settings.mesh_cache_mib);
    report["vertex_cache"] = json!(r.cache_report());
    report["mesh_stream"] = json!(o.mesh_stream);
    report["curve"] = json!(o.settings.curve);
    report["reinhard"] = json!(o.settings.curve == crate::renderer::Curve::Reinhard);
    // The camera sampler and the tree continuation budget are distinct.
    // Pairing tools need to know when several paths share a primary hit.
    if play && rig.animated && rig.has_portal && !o.settings.uniform {
        let nee = o.settings.nee;
        report["tree_sampling"] = json!({
            "primary_camera_samples":1,
            "bark_branches":if nee >= 4 {4} else {1},
            "leaf_branches":if nee >= 16 {2} else {1},
            "default_return_guide_probability_when_available":0.75,
            "leaf_return_guide_probability_with_panel_proposal":0.5,
            "leaf_conditional_vndf_probability_with_panel_proposal":0.375,
            "leaf_panel_vndf_probability_when_available":0.5,
            "light_budget_split_levels":[0,1]
        });
    }
    if let Some(retained) = &o.sequence.keyframes {
        report["keyframes"] = json!(retained);
    }
    if r.filter_ms.is_some() {
        report["filter_order"] = json!([
            "transmission",
            "reproject",
            "atrous_1",
            "atrous_2",
            "atrous_4",
            "coverage",
            "support",
            if record == Record::Layers {
                "sr_input_and_evaluate"
            } else {
                "glass_aa"
            }
        ]);
    }
    drop(r);
    drop(g);
    ensure!(
        gpu::validation_errors() == 0,
        "Vulkan validation errors in replay"
    );
    let mut output = new_file(dir, "report.json")?;
    serde_json::to_writer(&mut output, &report).context("write motion report")?;
    output.flush()?;
    println!(
        "{} frames, {record:?}, {}x{}, GPU p95 {:.3} ms, host incl. wait {:.3} ms",
        steps.len(),
        o.width,
        o.height,
        report["stats"][4]["p95"].as_f64().unwrap(),
        report["stats"][5]["p95"].as_f64().unwrap()
    );
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn check_retained_frame_indices_before_rendering() {
        for bad in ["", ",1", "0,", "2,2", "1,0", "-1", "65536", "a"] {
            assert!(keyframes(bad).is_err(), "{bad}");
        }
        let mut sequence = Sequence {
            count: Some(5),
            keyframes: Some(keyframes("0,2,4").unwrap()),
            record: Record::Analysis,
            ..Default::default()
        };
        assert_eq!(sequence.steps().unwrap().len(), 5);
        sequence.keyframes = Some(vec![5]);
        assert!(sequence.steps().is_err());
    }
}
