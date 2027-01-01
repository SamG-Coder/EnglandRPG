//! A strip at the top of the picture with the points of the compass, and a sign
//! for each thing that waits for him somewhere. The colour and the letter say
//! what it is (`parish::goals`). The ring is painted once for each size of the
//! picture and only turns afterwards, see `compassAt` in legend.glsl.
use super::{length, *};
use crate::{
    menu::book::{Hand, Letter, advance, written},
    parish::goals::{Kind, Seal},
};

/// Signs that find room at once, as in frame.glsl.
pub const SIGNS: usize = 8;
/// The words of the buffer before these belong to the text below.
const FIRST: usize = WIDTH * HEIGHT;
/// All sizes are those in a picture that is 1440 pixels high.
const TALL: f32 = 1440.;
const DEGREE: f32 = 6.2;
const RING: f32 = 42.;
const CELL: f32 = 46.;
const TOP: f32 = 24.;
/// He sees so many degrees to each side of the middle.
const SEEN: f32 = 62.;
/// A sign so near the middle, in degrees, says its name.
const NAMED: f32 = 4.5;
/// How strong the sign of something is that lies farther round, and that of
/// anything else while he follows one of them.
const ASIDE: f32 = 0.6;
const BEFORE: f32 = 0.5;
const NAME: [usize; 2] = [900, 44];

const PALE: [f32; 3] = [1., 0.957, 0.864];
const GOLD: [f32; 3] = [0.895, 0.745, 0.464];
const DARK_INK: [f32; 3] = [0.075, 0.058, 0.040];
/// Skin, the pen and the red of the maps.
pub(crate) const SKIN: [f32; 3] = [0.935, 0.895, 0.800];
const PEN: [f32; 3] = [0.215, 0.125, 0.075];
const RUBRIC: [f32; 3] = [0.730, 0.130, 0.085];

/// Something that waits for him somewhere.
#[derive(Clone, Debug, PartialEq)]
pub struct Sign {
    pub seal: Seal,
    /// Degrees from north, to the right.
    pub bearing: f32,
    pub name: String,
}

#[derive(Clone, Debug, Default, PartialEq)]
pub struct Compass {
    /// Where he looks, in degrees from north to the right.
    pub heading: f32,
    pub signs: Vec<Sign>,
    /// How much of all this is seen, up to one.
    pub share: f32,
}

/// What the shader gets.
#[repr(C)]
#[derive(Clone, Copy, Debug, Default, PartialEq, bytemuck::Pod, bytemuck::Zeroable)]
pub struct Words {
    /// The first word of the ring, how long the whole circle is and how high in
    /// pixels, and the first row of the picture that it covers.
    ring: UVec4,
    /// Pixels along the ring in the middle of the picture, how many are seen on
    /// each side, the side of a sign, and how much of it is seen.
    turned: Vec4,
    /// Pixels to the right of the middle, the number of the sign, how strong.
    signs: [Vec4; SIGNS],
    /// The name below: its first word, width, height and first row.
    name: UVec4,
}

/// What lies in the buffer now.
#[derive(Default)]
pub(super) struct Painted {
    size: [u32; 2],
    name: String,
    /// The seals, each in a place of its own.
    seals: [Option<Seal>; SIGNS],
    words: Words,
}

/// The way from one direction to another, to the right, from -180 to 180.
fn turn(from: f32, to: f32) -> f32 {
    (to - from + 180.).rem_euclid(360.) - 180.
}

/// Pixels before they are packed, colour times share.
pub(crate) struct Sheet {
    pub cells: Vec<Vec4>,
    pub w: usize,
    pub h: usize,
}

impl Sheet {
    pub fn new(w: usize, h: usize) -> Self {
        Self {
            cells: vec![Vec4::ZERO; w * h],
            w,
            h,
        }
    }

