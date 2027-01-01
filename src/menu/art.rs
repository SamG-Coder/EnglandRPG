//! The pages behind Esc and those of the start menu: one leaf each, written and
//! washed like the book (`book`) and framed like the maps. `tools/book/sheets.py`
//! draws the skins.
use super::{
    book::{Brush, Hand, Ink, Picture, Skin, ready},
    *,
};
use anyhow::{Context, Result};
use glam::UVec4;

mod begin;
mod loading;
mod title;
pub use title::{Line, Page as TitlePage, View};

/// How strong the yellow wash is behind a line at which he points, and behind
/// whatever is chosen.
const HOT: f32 = 0.55;
const CHOSEN: f32 = 0.40;
/// What that wash takes from red, green and blue.
const OCHRE: [f32; 3] = [0.05, 0.17, 0.60];
/// The height of a small letter against the size that the layout names.
const SMALL: f32 = 0.60;
/// How large the names of the tabs are.
pub const TAB: f32 = 17.;
/// How much larger a picture is when he points at its line.
const LARGER: f32 = 1.13;

/// With which ink, and how much of it.
#[derive(Clone, Copy, PartialEq)]
enum Tone {
    Word,
    /// Red, for whatever stands out.
    Mark,
    Soft,
    /// For what cannot be chosen now.
    Faint,
}
use Tone::*;

impl Tone {
    fn ink(self) -> (Ink, f32) {
        match self {
            Word => (Ink::Brown, 1.),
            Mark => (Ink::Red, 1.),
            Soft => (Ink::Brown, 0.74),
            Faint => (Ink::Brown, 0.36),
        }
    }
}

/// How wide a line of the menu is.
pub(super) fn width(text: &str, size: f32) -> f32 {
    Brush::length(Hand::Book, text, SMALL * size)
}

#[derive(Clone, Copy)]
enum Align {
    Left,
    Right,
    Center,
}

/// The picture beside a line that leads somewhere.
fn sign(action: Action) -> &'static str {
    match action {
        Action::Resume => "sunrise",
        Action::Open(Page::Options) => "key",
        Action::Open(Page::Keys) => "hand",
        Action::Open(Page::Viewpoints) => "church",
        Action::Open(Page::Scene) => "light",
        Action::Title => "gate",
        _ => "night",
    }
}

struct Canvas<'a> {
    brush: Brush<'a>,
    /// From the corner of the skin to where the layout begins.
    from: [f32; 2],
}

