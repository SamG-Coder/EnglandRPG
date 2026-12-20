//! Drive the real menu against a hidden swapchain without sending OS input.
//! The review never grabs the mouse or reads or writes a player's settings.
use super::*;
use crate::{
    dlss::Reconstruction,
    menu::{Action, Page},
};
use std::path::Path;

impl Live {
    fn menu_frames(&mut self, o: &Options, n: u32) -> Result<()> {
        let end = self.frames + n;
        for _ in 0..n + 32 {
            self.draw(o)?;
            if self.frames == end {
                return Ok(());
            }
        }
        bail!("could not present the menu")
    }

    fn test_click(&mut self, o: &Options, action: Action) -> Result<()> {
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

    pub(super) fn review_menu(&mut self, o: &Options) -> Result<()> {
        use Action::*;
        use Reconstruction::*;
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
        self.menu_back();
        self.test_click(o, Open(Page::Options))?;
        self.page_shot(o, Page::Options, dir, "options")?;
        self.test_click(o, Open(Page::Upscaler))?;
        self.page_shot(o, Page::Upscaler, dir, "upscaler")?;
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
        self.page_shot(o, Page::Confirm, dir, "confirm")?;
        ensure!(
            self.chain.output() == alternate,
            "resolution did not change"
        );
        self.test_click(o, Revert)?;
        self.menu_frames(o, 2)?;
        ensure!(self.chain.output() == start, "resolution rollback failed");
        // Switch in place. Keep the same pose, brightness, wind and shader
        // resources through a second visit to the original implementation.
        for method in [Orthographic, Camera, Perspective, Dlss] {
            self.test_click(o, Open(Page::Upscaler))?;
            self.test_click(o, Upscaler(method))?;
            self.test_click(o, Apply)?;
            self.menu_frames(o, 4)?;
            ensure!(
                self.renderer.reconstruction() == method,
                "failed to select {method:?}"
            );
            ensure!(
                self.renderer.camera == camera
                    && self.playback.wind == wind
                    && self.playback.phase == time,
                "simulation advanced while paused"
            );
            self.save_presented(dir, &format!("active-{method:?}"))?;
        }
        self.test_click(o, Back)?;
        self.menu_back();
        ensure!(!self.pause.open(), "resume failed");
        self.menu_frames(o, 8)?;
        self.save_presented(dir, "resumed")?;
        self.menu_back();
        self.test_click(o, Open(Page::Quit))?;
        self.page_shot(o, Page::Quit, dir, "quit")?;
        self.test_click(o, Back)?;
        self.test_click(o, Open(Page::Quit))?;
        self.test_click(o, Quit)?;
        println!("Menu review passed in {} frames", self.frames);
        Ok(())
    }
}
