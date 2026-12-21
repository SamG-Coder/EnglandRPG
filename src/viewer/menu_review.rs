//! Drive the real menu against a hidden swapchain without sending OS input.
//! The review never grabs the mouse or reads or writes a player's settings.
use super::*;
use crate::{
    menu::Graphics,
    menu::{Action, Feedback, Page, TRIAL_SECS},
    nvidia::{Ray, ScaleMode},
};
use std::{path::Path, time::Duration};

impl Live {
    fn menu_frames(&mut self, o: &Options, n: u32) -> Result<()> {
        let end = self.frames + n;
        for _ in 0..n + 32 {
            self.draw(o)?;
            if self.frames >= end && !self.dirty {
                return Ok(());
            }
        }
        bail!("could not present the menu")
    }

    fn test_click(&mut self, o: &Options, action: Action) -> Result<()> {
        if !self.pause.ready() {
            self.menu_frames(o, 1)?;
        }
        ensure!(self.pause.ready(), "menu unavailable for {action:?}");
        self.send_click(o, action)
    }

    fn send_click(&mut self, o: &Options, action: Action) -> Result<()> {
        let panel = self.pause_panel().context("menu closed before click")?;
        let [w, h] = self.chain.output();
        let [x, y] = panel.center([w, h], action);
        let surface = self.chain.extent;
        let factor = (surface.width as f64 / w as f64).min(surface.height as f64 / h as f64);
        let physical = [
            (surface.width as f64 - w as f64 * factor) * 0.5 + x as f64 * factor,
            (surface.height as f64 - h as f64 * factor) * 0.5 + y as f64 * factor,
        ];
        self.menu_pointer(Some(physical));
        let hover = self.pause_panel().unwrap().hover;
        ensure!(
            hover == Some(action),
            "expected {action:?} at {physical:?}, got {hover:?}"
        );
        ensure!(!self.menu_click(true, o), "premature click");
        let exit = self.menu_click(false, o);
        ensure!(exit == (action == Action::Quit), "unexpected exit command");
        self.menu_pointer(None);
        Ok(())
    }

    fn page_shot(&mut self, o: &Options, page: Page, dir: &Path, stem: &str) -> Result<()> {
        self.menu_frames(o, 2)?;
        ensure!(
            self.pause_panel().map(|p| p.page) == Some(page),
            "missing {page:?} panel"
        );
        self.save_presented(dir, stem)
    }

    fn review_neural(&mut self, o: &Options, dir: &Path) -> Result<()> {
        use crate::{
            menu::{Editor, Field, NeuralEdit},
            nvidia::layers::Layer,
        };
        use Action::*;
        let initial = self.pause.active.nvidia.reconstruction.neural;
        let timber = Layer::Wood as usize;
        let page = |editor| Page::Neural(editor);
        for (editor, name) in [(Editor::Main, "neural"), (Editor::Advanced, "advanced")] {
            self.test_click(o, Open(page(editor)))?;
            self.page_shot(o, page(editor), dir, name)?;
        }
        for changed in [true, false] {
            self.test_click(o, Neural(NeuralEdit::Order))?;
            self.test_click(o, Apply)?;
            self.menu_frames(o, 2)?;
            let current = self
                .renderer
                .mode()
                .neural()
                .context("Neural Rendering was lost")?;
            ensure!(
                (current.stage != initial.stage) == changed
                    && current == self.pause.active.nvidia.reconstruction.neural,
                "Neural processing order did not apply"
            );
        }
        self.test_click(o, Back)?;
        for (editor, name) in [
            (Editor::Layers, "layers"),
            (Editor::Layer(Layer::Wood), "timber"),
        ] {
            self.test_click(o, Open(page(editor)))?;
            self.page_shot(o, page(editor), dir, name)?;
        }
        for delta in [1, -1] {
            self.test_click(o, Neural(NeuralEdit::Step(Field::Paths, delta)))?;
            self.test_click(o, Apply)?;
            self.menu_frames(o, 2)?;
            let live = self
                .renderer
                .mode()
                .neural()
                .context("Neural Rendering was lost")?;
            ensure!(
                live == self.pause.active.nvidia.reconstruction.neural
                    && (live.layers.mix[timber].paths != initial.layers.mix[timber].paths)
                        == (delta > 0),
                "layer change was not applied"
            );
        }
        if !initial.layers.enabled {
            self.test_click(o, Back)?;
            self.test_click(o, Neural(NeuralEdit::UseLayers))?;
            self.test_click(o, Apply)?;
        } else {
            self.test_click(o, Back)?;
        }
        self.test_click(o, Back)?;
        for enabled in [false, true] {
            self.test_click(o, Neural(NeuralEdit::Enable))?;
            self.test_click(o, Apply)?;
            self.menu_frames(o, 2)?;
            ensure!(
                self.renderer.mode().neural() == enabled.then_some(initial),
                "Neural Rendering toggle failed"
            );
        }
        self.test_click(o, Back)?;
        Ok(())
    }

