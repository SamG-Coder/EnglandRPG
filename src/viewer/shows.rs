//! What one picture has besides the scene: the sounds that go with it, what
//! points him to things, and the line of text.
use super::*;
use crate::legend::Text;

impl Live {
    /// Tell the sound where his ears are and what there is to hear.
    pub(super) fn hears(
        &mut self,
        control: scene::Camera,
        dt: f32,
        grounded: bool,
        loaded: bool,
        timing: crate::sound::Timing,
    ) {
        if let Some(audio) = &mut self.audio {
            audio.motion = crate::sound::Travel {
                eye: control.eye,
                ahead: control.forward,
                seconds: dt,
                grounded: grounded
                    && !self.living.as_ref().is_some_and(|living| living.wades())
                    && !self.wader.as_ref().is_some_and(|wader| wader.wades()),
                loaded,
                timing,
            };
            if let Some(living) = &mut self.living {
                audio.hour = living.parish.now.hour() as f32;
                let fights = (self.bout.as_ref()).is_some_and(|bout| bout.duel.on_guard());
                audio.mood = living.mood(fights);
                audio.flame = living.heard(control);
                audio.speaker = living.says();
                let (swish, blow) = living.strikes(control);
                (audio.swish, audio.blow) = (swish, blow.or(audio.blow));
            }
            if let Some(wader) = &mut self.wader {
                audio.blow = wader.heard(control).or(audio.blow);
            }
            if let Some(done) = self.reads_sky.take_if(|it| it.is_finished()) {
                self.sky = match done.join() {
                    Ok(Ok(sky)) => Some(sky),
                    Ok(Err(reason)) => {
                        eprintln!("The fireworks are not heard: {reason:#}");
                        None
                    }
                    Err(_) => None,
                };
            }
            if let (Some(sky), Some((_, clock))) = (&mut self.sky, &self.fireworks) {
                audio.display(sky, *clock);
            }
        }
    }

    /// The mark on whoever he fights, the dot before him, and the compass.
    /// `plays` says that no page is open.
    pub(super) fn points_out(
        &mut self,
        o: &Options,
        control: scene::Camera,
        plays: bool,
        whole: f32,
    ) -> Result<()> {
        let fights =
            (self.bout.as_ref()).is_some_and(|bout| bout.duel.on_guard() || bout.duel.down());
        let r = &mut self.renderer;
        let clear = self.grounded && plays && self.close.is_none();
        r.mark = (self.bout.as_ref())
            .filter(|_| clear)
            .filter(|_| self.living.as_ref().is_none_or(|it| it.lens.is_none()))
            .and_then(|bout| bout.mark());
        let week = self.work.as_ref().map(|work| &work.week);
        let living = self.living.as_deref();
        let watched = o.smoke == 0 && !self.pacing.reviewing() && o.check_generation.is_none();
        r.dot = living
            .filter(|_| clear && watched && !fights)
            .filter(|_| !self.playback.blackout && r.settings.debug_view == 0)
            .and_then(|it| it.dot(control.eye, r.dot, whole));
        // It goes in a fight, in a talk and while somebody is asleep.
        let points = living
            .filter(|it| clear && !fights && (watched || it.shows_points))
            .filter(|_| !self.playback.blackout && r.settings.debug_view == 0)
            .filter(|it| it.lens.is_none() && !it.speaks() && it.dark() == 0. && !it.is_dead());
        let step = whole / 0.3;
        self.points.share = match points {
            Some(it) => {
                self.points.signs = it.signs(control.eye);
                (self.points.share + step).min(1.)
            }
            None => (self.points.share - step).max(0.),
        };
        self.points.heading = control.heading();
        r.points(Some(&self.points))?;
        r.fades(whole);
        r.darken(living.map_or(week.map_or(0., Week::dark), living::Living::dark));
        Ok(())
    }

