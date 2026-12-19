//! Exercise the live Windows window, including mode switches, shortcuts
//! and handling. Read back the very bytes presented to the swapchain.
use super::*;
use crate::dlss::Mode;
use std::path::Path;

pub(crate) const VILLAGE_FRAMES: u32 = 794;

impl Live {
    fn save_presented(&mut self, path: &Path, stem: &str) -> Result<()> {
        let mut pixels = self.renderer.preview_bytes()?;
        let extent = self.chain.extent;
        ensure!(
            pixels.len() == 4 * extent.width as usize * extent.height as usize
                && pixels.chunks_exact(4).all(|p| p[3] == 255)
                && pixels.chunks_exact(4).any(|p| p[..3] != pixels[..3]),
            "no scene at {stem}"
        );
        if self.chain.bgra {
            for p in pixels.chunks_exact_mut(4) {
                p.swap(0, 2);
            }
        }
        let file = File::create_new(path.join(format!("{stem}.png")))?;
        let mut encoder = png::Encoder::new(BufWriter::new(file), extent.width, extent.height);
        encoder.set_color(png::ColorType::Rgba);
        encoder.set_depth(png::BitDepth::Eight);
        let mut writer = encoder.write_header()?;
        writer.write_image_data(&pixels)?;
        writer.finish()?;
        println!(
            "{stem}  {}  {:?}  {}",
            self.renderer.mode().label(),
            self.renderer.render_size(),
            self.errand
                .as_ref()
                .map_or("", |j| j.hint(self.renderer.camera))
        );
        Ok(())
    }

    pub(super) fn check_village(&mut self, o: &Options, scene: &Scene) -> Result<()> {
        let dir = o.smoke_village.as_ref().unwrap();
        fs::create_dir_all(dir)?;
        ensure!(
            self.errand.is_some() && self.grounded,
            "review needs the walkable village and trough"
        );
        let quality = matches!(self.renderer.mode(), Mode::Auto | Mode::Quality);
        ensure!(
            quality || self.renderer.mode() == Mode::Off,
            "start with auto, quality or off"
        );
        let mut attempts = 0;
        self.input.focus(true);
        // At 60 Hz the trough takes 95 frames to leave its board.
        let mut checks = vec![
            (24, K::Digit1, "lane"),
            (25, K::F1, "help"),
            (46, K::F6, "antialias"),
            (66, K::F6, "native"),
            (86, K::F6, "quality"),
            (103, K::Digit0, "east"),
            (120, K::F7, "manor"),
            (139, K::Digit3, "dough"),
            (181, K::KeyX, "lift"),
            (241, K::Digit4, "carried"),
            (345, K::KeyX, "returned"),
            (356, K::KeyR, "reset"),
        ];
        if self.gate.is_some() {
            checks.extend([
                (378, K::F8, "gate"),
                (476, K::KeyX, "swing"),
                (584, K::KeyP, "closed"),
                (682, K::KeyX, "opening"),
                (VILLAGE_FRAMES, K::Digit2, "open"),
            ]);
        }
        for (end, key, name) in checks {
            // Requesting a tour or a visit partway through the swing
            // must leave both the player and the moving solid in place.
            if quality || key != K::F6 {
                ensure!(
                    self.input.key(key, ElementState::Pressed, false, false),
                    "ignored {key:?}"
                );
                self.press(key, o);
                self.input.key(key, ElementState::Released, false, false);
            }
            while self.frames < end {
                attempts += 1;
                ensure!(attempts <= VILLAGE_FRAMES + 16, "no present for {name}");
                self.draw(o, scene)?;
            }
            let mode = self.renderer.mode();
            let expected = if !quality || end == 66 {
                Mode::Off
            } else if end == 46 {
                Mode::Dlaa
            } else {
                Mode::Quality
            };
            ensure!(
                mode.label() == expected.label(),
                "wrong reconstruction at {name}"
            );
            if matches!(key, K::Digit1 | K::Digit0 | K::Digit3 | K::F7) {
                let expected = self.visits.at(key).context("missing village start")?;
                ensure!(self.renderer.camera == expected, "failed to walk at {name}");
            }
            let job = self.errand.as_ref().unwrap();
            if key == K::Digit3 || name == "returned" {
                ensure!(
                    job.hint(self.renderer.camera).starts_with('X'),
                    "cannot lift"
                );
            }
            ensure!(
                job.busy() == matches!(name, "lift" | "carried"),
                "wrong handling stage at {name}"
            );
            if let Some(gate) = &self.gate {
                ensure!(
                    gate.busy() == matches!(name, "swing" | "opening")
                        && gate.open() == !matches!(name, "swing" | "closed" | "opening"),
                    "wrong gate position at {name}"
                );
                if end >= 378 {
                    let prompt = gate.hint(self.renderer.camera, false);
                    let expected = match name {
                        "gate" | "open" => "X   Close the south",
                        "closed" => "X   Open the south",
                        _ => "X   Stop",
                    };
                    ensure!(
                        prompt.starts_with(expected),
                        "lost the grip at {name}: {prompt}"
                    );
                }
            }
            if key == K::Digit4 {
                ensure!(
                    self.renderer.camera.eye.y > 12. && !job.hint(self.renderer.camera).is_empty(),
                    "jumped while carrying"
                );
            }
            self.save_presented(dir, name)?;
        }
        Ok(())
    }
}
