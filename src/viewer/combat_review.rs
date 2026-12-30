//! Drive the production gesture and travel paths at a repeatable cadence.
use super::*;
use glam::Vec2;
use std::time::Duration;

/// A replayed encounter. All times are sixtieths of a second.
pub(super) struct Script {
    pub length: u32,
    /// When he begins to pull, how the mouse moves then, and for how long
    /// he holds the button.
    swings: &'static [(u32, Vec2)],
    pull: u32,
    /// Strokes that differ in how long he holds the button: when he presses
    /// it, for how long, and how far the mouse goes in all meanwhile.
    clicks: &'static [(u32, u32, Vec2)],
    steps: &'static [(K, u32, u32)],
    /// He raises his guard and lowers it again.
    guard: &'static [(u32, bool)],
    /// He looks to the right by so many radians, from here to there.
    looks: &'static [(u32, u32, f32)],
    /// They are at peace when it begins.
    peace: bool,
    pictures: &'static [u32],
}

/// One cut at a distance, then four with a step in and out again. Their
/// paths differ to exercise lateral, overhead and rising cuts.
pub(super) const QUICK: Script = Script {
    length: 360,
    swings: &[
        (16, Vec2::new(7.0, 1.0)),
        (90, Vec2::new(8.0, 3.0)),
        (154, Vec2::new(-5.0, 7.0)),
        (226, Vec2::new(-2.0, -8.0)),
        (299, Vec2::new(7.0, 5.0)),
    ],
    pull: 20,
    clicks: &[],
    steps: &[
        (K::KeyW, 99, 114),
        (K::KeyS, 130, 158),
        (K::KeyW, 159, 171),
        (K::KeyS, 186, 208),
        (K::KeyW, 219, 239),
        (K::KeyS, 249, 273),
        (K::KeyW, 316, 338),
        (K::KeyS, 362, 386),
    ],
    guard: &[(190, true), (208, false)],
    looks: &[],
    peace: false,
    pictures: &[
        12, 33, 44, 47, 50, 61, 89, 112, 119, 123, 127, 134, 160, 182, 209, 248, 270, 296, 326,
        359, 374, 401, 442, 482, 539,
    ],
};

/// Four swings with all he has: from overhead at a distance, then from
/// overhead, from the right and from the left with a step in.
pub(super) const FULL: Script = Script {
    length: 480,
    swings: &[
        (11, Vec2::new(0.5, 13.0)),
        (114, Vec2::new(4.0, 12.0)),
        (233, Vec2::new(13.0, 1.0)),
        (340, Vec2::new(-13.0, 2.0)),
    ],
    pull: 42,
    clicks: &[],
    steps: &[
        (K::KeyW, 23, 34),
        (K::KeyS, 77, 99),
        (K::KeyW, 126, 146),
        (K::KeyS, 185, 207),
        (K::KeyW, 268, 285),
        (K::KeyS, 316, 338),
        (K::KeyW, 358, 374),
        (K::KeyS, 404, 426),
    ],
    guard: &[],
    looks: &[],
    peace: false,
    pictures: &[
        25, 39, 52, 58, 62, 66, 70, 75, 85, 99, 136, 155, 161, 165, 169, 173, 178, 188, 202, 255,
        274, 280, 284, 288, 292, 297, 307, 321, 362, 381, 387, 391, 395, 399, 404, 414, 428, 479,
    ],
};

/// He walks and runs away from the other man, comes back at a run with a
/// swing from overhead, then looks aside and leaves the fight.
const ROAM: Script = Script {
    length: 760,
    swings: &[(476, Vec2::new(4.0, 12.0))],
    pull: 42,
    clicks: &[],
    steps: &[
        (K::KeyW, 78, 306),
        (K::ShiftLeft, 180, 306),
        (K::KeyW, 356, 520),
        (K::ShiftLeft, 356, 520),
        (K::KeyW, 660, 740),
    ],
    guard: &[],
    looks: &[
        (48, 88, std::f32::consts::PI),
        (306, 346, std::f32::consts::PI),
        (620, 650, -2.2),
    ],
    peace: true,
    pictures: &[
        30, 60, 96, 112, 128, 150, 200, 222, 236, 250, 290, 330, 370, 410, 440, 470, 490, 505, 518,
        524, 530, 536, 545, 560, 600, 640, 670, 700, 720, 758,
    ],
};

/// A script from a file, as somebody writes it to try something out.
#[derive(serde::Deserialize)]
#[serde(deny_unknown_fields)]
struct Written {
    length: u32,
    #[serde(default)]
    clicks: Vec<(u32, u32, [f32; 2])>,
    /// Keys by their letter, `^` for Shift.
    #[serde(default)]
    steps: Vec<(char, u32, u32)>,
    #[serde(default)]
    guard: Vec<(u32, bool)>,
    #[serde(default)]
    looks: Vec<(u32, u32, f32)>,
    pictures: Vec<u32>,
}

