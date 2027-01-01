//! The pages of the start menu: one leaf beside a picture that the game itself
//! has made.
use super::*;

const PICTURE: &[u8] = include_bytes!("../../../assets/title/church-mere.png");
/// The page is laid out for a picture of this height.
const TALL: f32 = 1000.;
const LEFT: i32 = 130;
const WIDE: i32 = 640;
/// The leaf round that, and its corner in the window.
const LEAF: [f32; 2] = [768., 960.];
const CORNER: [f32; 2] = [66., 20.];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Page {
    Title,
    /// Where a new game begins.
    Begin,
    Load,
    Settings,
    Dev,
}

#[derive(Clone, Debug)]
pub struct Line {
    pub label: String,
    pub value: String,
    pub enabled: bool,
    /// The picture beside it (assets/book), if it has any.
    pub sign: &'static str,
}

impl Line {
    pub fn new(label: &str, value: &str) -> Self {
        Self {
            label: label.into(),
            value: value.into(),
            enabled: true,
            sign: "",
        }
    }

    pub fn sign(self, sign: &'static str) -> Self {
        Self { sign, ..self }
    }

    pub fn enabled(self, enabled: bool) -> Self {
        Self { enabled, ..self }
    }
}

pub struct View {
    pub page: Page,
    pub lines: Vec<Line>,
    pub focus: usize,
    pub note: String,
    /// How much of the village has been read, up to one, and the how manieth
    /// sheet he sees meanwhile (loading.rs).
    pub loading: Option<(f32, usize)>,
    /// The places from which he chooses, and how far to the right in each
    /// picture its person stands (begin.rs).
    pub pictures: Vec<(std::path::PathBuf, f32)>,
}

fn scale([w, h]: [u32; 2]) -> f32 {
    (h as f32 / TALL).min(w as f32 / 1000.)
}

/// The picture in this size. It is kept until the window has another one.
pub(super) fn background(size: [u32; 2]) -> Result<Vec<[u8; 4]>> {
    use std::sync::Mutex;
    type Kept = Option<([u32; 2], Vec<[u8; 4]>)>;
    static KEPT: Mutex<Kept> = Mutex::new(None);
    let mut kept = KEPT.lock().unwrap_or_else(|e| e.into_inner());
    if let Some((_, pixels)) = kept.as_ref().filter(|(s, _)| *s == size) {
        return Ok(pixels.clone());
    }
    let mut reader = png::Decoder::new(std::io::Cursor::new(PICTURE)).read_info()?;
    let mut data = vec![0; reader.output_buffer_size().context("title picture")?];
    let info = reader.next_frame(&mut data)?;
    anyhow::ensure!(info.color_type == png::ColorType::Rgb, "title picture");
    let [w, h] = size;
    let (iw, ih) = (info.width as usize, info.height as usize);
    // It fills the window, and what is too much is cut off on both sides.
    let step = (iw as f32 / w as f32).min(ih as f32 / h as f32);
    let [x0, y0] = [(iw, w), (ih, h)].map(|(i, n)| (i as f32 - n as f32 * step) * 0.5);
    let mut pixels = Vec::with_capacity((w * h) as usize);
    for y in 0..h {
        let v = (y0 + (y as f32 + 0.5) * step - 0.5).clamp(0., (ih - 1) as f32);
        let (row, fy) = (v as usize, v.fract());
        let below = (row + 1).min(ih - 1);
        for x in 0..w {
            let u = (x0 + (x as f32 + 0.5) * step - 0.5).clamp(0., (iw - 1) as f32);
            let (col, fx) = (u as usize, u.fract());
            let right = (col + 1).min(iw - 1);
            let at = |r: usize, c: usize, k: usize| f32::from(data[3 * (r * iw + c) + k]);
            let mix = |k| {
                let top = at(row, col, k) * (1. - fx) + at(row, right, k) * fx;
                let low = at(below, col, k) * (1. - fx) + at(below, right, k) * fx;
                (top * (1. - fy) + low * fy) as u8
            };
            pixels.push([mix(0), mix(1), mix(2), 255]);
        }
    }
    *kept = Some((size, pixels.clone()));
    Ok(pixels)
}

/// Lays one picture over another one, which hides all of the window.
pub(super) fn lay(
    window: &mut [[u8; 4]],
    size: [u32; 2],
    over: &[[u8; 4]],
    wide: u32,
    [x, y]: [u32; 2],
) {
    for (row, cells) in over.chunks_exact(wide as usize).enumerate() {
        let line = y as usize + row;
        if line >= size[1] as usize {
            break;
        }
        let from = line * size[0] as usize + x as usize;
        let room = (size[0] - x.min(size[0])) as usize;
        for (below, over) in window[from..].iter_mut().zip(cells).take(room) {
            let left = 255 - u32::from(over[3]);
            for (v, c) in below.iter_mut().zip(over).take(3) {
                *v = (u32::from(*c) + u32::from(*v) * left / 255).min(255) as u8;
            }
        }
    }
}

impl View {
    pub fn loading(share: f32, turn: usize) -> Self {
        Self {
            page: Page::Title,
            lines: vec![],
            focus: 0,
            note: String::new(),
            loading: Some((share, turn)),
            pictures: vec![],
        }
    }

