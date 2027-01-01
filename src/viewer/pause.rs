//! Modal navigation. Window events change intent only. Vulkan resources
//! are replaced on the next draw, after retirement of the previous frame.
use super::{preferences::Preferences, *};
use crate::menu::{
    Action, Control, Feedback, FightEdit, Page, Pair, Panel, SceneState, Sheet, TRIAL_SECS,
};
use std::time::Duration;
use winit::window::CursorIcon;

/// The village is saved after so long, even if he never opens a menu.
const KEEPS: Duration = Duration::from_secs(5 * 60);

const VISITS: [K; 12] = [
    K::Digit1,
    K::Digit2,
    K::Digit3,
    K::Digit4,
    K::Digit5,
    K::Digit6,
    K::Digit7,
    K::Digit8,
    K::Digit9,
    K::Digit0,
    K::F7,
    K::F8,
];

#[derive(Clone, Copy)]
enum Change {
    Apply,
    Revert,
}

struct Trial {
    previous: Preferences,
    deadline: Option<Instant>,
}

// Only one frame can be in flight. Changing the page or its viewport
// invalidates even a queued frame which has yet to reach presentation.
#[derive(Clone, Copy, PartialEq, Eq)]
enum Delivery {
    Waiting,
    Queued,
    Visible,
}

pub(super) struct Pause {
    pub(super) active: Preferences,
    /// His profile as it is written, also with what he has left open.
    said: Preferences,
    /// What this start has made of it, with this card, these libraries and
    /// the words on the line.
    given: Preferences,
    /// What Streamline could not go on with.
    lost: Option<lost::Lost>,
    edit: Preferences,
    page: Option<Page>,
    delivery: Delivery,
    pending: Option<Change>,
    trial: Option<Trial>,
    feedback: Feedback,
    pub(super) cursor: Option<[f64; 2]>,
    held: Option<Action>,
    /// Set by the arrow keys during a fight, cleared by the pointer.
    pub(super) focus: Option<Action>,
    /// In the pack the mouse and two keys turn him. Where the mouse had hold
    /// of him last, and which of the keys are down.
    pub(super) grip: Option<f64>,
    turning: [bool; 2],
    /// Parts of a row that the wheel has gone.
    wheel: f32,
    recapture: bool,
    can_save: bool,
    /// When the village was saved last, or when a menu was last open.
    kept: Instant,
    /// He leaves the game for the start menu.
    pub to_title: bool,
}

impl Pause {
    pub(super) fn start_presentation(
        &mut self,
        caps: crate::nvidia::Capabilities,
        o: &Options,
    ) -> Result<()> {
        o.nvidia.check_window(caps)?;
        if self.said.automatic.presentation {
            self.active.nvidia.presentation = o
                .nvidia
                .presentation(crate::nvidia::Presentation::recommended(caps))?;
            self.given.nvidia.presentation = self.active.nvidia.presentation;
        }
        self.resolve_presentation(caps, false)?;
        ensure!(
            o.check_generation.is_none() || self.active.nvidia.presentation.generated(),
            "generation check needs a supported Frame Generation mode"
        );
        Ok(())
    }
    pub(super) fn resolve_presentation(
        &mut self,
        caps: crate::nvidia::Capabilities,
        explicit: bool,
    ) -> Result<()> {
        let old = self.active.nvidia.presentation;
        let active = old.resolve(caps, explicit)?;
        if self.given.nvidia.presentation == old {
            // It was the card that changed this, and not he.
            self.given.nvidia.presentation = active;
        }
        self.active.nvidia.presentation = active;
        self.edit.nvidia.presentation = active;
        Ok(())
    }
    /// Streamline has failed, and the pictures go on without what it did.
    pub(super) fn loses_presentation(
        &mut self,
        caps: crate::nvidia::Capabilities,
        now: Instant,
    ) -> Result<()> {
        let had = self.active.nvidia.presentation;
        self.resolve_presentation(caps, false)?;
        let left = self.active.nvidia.presentation;
        self.lost = Some(lost::Lost::after(self.lost, had, left, now));
        Ok(())
    }
    /// It has not come back since.
    pub(super) fn has_lost_presentation(&self) -> bool {
        self.lost
            .is_some_and(|it| it.is_lost(self.active.nvidia.presentation))
    }
    /// He gets it back if it is time for that. Nothing changes behind a menu.
    pub(super) fn tries_presentation(&mut self, now: Instant, room: impl FnOnce() -> bool) -> bool {
        let active = self.active.nvidia.presentation;
        self.lost = self.lost.filter(|it| !it.is_over(active, now));
        let Some(lost) = self.lost.as_mut().filter(|_| self.page.is_none()) else {
            return false;
        };
        let Some(had) = lost.tries(active, now, room) else {
            return false;
        };
        if self.given.nvidia.presentation == active {
            self.given.nvidia.presentation = had;
        }
        self.active.nvidia.presentation = had;
        self.edit.nvidia.presentation = had;
        true
    }
    pub(super) fn audio_levels(&self) -> crate::sound::Levels {
        match self.page {
            Some(Page::Audio) => self.edit.audio,
            _ => self.active.audio,
        }
    }