    pub(super) fn review_menu(&mut self, o: &Options) -> Result<()> {
        use Action::*;
        let dir = o.smoke_menu.as_ref().unwrap();
        fs::create_dir_all(dir)?;
        self.input.focus(true);
        self.menu_frames(o, 32)?;
        self.save_presented(dir, "village")?;
        let camera = self.renderer.camera;
        let wind = self.playback.wind;
        let time = self.playback.phase;
        self.menu_back();
        self.page_shot(o, Page::Pause, dir, "pause")?;
        if self.pause_panel().unwrap().scene.visits != 0 {
            self.test_click(o, Open(Page::Viewpoints))?;
            self.page_shot(o, Page::Viewpoints, dir, "viewpoints")?;
            self.test_click(o, Back)?;
        }
        self.test_click(o, Open(Page::Scene))?;
        self.page_shot(o, Page::Scene, dir, "scene")?;
        if self.renderer.outdoor {
            self.test_click(o, Open(Page::Weather))?;
            self.page_shot(o, Page::Weather, dir, "weather")?;
            self.test_click(o, Back)?;
            ensure!(
                self.pause_panel().is_some_and(|p| p.page == Page::Scene),
                "weather lost the scene menu"
            );
        }
        self.menu_back();
        self.test_click(o, Open(Page::Options))?;
        self.page_shot(o, Page::Options, dir, "options")?;
        if self.renderer.outdoor {
            use crate::menu::Bus;
            self.test_click(o, Open(Page::Audio))?;
            self.test_click(o, Volume(Bus::Rain, -5))?;
            self.test_click(o, Volume(Bus::Steps, -5))?;
            self.page_shot(o, Page::Audio, dir, "audio")?;
            let levels = self.pause.audio_levels().context("missing audio page")?;
            ensure!(
                levels.rain == 95
                    && levels.steps == 95
                    && self.pause.active.audio == crate::sound::Levels::FULL,
                "wrong audio edits"
            );
            if self.grounded
                && let Some(audio) = &self.audio
            {
                ensure!(
                    !audio.heard_preview(levels),
                    "spurious step on entering audio controls"
                );
                self.test_click(o, PreviewStep)?;
                self.menu_frames(o, 2)?;
                ensure!(
                    self.audio.as_ref().is_some_and(|a| a.heard_preview(levels)),
                    "no surface under test step"
                );
            }
            self.test_click(o, RestoreAudio)?;
            ensure!(
                self.pause.audio_levels().context("missing audio page")?
                    == crate::sound::Levels::FULL,
                "wrong volume reset"
            );
            self.test_click(o, Back)?;
        }
        self.test_click(o, Open(Page::Upscaler))?;
        self.page_shot(o, Page::Upscaler, dir, "upscaler")?;
        if self.pause.active.nvidia.reconstruction.neural.enabled {
            self.review_neural(o, dir)?;
        }
        self.menu_back();
        self.test_click(o, Open(Page::Resolution))?;
        self.page_shot(o, Page::Resolution, dir, "resolution")?;
        let start = self.chain.output();
        let alternate = if start == [1280, 720] {
            [1600, 900]
        } else {
            [1280, 720]
        };
        self.test_click(o, Resolution(alternate))?;
        self.test_click(o, Apply)?;
        // Simulate a double click across the page transition. Apply and
        // Keep occupy the same slot, but the player has seen only Apply.
        self.apply_changes()?;
        ensure!(
            self.pause_panel().is_some_and(|p| p.page == Page::Confirm) && !self.pause.ready(),
            "new display trial must wait for its own presentation"
        );
        self.send_click(o, Keep)?;
        self.pause
            .schedule_timeout(Instant::now() + Duration::from_secs(u64::from(TRIAL_SECS)));
        self.page_shot(o, Page::Confirm, dir, "confirm")?;
        ensure!(
            self.chain.output() == alternate,
            "resolution did not change"
        );
        self.test_click(o, Revert)?;
        self.menu_frames(o, 2)?;
        ensure!(self.chain.output() == start, "resolution rollback failed");

        // Exercise timeout after presentation without sleeping in the review.
        self.test_click(o, Open(Page::Resolution))?;
        self.test_click(o, Resolution(alternate))?;
        self.test_click(o, Apply)?;
        self.menu_frames(o, 1)?;
        ensure!(
            self.pause.ready() && self.chain.output() == alternate,
            "missing display trial"
        );
        self.pause
            .schedule_timeout(Instant::now() + Duration::from_secs(u64::from(TRIAL_SECS)));
        self.menu_frames(o, 1)?;
        ensure!(
            self.chain.output() == start
                && self
                    .pause_panel()
                    .is_some_and(|p| p.feedback == Feedback::Reverted),
            "expired trial did not restore the previous resolution"
        );
        // Change the input size and model via real pointer hit testing.
        // Only include RR when NGX reports that it can create the feature.
        let base = self.pause.active.nvidia;
        let mut balanced = base;
        balanced.reconstruction.quality = ScaleMode::Balanced;
        let mut choices = vec![(Graphics::Quality, balanced)];
        if self.renderer.ray_available() {
            let mut ray = balanced;
            ray.reconstruction.ray = Ray::F;
            choices.extend([(Graphics::Ray, ray), (Graphics::Ray, balanced)]);
        }
        choices.push((Graphics::Quality, base));
        for (i, (key, config)) in choices.into_iter().enumerate() {
            self.test_click(o, Open(Page::Upscaler))?;
            self.test_click(o, Open(Page::Graphics(key)))?;
            if i < 2 {
                self.page_shot(
                    o,
                    Page::Graphics(key),
                    dir,
                    if i == 0 { "quality" } else { "ray" },
                )?;
            }
            self.test_click(o, Configure(config.into()))?;
            self.test_click(o, Apply)?;
            self.menu_frames(o, 2)?;
            let mode = self.pause.active.upscaler.mode(config.reconstruction);
            ensure!(
                self.renderer.mode() == mode
                    && self.renderer.render_size() == mode.resolution(start),
                "incorrect render size or reconstruction mode"
            );
            ensure!(
                self.renderer.camera == camera
                    && self.playback.wind == wind
                    && self.playback.phase == time,
                "simulation advanced while paused"
            );
        }
        self.review_presentation(o)?;
        self.test_click(o, Back)?;
        self.menu_back();
        ensure!(!self.pause.open(), "resume failed");
        self.menu_frames(o, 8)?;
        self.save_presented(dir, "resumed")?;
        if self.renderer.outdoor {
            use crate::weather::Weather;
            for (choice, name) in [
                (Weather::Rain, "rain"),
                (Weather::Clearing, "clearing"),
                (Weather::Fair, "fair"),
            ] {
                self.menu_back();
                self.test_click(o, Open(Page::Scene))?;
                self.test_click(o, Open(Page::Weather))?;
                self.test_click(o, SetWeather(choice))?;
                ensure!(
                    !self.pause.open() && self.playback.weather == choice,
                    "weather switch failed"
                );
                self.menu_frames(o, 32)?;
                self.save_presented(dir, name)?;
            }
        }
        self.menu_back();
        self.test_click(o, Open(Page::Quit))?;
        self.page_shot(o, Page::Quit, dir, "quit")?;
        self.test_click(o, Back)?;
        // Keep a real, delivered trial in this session. A hidden review
        // must never save to the player's settings file.
        self.test_click(o, Open(Page::Options))?;
        self.test_click(o, Open(Page::Resolution))?;
        self.test_click(o, Resolution(alternate))?;
        self.test_click(o, Apply)?;
        self.test_click(o, Keep)?;
        self.menu_frames(o, 1)?;
        ensure!(
            self.chain.output() == alternate
                && self
                    .pause_panel()
                    .is_some_and(|p| p.page == Page::Options && p.feedback == Feedback::Applied),
            "Keep did not apply the displayed resolution in this session"
        );
        self.test_click(o, Back)?;
        self.test_click(o, Open(Page::Quit))?;
        self.test_click(o, Quit)?;
        println!("Menu review passed in {} frames", self.frames);
        Ok(())
    }

