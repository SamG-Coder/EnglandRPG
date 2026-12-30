use super::*;
use anyhow::{Context, Result};
use fontdue::Font;
use glam::UVec4;
use std::{env, fs, path::PathBuf, sync::OnceLock};

mod begin;
mod title;
pub use title::{Line, Page as TitlePage, View};

type Colour = [u8; 3];
const PAPER: Colour = [249, 244, 227];
const GOLD: Colour = [228, 193, 125];
const SOFT: Colour = [186, 188, 175];
const INK: Colour = [21, 26, 24];

/// How large the names of the tabs are.
pub const TAB: f32 = 17.;

/// How wide a line of the menu is.
pub fn width(text: &str, size: f32) -> Option<f32> {
    Some(crate::legend::length(sans()?, text, size))
}

/// Where the name of a tab begins, and how far from its right end the mark of
/// the open one is. Many of them side by side have less room.
pub fn tab(name: &str, wide: i32) -> [i32; 2] {
    let spare = wide as f32 - 10. - width(name, TAB).unwrap_or(0.);
    if spare < 42. { [8, 12] } else { [16, 26] }
}

fn sans() -> Option<&'static Font> {
    static SANS: OnceLock<Option<Font>> = OnceLock::new();
    SANS.get_or_init(|| {
        let fonts = PathBuf::from(env::var_os("WINDIR").unwrap_or_else(|| "C:/Windows".into()))
            .join("Fonts");
        [
            "segoeui.ttf",
            "arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
        .into_iter()
        .find_map(|path| {
            Font::from_bytes(fs::read(fonts.join(path)).ok()?, Default::default()).ok()
        })
    })
    .as_ref()
}

#[derive(Clone, Copy)]
enum Align {
    Left,
    Right,
    Center,
}

struct Canvas {
    pixels: Vec<[u8; 4]>,
    area: Geometry,
    serif: &'static Font,
    sans: &'static Font,
}

impl Canvas {
    // Premultiplied display colours keep glyph edges and thin rules smooth.
    fn mark(&mut self, x: i32, y: i32, rgb: Colour, opacity: f32) {
        let [w, h] = self.area.size;
        if x < 0 || y < 0 || x as u32 >= w || y as u32 >= h || opacity <= 0. {
            return;
        }
        let p = &mut self.pixels[y as usize * w as usize + x as usize];
        let [r, g, b] = rgb;
        for (v, c) in p.iter_mut().zip([r, g, b, 255]) {
            *v = (*v as f32 * (1. - opacity) + c as f32 * opacity).round() as u8;
        }
    }

    fn fill(&mut self, Rect(x, y, w, h): Rect, c: Colour, alpha: f32) {
        let scale = self.area.scale;
        let px = |x| (x as f32 * scale).round() as i32;
        for j in px(y)..px(y + h) {
            for i in px(x)..px(x + w) {
                self.mark(i, j, c, alpha);
            }
        }
    }

    fn line(&mut self, a: [f32; 2], b: [f32; 2], width: f32, c: Colour, alpha: f32) {
        let s = self.area.scale;
        let [x0, y0] = a.map(|x| x * s);
        let [x1, y1] = b.map(|x| x * s);
        let [dx, dy] = [x1 - x0, y1 - y0];
        let inv = 1. / (dx * dx + dy * dy).max(0.0001);
        let r = (width * s * 0.5).max(0.4) + 0.5;
        for j in (y0.min(y1) - r).floor() as i32..(y0.max(y1) + r).ceil() as i32 {
            for i in (x0.min(x1) - r).floor() as i32..(x0.max(x1) + r).ceil() as i32 {
                let x = i as f32 + 0.5 - x0;
                let y = j as f32 + 0.5 - y0;
                let t = ((x * dx + y * dy) * inv).clamp(0., 1.);
                let dist = ((x - dx * t).powi(2) + (y - dy * t).powi(2)).sqrt();
                self.mark(i, j, c, alpha * (r - dist).clamp(0., 1.));
            }
        }
    }

    fn diamond(&mut self, x: f32, y: f32, r: f32, colour: Colour) {
        for sx in [-1., 1.] {
            for sy in [-1., 1.] {
                self.line([x + sx * r, y], [x, y + sy * r], 1.3, colour, 1.);
            }
        }
    }

