//! Drive the production gesture and travel paths at a repeatable cadence.
use super::*;
use glam::Vec2;
use std::time::Duration;

/// Moments of a replay to keep, in sixtieths of a second.
const PICTURES: [u32; 25] = [
    12, 33, 44, 47, 50, 61, 89, 112, 119, 123, 127, 134, 160, 182, 209, 248, 270, 296, 326, 359,
    374, 401, 442, 482, 539,
];

/// The replayed encounter, in sixtieths of a second. One swing at a
/// distance, then four with a step in and out again. Their paths differ to
/// exercise lateral, overhead and rising cuts.
const SWINGS: [(u32, Vec2); 5] = [
    (16, Vec2::new(-7.0, -1.0)),
    (90, Vec2::new(-8.0, -3.0)),
    (154, Vec2::new(5.0, -7.0)),
    (226, Vec2::new(2.0, 8.0)),
    (299, Vec2::new(-7.0, -5.0)),
];
const STEPS: [(K, u32, u32); 8] = [
    (K::KeyW, 99, 114),
    (K::KeyS, 130, 158),
    (K::KeyW, 159, 171),
    (K::KeyS, 186, 208),
    (K::KeyW, 219, 239),
    (K::KeyS, 249, 273),
    (K::KeyW, 316, 338),
    (K::KeyS, 362, 386),
];
/// He raises his guard and lowers it again.
const GUARD: [(u32, bool); 2] = [(190, true), (208, false)];

/// What the player does at one of these moments.
pub(super) fn script(moment: u32) -> Vec<Act> {
    let mut acts = vec![];
    for (key, from, to) in STEPS {
        if moment == from || moment == to {
            acts.push(Act::Key(key, moment == from));
        }
    }
    for (start, motion) in SWINGS {
        if moment == start || moment == start + 20 {
            acts.push(Act::Strike(moment == start));
        }
        if (start..start + 20).contains(&moment) {
            let turn = Vec2::ZERO;
            acts.push(Act::Point { motion, turn });
        }
    }
    let guard = GUARD.iter().filter(|g| g.0 == moment);
    acts.extend(guard.map(|g| Act::Guard(g.1)));
    acts
}

impl Live {
    /// Begin the encounter again with the man at this viewpoint. Without
    /// room for both, everything stays as it was.
    pub(super) fn restart_duel(&mut self, place: scene::Camera) -> Result<()> {
        let floor = self.footing.as_mut().unwrap();
        let bout = self.bout.as_mut().context("no active encounter")?;
        // What the player did up to now belongs to the old encounter.
        bout.listen(&mut self.input, Instant::now(), 0., false);
        bout.restart(place, floor)?;
        if let Some(gate) = &mut self.gate {
            gate.reset(floor);
        }
        if let Some(job) = &mut self.errand {
            job.reset();
        }
        self.grounded = true;
        self.input.clear_pending();
        self.playback.follow = false;
        player::cut(&mut self.renderer, &mut self.player, place);
        Ok(())
    }

    /// Set the man down at a viewpoint. An encounter begins again there.
    pub(super) fn visit(&mut self, place: scene::Camera) {
        if self.bout.is_none() {
            self.grounded = true;
            self.input.clear_pending();
            self.playback.follow = false;
            player::cut(&mut self.renderer, &mut self.player, place);
        } else if self.restart_duel(place).is_err() {
            self.cue = ("There is no room for an encounter there", 2.4);
        }
    }

    /// Hand over what the player does during image `i` of the replayed
    /// encounter, at `hz` images a second. Every act keeps its own moment, so
    /// each display replays the same fight.
    pub(super) fn script_fight(&mut self, i: u32, hz: u32) {
        let Some(bout) = &mut self.bout else { return };
        let end = f64::from(i + 1) / f64::from(hz);
        for moment in (60 * i).div_ceil(hz)..(60 * (i + 1)).div_ceil(hz) {
            let age = Duration::from_secs_f64(end - f64::from(moment) / 60.);
            for act in script(moment) {
                bout.hear(act, age, 1. / hz as f32);
            }
        }
    }

