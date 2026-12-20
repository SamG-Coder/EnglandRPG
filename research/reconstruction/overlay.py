"""Fail closed if the engine no longer has a known hook. Only edit OUT/lab."""
import shutil


def patch(edit, here, lab):
    stages = ["spatial", "gather", "resolve_lab"]
    for name in [s+".comp" for s in stages] + ["resolve_lab.glsl"]:
        shutil.copyfile(here/name, lab/"shaders"/name)
    edit("build.rs", ('"sr_input",', '"sr_input", "spatial", "gather", "resolve_lab",'),
         ('    build_ngx();', '''    build_ngx();
    println!("cargo:rerun-if-changed=shaders/resolve_lab.glsl");
    assert!(env::var_os("DLSS_SDK").is_some());'''))
    edit("src/main.rs", ('    load_mark("entry");', '''    load_mark("entry");
    ensure!(env::args().any(|x| x == "--sequence"), "headless laboratory only");'''),
         ('    load_mark("options");', '''    ensure!(o.sequence.output.is_some() &&
        ((o.sequence.record == replay::Record::Movie && o.settings.dlss == dlss::Mode::Quality
          && o.settings.sky_coverage == 0 && o.sequence.keyframes.is_some()) ||
          o.sequence.record == replay::Record::Reference), "unsupported laboratory recording");
    load_mark("options");'''))
    edit("src/dlss.rs",
         ("pub fn evaluate(&self, q: &Queue,", "pub fn evaluate(&self, q: &mut Queue,"),
         ("    pub fn display(", """    pub(crate) fn lab_image(&self, i: usize) -> vk::Image {
        self.driver.lab_image(i)
    }
    pub fn display("""))
    spv = '                include_bytes!(concat!(env!("OUT_DIR"), "/sr_display.spv")).as_slice(),'
    edit("src/dlss/driver.rs",
         ("const GUIDE_FORMATS: [vk::Format; 4]", "const GUIDE_FORMATS: [vk::Format; 13]"),
         ("    COLOR,\n];", """    COLOR,
    COLOR, // spatial
    COLOR, COLOR, COLOR, COLOR, // independent temporal colour histories
    vk::Format::R32G32B32A32_UINT, vk::Format::R32G32B32A32_UINT,
    vk::Format::R32G32B32A32_UINT, vk::Format::R32G32B32A32_UINT,
];"""),
         ("if i == 3 { out }", "if i >= 3 { out }"),
         ("pipes: [vk::Pipeline; 2]", "pipes: [vk::Pipeline; 5]"),
         ("pipes: [vk::Pipeline::null(); 2]", "pipes: [vk::Pipeline::null(); 5]"),
         (spv, "\n".join([spv]+[spv.replace("sr_display", n) for n in stages])),
         ("    pub fn evaluate(&self, q: &Queue,", """    pub(super) fn lab_image(&self, i: usize) -> vk::Image {
        self.images[i].0.raw
    }
    pub fn evaluate(&self, q: &mut Queue,"""),
         ("        let args = Inputs {", """        // Same read-only inputs. No pass can sample another method's output.
        q.stamp();
        for pass in 2..5 {
            self.dispatch(q, f.set, pass, image(3));
            q.barrier(Stage::ALL_COMMANDS, Stage::ALL_COMMANDS,
                Access::MEMORY_WRITE, Access::MEMORY_READ | Access::MEMORY_WRITE);
            q.stamp();
        }
        let args = Inputs {"""))
    edit("src/renderer.rs",
         ("    pub reconstruct_ms: f64,", """    pub reconstruct_ms: f64,
    pub lab_ms: [f64; 5],
    pub lab_valid: bool,
    pub lab_multiplier: f32,"""),
         ("            reconstruct_ms: 0.,", """            reconstruct_ms: 0.,
            lab_ms: [0.; 5], lab_valid: false, lab_multiplier: 0.,"""),
         ("                sr.evaluate(\n                    &self.q,", """                self.lab_valid = valid;
                self.lab_multiplier = frame.view.x;
                self.q.stamp();
                sr.evaluate(
                    &mut self.q,"""),
         ("            self.reconstruct_ms = if let Some", """            if reconstruct && self.dlss.is_some() {
                // Remaining times start with trace and common denoising.
                for slot in &mut self.lab_ms { *slot = times.remove(2); }
                times[1] += self.lab_ms.iter().sum::<f64>();
            }
            self.reconstruct_ms = if let Some"""))
    # Reuse the same transfer, layout, fence and extraction as presented_hdr.
    edit("src/renderer/presentation_check.rs",
         ("        let [width, height] = self.film.output;", """        let data = self.lab_pixels(image)?;
        self.lab_expand(data)
    }

    pub fn lab_read(&mut self, slot: usize) -> Result<Vec<[u16; 4]>> {
        let image = self.dlss.as_ref().unwrap().lab_image(slot);
        self.lab_pixels(image)
    }

    pub fn lab_parity(&self) -> usize { (self.frame_index.wrapping_sub(1) & 1) as usize }

    fn lab_pixels(&mut self, image: vk::Image) -> Result<Vec<[u16; 4]>> {
        let [width, height] = self.film.output;"""),
         ("""        let gain = self.loaded.gain;
        let data = dest.read::<[u16; 4]>()?;""", """        dest.read::<[u16; 4]>()
    }
    fn lab_expand(&self, data: Vec<[u16; 4]>) -> Result<Vec<[f32; 4]>> {
        let gain = self.loaded.gain;"""))
    edit("src/replay.rs",
         ("            let rgba = r.preview_bytes()?;", """            let parity = r.lab_parity();
            for (method, slot) in [("dlss", 3), ("spatial", 4), ("gather", 5+parity), ("resolve", 7+parity)] {
                let mut film = new_file(dir, &format!("{index:05}.{method}.f16"))?;
                film.write_all(bytemuck::cast_slice(&r.lab_read(slot)?))?;
                film.flush()?;
            }
            let rgba = r.preview_bytes()?;"""),
         ("        frames.push(frame);", """        if play {
            frame["lab_ms"] = json!(r.lab_ms);
            frame["history_valid"] = json!(r.lab_valid);
            frame["multiplier"] = json!(r.lab_multiplier);
        }
        frames.push(frame);"""),
         ('    report["plantings"]', '''    if play {
        report["lab_stage_order"] = json!(["sr_input", "spatial", "gather", "resolve", "dlss"]);
    }
    report["plantings"]'''))