    /// Whether the world is silent behind a page. Where he sets how loud it is
    /// he has to hear it.
    pub(super) fn hides_the_world(&self) -> bool {
        self.page.is_some_and(|page| page != Page::Audio)
    }

    /// What he saved holds. The start overrules only what it names.
    fn chosen(o: &Options, saved: Preferences) -> Preferences {
        let mut chosen = saved;
        if o.restore_display {
            chosen.fullscreen |= o.fullscreen;
        } else {
            [chosen.width, chosen.height] = [o.width, o.height];
            chosen.fullscreen = o.fullscreen;
        }
        chosen.upscaler = o.upscaler.unwrap_or(saved.upscaler);
        chosen
    }

    pub(super) fn new(o: &Options, village: bool) -> Self {
        // A check of the generated pictures looks at his own profile too.
        let is_his = (village || o.menu.is_some()) && o.review_live.is_none() && o.smoke == 0;
        let can_save = is_his && o.check_generation.is_none();
        let mut said = Preferences::new(
            o.width,
            o.height,
            o.fullscreen,
            o.upscaler.unwrap_or_default(),
        );
        said.automatic.presentation = o.smoke == 0 && o.review_live.is_none();
        said.automatic.neural = is_his;
        let mut active = said;
        if is_his {
            // The start menu has read them already, and shown them to him.
            match o.menu.map_or_else(Preferences::load, |menu| Ok(Some(menu))) {
                Ok(Some(saved)) => {
                    said = saved;
                    active = Self::chosen(o, saved);
                }
                Err(e) => eprintln!("Ignoring unreadable settings. {e:#}"),
                Ok(None) => {}
            }
        }
        // A local runtime may have been removed since the last save.
        // A new explicit request still goes through the strict loader.
        let neural = &mut active.nvidia.reconstruction.neural.enabled;
        *neural = (*neural || said.automatic.neural)
            && matches!(
                crate::nvidia::runtime::neural_rendering(),
                crate::nvidia::runtime::Runtime::Signed(_)
            );
        // Invalid CLI combinations were already rejected during parsing.
        active.nvidia = o
            .nvidia
            .apply(active.nvidia)
            .expect("validated NVIDIA preferences");
        Self {
            active,
            said,
            given: active,
            lost: None,
            edit: active,
            page: None,
            delivery: Delivery::Waiting,
            pending: None,
            trial: None,
            feedback: Feedback::None,
            cursor: None,
            held: None,
            focus: None,
            grip: None,
            turning: [false; 2],
            wheel: 0.,
            recapture: false,
            can_save,
            kept: Instant::now(),
            to_title: false,
        }
    }
    /// Whether it is time to save the village again. While he is busy with
    /// something that must not be interrupted that has to wait.
    fn is_due(&mut self, now: Instant, busy: bool) -> bool {
        if self.open() {
            // It was saved then, and stands still behind the menu.
            self.kept = now;
        }
        let due = !busy && now.duration_since(self.kept) >= KEEPS;
        if due {
            self.kept = now;
        }
        due
    }
    pub(super) fn open(&self) -> bool {
        self.page.is_some()
    }
    pub(super) fn page(&self) -> Option<Page> {
        self.page
    }
    pub(super) fn invalidate(&mut self) {
        self.held = None;
        self.delivery = Delivery::Waiting;
    }
    pub(super) fn queued(&mut self) {
        if self.open() && self.delivery == Delivery::Waiting {
            self.delivery = Delivery::Queued;
        }
    }
    pub(super) fn presented(&mut self, now: Instant) {
        if self.delivery == Delivery::Queued {
            self.delivery = Delivery::Visible;
            if let Some(trial) = &mut self.trial {
                trial
                    .deadline
                    .get_or_insert(now + Duration::from_secs(u64::from(TRIAL_SECS)));
            }
        }
    }
    pub(super) fn ready(&self) -> bool {
        self.delivery == Delivery::Visible && self.pending.is_none()
    }
    pub(super) fn sync_fullscreen(&mut self, fullscreen: bool) {
        self.active.fullscreen = fullscreen;
        self.edit.fullscreen = fullscreen;
    }
    pub(super) fn set_page(&mut self, page: Page) {
        self.invalidate();
        self.page = Some(page);
        self.feedback = Feedback::None;
    }
    /// What goes into his profile. Everything keeps the words that stand there
    /// until he changes it, even if this start could not do what they say or
    /// was told otherwise by its command line.
    fn kept(&self) -> Preferences {
        fn unless_changed<T: PartialEq>(kept: &mut T, given: T, said: T) {
            if *kept == given {
                *kept = said;
            }
        }
        let (said, given) = (&self.said, &self.given);
        let mut kept = self.active;
        kept.automatic = said.automatic;
        if [kept.width, kept.height] == [given.width, given.height] {
            [kept.width, kept.height] = [said.width, said.height];
        }
        unless_changed(&mut kept.fullscreen, given.fullscreen, said.fullscreen);
        unless_changed(&mut kept.upscaler, given.upscaler, said.upscaler);
        let (own, given, said) = (&mut kept.nvidia, given.nvidia, said.nvidia);
        if own.presentation == given.presentation {
            own.presentation = said.presentation;
        } else {
            kept.automatic.presentation = false;
        }
        let own = &mut own.reconstruction;
        let (given, said) = (given.reconstruction, said.reconstruction);
        unless_changed(&mut own.quality, given.quality, said.quality);
        unless_changed(&mut own.model, given.model, said.model);
        unless_changed(&mut own.ray, given.ray, said.ray);
        let enabled = own.neural.enabled;
        unless_changed(&mut own.neural, given.neural, said.neural);
        if enabled == given.neural.enabled {
            own.neural.enabled = said.neural.enabled;
        } else {
            kept.automatic.neural = false;
        }
        kept
    }