    fn paint(&mut self, x: i32, y: i32, ink: [f32; 3], share: f32) {
        // The ring has no end.
        let x = x.rem_euclid(self.w as i32) as usize;
        if share > 0. && (0..self.h as i32).contains(&y) {
            let cell = &mut self.cells[x + self.w * y as usize];
            let share = share.min(1.);
            let [r, g, b] = ink.map(|c| c * share);
            *cell = Vec4::new(r, g, b, share) + *cell * (1. - share);
        }
    }

    /// A letter of the book in this colour, from its corner on.
    fn stroke(&mut self, it: &Letter, [left, top]: [i32; 2], ink: [f32; 3], share: f32) {
        for (i, thick) in it.ink.iter().enumerate() {
            let [x, y] = [i % it.size[0], i / it.size[0]].map(|v| v as i32);
            let covers = (1. - (-3.2 * thick).exp()).min(1.) * share;
            if (0..self.w as i32).contains(&(left + x)) {
                self.paint(left + x, top + y, ink, covers);
            }
        }
    }

    /// Letters with something soft and dark behind them, so that they can be
    /// read before snow and before a wood. `at` is the middle of their feet.
    pub fn letters(&mut self, font: &Font, row: &str, size: f32, at: Vec2, ink: [f32; 3]) {
        let soft = (size * 0.09).max(1.);
        for (shade, ink, share) in [(true, DARK_INK, 0.5), (false, ink, 1.)] {
            let mut x = at.x - 0.5 * length(font, row, size);
            let mut prior = None;
            for c in row.chars() {
                if let Some(p) = prior {
                    x += font.horizontal_kern(p, c, size).unwrap_or(0.);
                }
                let (metrics, mask) = font.rasterize(c, size);
                let left = x.round() as i32 + metrics.xmin;
                let top = at.y.round() as i32 - metrics.ymin - metrics.height as i32;
                for (i, byte) in mask.into_iter().enumerate() {
                    let a = f32::from(byte) / 255. * share;
                    let to = [
                        left + (i % metrics.width) as i32,
                        top + (i / metrics.width) as i32,
                    ];
                    if !shade {
                        self.paint(to[0], to[1], ink, a);
                        continue;
                    }
                    for (dx, dy) in [(0., 0.), (1., 0.), (-1., 0.), (0., 1.), (0., -1.), (1., 1.)] {
                        let to = [(to[0], dx), (to[1], dy)]
                            .map(|(to, d): (i32, f32)| to + (d * soft).round() as i32);
                        self.paint(to[0], to[1], ink, a);
                    }
                }
                x += metrics.advance_width;
                prior = Some(c);
            }
        }
    }

    fn packed(self) -> impl Iterator<Item = [u8; 4]> {
        (self.cells.into_iter()).map(|cell| {
            (cell.clamp(Vec4::ZERO, Vec4::ONE) * 255.)
                .round()
                .to_array()
                .map(|v| v as u8)
        })
    }
}

/// How much of a pixel lies within an edge that is so far away.
fn inside(beyond: f32) -> f32 {
    (0.5 - beyond).clamp(0., 1.)
}