impl Canvas<'_> {
    fn at(&self, [x, y]: [f32; 2]) -> [f32; 2] {
        [x + self.from[0], y + self.from[1]]
    }

    fn wash(&mut self, Rect(x, y, w, h): Rect, much: f32) {
        let [x0, y0] = self.at([x as f32, y as f32]);
        let round = [x0, y0, x0 + w as f32, y0 + h as f32];
        self.brush.wash(round, OCHRE, much);
    }

    fn line(&mut self, a: [f32; 2], b: [f32; 2], wide: f32, tone: Tone) {
        let (ink, much) = tone.ink();
        let (a, b) = (self.at(a), self.at(b));
        self.brush.line(a, b, wide, ink, 0.9 * much);
    }

    /// Four lines that cross at the corners, as on the maps.
    fn frame(&mut self, Rect(x, y, w, h): Rect, wide: f32, tone: Tone) {
        let [x0, y0, x1, y1] = [x, y, x + w, y + h].map(|v| v as f32);
        let o = 3.;
        for (a, b) in [
            ([x0 - o, y0], [x1 + o, y0]),
            ([x0 - o, y1], [x1 + o, y1]),
            ([x0, y0 - o], [x0, y1 + o]),
            ([x1, y0 - o], [x1, y1 + o]),
        ] {
            self.line(a, b, wide, tone);
        }
    }

    fn diamond(&mut self, x: f32, y: f32, r: f32, tone: Tone) {
        for sx in [-1., 1.] {
            for sy in [-1., 1.] {
                self.line([x + sx * r, y], [x, y + sy * r], 1.2, tone);
            }
        }
    }

    /// As the scribe says yes.
    fn tick(&mut self, x: f32, y: f32) {
        self.line([x - 6., y], [x - 1.5, y + 5.], 2.2, Mark);
        self.line([x - 1.5, y + 5.], [x + 7., y - 7.], 1.9, Mark);
    }

    /// A line, and so much of it in red.
    fn bar(&mut self, [from, to]: [i32; 2], y: i32, share: f32) {
        let [from, to, y] = [from, to, y].map(|v| v as f32);
        let now = from + (to - from) * share.clamp(0., 1.);
        self.line([from, y], [to, y], 1.2, Soft);
        if now > from + 1. {
            self.line([from, y], [now, y], 3.4, Mark);
        }
    }

    fn picture(&mut self, name: &str, middle: [f32; 2], high: f32) {
        let middle = self.at(middle);
        self.brush.picture(Picture::named(name), middle, high);
    }

    fn text(&mut self, label: &str, [x, y]: [i32; 2], size: f32, tone: Tone, align: Align) {
        let high = SMALL * size;
        let wide = Brush::length(Hand::Book, label, high);
        let [x, y] = self.at([x as f32, y as f32]);
        let left = match align {
            Align::Left => x,
            Align::Right => x - wide,
            Align::Center => x - 0.5 * wide,
        };
        let (ink, much) = tone.ink();
        let at = [left, y + 0.62 * high];
        self.brush.thin(Hand::Book, label, at, high, ink, much);
    }

    fn caption(&mut self, label: &str, x: i32, y: i32) {
        self.text(label, [x, y], 18., Mark, Align::Left);
    }

    /// A name in the old hand with a large first letter, no longer than this.
    /// The letters stand on `y`.
    fn heading(&mut self, label: &str, [x, y]: [i32; 2], high: f32, room: f32) {
        let share = (room / Brush::length(Hand::Text, label, high).max(1.)).min(1.);
        let at = self.at([x as f32, y as f32]);
        let mut letters = label.chars();
        let first = letters.next();
        let first = first.and_then(|it| {
            self.brush
                .first(it, [at[0], at[1] + 1.], 1.63 * high * share)
        });
        let (from, rest) = match first {
            Some(from) => (from, letters.as_str()),
            None => (at[0], label),
        };
        let at = [from, at[1]];
        self.brush
            .write(Hand::Text, rest, at, high * share, Ink::Brown);
    }

    /// Two lines of the pen, as they part the pages of the book.
    fn rule(&mut self, [from, to]: [i32; 2], y: i32) {
        let [from, to, y] = [from, to, y].map(|v| v as f32);
        self.line([from, y], [to, y], 1.1, Word);
        self.line([from, y + 4.], [to, y + 4.], 0.8, Soft);
    }

    /// The key or button itself, if there is a picture of it.
    fn prompt(&mut self, text: &str, [x, y]: [i32; 2], size: f32) -> bool {
        let high = SMALL * size;
        let [x, y] = self.at([x as f32, y as f32]);
        self.brush.key(text, [x, y + 0.5 * high], high).is_some()
    }

    /// A text broken between its words, so that no line is wider than this.
    fn lines<'a>(&self, text: &'a str, size: f32, wide: f32) -> Vec<&'a str> {
        Brush::lines(Hand::Book, text, SMALL * size, wide)
    }

    fn header(&mut self, p: &Panel) {
        let place = if p.scene.village {
            "Wharram Percy"
        } else if p.scene.studio {
            "Lighting studio"
        } else {
            "EnglandRPG"
        };
        let (tag, title) = match p.page {
            Page::Pause => ("Paused", place),
            Page::Options => ("Paused", "Options"),
            Page::Keys => ("Paused", "Keys"),
            Page::Audio => ("Options", "Audio"),
            Page::Resolution => ("Options", "Resolution"),
            Page::Upscaler => ("Options", "NVIDIA DLSS"),
            Page::Graphics(key) => ("NVIDIA DLSS", key.name()),
            Page::Neural(editor) => editor.title(),
            Page::Fight(sheet) => sheet.title(),
            Page::Pack(_) | Page::Map(_) => ("", ""),
            Page::Viewpoints => ("Paused", "Viewpoints"),
            Page::Scene => ("Paused", "Scene controls"),
            Page::Weather => ("Scene controls", "Weather"),
            Page::Confirm => ("Options", "Keep changes?"),
            Page::Quit => ("Paused", "Quit to desktop?"),
        };
        self.picture("sheaf", [26., 22.], 34.);
        self.caption(tag, 52, 23);
        self.heading(title, [16, 99], 29., 480.);
        self.rule([10, 510], 119);
    }

    fn button(&mut self, p: &Panel, b: Button) {
        // A slider lights its whole row, also from its step buttons.
        let area = match (b.kind, b.bounds) {
            (Kind::Slider, Rect(_, y, _, h)) => Rect(10, y, 500, h),
            (_, bounds) => bounds,
        };
        let Rect(x, y, w, h) = area;
        let middle = y + h / 2;
        let part = |a| match a {
            Action::Fight(edit) => edit.part(),
            _ => None,
        };
        let hot = b.enabled
            && match b.kind {
                Kind::Slider => p.hover.is_some_and(|a| part(a) == part(b.action)),
                _ => p.hover == Some(b.action),
            };
        let down = hot && p.pressed == Some(b.action);
        let boxed = matches!(b.kind, Kind::Step | Kind::Secondary | Kind::Primary);
        let tone = match b.enabled {
            false => Faint,
            true if hot || b.checked || b.kind == Kind::Primary => Mark,
            true => Word,
        };
        // What he points at lies in a yellow wash, and what is chosen too.
        let inside = Rect(x + 1, y + 2, w - 2, h - 4);
        let much = match (down, hot) {
            (true, _) => 2. * HOT,
            (_, true) if b.checked => 1.6 * HOT,
            (_, true) => HOT,
            _ if b.checked => CHOSEN,
            _ if b.kind == Kind::Primary && b.enabled => 0.4 * CHOSEN,
            _ => 0.,
        };
        if much > 0. {
            self.wash(inside, much);
        }
        if boxed {
            let tone = if b.kind == Kind::Primary {
                tone
            } else {
                [Soft, tone][usize::from(hot)]
            };
            self.frame(inside, if hot { 2. } else { 1.1 }, tone);
        } else if b.kind == Kind::Tab && b.checked {
            self.frame(inside, 1.3, Mark);
        } else if b.action != Action::Open(Page::Quit) {
            let low = (y + h) as f32;
            let (wide, tone) = if hot { (1.8, Mark) } else { (0.8, Faint) };
            self.line([x as f32, low], [(x + w) as f32, low], wide, tone);
        }
        match b.kind {
            Kind::Link => {
                let tone = match p.hover {
                    None if b.action == Action::Resume => Mark,
                    _ => tone,
                };
                let quits = b.action == Action::Open(Page::Quit);
                let high = [40., 34.][usize::from(quits)] * if hot { LARGER } else { 1. };
                self.picture(sign(b.action), [(x + 30) as f32, middle as f32], high);
                let size = if quits { 29. } else { 34. };
                self.text(b.label, [x + 64, middle], size, tone, Align::Left);
            }
            Kind::Setting => {
                self.text(b.label, [x + 12, middle], 22., tone, Align::Left);
                let value = if b.enabled { Mark } else { Faint };
                self.text(&b.detail, [x + w - 40, middle], 21., value, Align::Right);
                let rx = (x + w - if hot { 14 } else { 20 }) as f32;
                let my = middle as f32;
                for side in [1., -1.] {
                    self.line([rx - 5., my + side * 6.], [rx + 2., my], 1.6, tone);
                }
            }
            Kind::Swatch(layer) => {
                // Same order as the first-hit palette in nr_output.comp.
                let colours: [_; crate::nvidia::layers::COUNT] = [
                    [133, 138, 145],
                    [110, 196, 255],
                    [163, 97, 59],
                    [150, 204, 56],
                    [20, 128, 94],
                    [199, 120, 46],
                    [252, 204, 71],
                    [247, 227, 184],
                    [130, 117, 171],
                    [97, 148, 194],
                    [199, 82, 133],
                    [217, 79, 48],
                    [28, 214, 235],
                    [255, 255, 255],
                    [255, 33, 135],
                    [128, 59, 255],
                    [255, 163, 138],
                    [94, 60, 46],
                    [36, 247, 156],
                    [250, 206, 153],
                    [135, 49, 110],
                    [174, 87, 23],
                    [189, 13, 23],
                ];
                let colour = colours[layer as usize].map(|c: u8| f32::from(c) / 255.);
                let at = self.at([(x + 16) as f32, middle as f32]);
                self.brush.dab(at, 7., colour);
                self.text(b.label, [x + 31, middle], 18., tone, Align::Left);
                self.text(&b.detail, [x + w - 10, middle], 17., Mark, Align::Right);
            }
            Kind::Slider => {
                let Action::Fight(FightEdit::Set(_, part, value)) = b.action else {
                    return;
                };
                let ink = if b.marked { Mark } else { Soft };
                self.text(b.label, [x + 12, middle], 19., tone, Align::Left);
                let [start, now, end] = [0, value, 100].map(|v| fight::position(v) as f32);
                let y = middle as f32;
                self.line([start, y], [end, y], 1.1, Soft);
                self.line([start, y], [now.max(start + 1.), y], 3., ink);
                // Preview the stop under the pointer before it is chosen.
                if let Some(Action::Fight(FightEdit::Set(_, p, to))) = p.hover
                    && p == part
                    && to != value
                {
                    let to = fight::position(to) as f32;
                    self.line([to, y - 7.], [to, y + 7.], 1.6, Soft);
                }
                self.line([now, y - 9.], [now, y + 9.], 4., tone);
                self.text(&b.detail, [434, middle], 18., ink, Align::Center);
            }
            Kind::Tab => {
                self.text(b.label, [x + w / 2, middle], TAB, tone, Align::Center);
            }
            Kind::Readout => {
                self.text(b.label, [x + 12, middle], 21., Word, Align::Left);
                self.text(&b.detail, [374, middle], 19., Mark, Align::Center);
            }
            Kind::Place => {
                let title = if b.detail.is_empty() {
                    b.label
                } else {
                    &b.detail
                };
                self.text(title, [x + 14, middle], 20., tone, Align::Left);
                if !b.detail.is_empty() && !b.label.is_empty() {
                    self.text(b.label, [x + w - 33, middle], 15., Soft, Align::Right);
                }
            }
            // The book draws its own (`book`).
            Kind::Thing => {}
            Kind::Choice => {
                let high = if b.detail.is_empty() {
                    middle
                } else {
                    middle - 13
                };
                self.text(b.label, [x + 19, high], 25., tone, Align::Left);
                self.text(&b.detail, [x + 19, middle + 16], 18., Soft, Align::Left);
            }
            Kind::Step | Kind::Primary | Kind::Secondary => {
                let size = if b.kind == Kind::Step { 30. } else { 23. };
                self.text(b.label, [x + w / 2, middle], size, tone, Align::Center);
            }
        }
        if b.marked {
            self.diamond((x - 5) as f32, middle as f32, 3., Mark);
        }
        if b.checked && b.kind != Kind::Tab {
            self.tick((x + w - 24) as f32, middle as f32);
        }
    }

    fn annotations(&mut self, p: &Panel) {
        let v = p.proposed;
        match p.page {
            Page::Pause => {
                let status = format!(
                    "{}   ·   {}",
                    size_text([v.width, v.height]),
                    v.upscaler.mode(v.nvidia.reconstruction).label()
                );
                self.text(&status, [13, 604], 17., Soft, Align::Left);
                self.rule([13, 502], 571);
            }
            Page::Options => {
                let y = Rows::new(p.scene).sensitivity + 24;
                if p.scene.fight.is_some() {
                    let label = if p.scene.village {
                        "Display, audio, mouse and fight"
                    } else {
                        "Display, mouse and fight"
                    };
                    self.caption(label, 20, 144);
                } else if p.scene.village {
                    self.caption("Display, audio and mouse", 20, 144);
                } else {
                    self.caption("Display", 20, 144);
                    self.caption("Mouse", 20, 376);
                }
                self.text("Sensitivity", [22, y], 20., Word, Align::Left);
                self.text(
                    &format!("{}%", v.sensitivity),
                    [406, y],
                    19.,
                    Mark,
                    Align::Center,
                );
                let status = match p.feedback {
                    Feedback::Saved => "Settings saved",
                    Feedback::Applied => "Settings applied for this session",
                    Feedback::SaveFailed => "Could not save your settings. Try Apply again.",
                    Feedback::Reverted => "Previous settings restored",
                    Feedback::CouldNotApply => "Could not apply this display setting.",
                    Feedback::CouldNotRestart | Feedback::None => "",
                };
                self.text(status, [20, 535], 16., Mark, Align::Left);
            }
            Page::Keys => {
                let mut y = keys::TOP;
                for group in keys::GROUPS {
                    self.caption(group.name, 20, y);
                    for [key, does] in group.keys {
                        y += keys::LINE;
                        if !self.prompt(key, [22, y], keys::SIZE * 0.90) {
                            self.text(key, [22, y], keys::SIZE, Mark, Align::Left);
                        }
                        self.text(does, [150, y], keys::SIZE, Word, Align::Left);
                    }
                    y += keys::NEXT;
                }
            }
            Page::Audio => {
                self.caption("Volume", 20, 144);
                for (i, (_, label, value)) in audio_rows(v.audio).into_iter().enumerate() {
                    let y = 184 + 57 * i as i32;
                    self.text(label, [22, y - 5], 20., Word, Align::Left);
                    self.bar([23, 261], y + 17, f32::from(value) / 100.);
                    self.text(&format!("{value}%"), [406, y], 19., Mark, Align::Center);
                }
                let note = if !p.scene.audio {
                    "Sound is off for this session."
                } else if !p.scene.walking {
                    "Return to walking to hear a test footstep."
                } else {
                    "Test a step on the ground beneath you."
                };
                self.text(note, [20, 484], 18., Soft, Align::Left);
                self.text(
                    "Apply to keep your changes.",
                    [20, 513],
                    17.,
                    Soft,
                    Align::Left,
                );
            }
            Page::Upscaler => {
                let output = [v.width, v.height];
                let input = v.upscaler.mode(v.nvidia.reconstruction).resolution(output);
                let size = format!(
                    "Render   {}     ·     Output   {}",
                    size_text(input),
                    size_text(output)
                );
                self.text(&size, [20, 502], 17., Mark, Align::Left);
                use crate::nvidia::runtime::Runtime;
                let status = match p.scene.capabilities.neural {
                    Runtime::Missing => "Neural Rendering   ·   Runtime not found".to_owned(),
                    Runtime::Unverified => "Neural Rendering   ·   Unverified runtime".to_owned(),
                    Runtime::Signed([a, b, c, d]) => {
                        format!("Neural Rendering   ·   {a}.{b}.{c}.{d} detected")
                    }
                };
                self.text(&status, [20, 530], 16., Soft, Align::Left);
            }
            Page::Fight(sheet) => {
                if let Some(bout) = p.scene.fight {
                    let [what, when] = sheet.notes(bout, p.hover, p.feedback);
                    self.text(what, [20, 467], 17., Soft, Align::Left);
                    self.text(when, [20, 491], 17., Mark, Align::Left);
                }
            }
            Page::Neural(Editor::Main) => {
                self.text(
                    "Surface layers follow materials automatically.",
                    [20, 518],
                    17.,
                    Soft,
                    Align::Left,
                );
            }
            Page::Neural(Editor::Advanced) => {
                for (i, line) in [
                    "Surfaces protects the sky and light sources.",
                    "Opaque also excludes leaves and glass.",
                    "Ray Reconstruction always runs first.",
                ]
                .into_iter()
                .enumerate()
                {
                    self.text(line, [22, 458 + 25 * i as i32], 17., Soft, Align::Left);
                }
            }
            Page::Neural(Editor::Layer(layer)) => {
                let note = if layer == crate::nvidia::layers::Layer::Water {
                    "Reflection and refraction"
                } else if layer.scatters() {
                    "More paths cost GPU time"
                } else {
                    "No additional paths"
                };
                self.text(note, [502, 532], 16., Soft, Align::Right);
            }
            Page::Graphics(Graphics::Generation) => {
                self.text(
                    "Frame Generation also enables NVIDIA Reflex.",
                    [20, 435],
                    17.,
                    Soft,
                    Align::Left,
                );
                if p.scene.capabilities.dynamic {
                    self.text(
                        "Dynamic follows a target frame rate.",
                        [20, 465],
                        17.,
                        Soft,
                        Align::Left,
                    );
                }
            }
            Page::Viewpoints if !p.scene.free => {
                self.text(
                    "Finish the current action before moving.",
                    [17, 531],
                    17.,
                    Mark,
                    Align::Left,
                );
            }
            Page::Confirm => {
                self.text(
                    &size_text([v.width, v.height]),
                    [14, 210],
                    38.,
                    Word,
                    Align::Left,
                );
                self.text(
                    v.upscaler.mode(v.nvidia.reconstruction).label(),
                    [14, 264],
                    22.,
                    Mark,
                    Align::Left,
                );
                self.text(
                    &format!("Reverting in {} seconds", p.seconds),
                    [14, 353],
                    21.,
                    Word,
                    Align::Left,
                );
                let left = f32::from(p.seconds) / f32::from(super::TRIAL_SECS);
                self.bar([14, 498], 393, left);
            }
            Page::Quit => {
                self.text(
                    "This will close EnglandRPG.",
                    [14, 205],
                    23.,
                    Word,
                    Align::Left,
                );
                self.text(
                    "Your current position will be lost.",
                    [14, 251],
                    20.,
                    Soft,
                    Align::Left,
                );
            }
            _ => {}
        }
    }
}

