//! Hidden presentation and pause checks. These run against the real swapchain
//! without polling the player's devices or changing their saved preferences.
use super::{input::WALK_SPEED, *};

pub(crate) const PAUSE_FRAMES: u32 = 800;

// Check sr_display.comp against the full-size HDR image it receives.
// Use an independent CPU conversion and allow a single code of rounding.
fn display_error(hdr: &[[f32; 4]], pixels: &[[u8; 4]], s: Settings) -> u8 {
    assert_eq!(hdr.len(), pixels.len());
    let mut error = 0;
    for (linear, pixel) in hdr.iter().zip(pixels) {
        for (i, x) in linear[..3].iter().enumerate() {
            let v = s.curve.preview(*x * s.exposure.exp2());
            let srgb = if v <= 0.0031308 {
                12.92 * v
            } else {
                1.055 * v.powf(1. / 2.4) - 0.055
            };
            let observed = pixel[if s.bgra { 2 - i } else { i }];
            error = error.max(observed.abs_diff((srgb * 255.).round() as u8));
        }
    }
    error
}

impl Live {
    pub(super) fn run_smoke(&mut self, o: &Options) -> Result<()> {
        if o.smoke_pause {
            return self.check_pause(o);
        }
        if o.smoke_menu.is_some() {
            return self.review_menu(o);
        }
        if o.smoke_village.is_some() && self.living.is_some() {
            return self.check_living(o);
        }
        if o.smoke_village.is_some() && self.work.is_some() {
            return self.check_work(o);
        }
        if o.smoke_village.is_some() && self.bout.is_some() {
            if let Some(script) = std::env::var_os("ENGLANDRPG_BLOOD") {
                return self.review_blood(o, script.as_ref());
            }
            return self.check_combat(o);
        }
        if o.smoke_village.is_some() && self.player.is_some() {
            return self.check_player(o);
        }
        if o.smoke_village.is_some() {
            return self.check_village(o);
        }
        // Hidden windows may never receive WM_PAINT. Drive presentation
        // explicitly and leave a few attempts for swapchain recreation.
        let frames = o.smoke;
        for _ in 0..frames.saturating_add(8) {
            match self.frames {
                2 => self.input.hold_for_review(&[K::KeyD, K::ArrowRight]),
                4 => self.input.hold_for_review(&[]),
                5 => self.input.hold_for_review(&[K::KeyQ]),
                6 => {
                    self.input.hold_for_review(&[]);
                    self.press(K::KeyC, o);
                }
                7 => self.dirty = true,
                9 => self.press(K::KeyR, o),
                _ => {}
            }
            if self.draw(o)? {
                return Ok(());
            }
        }
        bail!("unable to present {frames} frames")
    }

    pub(super) fn finish_smoke(&mut self, o: &Options, times: &[f64]) -> Result<()> {
        let [width, height] = self.chain.output();
        let r = &mut self.renderer;
        let order = [
            "acquire",
            "simulation",
            "extract",
            "input",
            "record_and_other",
            "submit",
            "fence_wait",
            "present",
            "host_through_present",
            "update",
            "trace",
            "reconstruct",
            "display_and_copy",
            "gpu_total",
        ];
        let stages = order
            .iter()
            .enumerate()
            .map(|(i, name)| {
                (
                    *name,
                    stats(&self.timing.iter().map(|t| t[i]).collect::<Vec<_>>()),
                )
            })
            .collect::<std::collections::BTreeMap<_, _>>();
        let report = json!({"width":width,"height":height,
            "reconstruction":r.mode().label(),"render_size":r.render_size(),
            "device":r.g.name,"driver_raw":r.g.driver,"validation":o.validate,
            "hidden":true,"present_mode":format!("{:?}", self.chain.mode),"warmup":o.warmup,
            "presentation":self.pause.active.nvidia.presentation,
            "memory":r.g.memory_stats(),"ms":stages});
        println!("WSI {report}");
        let c = r.capture()?;
        ensure!(
            c.rgb.iter().flatten().all(|v| v.is_finite() && *v >= 0.),
            "invalid viewer capture"
        );
        if o.settings.power > 0. && !self.playback.blackout {
            ensure!(c.rgb.iter().any(|v| v[0] > 0.), "empty viewer");
            ensure!(
                c.pixels.len() == width as usize * height as usize
                    && c.pixels.iter().any(|v| v[..3].iter().any(|&b| b != 0))
                    && c.pixels.iter().all(|v| v[3] == 255),
                "incomplete or black presentation image"
            );
        }
        println!(
            "Presented {} frames, {} samples after reset, last GPU ms {:?}",
            self.frames, r.samples, times
        );
        Ok(())
    }

