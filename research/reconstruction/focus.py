"""Optional, independent extra-ray ablation. Never feeds the equal-input passes."""
from pathlib import Path


def transport(lab: Path):
    # Reuse the checked-out engine integrator. No reimplementation of the
    # materials, direct sampling, bounces, fire radiance or dielectric stack.
    shaders = lab/"shaders"
    kernel, _ = (shaders/"trace.comp").read_text().split("void main(){")
    start = kernel.index("void recordGuide(")
    end = kernel.index("// Sample the same barycentric", start)
    kernel = kernel[:start]+"void recordGuide(uint i,bool init,vec4 g,vec4 color) {}\n"+kernel[end:]
    begin = kernel.index("layout(constant_id=0)")
    end = kernel.index('#include "dielectric.glsl"')
    kernel = kernel[:begin]+"""const bool liveCamera=false;
const bool hasGlass=true;
#define dualLights (dot(frame.fillU.xyz,frame.fillU.xyz)>0.)
"""+kernel[end:]
    return kernel


def add_focus(edit, here: Path, lab: Path):
    shaders = lab/"shaders"
    kernel = transport(lab)
    for index, name in enumerate(("perspective", "parallel")):
        (shaders/f"{name}.comp").write_text(kernel+f"\n#define PARALLEL {index}\n"+
                                            (here/"focus.glsl").read_text())
    edit("build.rs", ('"resolve_lab",', '"resolve_lab", "perspective", "parallel",'))
    edit("src/dlss.rs", ("pub milliseconds: f32,", "pub milliseconds: f32,\n    pub lab_focus: bool,"))
    code = '                include_bytes!(concat!(env!("OUT_DIR"), "/resolve_lab.spv")).as_slice(),'
    edit("src/dlss/driver.rs",
         ("[vk::Format; 13]", "[vk::Format; 15]"),
         ("    vk::Format::R32G32B32A32_UINT, vk::Format::R32G32B32A32_UINT,\n];",
          "    vk::Format::R32G32B32A32_UINT, vk::Format::R32G32B32A32_UINT,\n    COLOR, COLOR,\n];"),
         ("[vk::Pipeline; 5]", "[vk::Pipeline; 7]"),
         ("[vk::Pipeline::null(); 5]", "[vk::Pipeline::null(); 7]"),
         (code, "\n".join([code, code.replace("resolve_lab", "perspective"),
                                code.replace("resolve_lab", "parallel")])),
         ("for pass in 2..5 {", """for pass in 2..7 {
            if pass>=5 && !f.lab_focus { continue; }"""))
    edit("src/renderer.rs",
         ("pub lab_ms: [f64; 5],", "pub lab_ms: [f64; 7],\n    pub lab_focus: bool,"),
         ("lab_ms: [0.; 5],", "lab_ms: [0.; 7], lab_focus: false,"),
         ("                        milliseconds: self.frame_ms,",
          "                        milliseconds: self.frame_ms, lab_focus: self.lab_focus,"),
         ("for slot in &mut self.lab_ms { *slot = times.remove(2); }",
          """for (i,slot) in self.lab_ms.iter_mut().enumerate() {
                    *slot = if !self.lab_focus && (i==4 || i==5) { 0. } else { times.remove(2) };
                }"""))
    edit("src/replay.rs",
         ("        let mut cost = [0.; 11];", """        // Only benchmark retained frames. The final correction has no history.
        r.lab_focus = play && o.sequence.keyframes.as_ref().is_some_and(|keys| keys.contains(&index));
        let mut cost = [0.; 11];"""),
         ('("resolve", 7+parity)]', '("resolve", 7+parity), ("perspective", 13), ("parallel", 14)]'),
         ('"resolve", "dlss"]);', '"resolve", "perspective", "parallel", "dlss"]);'))
