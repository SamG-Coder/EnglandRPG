//! Close pictures of chosen cuts while they bleed, run and dry. The men stand
//! in the real scene and keep breathing. Between two pictures only the fight
//! advances, so half a minute of bleeding takes a few seconds.
use super::*;
use crate::{combat::Pass, people::Frame};
use std::path::Path;

/// Pictures that DLSS needs after a cut to a new camera.
const SETTLE: u32 = 28;
const HZ: f32 = 120.;

#[derive(serde::Deserialize)]
struct Script {
    /// Where the player stands and a point he faces, seen from above. The men
    /// stand where a fight usually begins without it.
    #[serde(default)]
    start: Option<[[f32; 2]; 2]>,
    seconds: f32,
    passes: Vec<Pass>,
    shots: Vec<Shot>,
}

#[derive(serde::Deserialize)]
struct Shot {
    name: String,
    actor: usize,
    /// A place on the body in the bind pose. It moves with its bone unless
    /// `ground` is set. Then it is relative to where the man stands.
    point: [f32; 3],
    #[serde(default)]
    ground: bool,
    /// A place on the sword he holds instead, which runs along z from its
    /// grip. The camera then turns with it.
    #[serde(default)]
    blade: bool,
    /// From that place to the camera, in the directions the man faces.
    offset: [f32; 3],
    fov: f32,
    /// Moments to stop at.
    #[serde(default)]
    times: Vec<f32>,
    /// Start, end and pictures per saved one, at 60 a second.
    #[serde(default)]
    film: Option<[f32; 3]>,
}

fn tick(seconds: f32) -> u32 {
    (seconds * HZ).round() as u32
}

impl Shot {
    fn camera(&self, duel: &crate::combat::Duel, frames: &[Frame]) -> Result<scene::Camera> {
        let (point, offset) = (self.point.into(), self.offset.into());
        if self.blade {
            let sword = duel.held(self.actor);
            let p = sword.transform_point3(point);
            return scene::Camera::new(p + sword.transform_vector3(offset), p, self.fov);
        }
        let p = duel.spot(frames, self.actor, point, !self.ground);
        let turn = frames[self.actor].facing.unwrap_or(glam::Quat::IDENTITY);
        scene::Camera::new(p + turn * offset, p, self.fov)
    }
}

impl Live {
    fn rehearsal_frame(
        &mut self,
        camera: scene::Camera,
        frames: &[Frame],
        cut: bool,
    ) -> Result<[f64; 2]> {
        self.chain.sleep();
        ensure!(
            self.chain.acquire()? == present::Acquired::Ready,
            "no image for the rehearsal"
        );
        let time = self.playback.advance(0.);
        let fire = self.playback.fire as f32;
        let mut pose = self
            .rig
            .compose(time, 0., fire, camera, Some(frames.to_vec()))?;
        pose.weather = self.playback.conditions();
        if self.rig.has_fires {
            pose.fire = fire;
        }
        self.bout.as_ref().unwrap().apply(&mut pose);
        let r = &mut self.renderer;
        if cut {
            r.cut();
        }
        r.set_pose(pose);
        r.notice(crate::legend::Text::Hidden, 0.)?;
        r.frame_ms = 1000. / 60.;
        let times = r.render(1, true, Some(&mut self.chain))?;
        let all = times.iter().sum::<f64>() + r.update_ms + r.reconstruct_ms;
        self.present_frame()?;
        Ok([times[0], all])
    }

    pub(super) fn review_blood(&mut self, o: &Options, script: &Path) -> Result<()> {
        let dir = o.smoke_village.as_ref().unwrap();
        fs::create_dir_all(dir)?;
        let script: Script = serde_json::from_reader(File::open(script)?)?;
        if let Some(start) = script.start {
            let [at, toward] = start.map(glam::Vec2::from_array);
            let floor = self.footing.as_ref().context("no ground")?;
            let eye = floor.step(at.extend(self.home.eye.z), Vec3::ZERO);
            ensure!(eye.truncate().distance(at) < 0.01, "the start is not free");
            self.home = chase::control(eye, (toward - at).extend(0.));
            self.restart_duel(self.home)?;
        }
        let control = self.home;
        let mut story = Vec::new();
        let mut busy = Vec::new();
        let mut blind = Vec::new();
        for step in 0..=tick(script.seconds) {
            let world = bout::World {
                player: self.player.as_mut().context("no player")?,
                floor: self.footing.as_mut().unwrap(),
                gate: None,
                errand: None,
                kept: false,
                laden: false,
                way: None,
                tether: None,
                carried: None,
            };
            let bout = self.bout.as_mut().unwrap();
            let start = Instant::now();
            let shown = bout.advance(1. / HZ, control, bout::Lead::Nobody, world);
            let frames = shown.frames;
            busy.push(start.elapsed().as_secs_f64() * 1000.);
            for pass in script.passes.iter().filter(|p| tick(p.time) == step) {
                bout.duel.rehearse(pass)?;
            }
            for shot in &script.shots {
                let duel = &self.bout.as_ref().unwrap().duel;
                let camera = shot.camera(duel, &frames)?;
                if shot.times.iter().any(|&t| tick(t) == step) {
                    // Seconds may have passed since the last picture.
                    self.bout.as_ref().unwrap().duel.await_blood();
                    for i in 0..SETTLE {
                        self.rehearsal_frame(camera, &frames, i == 0)?;
                    }
                    let seconds = step as f32 / HZ;
                    let name = format!("{}-{seconds:05.1}", shot.name);
                    blind.extend(self.save_presented(dir, &name).err());
                    let stains = self.bout.as_ref().unwrap().duel.stains();
                    story.push(json!({"shot":shot.name,"time":seconds,"stains":stains}));
                }
                if let Some([start, end, each]) = shot.film
                    && (tick(start)..=tick(end)).contains(&step)
                    && step % 2 == 0
                {
                    let n = (step - tick(start)) / 2;
                    let gpu = self.rehearsal_frame(camera, &frames, n == 0)?;
                    if n.is_multiple_of(each as u32) {
                        let name = format!("{}-film-{n:04}", shot.name);
                        blind.extend(self.save_presented(dir, &name).err());
                    }
                    story.push(json!({"shot":shot.name,"film":n,"gpu_ms":gpu}));
                }
            }
        }
        let fight = self.bout.as_ref().unwrap().duel.report();
        let report = json!({"fight":fight,"story":story,"advance_ms":stats(&busy)});
        serde_json::to_writer_pretty(File::create_new(dir.join("blood.json"))?, &report)?;
        // One camera inside a sleeve should not cost all the other pictures.
        ensure!(blind.is_empty(), "missing pictures: {blind:?}");
        Ok(())
    }
}
