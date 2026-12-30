//! A strip at the top of the picture with the points of the compass, and a sign
//! for each thing that waits for him somewhere. The colour and the letter say
//! what it is (`parish::goals`). The ring is painted once for each size of the
//! picture and only turns afterwards, see `compassAt` in legend.glsl.
use super::{length, *};
use crate::parish::goals::Kind;

/// Signs that find room at once, as in frame.glsl.
pub const SIGNS: usize = 8;
/// The words of the buffer before these belong to the text below.
const FIRST: usize = WIDTH * HEIGHT;
/// All sizes are those in a picture that is 1440 pixels high.
const TALL: f32 = 1440.;
const DEGREE: f32 = 6.2;
const RING: f32 = 42.;
const CELL: f32 = 36.;
const TOP: f32 = 24.;
/// He sees so many degrees to each side of the middle.
const SEEN: f32 = 62.;
/// A sign so near the middle, in degrees, says its name.
const NAMED: f32 = 4.5;
/// How strong the sign of something is that lies farther round.
const ASIDE: f32 = 0.6;
const NAME: [usize; 2] = [900, 44];

const PALE: [f32; 3] = [1., 0.957, 0.864];
const GOLD: [f32; 3] = [0.895, 0.745, 0.464];
const DARK_INK: [f32; 3] = [0.075, 0.058, 0.040];

/// Something that waits for him somewhere.
#[derive(Clone, Debug, PartialEq)]
pub struct Sign {
    pub kind: Kind,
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

/// A round sign with its letter, as a seal of wax has one.
pub(crate) fn seal(font: &Font, unit: f32, kind: Kind) -> Sheet {
    let side = (CELL * unit) as usize;
    let mut sheet = Sheet::new(side, side);
    let middle = 0.5 * side as f32;
    let radius = 13.5 * unit;
    let wax = kind.colour();
    for y in 0..side {
        for x in 0..side {
            let d = Vec2::new(x as f32 + 0.5 - middle, y as f32 + 0.5 - middle);
            let r = d.length();
            let shade = 1. - ((r - radius) / (3.6 * unit)).clamp(0., 1.);
            sheet.paint(x as i32, y as i32, DARK_INK, 0.62 * shade * shade);
            // Light from above on a rim that stands up.
            let up = -d.y / radius.max(1.);
            let rim = inside((r - radius + 1.3 * unit).abs() - 0.9 * unit);
            let light = 1. + 0.10 * up + rim * (0.10 + 0.22 * up);
            let ink = wax.map(|c| (c * light).clamp(0., 1.));
            sheet.paint(x as i32, y as i32, ink, inside(r - radius));
        }
    }
    let size = 19. * unit;
    let mut letter = [0; 4];
    let row = kind.letter().encode_utf8(&mut letter);
    // Its feet, so that the height of a capital lies in the middle.
    let (metrics, _) = font.rasterize(kind.letter(), size);
    let feet = Vec2::new(middle, middle + 0.5 * metrics.height as f32);
    let ink = if kind.is_pale() { DARK_INK } else { PALE };
    if kind.is_pale() {
        // Dark letters need no shade.
        let left = (middle - 0.5 * metrics.advance_width).round() as i32 + metrics.xmin;
        let top = feet.y.round() as i32 - metrics.height as i32;
        let (_, mask) = font.rasterize(kind.letter(), size);
        for (i, byte) in mask.into_iter().enumerate() {
            let to = [i % metrics.width, i / metrics.width].map(|v| v as i32);
            sheet.paint(left + to[0], top + to[1], ink, f32::from(byte) / 255.);
        }
    } else {
        sheet.letters(font, row, size, feet, ink);
    }
    sheet
}

/// Where each sign stands, in pixels to the right of the middle, so that none
/// covers another one, and how strong it is.
fn stands(compass: &Compass, degree: f32, cell: f32) -> Vec<[f32; 2]> {
    let most = SEEN * degree - 0.5 * cell;
    let mut all: Vec<_> = compass
        .signs
        .iter()
        .take(SIGNS)
        .map(|it| {
            let x = turn(compass.heading, it.bearing) * degree;
            [
                x.clamp(-most, most),
                if x.abs() > most { ASIDE } else { 1. },
            ]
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
        let named = seals + Kind::ALL.len() * side * side;
        if self.size != size {
            let mut all: Vec<_> = ring(font, unit).packed().collect();
            for kind in Kind::ALL {
                all.extend(seal(font, unit, kind).packed());
            }
            write(FIRST, &all)?;
            (self.size, self.name) = (size, String::new());
        }
        let top = (TOP * unit) as u32;
        let stands = stands(compass, degree, side as f32);
        let mut signs = [Vec4::ZERO; SIGNS];
        for (i, ([x, strong], it)) in stands.iter().zip(&compass.signs).enumerate() {
            signs[i] = Vec4::new(*x, it.kind as u8 as f32, 0., *strong);
        }
        // The one that he looks at says what it is.
        let near = compass.signs.iter().take(SIGNS).min_by(|a, b| {
            let far = |it: &Sign| turn(compass.heading, it.bearing).abs();
            far(a).total_cmp(&far(b))
        });
        let near = near.filter(|it| turn(compass.heading, it.bearing).abs() < NAMED);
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
            kind,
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
                signs: vec![sign(Kind::Story, 91.)],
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
            assert_eq!(writes, 2);
            assert!(painted.words().ring.y > 0 && painted.words().name.y > 0);
            painted.show(None, size, |_, _| unreachable!()).unwrap();
            assert_eq!(painted.words(), Words::default());
        }
    }
}
