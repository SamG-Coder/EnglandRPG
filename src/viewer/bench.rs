//! Speed figures from the real live loop, in a hidden window. The clock
//! steps exactly one sixtieth of a second per drawn frame and the controls
//! follow a script, so every build draws the same pictures. Only the time
//! they take can vary. Nothing is read back until the last frame is done.
use super::{player_review::steer, *};
use crate::clock::Row;
use glam::Vec2;
use std::{collections::BTreeMap, hash::Hasher};

/// Drawn before the figures start, standing in the home view.
pub(crate) const WARM: u32 = 60;
/// One pass over the walk or the scripted fight.
const ROUND: u32 = 360;

struct Frame {
    gpu: f64,
    flight: f64,
    cpu: Row,
    passes: Row,
}

/// A digest of every finished picture, in place of speed figures.
struct Pictures {
    every: u32,
    digests: Vec<String>,
}

pub(super) struct Bench {
    path: std::path::PathBuf,
    frames: Vec<Frame>,
    pictures: Option<Pictures>,
}

fn digest(picture: &[u8]) -> String {
    let mut hash = std::hash::DefaultHasher::new();
    hash.write(picture);
    format!("{:016x}", hash.finish())
}

/// Columns by name, one value per timed frame. A pass can sit out a frame.
fn columns<'a>(rows: impl Iterator<Item = &'a Row> + Clone) -> serde_json::Value {
    let mut table = BTreeMap::<_, Vec<f64>>::new();
    for (i, row) in rows.enumerate() {
        for &(name, ms) in row {
            let column = table.entry(name).or_default();
            column.resize(i, 0.);
            column.push(ms);
        }
    }
    let count = table.values().map(Vec::len).max().unwrap_or(0);
    for column in table.values_mut() {
        column.resize(count, 0.);
    }
    json!(table)
}

impl Bench {
    pub(super) fn new(o: &Options) -> Option<Self> {
        let path = o.bench.clone()?;
        crate::clock::start();
        Some(Self {
            path,
            frames: Vec::with_capacity(o.review_live? as usize),
            pictures: o.pictures.map(|every| Pictures {
                every,
                digests: Vec::new(),
            }),
        })
    }

    /// The frame's fence has passed and nothing else is on the queue.
    pub(super) fn completed(&mut self, gpu: f64, r: &mut Renderer, chain: &Chain) -> Result<()> {
        crate::clock::lap("present");
        self.frames.push(Frame {
            gpu,
            flight: r.q.flight_ms,
            cpu: crate::clock::take(),
            passes: r.q.passes.clone(),
        });
        if let Some(p) = &mut self.pictures {
            let bytes = r.preview_bytes()?;
            let shown = p.digests.len() as u32;
            p.digests.push(digest(&bytes));
            if p.every > 0 && shown >= WARM && (shown - WARM).is_multiple_of(p.every) {
                let stem = self.path.with_extension("");
                let path = format!("{}-{:04}.png", stem.display(), shown - WARM);
                let bytes = village_review::rgba(bytes, chain);
                village_review::write_png(path.as_ref(), &bytes, chain.output())?;
            }
        }
        Ok(())
    }

    /// Any change to an earlier frame survives in the temporal history, so
    /// equal digests of the final picture stand for its whole last round.
    pub(super) fn report(self, live: &mut Live, validation: bool, picture: &[u8]) -> Result<()> {
        let stem = self.path.file_stem().context("name the new file")?;
        let stem = stem.to_string_lossy().into_owned();
        let timed = &self.frames[WARM as usize..];
        let r = &live.renderer;
        let report = json!({
            "version":1, "device":r.g.name, "driver_raw":r.g.driver, "validation":validation,
            "output":live.chain.output(), "render_size":r.render_size(),
            "reconstruction":r.mode().label(), "neural":r.mode().neural().is_some(),
            "present_mode":format!("{:?}", live.chain.mode), "images":live.chain.image_count(),
            "presentation":live.pause.active.nvidia.presentation,
            "warm":WARM, "round":ROUND, "frames":timed.len(), "step_hz":60,
            "actors":live.rig.actors(), "fight":live.duel.as_ref().map(|d| d.report()),
            "memory":r.g.memory_stats(), "structures":r.world.report,
            "picture":digest(picture), "pictures":self.pictures.map(|p| p.digests),
            "gpu":timed.iter().map(|f| f.gpu).collect::<Vec<_>>(),
            "flight":timed.iter().map(|f| f.flight).collect::<Vec<_>>(),
            "cpu":columns(timed.iter().map(|f| &f.cpu)),
            "passes":columns(timed.iter().map(|f| &f.passes)),
        });
        let mut file = BufWriter::new(File::create_new(&self.path)?);
        serde_json::to_writer(&mut file, &report)?;
        file.flush()?;
        live.save_presented(self.path.parent().unwrap(), &stem)?;
        println!("Bench     {}", self.path.display());
        Ok(())
    }
}

impl Live {
    /// Set the controls for the next frame, right after the last was queued.
    pub(super) fn drive_bench(&mut self) -> Result<()> {
        // Sound levels follow the window focus. Mix them without a device.
        self.input.focus(true);
        let Some(frame) = self.frames.checked_sub(WARM) else {
            return Ok(());
        };
        // Every round starts at home with fresh history on the same path.
        let i = frame % ROUND;
        if self.duel.is_some() {
            if i == 0 {
                self.restart_duel()?;
            }
            self.script_fight(i);
        } else {
            if i == 0 {
                player::cut(&mut self.renderer, &mut self.player, self.home);
            }
            steer(&mut self.input, i);
        }
        Ok(())
    }

    /// The gestures and the step of the combat review, on the same frames.
    fn script_fight(&mut self, i: u32) {
        let duel = self.duel.as_mut().unwrap();
        self.input.hold_for_review(if (72..=96).contains(&i) {
            &[K::KeyW]
        } else {
            &[]
        });
        for (start, dir) in [
            (16, Vec2::new(-7., -1.)),
            (94, Vec2::new(-8., -3.)),
            (155, Vec2::new(5., -7.)),
            (224, Vec2::new(2., 8.)),
            (287, Vec2::new(-7., -5.)),
        ] {
            if i == start {
                duel.press(true);
            }
            if (start..start + 20).contains(&i) {
                duel.drag(dir);
            }
            if i == start + 20 {
                duel.press(false);
            }
        }
        if i == 192 {
            duel.cover(true);
        }
        if i == 218 {
            duel.cover(false);
        }
    }
}

#[test]
fn columns_keep_frames_aligned_when_a_pass_sits_out() {
    let rows: [Row; 3] = [
        vec![("trace", 1.)],
        vec![("sky", 5.), ("trace", 2.)],
        vec![("trace", 3.)],
    ];
    assert_eq!(
        columns(rows.iter()),
        json!({"sky":[0., 5., 0.], "trace":[1., 2., 3.]})
    );
    assert_eq!(columns([].iter()), json!({}));
}