impl Script {
    /// It is read once and stays until the program ends.
    fn read(path: &std::ffi::OsStr) -> Result<&'static Self> {
        fn keep<T>(all: Vec<T>) -> &'static [T] {
            Box::leak(all.into_boxed_slice())
        }
        let text = fs::read(path).context("script of a fight")?;
        let it: Written = serde_json::from_slice(&text)?;
        let key = |name: char| {
            Ok(match name {
                'W' => K::KeyW,
                'A' => K::KeyA,
                'S' => K::KeyS,
                'D' => K::KeyD,
                'Q' => K::KeyQ,
                '^' => K::ShiftLeft,
                _ => bail!("no key {name} in a fight"),
            })
        };
        let steps = it.steps.into_iter();
        let steps = steps.map(|(name, from, to)| Ok((key(name)?, from, to)));
        let clicks = it.clicks.into_iter();
        Ok(Box::leak(Box::new(Self {
            length: it.length,
            swings: &[],
            pull: 0,
            clicks: keep(
                clicks
                    .map(|(at, held, way)| (at, held, way.into()))
                    .collect(),
            ),
            steps: keep(steps.collect::<Result<_>>()?),
            guard: keep(it.guard),
            looks: keep(it.looks),
            peace: false,
            pictures: keep(it.pictures),
        })))
    }

    /// What the player does at one of these moments.
    pub(super) fn acts(&self, moment: u32) -> Vec<Act> {
        let mut acts = vec![];
        for &(key, from, to) in self.steps {
            if moment == from || moment == to {
                acts.push(Act::Key(key, moment == from));
            }
        }
        for &(start, motion) in self.swings {
            let end = start + self.pull;
            if moment == start || moment == end {
                acts.push(Act::Strike(moment == start));
            }
            if (start..end).contains(&moment) {
                let turn = Vec2::ZERO;
                acts.push(Act::Point { motion, turn });
            }
        }
        for &(start, held, way) in self.clicks {
            let end = start + held;
            if moment == start || moment == end {
                acts.push(Act::Strike(moment == start));
            }
            if (start..end).contains(&moment) {
                let (motion, turn) = (way / held as f32, Vec2::ZERO);
                acts.push(Act::Point { motion, turn });
            }
        }
        for &(from, to, by) in self.looks {
            if (from..to).contains(&moment) {
                let turn = Vec2::new(by / (to - from) as f32, 0.);
                let motion = turn * 400.;
                acts.push(Act::Point { motion, turn });
            }
        }
        let guard = self.guard.iter().filter(|g| g.0 == moment);
        acts.extend(guard.map(|g| Act::Guard(g.1)));
        acts
    }
}

impl Live {
    /// Begin the encounter again with the man at this viewpoint. Without
    /// room for both, everything stays as it was.
    pub(super) fn restart_duel(&mut self, place: scene::Camera) -> Result<()> {
        let floor = self.footing.as_mut().unwrap();
        let bout = self.bout.as_mut().context("no active encounter")?;
        // What the player did up to now belongs to the old encounter.
        bout.listen(&mut self.input, Instant::now(), 0., false);
        bout.restart(place, floor)?;
        if let Some(gate) = &mut self.gate {
            gate.reset(floor);
        }
        if let Some(job) = &mut self.errand {
            job.reset();
        }
        self.grounded = true;
        self.input.clear_pending();
        self.playback.follow = false;
        player::cut(&mut self.renderer, &mut self.player, place);
        Ok(())
    }

    /// Set the man down at a viewpoint. An encounter begins again there.
    pub(super) fn visit(&mut self, place: scene::Camera) {
        if self.bout.is_none() {
            self.grounded = true;
            self.input.clear_pending();
            self.playback.follow = false;
            player::cut(&mut self.renderer, &mut self.player, place);
        } else if self.restart_duel(place).is_err() {
            self.cue = ("There is no room for an encounter there", 2.4);
        }
    }

    /// Hand over what the player does during image `i` of the replayed
    /// encounter, at `hz` images a second. Every act keeps its own moment, so
    /// each display replays the same fight.
    pub(super) fn script_fight(&mut self, script: &Script, i: u32, hz: u32) {
        let gain = input::look_gain(self.renderer.camera.fov);
        let Some(bout) = &mut self.bout else { return };
        let end = f64::from(i + 1) / f64::from(hz);
        for moment in (60 * i).div_ceil(hz)..(60 * (i + 1)).div_ceil(hz) {
            let age = Duration::from_secs_f64(end - f64::from(moment) / 60.);
            for mut act in script.acts(moment) {
                // The script gives the angle that he really turns.
                if let Act::Point { turn, .. } = &mut act {
                    *turn /= gain;
                }
                bout.hear(act, age, 1. / hz as f32);
            }
        }
    }