    fn commit(&mut self) {
        self.trial = None;
        self.set_page(Page::Options);
        let kept = self.kept();
        if self.can_save
            && let Err(e) = kept.save()
        {
            self.feedback = Feedback::SaveFailed;
            eprintln!("Settings are active for this session only. {e:#}");
        } else {
            (self.said, self.given) = (kept, self.active);
            self.feedback = if self.can_save {
                Feedback::Saved
            } else {
                Feedback::Applied
            };
        }
    }
    fn seconds(&self, now: Instant) -> u8 {
        let Some(trial) = &self.trial else { return 0 };
        trial.deadline.map_or(TRIAL_SECS, |deadline| {
            deadline.saturating_duration_since(now).as_secs_f32().ceil() as u8
        })
    }
    pub(super) fn schedule_timeout(&mut self, now: Instant) {
        if self.trial.is_some() && self.seconds(now) == 0 {
            self.pending = Some(Change::Revert);
        }
    }
    pub(super) fn clear_pointer(&mut self) {
        self.held = None;
        self.cursor = None;
        self.grip = None;
        self.turning = [false; 2];
    }
    /// A and D turn him for as long as they are down.
    pub(super) fn turn_key(&mut self, key: K, down: bool) {
        match key {
            K::KeyA => self.turning[0] = down,
            K::KeyD => self.turning[1] = down,
            _ => {}
        }
    }
    pub(super) fn turning(&self) -> f32 {
        let [left, right] = self.turning.map(|down| f32::from(u8::from(down)));
        left - right
    }
}

impl Live {
    pub(super) fn pause_panel(&self) -> Option<Panel> {
        let p = &self.pause;
        let page = p.page?;
        let mut visits = 0;
        for (i, &key) in VISITS.iter().enumerate() {
            let there = self.visits.at(key).is_some() || (key == K::F8 && self.gate.is_some());
            if there && self.work.is_none() && self.living.is_none() {
                visits |= 1 << i;
            }
        }
        let experiment = self.playback.experiment.as_ref();
        let scene = SceneState {
            capabilities: crate::nvidia::Capabilities {
                ray: self.renderer.ray_available(),
                neural: crate::nvidia::runtime::neural_rendering(),
                ..self.chain.available()
            },
            village: self.renderer.outdoor(),
            living: self.living.is_some(),
            titled: std::env::var_os(crate::title::CALLED).is_some(),
            audio: self.audio.is_some(),
            studio: experiment.is_some(),
            running: self.playback.running,
            wind: self.playback.breeze,
            weather: self.playback.weather,
            power: !self.playback.blackout,
            walking: self.grounded,
            follow: self.playback.follow,
            visits,
            studio_lights: experiment.map_or([false; 3], Experiment::lights),
            prop: experiment.is_some_and(Experiment::moving),
            has_floor: self.footing.is_some(),
            free: !self.gate.as_ref().is_some_and(gate::Gate::busy)
                && !self.errand.as_ref().is_some_and(bread::Errand::busy),
            fight: self.bout.as_ref().map(|bout| Pair {
                settings: bout.duel.settings(),
                dropped: bout.duel.dropped(),
                fallen: bout.duel.fallen(),
            }),
            stock: self.stock(page),
        };
        let desktop = self
            .window
            .current_monitor()
            .map_or(self.chain.output(), |m| m.size().into());
        let mut panel = Panel {
            page,
            current: p.active,
            proposed: p.edit,
            desktop,
            scene,
            seconds: p.seconds(Instant::now()),
            hover: None,
            pressed: p.held,
            feedback: p.feedback,
        };
        panel.hover = if let Some(action) = p.focus {
            panel.focus(action)
        } else {
            p.cursor
                .and_then(|pt| self.chain.pixel(pt))
                .and_then(|pixel| panel.target(self.chain.output(), pixel))
        };
        Some(panel)
    }

