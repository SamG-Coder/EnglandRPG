//! Grounded movement, independent orbit, physical stops and direction changes.
//! Record the colour actually presented by the live swapchain without touching
//! the desktop or moving an OS pointer.
use super::*;

const LENGTH: u32 = 360;

pub(super) fn steer(input: &mut Input, frame: u32) {
    use K::*;
    input.hold_for_review(match frame % LENGTH {
        24..=95 => &[KeyW],
        96..=169 => &[ShiftLeft, KeyW],
        170..=207 => &[KeyW, ArrowRight],
        208..=235 => &[KeyA],
        256..=303 => &[ArrowRight],
        304..=334 => &[KeyS],
        _ => &[],
    });
}

impl Live {
    pub(super) fn check_player(&mut self, o: &Options) -> Result<()> {
        let dir = o.smoke_village.as_ref().unwrap();
        fs::create_dir_all(dir)?;
        let mut movie = (o.sequence.record == replay::Record::Movie)
            .then(|| File::create_new(dir.join("preview.rgba")))
            .transpose()?;
        let mut sound = self
            .audio
            .as_ref()
            .map(|_| {
                crate::sound::Recorder::new(BufWriter::new(File::create_new(
                    dir.join("sound.wav"),
                )?))
            })
            .transpose()?;
        let mut footfalls = Vec::new();
        let mut path = Vec::with_capacity(LENGTH as usize);
        let mut walked = 0.;
        let mut ran = 0.;
        let mut attempts = 0;
        let mut orbit = None;
        while self.frames < LENGTH {
            let i = self.frames;
            attempts += 1;
            ensure!(
                attempts < LENGTH + 24,
                "player review could not acquire a frame"
            );
            let before = self.renderer.camera.eye;
            steer(&mut self.input, i);
            self.draw(o)?;
            if self.frames == i {
                continue;
            }
            let control = self.renderer.camera;
            let xy = control.eye.truncate();
            ensure!(
                self.grounded && self.footing.as_ref().unwrap().clear(xy),
                "unwalkable player position at {i}"
            );
            let travel = xy.distance(before.truncate());
            ensure!(travel <= 4.05 / 60., "jump in player position at {i}");
            match i {
                24..=95 => walked += travel,
                96..=169 => ran += travel,
                256 => orbit = Some(control),
                303 => {
                    let start = orbit.unwrap();
                    ensure!(
                        control.eye.distance(start.eye) < 0.001
                            && control.forward.distance(start.forward) > 0.2,
                        "orbit moved player"
                    );
                }
                _ => {}
            }
            path.push([control.eye.x, control.eye.y, control.eye.z, travel * 60.]);
            if let (Some(recorder), Some(audio)) = (&mut sound, &self.audio) {
                let field = self.renderer.sound_field()?;
                if let Some(step) = recorder.moving_frame(field, audio.motion)? {
                    ensure!(!(256..=303).contains(&i), "orbit triggered a step at {i}");
                    footfalls.push((i, step));
                }
            }
            if let Some(file) = &mut movie {
                file.write_all(&self.presented_pixels("player")?)?;
            }
            if matches!(
                i,
                20 | 54 | 83 | 105 | 128 | 140 | 163 | 188 | 217 | 244 | 278 | 302 | 321 | 356
            ) {
                self.save_presented(dir, &format!("player-{i:03}"))?;
            }
        }
        if let Some(recorder) = sound {
            recorder.finish()?;
            ensure!(
                footfalls.iter().any(|(_, f)| f.right) && footfalls.iter().any(|(_, f)| !f.right),
                "expected audible footfalls on both feet"
            );
        }
        println!("Player    walked {walked:.3} m    ran {ran:.3} m    {LENGTH} frames");
        let report = json!({"output":self.chain.output(),"step_hz":60,
            "walk_metres":walked,"run_metres":ran,"eye_xyz_speed":path,"footfalls":footfalls});
        serde_json::to_writer_pretty(File::create_new(dir.join("travel.json"))?, &report)?;
        ensure!(
            walked > 0.2 && ran > 0.2,
            "expected a clear path in front of the fitted resident"
        );
        self.check_player_cuts(o, dir)?;
        Ok(())
    }

    // Keep these cuts out of the continuous movie and its audio track.
    fn check_player_cuts(&mut self, o: &Options, dir: &std::path::Path) -> Result<()> {
        self.input.hold_for_review(&[]);
        for (key, name) in [
            (K::Digit3, "cottage"),
            (K::Digit6, "church"),
            (K::Digit7, "pond"),
            (K::F7, "barn"),
            (K::Digit2, "cart"),
            (K::KeyR, "home"),
        ] {
            let Some(goal) = self
                .visits
                .at(key)
                .or((key == K::KeyR).then_some(self.home))
            else {
                continue;
            };
            self.press(key, o);
            let end = self.frames + 24;
            for _ in 0..32 {
                self.draw(o)?;
                ensure!(
                    self.grounded
                        && self.renderer.camera.eye.distance(goal.eye) < 0.001
                        && self
                            .renderer
                            .camera
                            .forward
                            .abs_diff_eq(chase::control(goal.eye, goal.forward).forward, 1e-5),
                    "player position or framing drifted during the cut to {name}"
                );
                if self.frames == end {
                    break;
                }
            }
            ensure!(self.frames == end, "player cut stalled at {name}");
            self.save_presented(dir, name)?;
        }
        Ok(())
    }
}