/// The whole circle, from north to the right.
fn ring(font: &Font, unit: f32) -> Sheet {
    let degree = DEGREE * unit;
    let mut sheet = Sheet::new((360. * degree).round() as usize, (RING * unit) as usize);
    let (w, h) = (sheet.w, sheet.h);
    let line = h as f32 - 3. * unit;
    for y in 0..h {
        // A breath of shade, darkest at the line.
        let v = (y as f32 + 0.5) / h as f32;
        let shade = 0.30 * (v * (2. - v)).powf(1.5);
        for x in 0..w {
            sheet.paint(x as i32, y as i32, DARK_INK, shade);
            let thin = inside((y as f32 + 0.5 - line).abs() - 0.6 * unit);
            sheet.paint(x as i32, y as i32, PALE, 0.55 * thin);
        }
    }
    for step in 0..24 {
        let at = step as f32 * 15.;
        let x = at * w as f32 / 360.;
        let name = match step {
            0 => "N",
            3 => "NE",
            6 => "E",
            9 => "SE",
            12 => "S",
            15 => "SW",
            18 => "W",
            21 => "NW",
            _ => "",
        };
        let long = if name.is_empty() { 7. } else { 4. } * unit;
        for y in (line - long) as i32..line as i32 {
            for dx in -2..=2 {
                let px = x.floor() as i32 + dx;
                let share = inside((px as f32 + 0.5 - x).abs() - 0.6 * unit);
                sheet.paint(px, y, PALE, 0.8 * share);
            }
        }
        if !name.is_empty() {
            let size = if name.len() == 1 { 24. } else { 16. } * unit;
            let ink = if step == 0 { GOLD } else { PALE };
            let feet = Vec2::new(x, line - 7. * unit);
            sheet.letters(font, name, size, feet, ink);
        }
    }
    sheet
}

/// A round sign as somebody would paint it on the map: a wash of colour that says
/// what it is, a ring of the pen that is not quite round, and the letter of the
/// quest with the number of its stage in the hand of the book. A red ring is round
/// the one that he follows. Over the land something dark lies behind it.
pub(crate) fn seal(unit: f32, it: Seal, shade: bool) -> Sheet {
    let side = (CELL * unit) as usize;
    let mut sheet = Sheet::new(side, side);
    let middle = 0.5 * side as f32;
    let radius = 16.4 * unit;
    let wash = it.kind.colour();
    // Each is drawn a little differently, and always in the same way.
    let seed = u32::from(it.letter) as f32 * 1.7 + it.kind as u8 as f32 * 2.3;
    let wave = |a: f32, more: f32| {
        let a = a + more;
        0.020 * (2. * a + seed).sin()
            + 0.016 * (3. * a - 1.3 * seed).sin()
            + 0.008 * (7. * a + 2.1 * seed).sin()
    };
    let grain = |x: f32, y: f32| {
        let p = Vec2::new(x, y) / unit;
        let soft = (0.31 * p.x + 0.9 * (0.23 * p.y + seed).sin()).sin()
            * (0.27 * p.y + 1.1 * (0.19 * p.x - seed).sin()).cos();
        let n = (p.x.floor() * 12.9898 + p.y.floor() * 78.233 + seed).sin() * 43758.547;
        0.6 * soft + 0.4 * (2. * n.fract().abs() - 1.)
    };
    for y in 0..side {
        for x in 0..side {
            let at = Vec2::new(x as f32 + 0.5, y as f32 + 0.5);
            let d = at - middle;
            let (r, a) = (d.length(), d.y.atan2(d.x));
            let edge = radius * (1. + wave(a, 0.));
            let out = if it.focus { edge + 4.6 * unit } else { edge };
            let (x, y) = (x as i32, y as i32);
            if shade {
                let soft = 1. - ((r - out) / (4. * unit)).clamp(0., 1.);
                sheet.paint(x, y, DARK_INK, 0.62 * soft * soft);
            }
            let skin = SKIN.map(|c| c * (1. + 0.03 * grain(at.x, at.y)));
            sheet.paint(x, y, skin, inside(r - out));
            // The brush has not met the line everywhere, and paint is darker where
            // it has dried last.
            let d = d - Vec2::new(-0.045, 0.035) * radius;
            let full = radius * (0.965 + wave(d.y.atan2(d.x), 0.5));
            let dried = ((d.length() / full - 0.72) / 0.28).clamp(0., 1.);
            let tone = 1. + 0.07 * grain(at.x, at.y) - 0.16 * dried * dried;
            let paint = wash.map(|c| (c * tone).clamp(0., 1.));
            sheet.paint(x, y, paint, 0.94 * inside(d.length() - full));
            let thick = (0.95 + 0.32 * (a + seed).sin()) * unit;
            sheet.paint(x, y, PEN, 0.92 * inside((r - edge).abs() - thick));
            if it.focus {
                let ring = edge + (3.4 + 0.3 * (3. * a + seed).sin()) * unit;
                sheet.paint(x, y, RUBRIC, 0.95 * inside((r - ring).abs() - 0.95 * unit));
            }
        }
    }
    let number = it.number.and_then(|it| char::from_digit(it.into(), 10));
    let high = if number.is_some() { 13.8 } else { 16.5 } * unit;
    let row = [(Some(it.letter), high), (number, 0.82 * high)];
    let row = row
        .into_iter()
        .filter_map(|(sign, high)| written(Hand::Book, sign?, 0, high));
    let row: Vec<_> = row.collect();
    let gap = 0.5 * unit;
    let wide = row.iter().map(|it| it.size[0] as f32).sum::<f32>() + gap * (row.len() as f32 - 1.);
    let Some(first) = row.first() else {
        return sheet;
    };
    // The letter stands in the middle, and the number on the same line.
    let line = (middle + first.up as f32 - 0.5 * first.size[1] as f32).round() as i32;
    let mut left = middle - 0.5 * wide;
    for it_ in &row {
        let corner = [left.round() as i32, line - it_.up];
        if it.kind.is_pale() {
            sheet.stroke(it_, corner, PEN, 1.);
        } else {
            let soft = unit.max(1.).round() as i32;
            for (dx, dy) in [(-1, 0), (1, 0), (0, -1), (0, 1), (1, 1)] {
                let at = [corner[0] + dx * soft, corner[1] + dy * soft];
                sheet.stroke(it_, at, PEN, 0.62);
            }
            sheet.stroke(it_, corner, SKIN, 1.);
        }
        left += it_.size[0] as f32 + gap;
    }
    sheet
}

