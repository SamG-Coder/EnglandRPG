//! Small, optional cues over the finished display. Rasterise only on
//! changes. Use the platform face in place, without bundling its files.
use crate::gpu::Buffer;
use anyhow::Result;
use fontdue::Font;
use glam::{UVec4, Vec2, Vec4};
use std::{
    collections::BTreeSet,
    env, fs,
    path::PathBuf,
    sync::{Mutex, OnceLock, PoisonError},
};

pub mod compass;
mod keys;
#[cfg(test)]
mod pictures;
mod speech;
pub(crate) use keys::prompt;

const WIDTH: usize = 1536;
const HEIGHT: usize = 320;
pub const BYTES: u64 = crate::menu::BYTES;
/// The marks of a page of the menu, and of the map, which lies in the middle.
pub(crate) const PAGE: u32 = 1 << 31;
pub(crate) const SKIN: u32 = 1 << 29;
/// A leaf of the book, which lies beside him and leaves the picture as it is.
pub(crate) const BOOK: u32 = 1 << 28;
const _: () = assert!(BYTES >= (WIDTH * HEIGHT * 4) as u64);
/// Where the darkness starts in the last word. The text's own strength lies
/// below it and the mark of the menu in the highest bit.
const DARK: u32 = 8;
/// Frame Generation gets the scene and the text apart, see finish.glsl.
const APART: u32 = 1 << 30;

/// A map can cover the whole picture.
pub(crate) fn bytes([w, h]: [u32; 2]) -> u64 {
    BYTES.max(4 * u64::from(w) * u64::from(h))
}