    /// Margin mark beside a value which is not at its default.
    fn mark_changed(&mut self, x: f32, y: f32) {
        self.diamond(x, y, 2.8, GOLD);
        self.diamond(x, y, 1.2, GOLD);
    }

    fn text(&mut self, label: &str, anchor: [i32; 2], size: f32, colour: Colour, align: Align) {
        self.typeset(label, anchor, size, colour, align, self.sans, 0.);
    }
    fn heading(&mut self, label: &str, x: i32, y: i32, size: f32, colour: Colour) {
        self.typeset(label, [x, y], size, colour, Align::Left, self.serif, 0.);
    }
    fn caption(&mut self, label: &str, x: i32, y: i32) {
        self.typeset(label, [x, y], 14., GOLD, Align::Left, self.sans, 2.5);
    }
    #[allow(clippy::too_many_arguments)]
    fn typeset(
        &mut self,
        label: &str,
        anchor: [i32; 2],
        size: f32,
        colour: Colour,
        align: Align,
        font: &Font,
        spacing: f32,
    ) {
        let scale = self.area.scale;
        let size = size * scale;
        let [mut x, y] = anchor.map(|v| v as f32 * scale);
        let tracking = spacing * scale;
        let width = crate::legend::length(font, label, size)
            + tracking * label.chars().count().saturating_sub(1) as f32;
        x -= match align {
            Align::Left => 0.,
            Align::Right => width,
            Align::Center => width * 0.5,
        };
        let baseline = (y + size * 0.34).round() as i32;
        let mut prior = None;
        for letter in label.chars() {
            if let Some(p) = prior {
                x += font.horizontal_kern(p, letter, size).unwrap_or(0.) + tracking;
            }
            let (g, ink) = font.rasterize(letter, size);
            let left = x.round() as i32 + g.xmin;
            let top = baseline - g.ymin - g.height as i32;
            for (i, a) in ink.into_iter().enumerate().filter(|&(_, a)| a != 0) {
                self.mark(
                    left + (i % g.width) as i32,
                    top + (i / g.width) as i32,
                    colour,
                    a as f32 / 255.,
                );
            }
            x += g.advance_width;
            prior = Some(letter);
        }
    }

    fn rule(&mut self, x: i32, y: i32, right: i32) {
        self.line(
            [x as f32, y as f32],
            [right as f32, y as f32],
            1.,
            GOLD,
            0.31,
        );
    }