    /// The page that is open, or else the one line that matters most now.
    pub(super) fn tells(
        &mut self,
        control: scene::Camera,
        panel: Option<crate::menu::Panel>,
        whole: f32,
    ) -> Result<()> {
        let week = self.work.as_ref().map(|work| &work.week);
        let living = self.living.as_deref();
        let r = &mut self.renderer;
        if let Some(panel) = panel {
            r.menu(panel)?;
        } else if r.outdoor() || self.bout.is_some() {
            let free = self.bout.as_ref().is_none_or(|bout| bout.duel.bare());
            let mut hint = self
                .errand
                .as_ref()
                .filter(|_| self.grounded && week.is_none_or(Week::works))
                .map_or("", |job| match job.hint(control) {
                    lift if !free && lift.starts_with('X') => "You need both hands for the trough",
                    hint => hint,
                });
            if self.grounded
                && let Some(gate) = &self.gate
            {
                let loaded = self.errand.as_ref().is_some_and(bread::Errand::busy);
                let prompt = gate.hint(control, loaded);
                if !prompt.is_empty() {
                    hint = prompt;
                }
            }
            // The key does this first (press_living).
            let offer = living.filter(|_| self.grounded).map_or("", |l| l.hint());
            if !offer.is_empty() {
                hint = offer;
            }
            // At peace his work comes first. When they call on him to give up he
            // can do so in a fight as well.
            if let Some(bout) = &self.bout
                && (hint.is_empty() || bout.duel.on_guard() || bout.duel.down())
            {
                let own = bout.duel.hint();
                if !(own.is_empty() && living.is_some_and(living::Living::is_called)) {
                    hint = own;
                }
            }
            let duel = self.bout.as_ref().map(|bout| &bout.duel);
            let drowned = living.is_some_and(living::Living::has_drowned);
            let fallen = drowned || duel.is_some_and(|duel| duel.down());
            if let Some(living) = living.filter(|_| fallen) {
                // Most of the time he gets up by himself.
                let stays = duel.is_some_and(|duel| duel.helpless());
                hint = if stays || living.is_dead() {
                    living.fallen()
                } else {
                    ""
                };
            }
            if let Some(work) = &self.work
                && !fallen
                && (hint.is_empty() || work.seen.spoken_to())
            {
                let word = work.week.hint(work.seen);
                hint = if word.is_empty() { hint } else { word };
            }
            // A new line waits until the one in the last picture is gone.
            let waits = r.is_fading();
            let (text, alpha) = if r.settings.debug_view != 0 || waits {
                (Text::Hidden, 0.)
            } else if let Some((line, alpha)) =
                (week.and_then(Week::line)).or(living.and_then(living::Living::line))
            {
                (Text::Line(line), alpha)
            } else if let Some((page, chosen)) = living.and_then(living::Living::spoken) {
                (Text::Speech(page, chosen), 1.)
            } else if living.is_some_and(living::Living::speaks) {
                (Text::Hidden, 0.)
            } else if self.help {
                (Text::Help, 1.)
            } else if self.cue.1 > 0. {
                (Text::Message(self.cue.0), (self.cue.1 * 2.5).min(1.))
            } else if !hint.is_empty() {
                (Text::Message(hint), 1.)
            } else {
                (Text::Hidden, 0.)
            };
            r.notice(text, alpha)?;
            if !waits {
                self.cue.1 = (self.cue.1 - whole).max(0.);
            }
        } else {
            r.notice(Text::Hidden, 0.)?;
        }
        Ok(())
    }

    /// For whoever plays in a window with a frame.
    pub(super) fn writes_title(&self, gpu: f64, plays: bool) {
        let r = &self.renderer;
        let [width, height] = self.chain.output();
        let view = r.mode().label();
        let channel = [
            "",
            "   sample",
            "   spatial",
            "   age",
            "   motion",
            "   direct diffuse",
            "   indirect diffuse",
            "   glossy",
        ][r.settings.debug_view as usize];
        let p = &self.playback;
        let playback = if p.follow {
            "guided"
        } else if self.grounded {
            "walking"
        } else {
            "free"
        };
        let state = if p.running && plays { "" } else { " paused" };
        let hint = self.errand.as_ref().map_or("", |job| job.hint(r.camera));
        self.window.set_title(&format!("EnglandRPG    {hint}    |    {} × {}    |    {playback}{state}    |    {view}{channel}    |    {:.2} ms GPU    |    EV {:+.2}    |    Esc  Menu",
            width, height, gpu, r.settings.exposure));
    }
}
