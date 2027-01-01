//! Strength of both men in an opt-in fight. There is no draft here. The
//! encounter stands still behind the menu and takes one complete pair of
//! settings, so a page can never leave one man or one joint half changed.
use super::{Action, Button, Feedback, Kind, Page, Rect};
use crate::combat::Settings;

const FULL: u8 = 100;
const STEP: u8 = 5;
const STOPS: i32 = (FULL / STEP) as i32;
/// Track of the slider. The pointer region ends half a stop beyond it.
const TRACK: i32 = 184;
const STOP: i32 = 8;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Man {
    Player,
    Opponent,
}

impl Man {
    pub const ALL: [Self; 2] = [Self::Player, Self::Opponent];
    fn name(self) -> &'static str {
        match self {
            Self::Player => "Player",
            Self::Opponent => "Opponent",
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Part {
    Grip,
    /// Index to little finger, then the thumb, as in the hand model.
    Digit(u8),
    Wrist,
    Elbow,
    Shoulder,
    LeadLeg,
    RearLeg,
    Traction,
}

impl Pair {
    pub(super) fn summary(self) -> &'static str {
        match self.settings.map(|s| s != Settings::default()) {
            [false, false] => "Full strength",
            [true, false] => "Player changed",
            [false, true] => "Opponent changed",
            [true, true] => "Both changed",
        }
    }
    pub(super) fn changed(self) -> bool {
        self.settings != <[Settings; 2]>::default()
    }
}

/// What the menu needs to know about the encounter behind it.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct Pair {
    pub settings: [Settings; 2],
    pub dropped: [bool; 2],
    pub fallen: [bool; 2],
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Sheet {
    pub man: Man,
    pub fingers: bool,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Edit {
    Set(Man, Part, u8),
    Step(Man, Part, i8),
    RestoreFingers(Man),
    RestoreMan(Man),
    RestoreBoth,
}

impl Part {
    pub const BODY: [Self; 7] = [
        Self::Grip,
        Self::Wrist,
        Self::Elbow,
        Self::Shoulder,
        Self::LeadLeg,
        Self::RearLeg,
        Self::Traction,
    ];
    pub const HAND: [Self; 5] = [
        Self::Digit(4),
        Self::Digit(0),
        Self::Digit(1),
        Self::Digit(2),
        Self::Digit(3),
    ];

    fn slot(self, s: &mut Settings) -> &mut u8 {
        match self {
            Self::Grip => &mut s.grip,
            Self::Digit(i) => &mut s.fingers[usize::from(i)],
            Self::Wrist => &mut s.wrist,
            Self::Elbow => &mut s.elbow,
            Self::Shoulder => &mut s.shoulder,
            Self::LeadLeg => &mut s.legs[0],
            Self::RearLeg => &mut s.legs[1],
            Self::Traction => &mut s.traction,
        }
    }

    pub fn value(self, mut s: Settings) -> u8 {
        *self.slot(&mut s)
    }

    fn label(self) -> &'static str {
        match self {
            Self::Grip => "Overall grip",
            Self::Digit(0) => "Index finger",
            Self::Digit(1) => "Middle finger",
            Self::Digit(2) => "Ring finger",
            Self::Digit(3) => "Little finger",
            Self::Digit(_) => "Thumb",
            Self::Wrist => "Wrist",
            Self::Elbow => "Elbow",
            Self::Shoulder => "Shoulder",
            Self::LeadLeg => "Lead leg",
            Self::RearLeg => "Rear leg",
            Self::Traction => "Ground traction",
        }
    }

    fn note(self) -> &'static str {
        match self {
            Self::Grip => "How hard the whole hand holds. At 0% he drops the sword.",
            Self::Digit(4) => "Presses against the four fingers. Without it he drops the sword.",
            Self::Digit(_) => "This finger's share of the grip on the handle.",
            Self::Wrist => "Strength to steer the blade and resist its weight.",
            Self::Elbow => "Strength to extend the arm and turn the forearm.",
            Self::Shoulder => "Strength to lift the arm and drive a swing.",
            Self::LeadLeg => "Weight his right leg, on the sword side, can carry.",
            Self::RearLeg => "Weight his left leg can carry.",
            Self::Traction => "Hold of his shoes on the ground. Low values make him slip.",
        }
    }
}

impl Edit {
    pub fn apply(self, pair: &mut [Settings; 2]) {
        match self {
            Self::Set(man, part, v) => *part.slot(&mut pair[man as usize]) = v.min(FULL),
            Self::Step(man, part, delta) => {
                // A value from the command line may lie between two stops.
                let v = part.slot(&mut pair[man as usize]);
                *v = if delta > 0 {
                    ((*v / STEP + 1) * STEP).min(FULL)
                } else {
                    v.saturating_sub(1) / STEP * STEP
                };
            }
            Self::RestoreFingers(man) => {
                pair[man as usize].fingers = Settings::default().fingers;
            }
            Self::RestoreMan(man) => pair[man as usize] = Settings::default(),
            Self::RestoreBoth => *pair = Default::default(),
        }
    }

    /// The slider this edit moves, whatever value either one carries.
    pub(super) fn part(self) -> Option<(Man, Part)> {
        match self {
            Self::Set(man, part, _) | Self::Step(man, part, _) => Some((man, part)),
            _ => None,
        }
    }

