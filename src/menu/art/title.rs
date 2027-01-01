//! The pages of the start menu, over a picture that the game itself has made.
use super::*;

const PICTURE: &[u8] = include_bytes!("../../../assets/title/church-mere.png");
/// The page is laid out for a picture of this height.
const TALL: f32 = 1000.;
const LEFT: i32 = 130;
const WIDE: i32 = 640;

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
}

impl Line {
    pub fn new(label: &str, value: &str) -> Self {
        Self {
            label: label.into(),
            value: value.into(),
            enabled: true,
        }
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
    /// How much of the village has been read, up to one.
    pub loading: Option<f32>,
    /// The places from which he chooses, and how far to the right in each
    /// picture its person stands (begin.rs).
    pub pictures: Vec<(std::path::PathBuf, f32)>,
}

fn scale([w, h]: [u32; 2]) -> f32 {
    (h as f32 / TALL).min(w as f32 / 1000.)
}

/// The picture in this size, darker on the left. It is kept until the window
/// has another size.
fn background(size: [u32; 2]) -> Result<Vec<[u8; 4]>> {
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
            let across = x as f32 / w as f32;
            let dark = 1. - 0.80 * (1. - (across / 0.72).min(1.)).powf(0.7);
            let at = |r: usize, c: usize, k: usize| f32::from(data[3 * (r * iw + c) + k]);
            let mix = |k| {
                let top = at(row, col, k) * (1. - fx) + at(row, right, k) * fx;
                let low = at(below, col, k) * (1. - fx) + at(below, right, k) * fx;
                ((top * (1. - fy) + low * fy) * dark) as u8
            };
            pixels.push([mix(0), mix(1), mix(2), 255]);
        }
    }
    *kept = Some((size, pixels.clone()));
    Ok(pixels)
}

impl View {
    pub fn loading(share: f32) -> Self {
        Self {
            page: Page::Title,
            lines: vec![],
            focus: 0,
            note: String::new(),
            loading: Some(share),
            pictures: vec![],
        }
    }

    /// Where the line is, in the units of the layout.
    fn row(&self, i: usize) -> Rect {
        let last = i + 1 == self.lines.len();
        match self.page {
            Page::Title => Rect(LEFT, 420 + 68 * i as i32, WIDE, 64),
            _ => Rect(LEFT, 250 + 58 * i as i32 + 14 * i32::from(last), WIDE, 56),
        }
    }

    pub fn under(&self, size: [u32; 2], at: [f64; 2]) -> Option<usize> {
        if self.page == Page::Begin {
            let columns = begin::columns(self.lines.len(), self.focus, size[0]);
            let inside =
                |[from, to]: &[u32; 2]| (f64::from(*from)..f64::from(*to)).contains(&at[0]);
            return columns.iter().position(inside);
        }
        let at = at.map(|v| v as f32 / scale(size));
        (0..self.lines.len()).find(|&i| self.row(i).contains(at))
    }

    /// Blue, green, red and nothing, from the top row down.
    pub fn paint(&self, size: [u32; 2]) -> Result<Vec<[u8; 4]>> {
        let serif = crate::legend::face()
            .or_else(sans)
            .context("menu requires a system typeface")?;
        let begins = self.page == Page::Begin && self.loading.is_none();
        let mut it = Canvas {
            pixels: if begins {
                begin::ground(self, size)
            } else {
                background(size)?
            },
            area: Geometry {
                origin: [0; 2],
                size,
                scale: scale(size),
            },
            serif,
            sans: sans().unwrap_or(serif),
        };
        if begins {
            begin::words(self, &mut it, size);
            for p in &mut it.pixels {
                p.swap(0, 2);
            }
            return Ok(it.pixels);
        }
        let (tag, title) = match self.page {
            Page::Begin => ("ENGLANDRPG", "New Game"),
            Page::Title => ("WHARRAM PERCY, YORKSHIRE, 1368", "EnglandRPG"),
            Page::Load => ("ENGLANDRPG", "Load Game"),
            Page::Settings => ("ENGLANDRPG", "Settings"),
            Page::Dev => ("SETTINGS  ·  DEV", "Demo scenes"),
        };
        let (top, large) = match self.page {
            Page::Title => (190, 88.),
            _ => (90, 56.),
        };
        it.crest(LEFT as f32 + 18., top as f32);
        it.caption(tag, LEFT + 50, top);
        let below = top + 24 + (0.75 * large) as i32;
        it.heading(title, LEFT, below, large, PAPER);
        let rule = below + (0.75 * large) as i32;
        it.rule(LEFT, rule, LEFT + WIDE - 22);
        it.diamond((LEFT + WIDE - 10) as f32, rule as f32, 4., GOLD);
        if let Some(share) = self.loading {
            self.wait(&mut it, share);
        } else {
            for i in 0..self.lines.len() {
                self.line(&mut it, i);
            }
            for (i, line) in it.lines(&self.note, 17., WIDE as f32).iter().enumerate() {
                let y = 905 + 25 * i as i32;
                it.text(line, [LEFT, y], 17., SOFT, Align::Left);
            }
        }
        for p in &mut it.pixels {
            p.swap(0, 2);
        }
        Ok(it.pixels)
    }

    fn line(&self, it: &mut Canvas, i: usize) {
        let line = &self.lines[i];
        let Rect(x, y, w, h) = self.row(i);
        let hot = i == self.focus && line.enabled;
        let middle = y + h / 2;
        let colour = match line.enabled {
            false => [112, 116, 108],
            true => PAPER,
        };
        if hot {
            it.fill(Rect(x, y, w, h), GOLD, super::HOT);
            it.fill(Rect(x, y + 3, 5, h - 6), GOLD, 0.95);
            it.diamond((x + 20) as f32, middle as f32, 4., GOLD);
        }
        let ends = [x as f32, (x + w) as f32].map(|x| [x, (y + h) as f32]);
        it.line(ends[0], ends[1], 1., SOFT, 0.18);
        let size = if self.page == Page::Title { 32. } else { 23. };
        let from = x + if hot { 48 } else { 40 };
        it.heading(&line.label, from, middle, size, colour);
        let soft = if hot { PAPER } else { SOFT };
        it.text(&line.value, [x + w - 16, middle], 18., soft, Align::Right);
    }

    fn wait(&self, it: &mut Canvas, share: f32) {
        it.heading("Loading", LEFT, 480, 32., PAPER);
        it.rule(LEFT, 530, LEFT + WIDE);
        let end = LEFT as f32 + WIDE as f32 * share.clamp(0., 1.);
        it.line([LEFT as f32, 530.], [end, 530.], 3., GOLD, 1.);
        it.diamond(end, 530., 5., GOLD);
    }
}