#[derive(Default, PartialEq, Eq, Copy, Clone)]
pub enum Text {
    #[default]
    Hidden,
    Message(&'static str),
    /// Alone in the middle of a dark picture.
    Line(&'static str),
    /// Who speaks, what he says and what one can answer, each on a line of its
    /// own, and the number of the answer that is chosen (speech.rs).
    Speech(&'static str, u8),
    Help,
}

/// A line that was put together during the game. Each is made once and stays.
pub fn kept(line: String) -> &'static str {
    static LINES: Mutex<BTreeSet<&'static str>> = Mutex::new(BTreeSet::new());
    let mut lines = LINES.lock().unwrap_or_else(PoisonError::into_inner);
    if let Some(line) = lines.get(line.as_str()) {
        return line;
    }
    let line = &*line.leak();
    lines.insert(line);
    line
}

#[derive(Default)]
pub struct Legend {
    pad: bool,
    previous: Text,
    menu: Option<crate::menu::Panel>,
    pub rect: UVec4,
    /// How far the picture below has gone dark, up to one.
    pub dark: f32,
    compass: compass::Painted,
}

pub(crate) fn face() -> Option<&'static Font> {
    static FACE: OnceLock<Option<Font>> = OnceLock::new();
    FACE.get_or_init(|| {
        let fonts = PathBuf::from(env::var_os("WINDIR").unwrap_or_else(|| "C:/Windows".into()))
            .join("Fonts");
        [
            "georgia.ttf",
            "times.ttf",
            "cambria.ttf",
            "segoeui.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
            "/usr/share/fonts/truetype/liberation2/LiberationSerif-Regular.ttf",
        ]
        .iter()
        .find_map(|file| {
            Font::from_bytes(fs::read(fonts.join(file)).ok()?, Default::default()).ok()
        })
    })
    .as_ref()
}

const HELP: &[&str] = &[
    "Wharram Percy",
    "WASD   Walk       Shift   Run       Wheel   Zoom",
    "Click   Look       Tab   Release mouse       X   Interact",
    "Esc   Options, viewpoints and scene controls",
];

const PAD_HELP: &[&str] = &[
    "Wharram Percy",
    "WASD   Walk       Shift   Run       Wheel   Zoom",
    "Mouse   Look       X   Interact       Z   Sword",
    "Esc   Options, viewpoints and scene controls",
];

struct Strip {
    pixels: Vec<[u8; 4]>,
    w: usize,
    h: usize,
}
impl Strip {
    /// Something dark below the letters that ends softly on all sides.
    fn shade(&mut self, size: f32, most: f32) {
        let (w, h) = (self.w, self.h);
        let fade = |x: f32| {
            let t = x.clamp(0., 1.);
            t * t * (3. - 2. * t)
        };
        for y in 0..h {
            let fy = fade(y.min(h - 1 - y) as f32 / (size * 1.12));
            for x in 0..w {
                let fx = fade(x.min(w - 1 - x) as f32 / (size * 3.32));
                self.pixels[y * w + x][2] = (fy * fx * most) as u8;
            }
        }
    }
    fn add(&mut self, x: i32, y: i32, channel: usize, strength: f32) {
        if (0..self.w as i32).contains(&x) && (0..self.h as i32).contains(&y) {
            let cell = &mut self.pixels[x as usize + self.w * y as usize][channel];
            *cell = (*cell).max((strength * 255.).round() as u8);
        }
    }
    fn letters(&mut self, font: &Font, row: &str, size: f32, at: Vec2, gold: bool) {
        let [mut x, y] = at.to_array();
        let mut prior = None;
        for c in row.chars() {
            if let Some(p) = prior {
                x += font.horizontal_kern(p, c, size).unwrap_or(0.);
            }
            let (metrics, ink) = font.rasterize(c, size);
            let left = x.round() as i32 + metrics.xmin;
            let top = y.round() as i32 - metrics.ymin - metrics.height as i32;
            for (i, byte) in ink.into_iter().enumerate() {
                let a = byte as f32 / 255.;
                let x = left + (i % metrics.width) as i32;
                let y = top + (i / metrics.width) as i32;
                self.add(x + 1, y + 2, 2, a * 0.96);
                self.add(x, y, usize::from(gold), a);
            }
            x += metrics.advance_width;
            prior = Some(c);
        }
    }
}
pub(crate) fn length(font: &Font, row: &str, size: f32) -> f32 {
    let mut prior = None;
    row.chars()
        .map(|c| {
            let kern = prior
                .and_then(|p| font.horizontal_kern(p, c, size))
                .unwrap_or(0.);
            prior = Some(c);
            kern + font.metrics(c, size).advance_width
        })
        .sum()
}

fn compose(font: &Font, text: Text, [width, height]: [u32; 2]) -> Option<Strip> {
    if width < 270 || height < 170 {
        return None;
    }
    let alone;
    if let Text::Speech(page, chosen) = text {
        return speech::compose(font, page, chosen, [width, height]);
    }
    let rows = match text {
        Text::Hidden | Text::Message("") | Text::Line("") => return None,
        Text::Help if crate::pad::hints() => PAD_HELP,
        Text::Help => HELP,
        Text::Speech(row, _) | Text::Message(row) | Text::Line(row) => {
            alone = [row];
            &alone
        }
    };
    let lines: Vec<_> = rows.iter().map(|row| keys::parts(row)).collect();
    let maximum = lines
        .iter()
        .map(|s| keys::width(font, s, 1.))
        .fold(0., f32::max);
    let labels = rows.len() as f32;
    let full = (height as f32 / 38.).clamp(18., 38.);
    let size = full
        .min((width as usize).min(WIDTH) as f32 / (maximum + 7.))
        .min((height as usize).min(HEIGHT) as f32 / (labels * 1.36 + 2.));
    let w = (((maximum + 6.8) * size).ceil() as usize)
        .min(WIDTH)
        .min(width as usize);
    let h = (((labels * 1.36 + 1.56) * size).ceil() as usize)
        .min(HEIGHT)
        .min(height as usize);
    let mut strip = Strip {
        pixels: vec![[0; 4]; WIDTH * HEIGHT],
        w,
        h,
    };
    strip.shade(size, 190.);
    let body = font.horizontal_line_metrics(size)?;
    let baseline = (h as f32 - (labels - 1.) * size * 1.36 + body.ascent + body.descent) * 0.5;
    for (index, line) in lines.iter().enumerate() {
        let accent = text == Text::Help && index == 0;
        strip.line(
            font,
            line,
            if accent { size * 1.15 } else { size },
            baseline + index as f32 * size * 1.36,
            accent,
        );
    }
    Some(strip)
}

/// A mark over the picture on the place that the player aims at: its middle
/// and radius in pixels and its strength, then the way of the drawn blade
/// on the screen, how far he has wound up and whether he is locked on.
pub fn sight(
    mark: Option<crate::combat::Mark>,
    dot: Option<(glam::Vec3, f32)>,
    camera: crate::scene::Camera,
    [width, height]: [u32; 2],
) -> [Vec4; 2] {
    let (point, near, share) = match (mark, dot) {
        (Some(mark), _) => (mark.at, 0.2, 0.),
        (None, Some((at, share))) if share > 0. => (at, 0.1, share.min(1.)),
        _ => return [Vec4::ZERO; 2],
    };
    let [eye, forward, right, up] = camera.vectors(width, height);
    let away = point.extend(1.) - eye;
    let depth = away.dot(forward);
    if depth < near {
        return [Vec4::ZERO; 2];
    }
    let half = 0.5 * Vec2::new(width as f32, height as f32);
    let across = |axis: Vec4| away.dot(axis) / (depth * axis.length_squared());
    let at = half + half * Vec2::new(across(right), -across(up));
    let Some(mark) = mark else {
        return [at.extend(0.0046 * half.y).extend(share), Vec4::NEG_W];
    };
    // As wide as a fist on him, but never lost or in the way.
    let radius = 0.085 * half.x / (depth * right.length());
    let radius = radius.clamp(0.018 * half.y, 0.07 * half.y);
    let strength = 0.42 + 0.50 * mark.near;
    [
        at.extend(radius).extend(strength),
        mark.line
            .extend(mark.wind)
            .extend(f32::from(u8::from(mark.locked))),
    ]
}

impl Legend {
    /// The text and the darkness as the shader reads them.
    pub fn drawn(&self, apart: bool) -> UVec4 {
        let dark = (self.dark.clamp(0., 1.) * 255.).round() as u32;
        self.rect | (UVec4::W * ((dark << DARK) | (u32::from(apart) * APART)))
    }