    pub(super) fn show_menu(&mut self) {
        self.show_page(Page::Pause);
        self.keep_village();
    }

    pub(super) fn show_page(&mut self, page: Page) {
        self.pad.reset();
        self.pause.recapture = self.input.captured;
        self.mouse_look(false);
        self.input.cancel_motion();
        self.cue.1 = 0.;
        self.help = false;
        self.pause.edit = self.pause.active;
        self.pause.focus = None;
        self.pause.set_page(page);
        self.pad_focus();
    }

    /// Nobody sees the disk while a menu is open.
    fn keep_village(&mut self) {
        if let Some(living) = &mut self.living {
            living.keep();
        }
    }

    /// Little is lost if the game or the whole computer stops.
    pub(super) fn keep_in_time(&mut self) {
        let Some(living) = &self.living else { return };
        let parish = &living.parish;
        let duel = self.bout.as_ref().map(|bout| &bout.duel);
        let busy = duel.is_some_and(|duel| duel.on_guard() || duel.down())
            || parish.asked.is_some()
            || parish.led.is_some()
            || parish.doom.as_ref().is_some_and(|it| !it.over)
            || living.still()
            || living.quiet() > 0.;
        if self.pause.is_due(Instant::now(), busy) {
            self.keep_village();
        }
    }

    fn resume(&mut self, capture: bool) {
        self.pad.reset();
        self.pause.page = None;
        self.pause.focus = None;
        self.pause.invalidate();
        self.pause.clear_pointer();
        self.input.cancel_motion();
        self.clock = Instant::now();
        self.window.set_cursor(CursorIcon::Default);
        if capture && self.input.focused && !self.playback.follow {
            self.mouse_look(true);
        }
    }

    pub(super) fn menu_back(&mut self) {
        if self.pause.pending.is_some() {
            return;
        }
        if self.pause.focus.is_some() {
            // Land on the entry which opened the page being left.
            self.pause.focus = self.pause.page.map(|page| match page {
                Page::Fight(sheet) if !sheet.fingers => Action::Open(Page::Fight(Sheet::START)),
                page => Action::Open(page),
            });
        }
        match self.pause.page {
            None => self.show_menu(),
            Some(Page::Pause) => self.resume(self.pause.recapture),
            Some(Page::Pack(_)) => {
                self.keep_village();
                self.resume(self.pause.recapture);
            }
            Some(Page::Map(_)) => self.resume(self.pause.recapture),
            Some(Page::Confirm) => self.pause.pending = Some(Change::Revert),
            Some(Page::Weather) => self.pause.set_page(Page::Scene),
            Some(Page::Graphics(_)) => self.pause.set_page(Page::Upscaler),
            Some(Page::Neural(editor)) => self.pause.set_page(editor.parent()),
            Some(Page::Fight(sheet)) => self.pause.set_page(sheet.parent()),
            Some(Page::Resolution | Page::Upscaler | Page::Audio) => {
                self.pause.set_page(Page::Options)
            }
            _ => {
                self.pause.edit = self.pause.active;
                self.pause.set_page(Page::Pause);
            }
        }
    }

    pub(super) fn menu_pointer(&mut self, at: Option<[f64; 2]>) {
        if at.is_some() && at != self.pause.cursor {
            self.pause.focus = None;
        }
        self.pause.cursor = at;
        if self.pause.open() {
            if self.pause.ready()
                && let Some(held) = self.pause.held
                && let Some(pixel) = at.and_then(|at| self.chain.pixel(at))
                && let Some(panel) = self.pause_panel()
                && let Some(edit) = panel.drag(self.chain.output(), pixel, held)
            {
                self.edit_fight(edit);
            }
            if let Some([x, _]) = at {
                self.drag_him(x);
            }
            let over = self
                .pause_panel()
                .and_then(|panel| panel.hover)
                .is_some_and(|action| !matches!(action, Action::Look(_)));
            self.window.set_cursor(if over {
                CursorIcon::Pointer
            } else if self.over_him() {
                CursorIcon::EwResize
            } else {
                CursorIcon::Default
            });
        }
    }

    pub(super) fn menu_click(&mut self, pressed: bool, o: &Options) -> bool {
        self.pause.grip = (self.pause.cursor)
            .filter(|_| pressed && self.over_him())
            .map(|[x, _]| x);
        if !self.pause.ready() || !self.input.focused || self.dirty {
            self.pause.held = None;
            return false;
        }
        self.pause.focus = None;
        let action = self.pause_panel().and_then(|panel| panel.hover);
        if pressed {
            self.pause.held = action;
            // A slider follows the pointer from the press, not the release.
            if let Some(Action::Fight(edit @ FightEdit::Set(..))) = action {
                self.edit_fight(edit);
            }
        } else if self.pause.held.take() == action
            && let Some(action) = action
        {
            return self.activate(action, o);
        }
        false
    }

