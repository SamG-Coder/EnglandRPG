//! Optional fitting diagnostic. Record the same solver states used for
//! rendering, without allocating Village meshes, a GPU or render targets.
use super::*;
use anyhow::{Result, ensure};
use serde::Deserialize;
use std::{
    fs::File,
    io::{BufWriter, Write},
    path::PathBuf,
};

#[derive(Deserialize)]
struct Fitting {
    yaw: f32,
    motion: Walk,
    items: Vec<Item>,
}

#[derive(Deserialize)]
struct Item {
    asset: String,
    fabric: Option<Fabric>,
    vertices: usize,
}

#[test]
#[ignore = "uses a prepared walking fitting"]
fn sample_sewn_panels() -> Result<()> {
    let path = PathBuf::from(std::env::var("PEOPLE_WALK")?);
    let fit: Fitting = serde_json::from_reader(File::open(&path)?)?;
    fit.motion.validate()?;
    let end = ((fit.motion.end() + 0.60) * RATE).ceil() as u32;
    let mut sim = Simulation::new(Arc::new(fit.motion), Quat::from_rotation_z(fit.yaw));
    let mut budget = Budget::default();
    for item in fit.items {
        let Some(fabric) = item.fabric else {
            continue;
        };
        ensure!(
            item.asset
                .bytes()
                .all(|b| b.is_ascii_alphanumeric() || b == b'-' || b == b'_'),
            "invalid garment name"
        );
        let piece = Pattern::load(
            &path.with_file_name(format!("{}.cloth", item.asset)),
            fabric,
            item.vertices,
            &mut budget,
        )?;
        sim.add(&piece, Region::Lower, &mut vec![]);
    }
    ensure!(sim.len() > 0, "no simulated clothing");
    let mut file = BufWriter::new(File::create_new(path.with_extension("panels.bin"))?);
    let weather = Sample::default();
    let mut duration = std::time::Duration::ZERO;
    for tick in 0..=end {
        let start = std::time::Instant::now();
        let step = sim.sample(tick as f32 / RATE, weather);
        duration += start.elapsed();
        for p in step {
            assert!(
                p.displacement.is_finite()
                    && p.rotation.is_finite()
                    && p.rotation.length_squared() > 0.95
            );
        }
        if tick % 10 == 0 {
            file.write_all(bytemuck::cast_slice(step))?;
        }
    }
    file.flush()?;
    eprintln!(
        "{} steps at 120 Hz, {} nodes, {:.3} ms/step",
        end + 1,
        sim.len(),
        duration.as_secs_f64() * 1000. / f64::from(end + 1)
    );
    Ok(())
}

impl Simulation {
    /// Individual CPU service time. These pieces normally run in parallel.
    pub(crate) fn item_times(&mut self) -> Vec<serde_json::Value> {
        let air = Air {
            velocity: Vec3::ZERO,
            moisture: 0.,
            ticks: 1.,
        };
        let mut times = vec![Vec::with_capacity(400); self.garments.len()];
        for i in 0..420 {
            let frame = self.walk.sample(i as f32 * STEP);
            let mut rest = &mut self.draw[..];
            for (g, t) in self.garments.iter_mut().zip(&mut times) {
                let (out, tail) = rest.split_at_mut(g.nodes.len());
                let start = std::time::Instant::now();
                g.integrate(&frame, i == 0, air, Some(out));
                let us = start.elapsed().as_secs_f64() * 1e6;
                std::hint::black_box(&out);
                if i >= 20 {
                    t.push(us);
                }
                rest = tail;
            }
        }
        self.garments
            .iter()
            .zip(times)
            .map(|(g, t)| {
                serde_json::json!({
                    "points":g.nodes.len(),"free":g.nodes.iter().filter(|n|n.travel>0.).count(),
                    "step_us":crate::stats(&t)
                })
            })
            .collect()
    }
}