    fn check_pause(&mut self, o: &Options) -> Result<()> {
        // Endpoint in presented frames, keys for this interval, expected
        // accumulated samples. The last moving frame is sample one.
        let stages: &[(&str, u32, &[K], u32)] = &[
            ("guided", 10, &[], 1),
            ("pause", 11, &[K::Space], 2),
            ("threshold", 777, &[], 768),
            ("free", 778, &[K::KeyC], 769),
            ("settled", 779, &[K::KeyC, K::KeyP, K::Space], 770),
            ("step", 780, &[K::KeyD, K::ArrowRight], 1),
            ("still", 781, &[], 2),
            ("off", 782, &[K::KeyO], 3),
            ("hold_off", 783, &[], 4),
            ("on", 784, &[K::KeyO], 5),
            ("hold_on", 785, &[], 6),
            ("resume", 786, &[K::KeyP], 1),
            ("moving_off", 787, &[K::KeyO], 1),
            ("moving_on", 788, &[K::KeyO], 1),
            ("retake", 789, &[K::Space, K::KeyD, K::ArrowRight], 1),
            ("rise", 790, &[K::KeyE], 1),
            ("hover", 791, &[], 2),
            ("land", 792, &[K::KeyC], 1),
            ("landed", 793, &[], 2),
            ("return", 794, &[K::KeyP], 1),
            ("camera_only", 795, &[K::KeyG, K::KeyL, K::KeyB], 1),
            ("hinge_only", 796, &[K::KeyG], 1),
            ("panel_only", 797, &[K::KeyG, K::KeyL], 1),
            ("wind_only", 798, &[K::KeyL, K::KeyB], 1),
            ("together", 799, &[K::KeyG, K::KeyL], 1),
            ("end", PAUSE_FRAMES, &[], 1),
        ];
        let mut rows = Vec::new();
        let mut attempts = 0;
        // Hidden windows have no OS focus. Exercise the local input
        // state, including a complete tap and repeated power changes.
        self.input.focus(true);
        for &(stage, end, keys, samples) in stages {
            let before = self.renderer.camera;
            let phase = self.playback.phase;
            let wind = self.playback.wind;
            let tap = matches!(end, 780 | 789);
            if end == 779 {
                // The same-size swapchain must survive recreation with
                // its paused radiance and accumulated samples intact.
                self.dirty = true;
            }
            for &key in keys {
                ensure!(
                    self.input.key(key, ElementState::Pressed, false, false),
                    "{stage} ignored {key:?}"
                );
                self.press(key, o);
                // Both movement edges arrive before we draw again. The
                // first manual frame must consume each tap exactly once.
                if tap {
                    self.input.key(key, ElementState::Released, false, false);
                }
            }
            // Steer against the arrow tap. A ground step must include
            // the pointer contribution exactly once in its curved path.
            const POINTER: f32 = -30. * 0.002;
            if end == 789 {
                self.pointer_look(POINTER, 0.);
            }
            while self.frames < end {
                attempts += 1;
                ensure!(attempts <= PAUSE_FRAMES + 8, "{stage} failed to present");
                self.draw(o)?;
            }
            if !tap {
                for &key in keys {
                    self.input.key(key, ElementState::Released, false, false);
                }
            }
            let r = &mut self.renderer;
            let p = &self.playback;
            let paused = matches!(end, 11..=785 | 789..=793);
            let manual = matches!(end, 778 | 780..=785 | 789..=793);
            let flight = matches!(end, 778 | 790 | 791);
            let off = matches!(end, 782 | 783 | 787);
            let channels = match end {
                795 => [false; 3],
                796 => [false, true, false],
                797 => [true, false, false],
                798 => [false, false, true],
                _ => [true; 3],
            };
            ensure!(
                p.running != paused
                    && p.follow != manual
                    && self.grounded != flight
                    && p.blackout == off
                    && [p.light, p.hinge, p.breeze] == channels
                    && (wind == p.wind) == (paused || !p.breeze),
                "{stage} unexpected playback state"
            );
            // A moving camera always has one raw sample. Only the submitted
            // history bit can distinguish a continuation from a full cut.
            let history = !matches!(end, 786 | 792 | 794);
            let pose = |phase: [f64; 3], wind: f64| {
                self.rig.pose(Time {
                    camera: 0.,
                    light: tour::panel(phase[1]),
                    rigid: tour::hinge(phase[2]),
                    wind: wind as f32,
                })
            };
            let mut a = pose(phase, wind)?;
            let mut b = pose(p.phase, p.wind)?;
            a.camera = before;
            b.camera = if manual {
                r.camera
            } else {
                let floor = self.footing.as_ref().context("missing tour footing")?;
                tour::camera(p.phase[0], floor)
            };
            if off {
                b.gain = 0.;
            }
            // Only the first interval spans multiple moving frames.
            if end > 10 {
                r.check_present(stage, &a, &b, history)?;
            }
            if end >= 794 {
                // These intervals are exactly one presented frame. Test
                // continuation from the old phase, including paused channels.
                let dt = f64::from(1.0f32 / 60.);
                for (i, active) in [true, p.light, p.hinge].into_iter().enumerate() {
                    let expected = if active {
                        (phase[i] + dt / tour::PERIOD).rem_euclid(1.)
                    } else {
                        phase[i]
                    };
                    ensure!(p.phase[i] == expected, "{stage} lost phase {i}");
                }
                if p.breeze {
                    ensure!(p.wind == (wind + dt) % 86400., "{stage} lost wind phase");
                }
                // A moving camera alone leaves the acceleration structures
                // untouched. Compare extracted transforms so absent foliage
                // and a stationary hinge require no spurious updates.
                let blades = self
                    .rig
                    .parts
                    .iter()
                    .filter(|part| part.kind == motion::Kind::Foliage)
                    .count() as u32;
                let bottom = if a.wind == b.wind { 0 } else { blades };
                let top = u32::from(
                    a.transforms != b.transforms
                        || bottom > 0
                        || (a.wind != b.wind && r.world.stem_count() > 0),
                );
                ensure!(
                    r.world.updates == [bottom, top],
                    "{stage} expected [{bottom}, {top}] updates, got {:?}",
                    r.world.updates
                );
            }
            if tap {
                ensure!(
                    before.eye != r.camera.eye && before.forward != r.camera.forward,
                    "{stage} did not move and turn"
                );
                if end == 789 {
                    let mut expected = before;
                    turn(&mut expected, POINTER + 1. / 60., 0.);
                    let right = (before.forward + expected.forward)
                        .cross(Vec3::Z)
                        .normalize();
                    // Ground level varies even during a short strafe.
                    let floor = self.footing.as_ref().context("missing tour footing")?;
                    let step = floor.step(before.eye, right * (WALK_SPEED / 60.));
                    ensure!(
                        expected.forward.distance(r.camera.forward) < 2.0e-6
                            && step.distance(r.camera.eye) < 0.000025,
                        "{stage} inconsistent mouse and keyboard turn"
                    );
                }
            } else if matches!(end, 790 | 792) {
                let dz = if flight { WALK_SPEED } else { -WALK_SPEED } / 60.;
                ensure!(
                    before.forward == r.camera.forward
                        && before.eye.truncate() == r.camera.eye.truncate()
                        && (r.camera.eye.z - before.eye.z - dz).abs() < 1.0e-6
                        && (flight
                            || self.footing.as_ref().is_some_and(|floor| {
                                floor.step(before.eye, Vec3::ZERO) == r.camera.eye
                            })),
                    "{stage} unexpected vertical movement"
                );
            } else {
                ensure!((before == r.camera) == paused, "{stage} camera motion");
            }
            ensure!(
                r.samples == samples,
                "{stage} expected {samples} samples, got {}",
                r.samples
            );
            let c = r.capture()?;
            ensure!(
                c.rgb.iter().flatten().all(|v| v.is_finite() && *v >= 0.),
                "{stage} invalid film"
            );
            let y = c
                .rgb
                .iter()
                .map(|v| {
                    0.2126 * f64::from(v[0]) + 0.7152 * f64::from(v[1]) + 0.0722 * f64::from(v[2])
                })
                .sum::<f64>()
                / c.rgb.len() as f64;
            let lit = c.pixels.iter().filter(|v| v[..3] != [0; 3]).count();
            // Compare the actual output-size HDR against the presented
            // bytes. The path tracer's raw mean is on a different grid.
            let error = if samples > 768 || matches!(end, 782..=785 | 787..=788) {
                Some(display_error(&r.presented_hdr()?, &c.pixels, r.settings))
            } else {
                None
            };
            rows.push(json!({
                "stage":stage, "frame":end, "samples":r.samples, "mean_y":y, "lit_pixels":lit,
                "max_display_error":error, "running":p.running, "guided":p.follow,
                "blackout":p.blackout, "grounded":self.grounded, "wind":p.wind,
                "phase":p.phase, "channels":channels, "updates":r.world.updates,
                "history":(end > 10).then_some(history), "lamp":b.light[0].to_array(),
                "eye":r.camera.eye.to_array(),
                "forward":r.camera.forward.to_array()
            }));
            ensure!(
                (y == 0.) == off && (lit == 0) == off,
                "{stage} unexpected light, mean {y}, {lit} lit pixels"
            );
            ensure!(
                error.is_none_or(|e| e <= 1),
                "{stage} display differs from reconstructed HDR by {error:?} codes"
            );
        }
        let report = json!({
            "device":self.renderer.g.name, "validation":o.validate, "frames":self.frames,
            "width": self.chain.extent.width, "height":self.chain.extent.height, "stages":rows
        });
        println!("PAUSE {report}");
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reconstructed_hdr_obeys_the_display_curve_and_channel_order() {
        let mut s = Options::parse(["room".to_string()].into_iter())
            .unwrap()
            .settings;
        let hdr = [[1., 0.5, 0.001, 0.]];
        let mut pixels = [[255, 188, 3, 255]];
        assert_eq!(display_error(&hdr, &pixels, s), 0);
        s.exposure = 1.;
        s.curve = renderer::Curve::Reinhard;
        s.bgra = true;
        pixels[0] = [7, 188, 213, 255];
        assert_eq!(display_error(&hdr, &pixels, s), 0);
        pixels[0][1] += 2;
        assert_eq!(display_error(&hdr, &pixels, s), 2);
    }
}