    /// The wheel moves a list that is longer than its page.
    pub(super) fn menu_wheel(&mut self, steps: f32) {
        self.pause.wheel -= steps;
        let rows = self.pause.wheel.trunc();
        self.pause.wheel -= rows;
        if rows != 0. {
            self.scroll_pack(rows as i8);
        }
    }

    fn pad_focus(&mut self) {
        if pad::hints()
            && let Some(panel) = self.pause_panel()
        {
            self.pause.focus = panel.hover.or_else(|| panel.travel(None, [0, 1]));
        }
    }

    pub(super) fn page_button(&mut self, change: pad::Change, o: &Options) -> bool {
        use pad::*;
        for (key, side) in [(K::KeyA, -1.), (K::KeyD, 1.)] {
            let turns = change.now.right.x * side > 0.25;
            if turns != (change.was.right.x * side > 0.25) {
                self.pause.turn_key(key, turns);
            }
        }
        if change.pressed(B | START | BACK) {
            self.menu_back();
            self.pad_focus();
            return false;
        }
        if let Some(way) = self.pad.direction(change.at) {
            self.page_direction(way, o);
        }
        if !self.pause.ready() || self.dirty {
            return false;
        }
        if let Some(Page::Map(chart)) = self.pause.page() {
            if change.pressed(LB | RB | A | X) {
                self.pause.set_page(Page::Map(chart.turned()));
            }
            return false;
        }
        if change.pressed(LB | RB)
            && let Some(panel) = self.pause_panel()
            && let Some(tab) = panel.tab(if change.pressed(RB) { 1 } else { -1 })
        {
            self.activate(tab, o);
            self.pause.focus = None;
            self.pad_focus();
        } else if change.pressed(A | X | LT) {
            self.pad_focus();
            let key = if change.pressed(LT) {
                K::KeyQ
            } else {
                K::Enter
            };
            if self.menu_key(key, false, o) {
                return true;
            }
            self.pad_focus();
        }
        false
    }

    pub(super) fn page_direction(&mut self, way: [i32; 2], o: &Options) {
        if !self.pause.ready() || self.dirty {
            return;
        }
        let Some(panel) = self.pause_panel() else {
            return;
        };
        let Some(from) = panel.hover else {
            self.pad_focus();
            return;
        };
        let [dx, dy] = way;
        if dy != 0 && matches!(panel.page, Page::Pack(_)) {
            let key = if dy > 0 { K::ArrowDown } else { K::ArrowUp };
            if self.pack_key(key, false, panel, Some(from), o) {
                return;
            }
        }
        if dx != 0
            && let Some(step) = from.step(dx as i8)
        {
            if panel.focus(step).is_some() {
                self.activate(step, o);
                // At the end of a scale the other button is still there.
                self.pause.focus = self.pause_panel().and_then(|now| {
                    now.focus(from)
                        .or_else(|| now.focus(step))
                        .or_else(|| from.step(-dx as i8))
                });
            }
            return;
        }
        self.pause.focus = panel.neighbour(from, way).or(Some(from));
    }

    /// Arrows choose a control and move a slider, Enter or Space activates.
    /// Returns true to quit.
    pub(super) fn menu_key(&mut self, key: K, repeat: bool, o: &Options) -> bool {
        if !self.pause.ready() || !self.input.focused || self.dirty {
            return false;
        }
        let Some(panel) = self.pause_panel() else {
            return false;
        };
        if let Page::Map(chart) = panel.page {
            match key {
                K::KeyM if !repeat => self.menu_back(),
                K::Space | K::Tab | K::Enter | K::ArrowLeft | K::ArrowRight if !repeat => {
                    self.pause.set_page(Page::Map(chart.turned()));
                }
                _ => {}
            }
            return false;
        }
        let from = self.pause.focus.or(panel.hover);
        // The pack is part of the game, and so are its keys.
        let key = match (panel.page, key) {
            (Page::Pack(_), K::KeyW) => K::ArrowUp,
            (Page::Pack(_), K::KeyS) => K::ArrowDown,
            (Page::Pack(_), K::KeyX) => K::Enter,
            (_, key) => key,
        };
        if self.pack_key(key, repeat, panel, from, o) {
            return false;
        }
        let slider = match from.and_then(|a| panel.focus(a)) {
            Some(Action::Fight(FightEdit::Set(man, part, _))) => Some((man, part)),
            _ => None,
        };
        let edit = slider.and_then(|(man, part)| match key {
            K::ArrowLeft => Some(FightEdit::Step(man, part, -1)),
            K::ArrowRight => Some(FightEdit::Step(man, part, 1)),
            K::Home => Some(FightEdit::Set(man, part, 0)),
            K::End => Some(FightEdit::Set(man, part, 100)),
            _ => None,
        });
        if let Some(edit) = edit {
            self.edit_fight(edit);
            self.pause.focus = from;
            return false;
        }
        let way = match key {
            K::ArrowUp => [0, -1],
            K::ArrowDown => [0, 1],
            K::ArrowLeft => [-1, 0],
            K::ArrowRight => [1, 0],
            K::Enter | K::NumpadEnter | K::Space if !repeat => {
                let Some(action) = self.pause.focus.and_then(|a| panel.focus(a)) else {
                    self.pause.focus = panel.travel(from, [0, 1]);
                    return false;
                };
                if slider.is_some() {
                    return false;
                }
                let exit = self.activate(action, o);
                // Stay put, or step off a button which this has disabled.
                if let Some(now) = self.pause_panel()
                    && let Some(focus) = self.pause.focus
                {
                    self.pause.focus = now
                        .focus(focus)
                        .or_else(|| now.travel(Some(focus), [0, -1]));
                }
                return exit;
            }
            _ => return false,
        };
        self.pause.focus = panel.travel(from, way);
        false
    }