    pub(super) fn check_combat(&mut self, o: &Options) -> Result<()> {
        let dir = o.smoke_village.as_ref().unwrap();
        fs::create_dir_all(dir)?;
        self.bout.as_ref().unwrap().duel.await_blood();
        let mut movie = (o.sequence.record == replay::Record::Movie)
            .then(|| File::create_new(dir.join("preview.rgba")))
            .transpose()?;
        let mut poses = std::env::var_os("ENGLANDRPG_COMBAT_POSES")
            .map(|_| File::create_new(dir.join("poses.ndjson")).map(BufWriter::new))
            .transpose()?;
        let mut guides = std::env::var_os("ENGLANDRPG_COMBAT_GUIDES")
            .map(|_| {
                crate::renderer::diagnostics::Guides::create(
                    &self.renderer,
                    &dir.join("guides.egd"),
                )
            })
            .transpose()?;
        // The script counts sixtieths of a second. The display may be faster.
        let hz: u32 = match std::env::var("ENGLANDRPG_COMBAT_HZ") {
            Ok(text) => text.parse().context("display rate of a replay")?,
            Err(_) => 60,
        };
        ensure!((60..=480).contains(&hz), "a replay shows 60 to 480 images");
        self.replay_hz = hz as f32;
        if let Ok(text) = std::env::var("ENGLANDRPG_COMBAT_CLOSE") {
            let (man, offset): (usize, [f32; 3]) = serde_json::from_str(&text)?;
            ensure!(man < 2, "there are two men");
            self.close = Some((man, offset.into()));
        }
        let image = |moment: u32| (moment * hz).div_ceil(60);
        let script = if let Some(path) = std::env::var_os("ENGLANDRPG_COMBAT_SCRIPT") {
            Script::read(&path)?
        } else if std::env::var_os("ENGLANDRPG_COMBAT_FULL").is_some() {
            &FULL
        } else if std::env::var_os("ENGLANDRPG_COMBAT_ROAM").is_some() {
            &ROAM
        } else {
            &QUICK
        };
        if script.peace {
            self.bout.as_mut().unwrap().duel.begin(false);
        }
        let settle = std::env::var_os("ENGLANDRPG_COMBAT_SETTLE").map_or(0, |_| 180);
        let count = image(script.length + settle);
        let wounds = flesh_review::Case::read()?;
        let count = wounds.as_ref().map_or(count, |w| w.frames);
        let mut attempts = 0;
        let mut submitted = None;
        let mut samples = Vec::new();
        while self.frames < count {
            let i = self.frames;
            attempts += 1;
            ensure!(attempts < count + 24, "combat review stalled");
            if submitted != Some(i) {
                submitted = Some(i);
                if let Some(case) = &wounds {
                    case.prepare(self, i);
                }
                if wounds.as_ref().is_none_or(|w| w.fight) {
                    self.script_fight(script, i, hz);
                }
            }
            let before = Instant::now();
            self.draw(o)?;
            if self.frames == i {
                continue;
            }
            samples.push(before.elapsed().as_secs_f64() * 1000.);
            if let Some(out) = &mut guides {
                out.append(&mut self.renderer, i)?;
            }
            if let Some(out) = &mut poses {
                self.bout.as_ref().unwrap().duel.export_poses(out)?;
            }
            if let Some(file) = &mut movie {
                file.write_all(&self.presented_pixels("combat")?)?;
            }
            if wounds.as_ref().is_some_and(|w| w.saves(i)) {
                self.save_presented(dir, &format!("wound-{i:03}"))?;
            } else if wounds.is_some() {
                continue;
            }
            if let Some(moment) = script.pictures.iter().find(|p| image(**p) == i) {
                self.save_presented(dir, &format!("combat-{moment:03}"))?;
            }
        }
        if let Some(out) = guides {
            out.finish()?;
        }
        if let Some(out) = &mut poses {
            out.flush()?;
        }
        let mut report = self.bout.as_ref().unwrap().duel.report();
        println!("Combat    {report}");
        report["step_hz"] = json!(hz);
        report["output"] = json!(self.chain.output());
        report["draw_ms"] = json!(samples);
        serde_json::to_writer_pretty(File::create_new(dir.join("combat.json"))?, &report)?;
        Ok(())
    }
}