/// The same without a letter, to say what its colour means.
pub(crate) fn colour(unit: f32, kind: Kind) -> Sheet {
    let bare = Seal {
        letter: ' ',
        ..Seal::of(kind)
    };
    seal(unit, bare, false)
}

/// Words in the hand of the book with this ink, and how far their feet are
/// below the upper edge.
pub(crate) fn words(text: &str, high: f32, ink: [f32; 3]) -> (Sheet, i32) {
    let feet = (1.6 * high) as i32;
    let long: f32 = (text.chars())
        .map(|sign| advance(Hand::Book, sign, 0, high))
        .sum();
    let mut sheet = Sheet::new(long as usize + 8, (2.4 * high) as usize);
    let mut at = 2.;
    for sign in text.chars() {
        if let Some(it) = written(Hand::Book, sign, 0, high) {
            let corner = [at as i32 + it.left, feet - it.up];
            sheet.stroke(&it, corner, ink, 1.);
        }
        at += advance(Hand::Book, sign, 0, high);
    }
    (sheet, feet)
}

/// Where each sign stands, in pixels to the right of the middle, so that none
/// covers another one, and how strong it is.
fn stands(compass: &Compass, degree: f32, cell: f32) -> Vec<[f32; 2]> {
    let most = SEEN * degree - 0.5 * cell;
    let follows = compass.signs.iter().any(|it| it.seal.focus);
    let mut all: Vec<_> = compass
        .signs
        .iter()
        .take(SIGNS)
        .map(|it| {
            let x = turn(compass.heading, it.bearing) * degree;
            let strong = match it.seal.focus {
                true => 1.,
                false if follows => BEFORE,
                false => 1.,
            };
            let aside = if x.abs() > most { ASIDE } else { 1. };
            [x.clamp(-most, most), strong * aside]
        })
        .collect();
    let mut order: Vec<_> = (0..all.len()).collect();
    order.sort_by(|a, b| all[*a][0].total_cmp(&all[*b][0]));
    let apart = 0.86 * cell;
    for _ in 0..8 {
        for pair in order.windows(2) {
            let [a, b] = [pair[0], pair[1]];
            let lack = apart - (all[b][0] - all[a][0]);
            if lack > 0. {
                all[a][0] = (all[a][0] - 0.5 * lack).max(-most);
                all[b][0] = (all[b][0] + 0.5 * lack).min(most);
            }
        }
    }
    all
}

