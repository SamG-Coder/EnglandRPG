//! The leaf while somebody writes on it. Ink and paint take their part from
//! the light of the skin, so that its grain shows through them.
use super::store::{self, Hand, Ink, PLAN, Ready, Sign};
use crate::legend;

/// What use does to a thing.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Default, Hash)]
pub enum Wears {
    #[default]
    Never,
    /// Holes and patches.
    Cloth,
    /// Rust, and nicks in a blade.
    Iron,
    /// There is less and less of it.
    Eaten,
}

/// A thing or a sign on the page, and how worn it is, in hundredths.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct Picture {
    pub sign: Sign,
    pub wears: Wears,
    pub worn: u8,
}

impl Default for Picture {
    fn default() -> Self {
        Self::plain(Sign::sack())
    }
}

impl Picture {
    pub fn plain(sign: Sign) -> Self {
        Self {
            sign,
            wears: Wears::Never,
            worn: 0,
        }
    }

    /// The picture of this name, or a tied sack.
    pub fn named(name: &str) -> Self {
        Self::plain(Sign::of(name).unwrap_or_else(Sign::sack))
    }

    pub fn worn(self, wears: Wears, much: f32) -> Self {
        Self {
            wears,
            worn: (100. * much.clamp(0., 1.)) as u8,
            ..self
        }
    }
}

pub struct Canvas<'a> {
    pub pixels: Vec<[u8; 4]>,
    pub ready: &'a mut Ready,
    /// Pixels for one step of the plan.
    pub unit: f32,
}

/// Steps in which the thickness of ink is told, for one that lets hardly any
/// light through, and how thick ink can be.
const FINE: f32 = 160.;
const THICK: usize = 288;

/// What is left of red, green and blue below ink of every thickness.
fn shares(takes: [f32; 3], much: f32) -> [[f32; 4]; THICK] {
    std::array::from_fn(|i| {
        let ink = i as f32 / FINE * much;
        let [r, g, b] = takes.map(|takes| (-takes * ink).exp());
        [r, g, b, 0.]
    })
}

impl<'a> Canvas<'a> {
    pub fn new(ready: &'a mut Ready) -> Self {
        let unit = ready.size[1] as f32 / PLAN.size[1];
        Self::on(ready, unit)
    }

    /// Any other skin, and how many pixels one step has there.
    pub fn on(ready: &'a mut Ready, unit: f32) -> Self {
        Self {
            pixels: ready.leaf.clone(),
            unit,
            ready,
        }
    }

    /// Lays something on one pixel: its share of the light, and how much of
    /// what lies there already is taken away before.
    #[inline]
    fn lay(&mut self, x: i32, y: i32, takes: [f32; 4]) {
        let [w, h] = self.ready.size;
        if x < 0 || y < 0 || x as usize >= w || y as usize >= h {
            return;
        }
        let at = y as usize * w + x as usize;
        let bare = self.ready.leaf[at];
        let pixel = &mut self.pixels[at];
        for i in 0..3 {
            let mut v = f32::from(pixel[i]);
            v += (f32::from(bare[i]) - v) * takes[3];
            pixel[i] = (v * takes[i] + 0.5).min(f32::from(pixel[3])) as u8;
        }
    }

    fn cut(&mut self, cut: &store::Cut, [left, top]: [i32; 2]) {
        for ([x, y], cell) in cut.cells() {
            self.lay(left + x, top + y, cell);
        }
    }

    /// A painted picture within these four sides, in pixels. So much of it has
    /// gone, and one sees the skin.
    pub fn miniature(
        &mut self,
        [x0, y0, x1, y1]: [u32; 4],
        gone: f32,
        colour: impl Fn(u32, u32) -> [f32; 3],
    ) {
        let [w, h] = self.ready.size.map(|n| n as u32);
        for y in y0..y1.min(h) {
            for x in x0..x1.min(w) {
                let at = (y * w + x) as usize;
                let bare = self.ready.leaf[at];
                let paint = colour(x - x0, y - y0);
                for i in 0..3 {
                    // Its grain shows through the paint.
                    let skin = f32::from(bare[i]);
                    let paint = paint[i] * (0.86 + 0.16 * skin / 230.);
                    let v = paint + (skin - paint) * gone;
                    self.pixels[at][i] = v.min(f32::from(bare[3])) as u8;
                }
            }
        }
    }