    /// Slide to the stop nearest to a logical horizontal position.
    pub(super) fn slide(self, x: f32) -> Self {
        let Self::Set(man, part, _) = self else {
            return self;
        };
        let stop = ((x - TRACK as f32) / STOP as f32).round() as i32;
        Self::Set(man, part, stop.clamp(0, STOPS) as u8 * STEP)
    }
}

pub(super) fn position(value: u8) -> i32 {
    TRACK + i32::from(value) * STOP / i32::from(STEP)
}

impl Sheet {
    pub const START: Self = Self {
        man: Man::Player,
        fingers: false,
    };

    pub fn parent(self) -> Page {
        if self.fingers {
            Page::Fight(Self {
                fingers: false,
                ..self
            })
        } else {
            Page::Options
        }
    }

    pub(super) fn title(self) -> (&'static str, &'static str) {
        match (self.fingers, self.man) {
            (false, _) => ("Options", "Fight physics"),
            (true, Man::Player) => ("The player's sword hand", "Fingers and thumb"),
            (true, Man::Opponent) => ("The opponent's sword hand", "Fingers and thumb"),
        }
    }

    pub(super) fn controls(self, bout: Pair, out: &mut Vec<Button>) {
        let own = bout.settings[self.man as usize];
        let edit = |e| Action::Fight(e);
        for man in Man::ALL {
            let changed = bout.settings[man as usize] != Settings::default();
            out.push(
                Button::new(
                    Action::Open(Page::Fight(Self { man, ..self })),
                    Rect(10 + 255 * man as i32, 132, 245, 36),
                    man.name(),
                    Kind::Tab,
                )
                .checked(man == self.man)
                .marked(changed),
            );
        }
        let mut y = 176;
        if self.fingers {
            for part in Part::HAND {
                slider(out, self.man, part, own, y, 48);
                y += 50;
            }
            out.push(
                Button::new(
                    edit(Edit::RestoreFingers(self.man)),
                    Rect(10, 511, 245, 38),
                    "Restore fingers",
                    Kind::Secondary,
                )
                .enabled(own.fingers != Settings::default().fingers),
            );
            return;
        }
        for part in Part::BODY {
            slider(out, self.man, part, own, y, 33);
            y += 34;
            if part == Part::Grip {
                out.push(
                    Button::new(
                        Action::Open(Page::Fight(Self {
                            fingers: true,
                            ..self
                        })),
                        Rect(10, y, 500, 33),
                        "Fingers and thumb",
                        Kind::Setting,
                    )
                    .detail(digits(own))
                    .marked(own.fingers != Settings::default().fingers),
                );
                y += 34;
            }
        }
        let name = match self.man {
            Man::Player => "Restore player",
            Man::Opponent => "Restore opponent",
        };
        out.push(
            Button::new(
                edit(Edit::RestoreMan(self.man)),
                Rect(10, 511, 245, 38),
                name,
                Kind::Secondary,
            )
            .enabled(own != Settings::default()),
        );
        out.push(
            Button::new(
                edit(Edit::RestoreBoth),
                Rect(265, 511, 245, 38),
                "Restore both men",
                Kind::Secondary,
            )
            .enabled(bout.changed()),
        );
    }

    /// Two plain lines. What the control does, then when it takes effect.
    pub(super) fn notes(
        self,
        bout: Pair,
        hover: Option<Action>,
        feedback: Feedback,
    ) -> [&'static str; 2] {
        let meaning = match hover {
            Some(Action::Fight(e)) => match e.part() {
                Some((_, part)) => part.note(),
                None => "Put these values back to 100%.",
            },
            Some(Action::Open(Page::Fight(Self { fingers: true, .. }))) if !self.fingers => {
                "Weaken one finger or the thumb by itself."
            }
            Some(Action::RestartFight) => "Both men start again. These settings stay as they are.",
            _ => "100% is his full strength. A diamond marks a changed value.",
        };
        let i = self.man as usize;
        let timing = if feedback == Feedback::CouldNotRestart {
            "Could not restart the fight from here."
        } else if bout.fallen[i] {
            "He has fallen. Restart the fight to stand him up."
        } else if bout.dropped[i] {
            "He has dropped his sword. Restart the fight to return it."
        } else {
            "Changes take effect when you resume and last until you quit."
        };
        [meaning, timing]
    }
}

fn digits(s: Settings) -> String {
    let mut weak = Part::HAND.into_iter().filter(|p| p.value(s) != FULL);
    match (weak.next(), weak.count()) {
        (None, _) => format!("All {FULL}%"),
        (Some(p), 0) => format!("{}  {}%", p.label(), p.value(s)),
        (Some(_), n) => format!("{} changed", n + 1),
    }
}

fn slider(out: &mut Vec<Button>, man: Man, part: Part, s: Settings, y: i32, h: i32) {
    let v = part.value(s);
    let edit = |e| Action::Fight(e);
    // The whole row lights up for either way of changing it.
    out.push(
        Button::new(
            edit(Edit::Set(man, part, v)),
            Rect(TRACK - STOP / 2, y, STOP * (STOPS + 1), h),
            part.label(),
            Kind::Slider,
        )
        .detail(format!("{v}%"))
        .marked(v != FULL),
    );
    for (delta, x, label, enabled) in [(-1, 358, "−", v > 0), (1, 468, "+", v < FULL)] {
        out.push(
            Button::new(
                edit(Edit::Step(man, part, delta)),
                Rect(x, y + 1, 42, h - 2),
                label,
                Kind::Step,
            )
            .enabled(enabled),
        );
    }
}