impl Painted {
    /// Something else has been written over it.
    pub fn lost(&mut self) {
        self.size = [0; 2];
    }

    pub fn words(&self) -> Words {
        self.words
    }

    /// The words for this picture. What has to be painted for it goes into the
    /// buffer first.
    pub fn show(
        &mut self,
        compass: Option<&Compass>,
        size: [u32; 2],
        mut write: impl FnMut(usize, &[[u8; 4]]) -> Result<()>,
    ) -> Result<()> {
        self.words = Words::default();
        let Some(compass) = compass.filter(|it| it.share > 0.) else {
            return Ok(());
        };
        let Some(font) = face() else { return Ok(()) };
        if size[0] < 640 || size[1] < 360 {
            return Ok(());
        }
        // A very high picture gets no more than fits into the buffer.
        let unit = (size[1] as f32 / TALL).min(2.);
        let degree = DEGREE * unit;
        let ringed = [(360. * degree).round() as usize, (RING * unit) as usize];
        let side = (CELL * unit) as usize;
        let seals = FIRST + ringed[0] * ringed[1];
        let named = seals + SIGNS * side * side;
        if self.size != size {
            write(FIRST, &ring(font, unit).packed().collect::<Vec<_>>())?;
            (self.size, self.name) = (size, String::new());
            self.seals = [None; SIGNS];
        }
        for (n, it) in compass.signs.iter().take(SIGNS).enumerate() {
            let own = Some(it.seal);
            if self.seals[n] != own {
                let sheet = seal(unit, it.seal, true);
                write(seals + n * side * side, &sheet.packed().collect::<Vec<_>>())?;
                self.seals[n] = own;
            }
        }
        let top = (TOP * unit) as u32;
        let stands = stands(compass, degree, side as f32);
        let mut signs = [Vec4::ZERO; SIGNS];
        for (i, [x, strong]) in stands.iter().enumerate() {
            signs[i] = Vec4::new(*x, i as f32, 0., *strong);
        }
        // The one that he looks at says what it is, and the one that he follows
        // does so wherever he looks.
        let near = compass.signs.iter().take(SIGNS).min_by(|a, b| {
            let far = |it: &Sign| turn(compass.heading, it.bearing).abs();
            far(a).total_cmp(&far(b))
        });
        let near = near.filter(|it| turn(compass.heading, it.bearing).abs() < NAMED);
        let near = near.or_else(|| compass.signs.iter().take(SIGNS).find(|it| it.seal.focus));
        let [w, h] = NAME.map(|it| (it as f32 * unit) as usize);
        let mut name = UVec4::ZERO;
        if let Some(it) = near {
            if self.name != it.name {
                let mut sheet = Sheet::new(w, h);
                let letter = (22. * unit).min(
                    22. * unit * w as f32 / { length(font, &it.name, 22. * unit) + 24. * unit },
                );
                let feet = Vec2::new(0.5 * w as f32, 0.68 * h as f32);
                sheet.letters(font, &it.name, letter, feet, PALE);
                write(named, &sheet.packed().collect::<Vec<_>>())?;
                self.name.clone_from(&it.name);
            }
            let row = top + ringed[1] as u32 + side as u32;
            name = UVec4::new(named as u32, w as u32, h as u32, row);
        }
        self.words = Words {
            ring: UVec4::new(FIRST as u32, ringed[0] as u32, ringed[1] as u32, top),
            turned: Vec4::new(
                compass.heading.rem_euclid(360.) * ringed[0] as f32 / 360.,
                SEEN * degree,
                side as f32,
                compass.share.min(1.),
            ),
            signs,
            name,
        };
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sign(kind: Kind, bearing: f32) -> Sign {
        Sign {
            seal: Seal::of(kind),
            bearing,
            name: format!("{kind:?}"),
        }
    }

    #[test]
    fn a_sign_goes_to_the_side_on_which_the_thing_lies() {
        assert_eq!(turn(350., 10.), 20.);
        assert_eq!(turn(10., 350.), -20.);
        assert_eq!(turn(0., 180.).abs(), 180.);
        let mut compass = Compass {
            heading: 350.,
            signs: vec![sign(Kind::Story, 10.), sign(Kind::Home, 300.)],
            share: 1.,
        };
        let at = stands(&compass, 6., 36.);
        assert!((at[0][0] - 120.).abs() < 0.01 && (at[1][0] + 300.).abs() < 0.01);
        assert!(at.iter().all(|it| it[1] == 1.));
        // Behind him it waits at the edge, on the shorter way round.
        compass.signs = vec![sign(Kind::Law, 190.)];
        let [x, strong] = stands(&compass, 6., 36.)[0];
        assert!(x < -300. && strong == ASIDE);
    }

    #[test]
    fn the_one_that_he_follows_is_stronger_than_the_others() {
        let mut compass = Compass {
            heading: 0.,
            signs: vec![sign(Kind::Story, 40.), sign(Kind::Favour, 1.)],
            share: 1.,
        };
        compass.signs[0].seal.focus = true;
        let at = stands(&compass, 6., 46.);
        assert!(at[0][1] == 1. && at[1][1] == BEFORE);
    }

    #[test]
    fn signs_in_one_direction_stand_side_by_side() {
        let compass = Compass {
            heading: 0.,
            signs: Kind::ALL.map(|kind| sign(kind, 1.)).to_vec(),
            share: 1.,
        };
        let mut at: Vec<_> = (stands(&compass, 6., 36.).iter()).map(|it| it[0]).collect();
        at.sort_by(f32::total_cmp);
        assert!(at.windows(2).all(|it| it[1] - it[0] > 20.), "{at:?}");
        assert!(at.iter().all(|x| x.abs() < SEEN * 6.));
    }

    #[test]
    fn it_finds_room_behind_the_text_in_every_size() {
        for size in [[1280, 720], [2560, 1440], [3840, 2160], [7680, 4320]] {
            let mut painted = Painted::default();
            let mut most = 0;
            let mut writes = 0;
            let compass = Compass {
                heading: 90.,
                signs: vec![sign(Kind::Story, 91.); SIGNS],
                share: 1.,
            };
            for _ in 0..2 {
                painted
                    .show(Some(&compass), size, |from, all| {
                        assert!(from >= FIRST);
                        most = most.max(from + all.len());
                        writes += 1;
                        Ok(())
                    })
                    .unwrap();
            }
            if face().is_none() {
                return;
            }
            assert!(most as u64 * 4 <= BYTES, "{size:?} needs {most} words");
            // Nothing is painted twice.
            assert_eq!(writes, 2 + SIGNS);
            // The next stage is another seal and nothing else.
            let mut next = compass.clone();
            next.signs[0].seal.number = Some(3);
            let mut fresh = vec![];
            let keeps = |from, all: &[[u8; 4]]| {
                fresh.push((from, all.to_vec()));
                Ok(())
            };
            painted.show(Some(&next), size, keeps).unwrap();
            assert_eq!(fresh.len(), 1);
            let unit = (size[1] as f32 / TALL).min(2.);
            let letter = seal(unit, Seal::of(Kind::Story), true);
            assert_ne!(fresh[0].1, letter.packed().collect::<Vec<_>>());
            assert!(painted.words().ring.y > 0 && painted.words().name.y > 0);
            painted.show(None, size, |_, _| unreachable!()).unwrap();
            assert_eq!(painted.words(), Words::default());
        }
    }
}
