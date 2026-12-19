"""Build the ordinary and two private logged variants at the measured revision."""
import argparse
import os
from pathlib import Path
from shutil import copyfile
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = ROOT/"out"/"refit"
REVISION = "29b3faf071eb1243ef6013a1c60213dfe97dbb07"


def edited(path, changes):
    s = path.read_text(encoding="utf8")
    for old, new in changes:
        if s.count(old) != 1:
            raise ValueError(f"Unknown renderer revision for {path.name} at {old}")
        s = s.replace(old, new)
    path.write_text(s, encoding="utf8")


def build(dest):
    if not dest.resolve().is_relative_to(WORK.resolve()) or dest.resolve() == WORK.resolve():
        raise ValueError("Use a fresh subdirectory of out/refit")
    dest.mkdir(parents=True)
    members = subprocess.check_output([
        "git", "ls-tree", "-r", "--name-only", REVISION, "--", "src", "shaders",
        "build.rs", "Cargo.lock", "Cargo.toml"], cwd=ROOT, encoding="utf8").splitlines()
    source = [(name, subprocess.check_output(["git", "show", REVISION+":"+name], cwd=ROOT))
              for name in members]
    env = dict(os.environ, CARGO_TARGET_DIR=str(dest/"target"), CARGO_INCREMENTAL="0")
    for mode in ("stock", "audit", "canonical"):
        path = dest/mode
        for name, payload in source:
            target = path/name
            if not target.resolve().is_relative_to(path.resolve()):
                raise ValueError("path outside private build")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)
        if mode != "stock":
            instrument(path)
        if mode == "canonical":
            choose_stable_hit(path)
        subprocess.run(["cargo", "build", "--release", "--offline", "--locked"],
                       cwd=path, env=env, check=True)
        copyfile(dest/"target"/"release"/"englandrpg.exe", dest/(mode+".exe"))


def choose_stable_hit(dest):
    # Only intervene at the recorded primary rays. A witness read is
    # intentionally expensive. Avoid changing the production tracer.
    edited(dest/"shaders"/"visibility.glsl", [
        ("        hit.b=bary(rayQueryGetIntersectionBarycentricsEXT(q,true));",
         """        hit.b=bary(rayQueryGetIntersectionBarycentricsEXT(q,true));
#ifdef RAY_LOG
        if(auditStart!=0xffffffffu && auditCount==1u) {
            uint row=auditStart+AUDIT_WORDS;
            vec4 times=rayLog[row+3u];
            vec4 a=rayLog[row+7u],b=rayLog[row+8u];
            uvec2 range=objects[hit.objectID].flags.yz;
            if(times.x==times.y && times.y==times.z && times.w>=2.
               && min(a.w,b.w)>=float(range.x) && max(a.w,b.w)<float(range.x+range.y)) {
                vec4 first=a.w<b.w?a:b;
                hit.tri=int(first.w);
                hit.b=first.xyz;
            }
        }
#endif""")])


def instrument(dest):
    edited(dest/"src"/"renderer.rs", [
        ("let bindings = (0..21)", "let bindings = (0..22)"),
        ("(storage, 38)", "(storage, 40)"),
        ("&film.reflections,", "&film.reflections,\n                    &film.ray_log,"),
        ("reflections: Buffer,", "reflections: Buffer,\n    ray_log: Buffer,"),
        ("reflections: live(16)?,", """reflections: live(16)?,
            ray_log: Buffer::new(g, 2_048_000, Usage::STORAGE_BUFFER | Usage::TRANSFER_SRC, false)?,"""),
        ("    pub fn capture(&mut self)", """    pub fn path_log(&mut self) -> Result<(Vec<u8>, Vec<u8>)> {
        let f = &self.film;
        let b = Buffer::new(&self.g, 2_048_000,
                            Usage::TRANSFER_DST, true)?;
        let v = Buffer::new(&self.g, self.world.vertices.desc()[0].range, Usage::TRANSFER_DST, true)?;
        let cmd = self.q.begin()?;
        self.q.barrier(Stage::COMPUTE_SHADER | Stage::TRANSFER, Stage::TRANSFER,
                       Access::SHADER_WRITE | Access::TRANSFER_WRITE, Access::TRANSFER_READ);
        f.ray_log.copy_to(cmd, &b);
        self.world.vertices.copy_to(cmd, &v);
        self.q.barrier(Stage::TRANSFER, Stage::HOST, Access::TRANSFER_WRITE, Access::HOST_READ);
        self.q.finish(None)?;
        Ok((b.read()?, v.read()?))
    }

    pub fn capture(&mut self)""")])
    edited(dest/"src"/"main.rs", [
        ("    let c = r.capture()?;", """    let c = r.capture()?;
    ensure!(o.width==384 && o.height==384 && o.samples==128 && !o.settings.temporal &&
            o.settings.nee==1 && o.settings.bounce_nee==1 && o.settings.depth==12, "diagnostic build only");
    let (log, vertices) = r.path_log()?;
    File::create_new(output("audit"))?.write_all(&log)?;
    File::create_new(output("pos"))?.write_all(&vertices)?;
    File::create_new(output("index"))?.write_all(bytemuck::cast_slice(&scene.indices))?;
    File::create_new(output("maps"))?.write_all(bytemuck::cast_slice(&scene.maps))?;""")])
    edited(dest/"src"/"replay.rs", [
        ("        for (s, &v) in stages.iter_mut().zip(&cost) {", """        if index==29 || index==117 {
            ensure!(o.width==320 && o.height==320 && play && o.warmup==0 &&
                    o.settings.nee==1 && o.settings.bounce_nee==1 && o.settings.depth==12, "diagnostic build only");
            let (log, vertices) = r.path_log()?;
            fs::write(dir.join(format!("{index}.audit")), &log[..4000])?;
            fs::write(dir.join(format!("{index}.pos")), &vertices)?;
        }
        for (s, &v) in stages.iter_mut().zip(&cost) {""")])
    shaders = dest/"shaders"
    audit = (HERE/"audit.glsl").read_text(encoding="utf8")
    edited(shaders/"trace.comp", [
        ('#include "visibility.glsl"', '#define RAY_LOG 1\n#include "visibility.glsl"'),
        ("        vec3 l=radiance(", "        beginAudit(xy,seq+s);\n        vec3 l=radiance("),
        ("        sum+=vec4(l,", "        finishAudit(l);\n        sum+=vec4(l,")])
    edited(shaders/"visibility.glsl", [
        ("struct Hit {", "#ifdef RAY_LOG\n"+audit+"\n#endif\nstruct Hit {"),
        ("    if(rayQueryGetIntersectionTypeEXT(q,true)==gl_RayQueryCommittedIntersectionNoneEXT)return false;",
         """    if(rayQueryGetIntersectionTypeEXT(q,true)==gl_RayQueryCommittedIntersectionNoneEXT){
#ifdef RAY_LOG
        auditRay(o,d,farT,shadow,-1,farT,vec3(0.));
#endif
        return false;
    }
#ifdef RAY_LOG
    auditRay(o,d,farT,shadow,rayQueryGetIntersectionInstanceCustomIndexEXT(q,true)+
             rayQueryGetIntersectionPrimitiveIndexEXT(q,true),rayQueryGetIntersectionTEXT(q,true),
             bary(rayQueryGetIntersectionBarycentricsEXT(q,true)));
#endif""")])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", help="name for a fresh directory under out/refit")
    args = parser.parse_args()
    build(WORK/args.name)