    pub(super) fn check_combat(&mut self, o: &Options) -> Result<()> {
        let dir = o.smoke_village.as_ref().unwrap();
        fs::create_dir_all(dir)?;
        self.bout.as_ref().unwrap().duel.await_blood();
        let mut movie = (o.sequence.record == replay::Record::Movie)
            .then(|| File::create_new(dir.join("preview.rgba")))
            .transpose()?;
        let mut poses = std::env::var_os("ENGLANDRPG_COMBAT_POSES")
            .map(|_| File::create_new(dir.join("poses.ndjson")).map(BufWriter::new))
            .transpose()?;
        let mut guides = std::env::var_os("ENGLANDRPG_COMBAT_GUIDES")
            .map(|_| {
                crate::renderer::diagnostics::Guides::create(
                    &self.renderer,
                    &dir.join("guides.egd"),
                )
            })
            .transpose()?;
        // The script counts sixtieths of a second. The display may be faster.
        let hz: u32 = match std::env::var("ENGLANDRPG_COMBAT_HZ") {
            Ok(text) => text.parse().context("display rate of a replay")?,
            Err(_) => 60,
        };
        ensure!((60..=480).contains(&hz), "a replay shows 60 to 480 images");
        self.replay_hz = hz as f32;
        if let Ok(text) = std::env::var("ENGLANDRPG_COMBAT_CLOSE") {
            let (man, offset): (usize, [f32; 3]) = serde_json::from_str(&text)?;
            ensure!(man < 2, "there are two men");
            self.close = Some((man, offset.into()));
        }
        let image = |moment: u32| (moment * hz).div_ceil(60);
        let count = image(if std::env::var_os("ENGLANDRPG_COMBAT_SETTLE").is_some() {
            540
        } else {
            360
        });
        let wounds = flesh_review::Case::read()?;
        let count = wounds.as_ref().map_or(count, |w| w.frames);
        let mut attempts = 0;
        let mut submitted = None;
        let mut samples = Vec::new();
        while self.frames < count {
            let i = self.frames;
            attempts += 1;
            ensure!(attempts < count + 24, "combat review stalled");
            if submitted != Some(i) {
                submitted = Some(i);
                if let Some(case) = &wounds {
                    case.prepare(self, i);
                }
                if wounds.as_ref().is_none_or(|w| w.fight) {
                    self.script_fight(i, hz);
                }
            }
            let before = Instant::now();
            self.draw(o)?;
            if self.frames == i {
                continue;
            }
            samples.push(before.elapsed().as_secs_f64() * 1000.);
            if let Some(out) = &mut guides {
                out.append(&mut self.renderer, i)?;
            }
            if let Some(out) = &mut poses {
                self.bout.as_ref().unwrap().duel.export_poses(out)?;
            }
            if let Some(file) = &mut movie {
                file.write_all(&self.presented_pixels("combat")?)?;
            }
            if wounds.as_ref().is_some_and(|w| w.saves(i)) {
                self.save_presented(dir, &format!("wound-{i:03}"))?;
            } else if wounds.is_some() {
                continue;
            }
            if let Some(moment) = PICTURES.iter().find(|p| image(**p) == i) {
                self.save_presented(dir, &format!("combat-{moment:03}"))?;
            }
        }
        if let Some(out) = guides {
            out.finish()?;
        }
        if let Some(out) = &mut poses {
            out.flush()?;
        }
        let mut report = self.bout.as_ref().unwrap().duel.report();
        println!("Combat    {report}");
        report["step_hz"] = json!(hz);
        report["output"] = json!(self.chain.output());
        report["draw_ms"] = json!(samples);
        serde_json::to_writer_pretty(File::create_new(dir.join("combat.json"))?, &report)?;
        Ok(())
    }
}