    /// Where the line is, in the units of the layout.
    fn row(&self, i: usize) -> Rect {
        let last = i + 1 == self.lines.len();
        match self.page {
            Page::Title => Rect(LEFT, 322 + 96 * i as i32, WIDE, 88),
            _ => Rect(LEFT, 226 + 58 * i as i32 + 14 * i32::from(last), WIDE, 54),
        }
    }

    pub fn under(&self, size: [u32; 2], at: [f64; 2]) -> Option<usize> {
        if self.page == Page::Begin {
            let columns = begin::columns(self.lines.len(), self.focus, size[0]);
            // What lies beside them belongs to the nearest one.
            let last = columns.len().checked_sub(1)?;
            let before = columns.iter().position(|it| at[0] < f64::from(it[1]));
            return Some(before.unwrap_or(last));
        }
        let at = at.map(|v| v as f32 / scale(size));
        (0..self.lines.len()).find(|&i| self.row(i).contains(at))
    }

    /// Blue, green, red and nothing, from the top row down.
    pub fn paint(&self, size: [u32; 2]) -> Result<Vec<[u8; 4]>> {
        let unit = scale(size);
        let mut pixels = match (self.loading, self.page) {
            (Some((share, turn)), _) => loading::paint(share, turn, size)?,
            (None, Page::Begin) => {
                let mut ground = background(size)?;
                loading::dim(&mut ground);
                let sheet = leaf(Skin::Sheet, size, (unit, [0.; 2]), |it| {
                    begin::write(self, it, size);
                });
                lay(&mut ground, size, &sheet, size[0], [0; 2]);
                ground
            }
            _ => {
                let mut ground = background(size)?;
                let own = LEAF.map(|v| (v * unit).round().max(1.) as u32);
                let corner = CORNER.map(|v| (v * unit).round() as u32);
                let from = CORNER.map(|v| -v);
                let leaf = leaf(Skin::Leaf, own, (unit, from), |it| self.write(it));
                lay(&mut ground, size, &leaf, own[0], corner);
                ground
            }
        };
        for p in &mut pixels {
            p.swap(0, 2);
        }
        Ok(pixels)
    }

    fn write(&self, it: &mut Canvas) {
        let (tag, title) = match self.page {
            Page::Title | Page::Begin => ("Wharram Percy in Yorkshire, 1368", "EnglandRPG"),
            Page::Load => ("EnglandRPG", "Load Game"),
            Page::Settings => ("EnglandRPG", "Settings"),
            Page::Dev => ("Settings", "Demo scenes"),
        };
        let first = self.page == Page::Title;
        let (top, large) = if first { (100, 50.) } else { (92, 35.) };
        it.picture("sheaf", [LEFT as f32 + 20., top as f32], 46.);
        it.text(tag, [LEFT + 52, top], 25., Mark, Align::Left);
        let line = if first { 238 } else { 182 };
        it.heading(title, [LEFT + 14, line], large, WIDE as f32);
        it.rule([LEFT, LEFT + WIDE], line + 24);
        for i in 0..self.lines.len() {
            self.line(it, i);
        }
        let rows = it.lines(&self.note, 22., WIDE as f32);
        let from = if first { 842 } else { 862 };
        for (i, row) in rows.iter().take(3).enumerate() {
            let y = from + 25 * i as i32;
            it.text(row, [LEFT, y], 22., Soft, Align::Left);
        }
    }

    fn line(&self, it: &mut Canvas, i: usize) {
        let line = &self.lines[i];
        let Rect(x, y, w, h) = self.row(i);
        let hot = i == self.focus && line.enabled;
        let middle = y + h / 2;
        let tone = match (line.enabled, hot) {
            (false, _) => Faint,
            (_, true) => Mark,
            _ => Word,
        };
        if hot {
            it.wash(Rect(x, y + 2, w, h - 4), HOT);
        }
        let low = (y + h) as f32;
        let (wide, ink) = if hot { (1.9, Mark) } else { (0.9, Faint) };
        it.line([x as f32, low], [(x + w) as f32, low], wide, ink);
        let first = self.page == Page::Title;
        let from = if first { x + 88 } else { x + 50 };
        if !line.sign.is_empty() {
            let high = if first { 58. } else { 36. } * if hot { LARGER } else { 1. };
            let at = [if first { x + 42 } else { x + 24 } as f32, middle as f32];
            it.picture(line.sign, at, high);
        } else if hot {
            it.picture("pointer", [(x + 24) as f32, middle as f32], 34.);
        }
        let size = if first { 42. } else { 28. };
        it.text(&line.label, [from, middle], size, tone, Align::Left);
        // What stands beside it takes the room that is left.
        let room = (x + w - 14 - from) as f32 - width(&line.label, size) - 20.;
        let small = if first { 24. } else { 23. };
        let share = (room / width(&line.value, small).max(1.)).clamp(0.5, 1.);
        let value = if hot { Mark } else { Soft };
        let end = [x + w - 14, middle];
        it.text(&line.value, end, small * share, value, Align::Right);
    }
}