    // A pair of grain heads framing the chapter mark.
    fn crest(&mut self, x: f32, y: f32) {
        for side in [-1., 1.] {
            self.line(
                [x + side * 1.5, y + 15.],
                [x + side * 13., y - 13.],
                1.15,
                GOLD,
                0.95,
            );
            for i in 0..4 {
                let t = i as f32;
                let bx = x + side * (5.3 + 2. * t);
                let by = y + 5. - t * 4.7;
                for (dx, dy) in [(-0.6, -6.2), (5.3, -3.5)] {
                    self.line(
                        [bx, by],
                        [bx + dx * side * 0.68, by + dy * 0.68],
                        2.25,
                        GOLD,
                        0.95,
                    );
                    self.line(
                        [bx + dx * side * 0.68, by + dy * 0.68],
                        [bx + dx * side, by + dy],
                        1.,
                        GOLD,
                        0.95,
                    );
                }
            }
        }
        self.diamond(x, y - 5., 3., GOLD);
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
            Page::Pause => ("PAUSED", place),
            Page::Options => ("PAUSED", "Options"),
            Page::Keys => ("PAUSED", "Keys"),
            Page::Audio => ("OPTIONS", "Audio"),
            Page::Resolution => ("OPTIONS", "Resolution"),
            Page::Upscaler => ("OPTIONS", "NVIDIA DLSS"),
            Page::Graphics(key) => ("NVIDIA DLSS", key.name()),
            Page::Neural(editor) => editor.title(),
            Page::Fight(sheet) => sheet.title(),
            Page::Pack(view) => (
                p.scene.stock.map_or("", |stock| stock.who),
                view.shelf.title(),
            ),
            Page::Map(_) => ("", ""),
            Page::Viewpoints => ("PAUSED", "Viewpoints"),
            Page::Scene => ("PAUSED", "Scene controls"),
            Page::Weather => ("SCENE CONTROLS", "Weather"),
            Page::Confirm => ("OPTIONS", "Keep changes?"),
            Page::Quit => ("PAUSED", "Quit to desktop?"),
        };
        self.crest(28., 23.);
        self.caption(tag, 59, 23);
        self.heading(
            title,
            10,
            78,
            if title.len() >= 16 { 40. } else { 50. },
            PAPER,
        );
        self.rule(12, 123, 475);
        self.diamond(487., 123., 4., GOLD);
        self.rule(498, 123, 508);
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
        let link = b.kind == Kind::Link;
        // Gold letters say that he wears a thing. The box is the pointer's.
        let thing = matches!(b.kind, Kind::Thing(_));
        let primary = b.kind == Kind::Primary && b.enabled;
        let accent = if !b.enabled {
            [134, 136, 127]
        } else if primary {
            INK
        } else if (hot && !thing) || b.checked {
            GOLD
        } else {
            PAPER
        };
        if primary {
            self.fill(
                area,
                if hot { PAPER } else { GOLD },
                if down { 0.78 } else { 1. },
            );
        } else if hot || (b.checked && !thing) {
            self.fill(
                area,
                GOLD,
                if down {
                    0.26
                } else if hot {
                    0.16
                } else {
                    0.09
                },
            );
            self.fill(Rect(x, y + 3, 3, h - 6), GOLD, 0.95);
        }
        if !primary {
            if matches!(b.kind, Kind::Step | Kind::Secondary | Kind::Primary) {
                self.fill(area, SOFT, 0.085);
                for r in [
                    Rect(x, y, w, 1),
                    Rect(x, y + h - 1, w, 1),
                    Rect(x, y, 1, h),
                    Rect(x + w - 1, y, 1, h),
                ] {
                    self.fill(r, GOLD, 0.40);
                }
            } else if !link || b.action != Action::Open(Page::Quit) {
                self.line(
                    [x as f32, (y + h) as f32],
                    [(x + w) as f32, (y + h) as f32],
                    1.,
                    SOFT,
                    0.21,
                );
            }
        }
        match b.kind {
            Kind::Link => {
                let active = hot || (p.hover.is_none() && b.action == Action::Resume);
                if active {
                    self.diamond((x + 19) as f32, middle as f32, 5., GOLD);
                    self.fill(Rect(x + 18, middle - 1, 2, 2), GOLD, 1.);
                }
                self.heading(
                    b.label,
                    x + 40,
                    middle,
                    if b.action == Action::Open(Page::Quit) {
                        25.
                    } else {
                        30.
                    },
                    if active { GOLD } else { accent },
                );
            }
            Kind::Setting => {
                self.text(b.label, [x + 12, middle], 20., accent, Align::Left);
                self.text(
                    &b.detail,
                    [x + w - 44, middle],
                    19.,
                    if b.enabled { GOLD } else { SOFT },
                    Align::Right,
                );
                let (rx, my) = ((x + w - 20) as f32, middle as f32);
                for side in [1., -1.] {
                    self.line([rx - 3., my + side * 5.], [rx + 2., my], 1.7, accent, 0.85);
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
                self.diamond((x + 16) as f32, middle as f32, 6., colours[layer as usize]);
                self.text(b.label, [x + 31, middle], 17., accent, Align::Left);
                self.text(&b.detail, [x + w - 10, middle], 16., GOLD, Align::Right);
            }
            Kind::Slider => {
                let Action::Fight(FightEdit::Set(_, part, value)) = b.action else {
                    return;
                };
                let ink = if b.marked { GOLD } else { SOFT };
                self.text(b.label, [x + 12, middle], 18., accent, Align::Left);
                let [start, now, end] = [0, value, 100].map(fight::position);
                self.fill(Rect(start, middle - 1, end - start, 3), SOFT, 0.32);
                self.fill(Rect(start, middle - 1, now - start, 3), ink, 0.95);
                // Preview the stop under the pointer before it is chosen.
                if let Some(Action::Fight(FightEdit::Set(_, p, to))) = p.hover
                    && p == part
                    && to != value
                {
                    self.fill(Rect(fight::position(to) - 1, middle - 6, 2, 13), PAPER, 0.6);
                }
                self.fill(Rect(now - 3, middle - 8, 6, 17), accent, 1.);
                self.text(&b.detail, [434, middle], 18., ink, Align::Center);
            }
            Kind::Tab => {
                let [left, _] = tab(b.label, w);
                self.text(b.label, [x + left, middle], TAB, accent, Align::Left);
            }
            Kind::Readout => {
                self.text(b.label, [x + 12, middle], 20., PAPER, Align::Left);
                self.text(&b.detail, [374, middle], 18., GOLD, Align::Center);
            }
            Kind::Place => {
                let title = if b.detail.is_empty() {
                    b.label
                } else {
                    &b.detail
                };
                self.text(title, [x + 16, middle], 19., accent, Align::Left);
                if !b.detail.is_empty() && !b.label.is_empty() {
                    self.text(b.label, [x + w - 33, middle], 14., SOFT, Align::Right);
                }
            }
            Kind::Thing(place) => {
                // Nobody gives anything for it.
                let ink = if b.detail.is_empty() { SOFT } else { accent };
                self.text(b.label, [x + 14, middle], 18., ink, Align::Left);
                self.text(place, [x + w - 88, middle], 16., GOLD, Align::Right);
                self.text(&b.detail, [x + w - 12, middle], 17., SOFT, Align::Right);
            }
            Kind::Choice => {
                self.heading(b.label, x + 19, middle - 14, 24., accent);
                self.text(&b.detail, [x + 19, middle + 17], 16., SOFT, Align::Left);
                self.diamond(
                    (x + w - 26) as f32,
                    middle as f32,
                    9.,
                    if b.checked { GOLD } else { SOFT },
                );
            }
            Kind::Step | Kind::Primary | Kind::Secondary => {
                self.text(
                    b.label,
                    [x + w / 2, middle],
                    if b.kind == Kind::Step { 27. } else { 20. },
                    accent,
                    Align::Center,
                );
            }
        }
        if b.marked {
            self.mark_changed((x - 5) as f32, middle as f32);
        }
        if b.checked && !thing {
            let right = match b.kind {
                Kind::Tab => tab(b.label, w)[1],
                _ => 26,
            };
            let cx = (x + w - right) as f32;
            let cy = middle as f32;
            self.line([cx - 3., cy], [cx + 3., cy], 3., GOLD, 1.);
            self.line([cx, cy - 3.], [cx, cy + 3.], 3., GOLD, 1.);
        }
    }