    /// Whether a page of the menu lies over the scene.
    pub fn is_page(&self) -> bool {
        self.menu.is_some()
    }

    pub fn menu(
        &mut self,
        panel: crate::menu::Panel,
        output: [u32; 2],
        buffer: &Buffer,
    ) -> Result<()> {
        if self.menu != Some(panel) || self.pad != crate::pad::hints() {
            let (pixels, rect) = crate::menu::raster(panel, output)?;
            buffer.write_prefix(&pixels)?;
            self.compass.lost();
            self.rect = rect;
            self.menu = Some(panel);
            self.pad = crate::pad::hints();
        }
        Ok(())
    }

    /// The strip at the top, or none. Not over a page of the menu.
    pub fn points(
        &mut self,
        compass: Option<&compass::Compass>,
        output: [u32; 2],
        buffer: &Buffer,
    ) -> Result<()> {
        let compass = compass.filter(|_| !self.is_page());
        let write = |from: usize, all: &[[u8; 4]]| {
            buffer.patch(|put| put(4 * from, bytemuck::cast_slice(all)))
        };
        self.compass.show(compass, output, write)
    }

    pub fn compass(&self) -> compass::Words {
        self.compass.words()
    }

    pub fn update(
        &mut self,
        text: Text,
        alpha: f32,
        output: [u32; 2],
        buffer: &Buffer,
    ) -> Result<()> {
        if self.menu.take().is_some() || self.previous != text || self.pad != crate::pad::hints() {
            self.pad = crate::pad::hints();
            self.previous = text;
            self.rect = UVec4::ZERO;
            if text != Text::Hidden
                && let Some(font) = face()
                && let Some(strip) = compose(font, text, output)
            {
                buffer.write_prefix(&strip.pixels[..strip.w * strip.h])?;
                let low = output[1].saturating_sub(strip.h as u32 + output[1] / 19);
                let top = match text {
                    Text::Line(_) => output[1].saturating_sub(strip.h as u32) / 2,
                    _ => low,
                };
                self.rect = UVec4::new(strip.w as u32, strip.h as u32, top, 0);
            }
        }
        self.rect.w = if self.rect.x == 0 {
            0
        } else {
            (alpha.clamp(0., 1.) * 255.).round() as u32
        };
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_dot_follows_the_view_and_gives_way_to_the_blade() {
        use glam::Vec3;
        let view = crate::scene::Camera::new(Vec3::ZERO, Vec3::Y, 90.).unwrap();
        let output = [2560, 1440];
        let dot = Some((Vec3::new(1., 2., 0.5), 0.6));
        let [at, cut] = sight(None, dot, view, output);
        assert!(at.abs_diff_eq(Vec4::new(1920., 400., 3.312, 0.6), 0.001));
        assert_eq!(cut, Vec4::NEG_W);
        for hidden in [(-Vec3::Y, 1.), (Vec3::Y, 0.)] {
            assert_eq!(sight(None, Some(hidden), view, output), [Vec4::ZERO; 2]);
        }
        let mark = Some(crate::combat::Mark {
            at: Vec3::Y,
            locked: true,
            near: 1.,
            line: Vec2::X,
            wind: 0.5,
        });
        let blade = sight(mark, dot, view, output);
        assert_eq!(blade, sight(mark, None, view, output));
        assert_eq!(blade[1].w, 1.);
    }

    #[test]
    fn cues_fit_changed_display_extents() {
        let Some(font) = face() else { return };
        for size in [
            [270, 170],
            [800, 600],
            [1600, 900],
            [3840, 2160],
            [5120, 1440],
        ] {
            for cue in [Text::Help, Text::Message("X   Lift the dough trough")] {
                let s = compose(font, cue, size).unwrap();
                assert!(s.w <= size[0] as usize && s.h <= size[1] as usize);
                assert!(s.pixels.len() as u64 * 4 <= BYTES);
                assert!(s.pixels[..s.w * s.h].iter().any(|p| p[0] > 48));
                assert!(s.pixels[s.w * s.h..].iter().all(|v| *v == [0; 4]));
            }
        }
        assert!(compose(font, Text::Hidden, [1600, 900]).is_none());
        let legend = Legend {
            rect: UVec4::new(1, 2, 3, 200 | 1 << 31),
            dark: 0.5,
            ..Default::default()
        };
        let whole = 200 | 128 << DARK | 1 << 31;
        assert_eq!(legend.drawn(false), UVec4::new(1, 2, 3, whole));
        assert_eq!(legend.drawn(true), UVec4::new(1, 2, 3, whole | APART));
    }
}