    /// A seal as the compass has it, round this place.
    pub fn seal(&mut self, sheet: &crate::legend::compass::Sheet, middle: [f32; 2]) {
        let [w, h] = self.ready.size;
        let half = [sheet.w, sheet.h].map(|v| 0.5 * v as f32);
        let left = (middle[0] * self.unit - half[0]).round() as i32;
        let top = (middle[1] * self.unit - half[1]).round() as i32;
        for (i, cell) in sheet.cells.iter().enumerate() {
            let x = left + (i % sheet.w) as i32;
            let y = top + (i / sheet.w) as i32;
            if x < 0 || y < 0 || x as usize >= w || y as usize >= h {
                continue;
            }
            let pixel = &mut self.pixels[y as usize * w + x as usize];
            for (below, over) in pixel.iter_mut().zip(cell.to_array()).take(3) {
                *below = (f32::from(*below) * (1. - cell.w) + 255. * over + 0.5) as u8;
            }
        }
    }

    /// A picture that hides whatever lies below its paint.
    pub fn cover(&mut self, it: Picture, middle: [f32; 2], high: f32) {
        let cut = self.ready.picture(it.sign, high * self.unit);
        let half = 0.5 * cut.size[0] as f32;
        let [left, top] = middle.map(|v| (v * self.unit - half).round() as i32);
        for ([x, y], [r, g, b, _]) in cut.cells() {
            let hides = ((1. - r.min(g).min(b)) * 12.).clamp(0., 1.);
            self.lay(left + x, top + y, [r, g, b, hides]);
        }
    }

    /// The same as a cut, but only where another one has paint.
    fn mark(&mut self, cut: &store::Cut, at: [i32; 2], on: Option<(&store::Cut, [i32; 2])>) {
        let Some((below, from)) = on else {
            return self.cut(cut, at);
        };
        for ([x, y], cell) in cut.cells() {
            let [x, y] = [at[0] + x, at[1] + y];
            if below.is_painted([x - from[0], y - from[1]]) {
                self.lay(x, y, cell);
            }
        }
    }

    /// A picture in the middle of this place, `high` steps from the foot of
    /// the thing to its top.
    pub fn picture(&mut self, it: Picture, middle: [f32; 2], high: f32) {
        let much = f32::from(it.worn) / 100.;
        let sign = match it.wears {
            Wears::Eaten => it.sign.eaten(much),
            _ => it.sign,
        };
        let size = high * self.unit;
        let cut = self.ready.picture(sign, size);
        let [x, y] = middle.map(|v| v * self.unit);
        let place = [x, y].map(|v| (v - 0.5 * cut.size[0] as f32).round() as i32);
        self.cut(&cut, place);
        // From in poor repair on one sees it from afar.
        let marks = match much {
            ..0.1 => 0,
            ..0.4 => 1,
            ..0.75 => 3,
            _ => 6,
        };
        let foot = [x, y + 0.5 * size];
        let put = |canvas: &mut Self, name: &str, at: [f32; 2]| {
            if let Some(mark) = canvas.ready.mark(name, size) {
                let half = 0.5 * mark.size[0] as f32;
                let [x, y] = [foot[0] + at[0] * size, foot[1] - at[1] * size];
                let to = [x - half, y - half].map(|v| v.round() as i32);
                // Rust stays on the iron.
                let own = name.starts_with("rust").then_some((&*cut, place));
                canvas.mark(&mark, to, own);
            }
        };
        let room = 0.5 * Ready::share_of_mark(size);
        match it.wears {
            Wears::Cloth => {
                let kinds = ["patch-a", "hole-a", "hole-b", "patch-b", "hole-b", "hole-a"];
                let wide = sign.spots().iter().filter(|spot| spot[2] > 0.55 * room);
                for (name, spot) in kinds.into_iter().zip(wide).take(marks) {
                    put(self, name, [spot[0], spot[1]]);
                }
            }
            Wears::Iron => {
                for (i, spot) in sign.spots().iter().enumerate().take(marks) {
                    put(self, ["rust-a", "rust-b"][i % 2], [spot[0], spot[1]]);
                }
                for nick in sign.nicks().iter().take(marks.saturating_sub(1)) {
                    let side = if nick[2] > 0. { "nick-up" } else { "nick-down" };
                    put(self, side, [nick[0], nick[1]]);
                }
            }
            Wears::Eaten | Wears::Never => {}
        }
    }

    /// How long a line of letters is that are as high as this.
    pub fn length(hand: Hand, text: &str, high: f32) -> f32 {
        let one = |(turn, sign): (usize, char)| store::advance(hand, sign, turn, high);
        text.chars().enumerate().map(one).sum()
    }

    /// Writes from this place on the line. Returns where it ends.
    pub fn write(&mut self, hand: Hand, text: &str, at: [f32; 2], high: f32, ink: Ink) -> f32 {
        self.thin(hand, text, at, high, ink, 1.)
    }