    /// Both men change together, between two steps of a fight at rest.
    fn edit_fight(&mut self, edit: FightEdit) {
        if let Some(bout) = &mut self.bout {
            let mut settings = bout.duel.settings();
            edit.apply(&mut settings);
            bout.duel.configure(settings);
        }
    }

    pub(super) fn activate(&mut self, action: Action, o: &Options) -> bool {
        use Action::*;
        let p = &mut self.pause;
        p.feedback = Feedback::None;
        match action {
            Resume => self.resume(true),
            Back => self.menu_back(),
            Quit => return true,
            Title => {
                p.to_title = true;
                return true;
            }
            Open(page) => p.set_page(page),
            WindowMode => p.edit.fullscreen ^= true,
            Resolution([w, h]) => {
                p.edit.width = w;
                p.edit.height = h;
                p.set_page(Page::Options);
            }
            Configure(config) => {
                config.apply(&mut p.edit.nvidia);
                p.set_page(Page::Upscaler);
            }
            Neural(edit) => {
                if let Some(Page::Neural(editor)) = p.page {
                    editor.edit(&mut p.edit.nvidia.reconstruction.neural, edit);
                }
            }
            Fight(edit) => self.edit_fight(edit),
            Use(row) => self.use_thing(row),
            Mark(row, follows) => self.mark_quest(row, follows),
            Scroll(rows) => self.scroll_pack(rows),
            Look(_) => {}
            Turn => {
                if let Some(Page::Map(chart)) = p.page {
                    p.set_page(Page::Map(chart.turned()));
                }
            }
            RestartFight => match self.begin_again() {
                Ok(()) => self.resume(true),
                Err(reason) => {
                    eprintln!("Could not restart the fight. {reason:#}");
                    self.pause.feedback = Feedback::CouldNotRestart;
                }
            },
            Volume(bus, delta) => bus.change(&mut p.edit.audio, delta),
            RestoreAudio => p.edit.audio = crate::sound::Levels::FULL,
            PreviewStep => {
                if let Some(audio) = &mut self.audio {
                    audio.test_step();
                }
            }
            Readout(_) => {}
            Sensitivity(step) => {
                p.edit.sensitivity = p
                    .edit
                    .sensitivity
                    .saturating_add_signed(step)
                    .clamp(25, 200)
            }
            Invert => p.edit.invert_y ^= true,
            Apply => p.pending = Some(Change::Apply),
            Keep => {
                if p.seconds(Instant::now()) > 0 {
                    p.commit();
                } else {
                    p.pending = Some(Change::Revert);
                }
            }
            Revert => p.pending = Some(Change::Revert),
            Visit(i) => {
                self.press(VISITS[usize::from(i)], o);
                self.resume(true);
            }
            SetWeather(weather) => {
                if self.playback.weather != weather {
                    self.playback.weather = weather;
                    self.playback.weather_time = 0.;
                    self.renderer.cut();
                }
                self.resume(true);
            }
            Scene(control) => {
                use Control::*;
                let key = match control {
                    Motion => K::Space,
                    Wind => K::KeyB,
                    Power => K::KeyO,
                    Camera => K::KeyC,
                    Follow => K::KeyP,
                    Home => K::KeyR,
                    KeyLight => K::KeyU,
                    FillLight => K::KeyI,
                    Fire => K::KeyN,
                    Prop => K::KeyM,
                    Shake => K::F6,
                    Shutter => K::KeyK,
                };
                self.press(key, o);
                if matches!(control, Follow | Home | Shake) {
                    self.resume(false);
                }
            }
        }
        false
    }

    // Use the full requested reconstruction output. A borderless window
    // retains its desktop mode. A smaller window gets the same centred fit.
    fn try_video(&mut self, next: Preferences) -> Result<()> {
        let size = [next.width, next.height];
        self.chain.suspend();
        self.chain.configure(next.nvidia.presentation)?;
        self.renderer
            .resize(size, next.upscaler.mode(next.nvidia.reconstruction))?;
        self.chain.set_output(size)?;
        Ok(())
    }