    fn prompt(&mut self, text: &str, anchor: [i32; 2], size: f32) -> bool {
        let scale = self.area.scale;
        let [x, y] = anchor.map(|v| (v as f32 * scale).round() as i32);
        crate::legend::prompt(self.sans, text, size * scale, |i, j, ink, shade| {
            self.mark(x + i, y + j, INK, 0.38 * shade);
            self.mark(x + i, y + j, PAPER, ink);
        })
    }

    /// What stands round the list of his things.
    fn belongings(&mut self, view: PackView, stock: Stock, hover: Option<Action>) {
        if stock.count == 0 {
            self.text(view.shelf.empty(), [24, 193], 18., SOFT, Align::Left);
        }
        for (line, full) in PackView::ways(stock) {
            self.fill(line, SOFT, 0.20);
            self.fill(Rect(line.0, line.1, full, line.3), GOLD, 0.85);
        }
        if let Some([from, to]) = view.bar(stock.count) {
            self.fill(Rect(508, 176, 3, 272), SOFT, 0.20);
            self.fill(Rect(508, from, 3, to - from), GOLD, 0.70);
        }
        self.text("All you carry", [24, 463], 17., SOFT, Align::Left);
        self.text(stock.load, [498, 463], 17., PAPER, Align::Right);
        for (i, note) in view.notes(stock, hover).into_iter().enumerate() {
            // Lines that begin with a key say what it does.
            let at = [24, 493 + 21 * i as i32];
            if !note.contains("   ") || !self.prompt(note, at, 17.) {
                self.text(note, at, 17., SOFT, Align::Left);
            }
        }
        self.rule(13, 551, 507);
        // Many coins of every kind need three lines, and those have to be small.
        let (sum, first, step, size) = if self.lines(stock.coins, 16., 316.).len() > 2 {
            (573, 598, 15, 14.)
        } else {
            (580, 605, 20, 16.)
        };
        self.heading(stock.purse, 24, sum, 30., GOLD);
        let beside = 36 + crate::legend::length(self.serif, stock.purse, 30.) as i32;
        self.text("in your purse", [beside, sum + 1], 17., SOFT, Align::Left);
        for (i, line) in self.lines(stock.coins, size, 316.).into_iter().enumerate() {
            self.text(line, [24, first + step * i as i32], size, SOFT, Align::Left);
        }
    }