    /// The same with less ink in the quill.
    pub fn thin(
        &mut self,
        hand: Hand,
        text: &str,
        [mut x, y]: [f32; 2],
        high: f32,
        ink: Ink,
        much: f32,
    ) -> f32 {
        let shares = shares(ink.takes(), much);
        let line = (y * self.unit).round() as i32;
        for (turn, sign) in text.chars().enumerate() {
            let own = self.ready.letter(hand, sign, turn, high * self.unit);
            let strange = || store::strange(sign, high * self.unit).map(|it| it.1.into());
            if let Some(it) = own.or_else(strange).filter(|_| sign != ' ') {
                let left = (x * self.unit).round() as i32 + it.left;
                for (i, ink) in it.ink.iter().enumerate().filter(|(_, ink)| **ink > 0.004) {
                    let [a, b] = [i % it.size[0], i / it.size[0]].map(|n| n as i32);
                    self.lay(left + a, line - it.up + b, shares[(ink * FINE) as usize]);
                }
            }
            x += store::advance(hand, sign, turn, high);
        }
        x
    }

    /// A line that ends here.
    pub fn write_to(&mut self, hand: Hand, text: &str, at: [f32; 2], high: f32, ink: Ink) -> f32 {
        let left = at[0] - Self::length(hand, text, high);
        self.write(hand, text, [left, at[1]], high, ink);
        left
    }

    /// A line round this place.
    pub fn write_at(&mut self, hand: Hand, text: &str, at: [f32; 2], high: f32, ink: Ink) {
        let left = at[0] - 0.5 * Self::length(hand, text, high);
        self.write(hand, text, [left, at[1]], high, ink);
    }

    /// The text in lines that are no longer than this, broken between words.
    pub fn lines(hand: Hand, text: &str, high: f32, wide: f32) -> Vec<&str> {
        let mut all = vec![];
        let mut rest = text.trim();
        while !rest.is_empty() {
            let mut end = rest.len();
            while Self::length(hand, &rest[..end], high) > wide {
                let Some(shorter) = rest[..end].rfind(' ') else {
                    break;
                };
                end = shorter;
            }
            all.push(&rest[..end]);
            rest = rest[end..].trim_start();
        }
        all
    }

    /// A first letter in blue with red work of the pen. Returns where the next
    /// one begins, or nothing if nobody has drawn it.
    pub fn first(&mut self, sign: char, at: [f32; 2], high: f32) -> Option<f32> {
        let (cut, foot) = self.ready.first(sign, high * self.unit)?;
        let [x, y] = at.map(|v| (v * self.unit).round() as i32);
        self.cut(&cut, [x - foot[0], y - foot[1]]);
        Some(at[0] + foot[2] as f32 / self.unit + 0.13 * high)
    }

    /// A thin wash over some part of the leaf with an edge that is not quite
    /// straight: what it takes from red, green and blue.
    pub fn wash(&mut self, [left, top, right, foot]: [f32; 4], takes: [f32; 3], much: f32) {
        let [x0, y0, x1, y1] = [left, top, right, foot].map(|v| v * self.unit);
        let unit = self.unit;
        let wave = |t: f32, k: f32| {
            let t = t / unit;
            unit * (1.5 * (t * 0.031 + k).sin() + 0.9 * (t * 0.083 + 2.3 * k).sin())
        };
        let edge = 2.6 * unit.max(0.6);
        for y in (y0 - 6.) as i32..=(y1 + 6.) as i32 {
            for x in (x0 - 6.) as i32..=(x1 + 6.) as i32 {
                let (u, v) = (x as f32 + 0.5, y as f32 + 0.5);
                let inside = (u - x0 - wave(v, 0.4))
                    .min(x1 + wave(v, 1.9) - u)
                    .min(v - y0 - wave(u, 3.1))
                    .min(y1 + wave(u, 4.7) - v);
                if inside <= 0. {
                    continue;
                }
                // Paint gathers at the rim before it is dry.
                let rim = 1. + 0.35 * (1. - (inside / edge - 1.).abs()).clamp(0., 1.);
                let there = (inside + 0.5).min(1.) * much * rim;
                let [r, g, b] = takes.map(|takes| (-takes * there).exp());
                self.lay(x, y, [r, g, b, 0.]);
            }
        }
    }

