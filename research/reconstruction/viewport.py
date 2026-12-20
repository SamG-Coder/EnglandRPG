"""Add a fixed output resolution and borderless option to the disposable Studio."""
from pathlib import Path
import shutil


def viewport(edit,lab):
    shutil.copyfile(Path(__file__).with_name("fit.rs"), lab/"src/fit.rs")
    edit("src/present.rs",
        ("pub struct Chain {",'''#[path = "fit.rs"]
mod fit;
pub struct Chain {
    pub output: vk::Extent2D,
    scale: Option<fit::Transfer>,'''),
        ("            let mut out = Self {\n                g: g.clone(),",'''            let output=fit::output(extent)?;
            let mut out = Self {
                output,
                scale: None,
                g: g.clone(),'''),
        ("            out.images = out.loader.get_swapchain_images(handle)?;",
         '''            out.images = out.loader.get_swapchain_images(handle)?;
            out.scale=fit::Transfer::new(g,f.format,output,extent)?;'''),
        ("            self.g.dev.cmd_copy_buffer_to_image(",'''            if let Some(fit)=&self.scale {
                fit.record(cmd,src,image,self.extent);
            } else {
            self.g.dev.cmd_copy_buffer_to_image('''),
        ("                &[copy],\n            );", "                &[copy],\n            );\n            }"))
    edit("src/viewer.rs",
        ("        let pacing = Pacing::new(o);",'''        let pacing = Pacing::new(o);
        let fullscreen = interactive && std::env::var_os("LAB_FULLSCREEN").is_some();'''),
        ("                .with_inner_size(PhysicalSize::new(o.width, o.height)),",
         '''                .with_inner_size(PhysicalSize::new(o.width, o.height))
                .with_fullscreen(fullscreen.then_some(Fullscreen::Borderless(None))),'''),
        ("            chain.extent.width,\n            chain.extent.height,",
         "            chain.output.width,\n            chain.output.height,"),
        ("        renderer.studio = start_mode;",'''        renderer.studio = start_mode;
        println!("STUDIO {}    base {:?}    output {}x{}    window {}x{}    fullscreen {}",
            studio_label(start_mode),renderer.render_size(),chain.output.width,chain.output.height,
            chain.extent.width,chain.extent.height,window.fullscreen().is_some());'''),
        ("        let extent = self.chain.extent;", "        let extent = self.chain.output;"),
        ("            self.cue.1 = (self.cue.1 - dt).max(0.);\n        }\n        let record = Instant::now();",
         '''            self.cue.1 = (self.cue.1 - dt).max(0.);
        } else if o.experiment && o.smoke==0 {
            // The title bar is hidden in borderless mode. Reuse the existing
            // post-tonemap legend so labels never enter the scene or history.
            let text=if self.window.fullscreen().is_some() {
                crate::legend::Text::Message(studio_label(r.studio))
            } else {crate::legend::Text::Hidden};
            r.notice(text,1.)?;
        }
        let record = Instant::now();'''),
        ("self.chain.extent.width,self.chain.extent.height,gpu,r.settings.exposure",
         "self.chain.output.width,self.chain.output.height,gpu,r.settings.exposure"),
        ('let report = json!({"width":self.chain.extent.width,"height":self.chain.extent.height,',
         '''let report = json!({"width":self.chain.output.width,"height":self.chain.output.height,
                "surface":[self.chain.extent.width,self.chain.extent.height],'''),
        ("== self.chain.extent.width as usize * self.chain.extent.height as usize",
         "== self.chain.output.width as usize * self.chain.output.height as usize"),
        ("        self.frames += 1;\n        if o.smoke == 0 {",'''        self.frames += 1;
        if self.frames==3 && o.smoke==0 {
            println!("LIVE {}    base {:?}    output {}x{}    surface {}x{}    fullscreen {}",
                 studio_label(r.studio),r.render_size(),self.chain.output.width,self.chain.output.height,
                 self.chain.extent.width,self.chain.extent.height,self.window.fullscreen().is_some());
        }
        if o.smoke == 0 {'''))