    /// A text broken between its words, so that no line is wider than this.
    fn lines<'a>(&self, text: &'a str, size: f32, width: f32) -> Vec<&'a str> {
        let mut out = vec![];
        let mut rest = text;
        while !rest.is_empty() {
            let mut end = rest.len();
            while crate::legend::length(self.sans, &rest[..end], size) > width {
                let Some(shorter) = rest[..end].rfind(' ') else {
                    break;
                };
                end = shorter;
            }
            out.push(&rest[..end]);
            rest = rest[end..].trim_start();
        }
        out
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
                self.text(&status, [13, 604], 17., SOFT, Align::Left);
                self.rule(13, 571, 489);
            }
            Page::Options => {
                let y = Rows::new(p.scene).sensitivity + 24;
                if p.scene.fight.is_some() {
                    let label = if p.scene.village {
                        "DISPLAY, AUDIO, MOUSE AND FIGHT"
                    } else {
                        "DISPLAY, MOUSE AND FIGHT"
                    };
                    self.caption(label, 20, 144);
                } else if p.scene.village {
                    self.caption("DISPLAY, AUDIO AND MOUSE", 20, 144);
                } else {
                    self.caption("DISPLAY", 20, 144);
                    self.caption("MOUSE", 20, 376);
                }
                self.text("Sensitivity", [22, y], 20., PAPER, Align::Left);
                self.text(
                    &format!("{}%", v.sensitivity),
                    [406, y],
                    19.,
                    GOLD,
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
                self.text(status, [20, 535], 16., GOLD, Align::Left);
            }
            Page::Keys => {
                let mut y = keys::TOP;
                for group in keys::GROUPS {
                    self.caption(group.name, 20, y);
                    for [key, does] in group.keys {
                        y += keys::LINE;
                        if !self.prompt(key, [22, y], keys::SIZE * 0.90) {
                            self.text(key, [22, y], keys::SIZE, GOLD, Align::Left);
                        }
                        self.text(does, [150, y], keys::SIZE, PAPER, Align::Left);
                    }
                    y += keys::NEXT;
                }
            }
            Page::Audio => {
                self.caption("VOLUME", 20, 144);
                for (i, (_, label, value)) in audio_rows(v.audio).into_iter().enumerate() {
                    let y = 184 + 57 * i as i32;
                    self.text(label, [22, y - 5], 20., PAPER, Align::Left);
                    self.fill(Rect(23, y + 16, 238, 3), SOFT, 0.32);
                    self.fill(
                        Rect(23, y + 16, 238 * i32::from(value) / 100, 3),
                        GOLD,
                        0.95,
                    );
                    self.text(&format!("{value}%"), [406, y], 19., GOLD, Align::Center);
                }
                let note = if !p.scene.audio {
                    "Sound is off for this session."
                } else if !p.scene.walking {
                    "Return to walking to hear a test footstep."
                } else {
                    "Test a step on the ground beneath you."
                };
                self.text(note, [20, 484], 18., SOFT, Align::Left);
                self.text(
                    "Apply to keep your changes.",
                    [20, 513],
                    17.,
                    SOFT,
                    Align::Left,
                );
            }
            Page::Upscaler => {
                let output = [v.width, v.height];
                let input = v.upscaler.mode(v.nvidia.reconstruction).resolution(output);
                let size = format!(
                    "Render   {}     →     Output   {}",
                    size_text(input),
                    size_text(output)
                );
                self.text(&size, [20, 502], 17., GOLD, Align::Left);
                use crate::nvidia::runtime::Runtime;
                let status = match p.scene.capabilities.neural {
                    Runtime::Missing => "Neural Rendering   ·   Runtime not found".to_owned(),
                    Runtime::Unverified => "Neural Rendering   ·   Unverified runtime".to_owned(),
                    Runtime::Signed([a, b, c, d]) => {
                        format!("Neural Rendering   ·   {a}.{b}.{c}.{d} detected")
                    }
                };
                self.text(&status, [20, 530], 16., SOFT, Align::Left);
            }
            Page::Fight(sheet) => {
                if let Some(bout) = p.scene.fight {
                    let [what, when] = sheet.notes(bout, p.hover, p.feedback);
                    self.text(what, [20, 467], 17., SOFT, Align::Left);
                    self.text(when, [20, 491], 17., GOLD, Align::Left);
                }
            }
            Page::Pack(view) => {
                if let Some(stock) = p.scene.stock {
                    self.belongings(view, stock, p.hover);
                }
            }
            Page::Neural(Editor::Main) => {
                self.text(
                    "Surface layers follow materials automatically.",
                    [20, 518],
                    17.,
                    SOFT,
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
                    self.text(line, [22, 458 + 25 * i as i32], 17., SOFT, Align::Left);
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
                self.text(note, [502, 532], 16., SOFT, Align::Right);
            }
            Page::Graphics(Graphics::Generation) => {
                self.text(
                    "Frame Generation also enables NVIDIA Reflex.",
                    [20, 435],
                    17.,
                    SOFT,
                    Align::Left,
                );
                if p.scene.capabilities.dynamic {
                    self.text(
                        "Dynamic follows a target frame rate.",
                        [20, 465],
                        17.,
                        SOFT,
                        Align::Left,
                    );
                }
            }
            Page::Viewpoints if !p.scene.free => {
                self.text(
                    "Finish the current action before moving.",
                    [17, 531],
                    17.,
                    GOLD,
                    Align::Left,
                );
            }
            Page::Confirm => {
                self.heading(&size_text([v.width, v.height]), 14, 210, 34., PAPER);
                self.text(
                    v.upscaler.mode(v.nvidia.reconstruction).label(),
                    [14, 264],
                    22.,
                    GOLD,
                    Align::Left,
                );
                self.text(
                    &format!("Reverting in {} seconds", p.seconds),
                    [14, 353],
                    21.,
                    PAPER,
                    Align::Left,
                );
                self.fill(Rect(14, 392, 484, 3), SOFT, 0.30);
                self.fill(
                    Rect(
                        14,
                        392,
                        484 * i32::from(p.seconds) / i32::from(super::TRIAL_SECS),
                        3,
                    ),
                    GOLD,
                    0.95,
                );
            }
            Page::Quit => {
                self.text(
                    "This will close EnglandRPG.",
                    [14, 205],
                    23.,
                    PAPER,
                    Align::Left,
                );
                self.text(
                    "Your current position will be lost.",
                    [14, 251],
                    20.,
                    SOFT,
                    Align::Left,
                );
            }
            _ => {}
        }
    }
}

pub fn raster(panel: Panel, output: [u32; 2]) -> Result<(Vec<[u8; 4]>, UVec4)> {
    if let Page::Map(chart) = panel.page {
        return super::chart::raster(chart, output);
    }
    let area = Geometry::new(output);
    let serif = crate::legend::face()
        .or_else(sans)
        .context("menu requires a system typeface")?;
    let [w, h] = area.size;
    let mut canvas = Canvas {
        pixels: vec![[0; 4]; (w * h) as usize],
        area,
        serif,
        sans: sans().unwrap_or(serif),
    };
    canvas.header(&panel);
    canvas.annotations(&panel);
    for button in panel.buttons() {
        canvas.button(&panel, button);
    }
    let [x, y] = area.origin;
    Ok((canvas.pixels, UVec4::new(w, h, x | (y << 16), 1 << 31)))
}