/// One leaf of this size on which the layout begins at `from`. Hands over the
/// pixels when `write` is done with it.
fn leaf(
    skin: Skin,
    size: [u32; 2],
    (unit, from): (f32, [f32; 2]),
    write: impl FnOnce(&mut Canvas),
) -> Vec<[u8; 4]> {
    let mut kept = ready(skin, size.map(|n| n as usize));
    let ready = kept.as_mut().expect("the skin");
    let brush = Brush::on(ready, unit);
    let mut canvas = Canvas { brush, from };
    write(&mut canvas);
    canvas.brush.pixels
}

/// The leaf on which nothing stands.
#[cfg(test)]
pub(super) fn bare(size: [u32; 2], unit: f32) -> Vec<[u8; 4]> {
    leaf(Skin::Leaf, size, (unit, MARGIN), |_| {})
}

pub fn raster(panel: Panel, output: [u32; 2]) -> Result<(Vec<[u8; 4]>, UVec4)> {
    match panel.page {
        Page::Map(chart) => return super::chart::raster(chart, panel.hover, output),
        Page::Pack(view) => {
            return super::book::raster(view, panel.scene.stock, panel.hover, output);
        }
        _ => {}
    }
    let area = Geometry::new(output);
    let ([x, y], size) = area.leaf();
    let pixels = leaf(Skin::Leaf, size, (area.scale, MARGIN), |canvas| {
        canvas.header(&panel);
        canvas.annotations(&panel);
        for button in panel.buttons() {
            canvas.button(&panel, button);
        }
    });
    let what = crate::legend::PAGE | crate::legend::BOOK;
    Ok((pixels, UVec4::new(size[0], size[1], x | (y << 16), what)))
}