    pub(super) fn apply_changes(&mut self) -> Result<()> {
        self.pause.schedule_timeout(Instant::now());
        let Some(change) = self.pause.pending.take() else {
            return Ok(());
        };
        let old = self.pause.active;
        let next = match change {
            Change::Apply => self.pause.edit,
            Change::Revert => {
                self.pause
                    .trial
                    .take()
                    .context("no display settings to revert")?
                    .previous
            }
        };
        let resize = old.width != next.width || old.height != next.height;
        let switched = old.fullscreen != next.fullscreen;
        self.pause.held = None;
        if let Err(reason) = self.try_video(next) {
            eprintln!("Could not switch to {next:?}. {reason:#}");
            self.try_video(old)
                .context("restore prior rendering settings")?;
            self.pause.edit = old;
            self.pause.set_page(Page::Options);
            self.pause.feedback = Feedback::CouldNotApply;
            return Ok(());
        }
        if switched {
            let target = next
                .fullscreen
                .then_some(Fullscreen::Borderless(self.window.current_monitor()));
            self.window.set_fullscreen(target);
        }
        if !next.fullscreen && (resize || switched) {
            let monitor = self.window.current_monitor();
            let size = window_size(next, monitor.as_ref());
            self.window.set_maximized(false);
            let _ = self.window.request_inner_size(size);
            if let Some(m) = monitor {
                let screen = m.size();
                let mut at = m.position();
                at.x += (screen.width.saturating_sub(size.width) / 2) as i32;
                at.y += (screen.height.saturating_sub(size.height) / 2) as i32;
                self.window.set_outer_position(at);
            }
        }
        self.dirty |= switched || (resize && !next.fullscreen);
        self.pause.active = next;
        self.pause.edit = next;
        self.pacing.freeze();
        match change {
            Change::Revert => {
                self.pause.set_page(Page::Options);
                self.pause.feedback = Feedback::Reverted;
            }
            Change::Apply if switched || resize => {
                self.pause.trial = Some(Trial {
                    previous: old,
                    deadline: None,
                });
                self.pause.set_page(Page::Confirm);
                self.pad_focus();
            }
            Change::Apply => {
                let page = self.pause.page;
                self.pause.commit();
                if matches!(page, Some(Page::Neural(_)))
                    && self.pause.feedback != Feedback::SaveFailed
                {
                    self.pause.page = page;
                }
            }
        }
        println!(
            "Display  {} × {}  {}  {}",
            next.width,
            next.height,
            if next.fullscreen {
                "fullscreen"
            } else {
                "windowed"
            },
            self.renderer.mode().label()
        );
        Ok(())
    }
}