    fn apply_graphics(
        &mut self,
        o: &Options,
        key: Graphics,
        settings: crate::nvidia::Nvidia,
    ) -> Result<()> {
        use Action::*;
        self.test_click(o, Open(Page::Upscaler))?;
        self.test_click(o, Open(Page::Graphics(key)))?;
        self.test_click(o, Configure(settings.into()))?;
        self.test_click(o, Apply)?;
        self.menu_frames(o, 2)?;
        ensure!(
            self.pause.active.nvidia == settings,
            "{key:?} did not apply"
        );
        Ok(())
    }

    fn review_presentation(&mut self, o: &Options) -> Result<()> {
        use crate::nvidia::{Generation, Reflex};
        use Action::*;
        let caps = self.chain.available();
        if !caps.reflex {
            return Ok(());
        }
        let base = self.pause.active.nvidia;
        let mut next = base;
        next.presentation.reflex = Reflex::Off;
        next.presentation.generation = Generation::Off;
        if next != base {
            self.apply_graphics(o, Graphics::Reflex, next)?;
        }
        if !next.presentation.vsync {
            next.presentation.vsync = true;
            self.apply_graphics(o, Graphics::Vsync, next)?;
        }
        if caps.max_multiplier >= 2 {
            next.presentation.vsync = false;
            next.presentation.reflex = Reflex::On;
            next.presentation.generation = Generation::X2;
            self.apply_graphics(o, Graphics::Generation, next)?;
            if caps.max_multiplier >= 6 {
                next.presentation.generation = Generation::X6;
                self.apply_graphics(o, Graphics::Generation, next)?;
            }
        }
        next.presentation.reflex = Reflex::Boost;
        self.apply_graphics(o, Graphics::Reflex, next)?;
        self.test_click(o, Back)?;
        self.menu_back();
        let tagged = self.chain.generation_counts().0;
        self.menu_frames(o, 4)?;
        if next.presentation.generated() {
            ensure!(
                self.chain.generation_counts().0 > tagged,
                "generation did not resume"
            );
        }
        self.menu_back();
        self.test_click(o, Open(Page::Options))?;
        for key in [
            Graphics::Reflex,
            Graphics::Vsync,
            Graphics::Generation,
            Graphics::Reflex,
        ] {
            let before = next;
            match key {
                Graphics::Reflex if next.presentation.reflex == Reflex::Boost => {
                    next.presentation.reflex = Reflex::Off;
                    next.presentation.generation = Generation::Off;
                }
                Graphics::Vsync => next.presentation.vsync = base.presentation.vsync,
                Graphics::Generation if base.presentation.generated() => {
                    next.presentation.reflex = Reflex::On;
                    next.presentation.generation = base.presentation.generation;
                }
                Graphics::Reflex => next.presentation.reflex = base.presentation.reflex,
                _ => {}
            }
            if next != before {
                self.apply_graphics(o, key, next)?;
            }
        }
        ensure!(
            self.pause.active.nvidia == base,
            "presentation settings did not restore"
        );
        Ok(())
    }
}
