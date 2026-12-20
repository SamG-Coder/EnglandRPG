"""Build a Studio-only native viewer. Each frame dispatches only its selected method."""
import shutil
from focus import transport


def studio(edit, here, lab):
    shaders = lab/"shaders"
    shutil.copyfile(here/"resolve_lab.glsl", shaders/"resolve_lab.glsl")
    # Key 3 has no transport kernel. Reuse exactly the engine's base-film
    # preparation, but target a shared tile in the same dispatch.
    source = (shaders/"sr_input.comp").read_text()
    body = source.split("    if(!inBounds(p))return;",1)[1].split("    imageStore(radianceImage",1)[0]
    (shaders/"tile_input.glsl").write_text("void stageInput(ivec2 p,uint slot) {"+body+"""
    vec3 c=clamp(hdr,vec3(0.),vec3(64000.));
    tile[slot]=vec4(unpackHalf2x16(packHalf2x16(c.xy)),unpackHalf2x16(packHalf2x16(c.zz)).x,depth);
    velocities[slot]=unpackHalf2x16(packHalf2x16(clamp(motion,-16000.,16000.)));
}
""")
    shutil.copyfile(here/"orthographic.comp", shaders/"fused3.comp")
    src = transport(lab)+"""
#define PARALLEL 0
#define FUSED 1
#define METHOD 2
#define REVISION 3
vec4 temporalPixel;
// Match the half-float handoff in the two-dispatch control without a
// memory round trip or a cross-workgroup dependency.
vec4 unpackFilm(vec4 c) {
    return vec4(unpackHalf2x16(packHalf2x16(c.xy)),unpackHalf2x16(packHalf2x16(c.zw)));
}
#include "resolve_lab.glsl"
#include "legend.glsl"
#include "display.glsl"
"""+(here/"focus.glsl").read_text()
    (shaders/"fused2.comp").write_text(src)
    edit("build.rs", ('"sr_input",','"sr_input", "fused2", "fused3",'),
         ('    build_ngx();','''    build_ngx();
    println!("cargo:rerun-if-changed=shaders/resolve_lab.glsl");
    println!("cargo:rerun-if-changed=shaders/tile_input.glsl");'''))
    edit("src/dlss.rs", ("pub milliseconds: f32,", "pub milliseconds: f32,\n    pub studio: usize,"))
    spv = '                include_bytes!(concat!(env!("OUT_DIR"), "/sr_display.spv")).as_slice(),'
    edit("src/dlss/driver.rs",
         ("const GUIDE_FORMATS: [vk::Format; 4]", "const GUIDE_FORMATS: [vk::Format; 8]"),
         ("    COLOR,\n];", """    COLOR, COLOR, COLOR,
    vk::Format::R32G32B32A32_UINT, vk::Format::R32G32B32A32_UINT,
];"""),
         ("if i == 3 { out }", "if i >= 3 { out }"),
         ("pipes: [vk::Pipeline; 2]", "pipes: [vk::Pipeline; 4]"),
         ("pipes: [vk::Pipeline::null(); 2]", "pipes: [vk::Pipeline::null(); 4]"),
         (spv, "\n".join([spv]+[spv.replace("sr_display", n) for n in ("fused2", "fused3")])),
         ("    pipes: [vk::Pipeline; 4],", "    calls: std::cell::Cell<u32>,\n    pipes: [vk::Pipeline; 4],"),
         ("            pipes: [vk::Pipeline::null(); 4],", "            calls: std::cell::Cell::new(0),\n            pipes: [vk::Pipeline::null(); 4],"),
         ("            d.cmd_dispatch(q.cmd,", """            self.calls.set(self.calls.get()+1);
            d.cmd_dispatch(q.cmd,"""),
         ("        self.dispatch(q, f.set, 0, input);", """        self.calls.set(0);
        if f.studio == 3 {
            self.dispatch(q, f.set, 3, image(3));
            ensure!(self.calls.get()==1, "orthographic dispatch count");
            return Ok(());
        }
        self.dispatch(q, f.set, 0, input);"""),
         ("        let args = Inputs {", """        if f.studio == 2 {
            self.dispatch(q, f.set, f.studio, image(3));
            return Ok(());
        }
        let args = Inputs {"""))
    edit("src/renderer.rs",
         ("    pub frame_ms: f32,", "    pub frame_ms: f32,\n    pub studio: usize,"),
         ("            frame_ms: 1000. / 60.,", "            frame_ms: 1000. / 60., studio: 1,"),
         ("                        milliseconds: self.frame_ms,",
          "                        milliseconds: self.frame_ms, studio: self.studio,"),
         ("            sr.display(&self.q, descriptor);",
          """            // Methods 2 and 3 already wrote HDR and the encoded presentation.
            if self.studio == 1 { sr.display(&self.q, descriptor); }"""))
    edit("src/main.rs",
         ('    load_mark("entry");', '''    load_mark("entry");
    ensure!(env::args().any(|a| a == "--experiment" || a == "--sequence"), "Research Studio only");'''),
         ('    load_mark("scene");', '''    ensure!(o.settings.dlss == dlss::Mode::Quality &&
        ((scene.site.is_none() && o.experiment) || o.sequence.output.is_some()), "Open the lighting studio");
    load_mark("scene");'''))
    edit("src/replay.rs",
         ("    let rig = scene.into_rig();", """    let rig = scene.into_rig();
    r.studio = std::env::var("LAB_REPLAY").unwrap_or_else(|_| "1".into()).parse()?;
    ensure!((1..=3).contains(&r.studio), "expected LAB_REPLAY from 1 to 3");"""),
         ('"reconstruction":r.mode().label()', '"reconstruction":crate::viewer::studio_label(r.studio)'))
    edit("src/viewer.rs",
         ("impl Live {\n    fn create", '''pub(crate) fn studio_label(mode: usize) -> &'static str {
    match mode {
        1 => "[1] DLSS 4.5 Quality",
        2 => "[2] Perspective tracing + extra paths",
        3 => "[3] Orthographic - base only - one pass",
        _ => unreachable!(),
    }
}

const STUDIO_KEYS: &str = "1 DLSS    2 Perspective + rays    3 Orthographic base";

impl Live {
    fn create'''),
         ('.with_title("EnglandRPG")',
          '.with_title(format!("{}    |    EnglandRPG Studio    |    {STUDIO_KEYS}", studio_label(start_mode)))'),
         ("        let interactive = o.smoke == 0;", """        let interactive = o.smoke == 0;
        let start_mode = if interactive && std::env::var_os("LAB_START_ORTHO").is_some() { 3 } else { 1 };"""),
         ("        renderer.settings.bgra = chain.bgra;", """        renderer.studio = start_mode;
        renderer.settings.bgra = chain.bgra;"""),
         ("        if k == K::F1 && r.outdoor {", '''        let select = match k {
            K::Digit1 | K::Numpad1 => Some(1),
            K::Digit2 | K::Numpad2 => Some(2),
            K::Digit3 | K::Numpad3 => Some(3),
            _ => None,
        };
        if let Some(mode) = select {
            if r.studio != mode {
                r.studio = mode;
                r.cut(); // never reuse temporal data belonging to a different mode
                let title = format!("{}    |    EnglandRPG Studio    |    {STUDIO_KEYS}", studio_label(mode));
                self.window.set_title(&title);
                if o.smoke > 0 {
                    assert_eq!(self.window.title(),title);
                    println!("SWITCH {title}");
                }
            }
            return;
        }
        if k == K::F1 && r.outdoor {'''),
         ('            let view = r.mode().label();', '            let view = studio_label(r.studio);'),
         ('"EnglandRPG    {hint}    |    {} × {}    |    {playback}{state}    |    {view}{channel}    |    {:.2} ms GPU    |    EV {:+.2}    |    Click  look     Esc  release     F11  fullscreen"',
          '"{view}{channel}    |    EnglandRPG Studio    |    {STUDIO_KEYS}    |    {} × {}    |    {:.2} ms GPU    |    EV {:+.2}    |    {playback}{state} {hint}"'),
         ('"reconstruction":r.mode().label()', '"reconstruction":studio_label(r.studio)'),
         ("                            if live.frames == 2 {", """                            if self.o.experiment {
                                let key = match live.frames {
                                    1 => Some(K::Digit2), 4 => Some(K::Digit3),
                                    8 => Some(K::Digit1), 10 => Some(K::Numpad2),
                                    12 => Some(K::Numpad3), 15 => Some(K::Numpad1),
                                    _ => None
                                };
                                if let Some(k) = key { live.press(k, &self.o); }
                            }
                            if live.frames == 2 {"""),
         ("                            if live.draw(&self.o)? {", """                            let done = live.draw(&self.o)?;
                            if self.o.experiment && matches!(live.frames, 1 | 3 | 6 | 9 | 12 | 14 | 16) {
                                let hdr = live.renderer.presented_hdr()?;
                                let c = live.renderer.capture()?;
                                let error = display_error(&hdr, &c.pixels, live.renderer.settings);
                                ensure!(error<=1 && hdr.iter().any(|x| x[0]>0.), "bad presentation {error}");
                                println!("PRESENT {} max error {error}", studio_label(live.renderer.studio));
                            }
                            if done {"""))