pub(super) fn window_size(
    settings: Preferences,
    monitor: Option<&winit::monitor::MonitorHandle>,
) -> PhysicalSize<u32> {
    let Preferences { width, height, .. } = settings;
    let Some(screen) = monitor.map(|m| m.size()) else {
        return PhysicalSize::new(width, height);
    };
    let scale = (screen.width.saturating_sub(32) as f64 / width as f64)
        .min(screen.height.saturating_sub(110) as f64 / height as f64)
        .clamp(0.1, 1.);
    PhysicalSize::new(
        (width as f64 * scale).round().max(1.) as u32,
        (height as f64 * scale).round().max(1.) as u32,
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    fn menu() -> Pause {
        let options = Options::parse(["room".to_owned()].into_iter()).unwrap();
        Pause::new(&options, false)
    }

    #[test]
    fn a_start_overrules_only_what_it_names() {
        let line = |line: &str| {
            let words = format!("room --view {line}");
            Options::parse(words.split_whitespace().map(str::to_owned)).unwrap()
        };
        let mut saved = Preferences::new(2560, 1440, true, Default::default());
        saved.nvidia.reconstruction.neural.enabled = true;
        saved.sensitivity = 140;
        let chosen = |o: &Options| {
            let chosen = Pause::chosen(o, saved);
            let nvidia = o.nvidia.apply(chosen.nvidia).unwrap();
            Preferences { nvidia, ..chosen }
        };

        // Only another size: the picture is made as he saved it.
        let sized = Preferences {
            width: 1920,
            height: 1080,
            fullscreen: false,
            ..saved
        };
        assert_eq!(chosen(&line("--width 1920 --height 1080")), sized);

        // Without a size the display is his as well.
        let mut bare = line("");
        bare.restore_display = true;
        assert_eq!(chosen(&bare), saved);

        // What is named goes first, and nothing else changes with it.
        let named = chosen(&line("--width 1920 --height 1080 --dlss-nr off"));
        assert!(!named.nvidia.reconstruction.neural.enabled);
        let mut again = named;
        again.nvidia.reconstruction.neural.enabled = true;
        assert_eq!(again, sized);
    }

    #[test]
    fn what_he_does_not_change_keeps_its_words_in_the_profile() {
        use crate::nvidia::{Capabilities, Generation, Presentation, Reflex};
        let caps = Capabilities {
            reflex: true,
            max_multiplier: 6,
            ..Default::default()
        };
        let most = Presentation::recommended(caps);
        let start = |menu: Preferences, caps| {
            let mut o = Options::parse(["room".to_owned()].into_iter()).unwrap();
            (o.menu, o.restore_display) = (Some(menu), true);
            let mut pause = Pause::new(&o, false);
            pause.start_presentation(caps, &o).unwrap();
            pause
        };

        // Somebody new gets the most, and it stays open while he only
        // changes the volume.
        let fresh = Preferences::new(1920, 1080, true, Default::default());
        let mut pause = start(fresh, caps);
        assert_eq!(pause.active.nvidia.presentation, most);
        pause.active.audio.master = 40;
        assert_eq!(pause.kept().automatic, fresh.automatic);
        assert_eq!(pause.kept().nvidia, fresh.nvidia);
        assert_eq!(pause.kept().audio.master, 40);

        // His own choice outlives a start without the libraries for it.
        let mut his = fresh;
        his.automatic = Default::default();
        his.nvidia.presentation = most;
        his.nvidia.reconstruction.neural.enabled = true;
        let mut pause = start(his, Capabilities::default());
        assert_eq!(pause.active.nvidia.presentation, Presentation::default());
        pause.active.sensitivity = 60;
        assert_eq!(pause.kept().nvidia, his.nvidia);

        // What he changes himself is what he has chosen from then on.
        let mut pause = start(fresh, caps);
        pause.active.nvidia.presentation.generation = Generation::X2;
        pause.active.nvidia.reconstruction.neural.enabled ^= true;
        let kept = pause.kept();
        assert_eq!(kept.automatic, Default::default());
        assert_eq!(kept.nvidia, pause.active.nvidia);
        assert_eq!(kept.nvidia.presentation.reflex, Reflex::On);
    }

    #[test]
    fn a_first_start_from_the_menu_takes_what_the_menu_shows() {
        let mut o = Options::parse(["room".to_owned()].into_iter()).unwrap();
        o.restore_display = true;
        o.menu = Some(Preferences::new(1920, 1080, true, Default::default()));
        // Not only in the village, but in the room for fights as well.
        for village in [false, true] {
            let now = Pause::new(&o, village).active;
            assert_eq!([now.width, now.height], [1920, 1080]);
            assert!(now.fullscreen);
        }
    }

    #[test]
    fn the_village_is_saved_in_the_first_quiet_moment_after_five_minutes() {
        let mut pause = menu();
        let began = pause.kept;
        let mut is_due =
            |minutes: f32, busy| pause.is_due(began + Duration::from_secs_f32(60. * minutes), busy);
        assert!(!is_due(4.9, false));
        assert!(!is_due(5.5, true));
        assert!(is_due(6., false));
        assert!(!is_due(10.9, false));
        assert!(is_due(11., false));
        // Behind a menu nothing happens that would be lost.
        pause.set_page(Page::Pause);
        assert!(!pause.is_due(began + 20 * KEEPS, false));
        pause.page = None;
        assert!(!pause.is_due(began + 20 * KEEPS, false));
        assert!(pause.is_due(began + 21 * KEEPS, false));
    }

    #[test]
    fn trial_only_arms_on_its_own_first_successful_presentation() {
        let mut pause = menu();
        let now = Instant::now();
        let duration = Duration::from_secs(u64::from(TRIAL_SECS));
        pause.set_page(Page::Options);
        pause.queued();
        pause.trial = Some(Trial {
            previous: pause.active,
            deadline: None,
        });
        pause.set_page(Page::Confirm);
        pause.presented(now);
        assert!(!pause.ready());

        pause.queued();
        let shown = now + duration;
        pause.schedule_timeout(shown);
        assert!(pause.pending.is_none() && !pause.ready());
        pause.presented(shown);
        assert!(pause.ready());
        assert_eq!(pause.seconds(shown), TRIAL_SECS);

        // Recreating the viewport cancels the held click, without restarting the trial.
        pause.held = Some(Action::Keep);
        pause.invalidate();
        assert!(pause.held.is_none() && !pause.ready());
        pause.queued();
        pause.presented(shown + Duration::from_secs(1));
        assert!(pause.ready());
        pause.schedule_timeout(shown + duration);
        assert!(!pause.ready() && matches!(pause.pending, Some(Change::Revert)));
    }

    #[test]
    fn fullscreen_shortcut_updates_both_sides_of_the_next_trial() {
        let mut pause = menu();
        for fullscreen in [true, false] {
            pause.sync_fullscreen(fullscreen);
            assert_eq!(pause.active.fullscreen, fullscreen);
            assert_eq!(pause.edit, pause.active);
        }
    }
}