    /// A round dab of paint in this colour, with a line of the pen round it.
    pub fn dab(&mut self, [x, y]: [f32; 2], radius: f32, colour: [f32; 3]) {
        let takes = colour.map(|c| -c.max(0.02).ln());
        let r = radius * self.unit;
        let [cx, cy] = [x, y].map(|v| v * self.unit);
        for v in (cy - r - 1.) as i32..=(cy + r + 1.) as i32 {
            for u in (cx - r - 1.) as i32..=(cx + r + 1.) as i32 {
                let away = (u as f32 + 0.5 - cx).hypot(v as f32 + 0.5 - cy);
                let share = (r - away + 0.5).clamp(0., 1.);
                let half = (0.09 * r).max(0.5);
                let edge = (half - (away - r).abs() + 0.5).clamp(0., 1.);
                let pen = Ink::Brown.takes();
                let [r, g, b] = [0, 1, 2].map(|i| (-takes[i] * share - 0.9 * pen[i] * edge).exp());
                self.lay(u, v, [r, g, b, 0.]);
            }
        }
    }

    /// A round dot of ink.
    pub fn dot(&mut self, at: [f32; 2], radius: f32, ink: Ink, much: f32) {
        let [cx, cy] = at.map(|v| v * self.unit);
        let r = radius * self.unit;
        let takes = ink.takes();
        for y in (cy - r - 1.) as i32..=(cy + r + 1.) as i32 {
            for x in (cx - r - 1.) as i32..=(cx + r + 1.) as i32 {
                let away = (x as f32 + 0.5 - cx).hypot(y as f32 + 0.5 - cy);
                let share = (r - away + 0.5).clamp(0., 1.) * much;
                let [r, g, b] = takes.map(|takes| (-takes * share).exp());
                self.lay(x, y, [r, g, b, 0.]);
            }
        }
    }

    /// A line of the pen between two places, a little uneven.
    pub fn line(&mut self, from: [f32; 2], to: [f32; 2], wide: f32, ink: Ink, much: f32) {
        let [ax, ay, bx, by] = [from[0], from[1], to[0], to[1]].map(|v| v * self.unit);
        let long = (bx - ax).hypot(by - ay).max(0.1);
        let way = [(bx - ax) / long, (by - ay) / long];
        let room = wide * self.unit + 3.;
        let takes = ink.takes();
        for y in (ay.min(by) - room) as i32..=(ay.max(by) + room) as i32 {
            for x in (ax.min(bx) - room) as i32..=(ax.max(bx) + room) as i32 {
                let [dx, dy] = [x as f32 + 0.5 - ax, y as f32 + 0.5 - ay];
                let along = dx * way[0] + dy * way[1];
                let s = along / self.unit;
                let sway = 0.6 * (s * 0.052 + from[1]).sin() + 0.35 * (s * 0.19 + from[0]).sin();
                let aside = (dy * way[0] - dx * way[1] - sway * self.unit).abs();
                let half = 0.5 * wide * self.unit * (1. + 0.16 * (s * 0.11 + from[0]).sin());
                let ends = along.min(long - along) + 0.5;
                let share = (half - aside + 0.5).clamp(0., 1.) * ends.clamp(0., 1.);
                if share > 0. {
                    let share = share * much * (0.92 + 0.10 * (s * 0.027 + from[1]).sin());
                    let [r, g, b] = takes.map(|takes| (-takes * share).exp());
                    self.lay(x, y, [r, g, b, 0.]);
                }
            }
        }
    }

    /// The sign of a key or of a button of the pad, as the quill draws it.
    /// Returns how wide it is, or nothing if there is no such key.
    pub fn key(&mut self, name: &str, [x, y]: [f32; 2], high: f32) -> Option<f32> {
        // Two of them in one hint have a word between them.
        if name == "Q or right click" && !crate::pad::hints() {
            let mut at = x + self.key("Q", [x, y], high)? + 0.45 * high;
            at = self.write(Hand::Book, "or", [at, y], high, Ink::Brown) + 0.3 * high;
            return Some(at + self.key("Right mouse", [at, y], high)? - x);
        }
        let font = legend::face()?;
        let [left, middle] = [x * self.unit, (y - 0.5 * high) * self.unit];
        let takes = Ink::Brown.takes();
        let mut wide = 0;
        let mut put = vec![];
        let drawn = legend::prompt(font, name, 1.52 * high * self.unit, |i, j, ink, _| {
            if ink > 0. {
                wide = wide.max(i);
                put.push((i, j, ink));
            }
        });
        for (i, j, ink) in put {
            let [r, g, b] = takes.map(|takes| (-takes * 1.05 * ink).exp());
            self.lay(left as i32 + i, middle.round() as i32 + j, [r, g, b, 0.]);
        }
        drawn.then_some(wide as f32 / self.unit)
    }
}
