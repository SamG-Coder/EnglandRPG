//! Drive the production gesture and travel paths at a repeatable cadence.
use super::*;
use glam::Vec2;

impl Live {
    pub(super) fn restart_duel(&mut self) -> Result<()> {
        let duel = self.duel.as_mut().context("no active duel")?;
        duel.reset(
            self.home.eye,
            self.home.forward,
            self.footing.as_ref().unwrap(),
        )?;
        self.grounded = true;
        self.input.clear_pending();
        self.playback.follow = false;
        player::cut(&mut self.renderer, &mut self.player, self.home);
        Ok(())
    }

    pub(super) fn check_combat(&mut self, o: &Options) -> Result<()> {
        let dir = o.smoke_village.as_ref().unwrap();
        fs::create_dir_all(dir)?;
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
        let count = if std::env::var_os("ENGLANDRPG_COMBAT_SETTLE").is_some() {
            540
        } else {
            360
        };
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
                let i = if wounds.as_ref().is_none_or(|w| w.fight) {
                    i
                } else {
                    u32::MAX
                };
                let duel = self.duel.as_mut().unwrap();
                // First swing at a distance, then walk into range. Distinct
                // paths exercise lateral, overhead and rising trajectories.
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
                self.duel.as_ref().unwrap().export_poses(out)?;
            }
            if let Some(file) = &mut movie {
                file.write_all(&self.presented_pixels("combat")?)?;
            }
            if wounds.as_ref().is_some_and(|w| w.saves(i)) {
                self.save_presented(dir, &format!("wound-{i:03}"))?;
            } else if wounds.is_some() {
                continue;
            }
            if matches!(
                i,
                12 | 33
                    | 44
                    | 47
                    | 50
                    | 61
                    | 89
                    | 112
                    | 119
                    | 123
                    | 127
                    | 134
                    | 160
                    | 182
                    | 209
                    | 248
                    | 270
                    | 296
                    | 326
                    | 359
                    | 374
                    | 401
                    | 442
                    | 482
                    | 539
            ) {
                self.save_presented(dir, &format!("combat-{i:03}"))?;
            }
        }
        if let Some(out) = guides {
            out.finish()?;
        }
        if let Some(out) = &mut poses {
            out.flush()?;
        }
        let mut report = self.duel.as_ref().unwrap().report();
        println!("Combat    {report}");
        report["step_hz"] = json!(60);
        report["output"] = json!(self.chain.output());
        report["draw_ms"] = json!(samples);
        serde_json::to_writer_pretty(File::create_new(dir.join("combat.json"))?, &report)?;
        Ok(())
    }
}
