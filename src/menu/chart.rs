//! The map that he carries, some skins on which somebody has drawn the country
//! round York, the road to the north and the land at Loch Ness (tools/map). It lies over the picture
//! with a mark for the place where he is and one for whatever waits for him.
use crate::{
    legend::{compass, face},
    parish::{Place, goals},
};
use anyhow::{Context, Result};
use glam::{UVec4, Vec2, Vec4};
use serde::Deserialize;
use std::{collections::BTreeMap, sync::LazyLock};

/// Marks that find room on it, with his own one before the others.
pub const MARKS: usize = 9;
/// So much of the picture it fills, and never more pixels than it has times
/// this.
const FILLS: [f32; 2] = [0.93, 0.89];
const LARGER: f32 = 1.35;
/// The line below it, in a picture that is 1440 pixels high.
const FOOT: f32 = 52.;
/// One share of the length of a side, for a place on the skin.
const FINE: f32 = 65535.;
const HINT: &str = "M   Close          Space   Next map";
const PAD_HINT: &str = "B   Close          RB   Next map";
const RED: [f32; 3] = [0.69, 0.13, 0.08];
const INK: [f32; 3] = [0.16, 0.10, 0.06];

/// One of them, on the skin in shares of its sides.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Mark {
    /// Nothing for himself.
    pub kind: Option<goals::Kind>,
    at: [u16; 2],
    /// Where he looks, in degrees from the top to the right.
    turn: u16,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Chart {
    pub sheet: u8,
    /// The skin on which each one stands, too.
    marks: [Option<(u8, Mark)>; MARKS],
}

/// How a place of the game lies on the skin: points at even distances in its
/// own metres, from the south west to the east and then to the north.
#[derive(Debug, Deserialize)]
struct Grid {
    lower: [f32; 2],
    step: [f32; 2],
    count: [usize; 2],
    points: Vec<[f32; 2]>,
}

#[derive(Debug, Deserialize)]
struct Skin {
    size: [f32; 2],
    places: BTreeMap<Place, Grid>,
}

macro_rules! skins {
    ($($name:literal),* $(,)?) => {
        const PICTURES: &[&[u8]] =
            &[$(include_bytes!(concat!("../../assets/map/", $name, ".png"))),*];
        /// A place that lies on several of them is shown on the first one.
        static SKINS: LazyLock<Vec<Skin>> = LazyLock::new(|| {
            [$(include_str!(concat!("../../assets/map/", $name, ".json"))),*]
                .into_iter()
                .map(|text| serde_json::from_str(text).expect("the map"))
                .collect()
        });
    };
}
skins!["country", "glen", "north"];

impl Grid {
    /// A point outside lies where the nearest one inside does.
    fn at(&self, p: Vec2) -> Vec2 {
        let [nx, ny] = self.count;
        let most = Vec2::new(nx as f32 - 1., ny as f32 - 1.);
        let q = (p - Vec2::from(self.lower)) / Vec2::from(self.step);
        let q = q.clamp(Vec2::ZERO, most);
        let [i, j] = [(q.x as usize).min(nx - 2), (q.y as usize).min(ny - 2)];
        let f = q - Vec2::new(i as f32, j as f32);
        let point = |i: usize, j: usize| Vec2::from(self.points[j * nx + i]);
        let low = point(i, j).lerp(point(i + 1, j), f.x);
        let high = point(i, j + 1).lerp(point(i + 1, j + 1), f.x);
        low.lerp(high, f.y)
    }
}

impl Mark {
    /// Where somebody or something lies, and the skin on which that is.
    fn new(
        kind: Option<goals::Kind>,
        place: Place,
        at: Vec2,
        looks: Option<Vec2>,
    ) -> Option<(u8, Self)> {
        let (sheet, skin) =
            (SKINS.iter().enumerate()).find(|(_, it)| it.places.contains_key(&place))?;
        let grid = &skin.places[&place];
        let here = grid.at(at);
        let turn = looks.map_or(0., |way| {
            let way = grid.at(at + 40. * way) - here;
            way.x.atan2(-way.y).to_degrees().rem_euclid(360.)
        });
        let share = here / Vec2::from(skin.size);
        let at = share.to_array().map(|v| (v.clamp(0., 1.) * FINE) as u16);
        let turn = turn as u16;
        Some((sheet as u8, Self { kind, at, turn }))
    }
}

impl Chart {
    /// He is at this point of a place and looks this way. The others are what
    /// waits for him, each in its own place.
    pub fn new(
        him: (Place, Vec2, Vec2),
        waits: impl IntoIterator<Item = (goals::Kind, Place, Vec2)>,
    ) -> Self {
        let (place, at, looks) = him;
        let own = Mark::new(None, place, at, Some(looks));
        let rest = (waits.into_iter())
            .filter_map(|(kind, place, at)| Mark::new(Some(kind), place, at, None));
        let mut marks = [None; MARKS];
        for (slot, mark) in marks.iter_mut().zip(own.into_iter().chain(rest)) {
            *slot = Some(mark);
        }
        Self {
            sheet: own.map_or(0, |(sheet, _)| sheet),
            marks,
        }
    }

    /// He turns to the next skin.
    pub fn turned(self) -> Self {
        Self {
            sheet: (self.sheet + 1) % PICTURES.len() as u8,
            ..self
        }
    }
}

/// The skin in this size, each pixel the mean of what it covers. It is kept
/// while he looks at it.
fn skin(sheet: usize, [w, h]: [usize; 2]) -> Result<Vec<[u8; 4]>> {
    use std::sync::Mutex;
    type Kept = Option<((usize, [usize; 2]), Vec<[u8; 4]>)>;
    static KEPT: Mutex<Kept> = Mutex::new(None);
    let mut kept = KEPT.lock().unwrap_or_else(|e| e.into_inner());
    if let Some((_, pixels)) = kept.as_ref().filter(|(what, _)| *what == (sheet, [w, h])) {
        return Ok(pixels.clone());
    }
    let mut decoder = png::Decoder::new(std::io::Cursor::new(PICTURES[sheet]));
    decoder.set_transformations(png::Transformations::normalize_to_color8());
    let mut reader = decoder.read_info()?;
    let mut data = vec![0; reader.output_buffer_size().context("the map")?];
    let info = reader.next_frame(&mut data)?;
    anyhow::ensure!(info.color_type == png::ColorType::Rgba, "the map");
    let (iw, ih) = (info.width as usize, info.height as usize);
    // Along the rows first, then along the columns, with colour times share.
    let mut rows = vec![Vec4::ZERO; w * ih];
    for y in 0..ih {
        for x in 0..w {
            rows[y * w + x] = mean(x, w, iw, |i| {
                let at = 4 * (y * iw + i);
                let [r, g, b, a] = [0, 1, 2, 3].map(|c| f32::from(data[at + c]) / 255.);
                Vec4::new(r * a, g * a, b * a, a)
            });
        }
    }
    let mut pixels = Vec::with_capacity(w * h);
    for y in 0..h {
        for x in 0..w {
            pixels.push(packed(mean(y, h, ih, |i| rows[i * w + x])));
        }
    }
    *kept = Some(((sheet, [w, h]), pixels.clone()));
    Ok(pixels)
}

/// The mean of a line of `from` cells over one of its `to` equal parts, or
/// between two of them if there are more parts than cells.
fn mean(part: usize, to: usize, from: usize, cell: impl Fn(usize) -> Vec4) -> Vec4 {
    let step = from as f32 / to as f32;
    let middle = (part as f32 + 0.5) * step;
    let half = 0.5 * step.max(1.);
    let (low, high) = (middle - half, middle + half);
    let (mut sum, mut all) = (Vec4::ZERO, 0.);
    for i in low.floor().max(0.) as usize..(high.ceil() as usize).min(from) {
        let share = (high.min(i as f32 + 1.) - low.max(i as f32)).max(0.);
        sum += share * cell(i);
        all += share;
    }
    sum / all.max(1e-6)
}

fn packed(cell: Vec4) -> [u8; 4] {
    (cell * 255.).round().to_array().map(|v| v as u8)
}

fn lay(pixel: &mut [u8; 4], over: Vec4) {
    let below = Vec4::from(pixel.map(f32::from)) / 255.;
    *pixel = packed(over + below * (1. - over.w));
}

/// An arrow head in red ink that shows where he looks, with a ring round the
/// place where he is.
fn himself(unit: f32, turn: f32, d: Vec2) -> Vec4 {
    let (sin, cos) = turn.to_radians().sin_cos();
    // Along his way and to the right of it.
    let p = Vec2::new(d.x * cos + d.y * sin, d.x * sin - d.y * cos) / unit;
    let inside = |beyond: f32| (0.5 - beyond * unit).clamp(0., 1.);
    let head = (p.x.abs() * 0.93 + p.y * 0.42 - 7.4).max(-9. - p.y);
    // The notch at its back.
    let head = head.max(-(p.x.abs() * 0.55 + p.y + 5.5));
    let ring = (d.length() / unit - 21.).abs() - 1.3;
    let mut out = Vec4::ZERO;
    let mut paint = |ink: [f32; 3], share: f32| {
        out = Vec4::new(ink[0], ink[1], ink[2], 1.) * share + out * (1. - share);
    };
    paint(INK, inside(head - 1.8));
    paint(RED, inside(head).max(0.9 * inside(ring)));
    out
}

pub(super) fn raster(chart: Chart, [w, h]: [u32; 2]) -> Result<(Vec<[u8; 4]>, UVec4)> {
    let unit = (h as f32 / 1440.).min(w as f32 / 2000.);
    let foot = (FOOT * unit) as usize;
    let sheet = usize::from(chart.sheet);
    let own = Vec2::from(SKINS[sheet].size);
    let room = Vec2::new(w as f32 * FILLS[0], h as f32 * FILLS[1] - foot as f32);
    let scale = (room / own).min_element().min(LARGER);
    let [sw, sh] = (own * scale).round().to_array().map(|v| v.max(1.) as usize);
    let mut pixels = skin(sheet, [sw, sh])?;
    pixels.resize(sw * (sh + foot), [0; 4]);
    let mut put = |x: i32, y: i32, over: Vec4| {
        if over.w > 0. && (0..sw as i32).contains(&x) && (0..(sh + foot) as i32).contains(&y) {
            lay(&mut pixels[y as usize * sw + x as usize], over);
        }
    };
    let font = face().context("a map requires a system typeface")?;
    let here = |mark: &Mark| {
        Vec2::from(mark.at.map(|v| f32::from(v) / FINE)) * Vec2::new(sw as f32, sh as f32)
    };
    // His own mark comes last, so that nothing hides it.
    let marks = chart.marks.iter().flatten().rev();
    for (_, mark) in marks.filter(|(on, _)| *on == chart.sheet) {
        let at = here(mark);
        let Some(kind) = mark.kind else {
            let far = (24. * unit).ceil() as i32;
            for y in -far..=far {
                for x in -far..=far {
                    let p = at.floor() + Vec2::new(x as f32, y as f32);
                    let over = himself(unit, f32::from(mark.turn), p + 0.5 - at);
                    put(p.x as i32, p.y as i32, over);
                }
            }
            continue;
        };
        let seal = compass::seal(font, unit, kind);
        let corner = (at - 0.5 * seal.w as f32).round();
        for (i, cell) in seal.cells.iter().enumerate() {
            let [x, y] = [i % seal.w, i / seal.w].map(|v| v as i32);
            put(corner.x as i32 + x, corner.y as i32 + y, *cell);
        }
    }
    let hint = if crate::pad::hints() { PAD_HINT } else { HINT };
    let mut line = compass::Sheet::new(sw, foot);
    let feet = Vec2::new(0.5 * sw as f32, 0.72 * foot as f32);
    line.letters(font, hint, 25. * unit, feet, [1., 0.957, 0.864]);
    for (i, cell) in line.cells.iter().enumerate() {
        put((i % sw) as i32, (sh + i / sw) as i32, *cell);
    }
    let [x, y] = [
        (w as usize - sw) / 2,
        (h as usize).saturating_sub(sh + foot) / 2,
    ];
    let place = x as u32 | ((y as u32) << 16);
    let what = crate::legend::PAGE | crate::legend::SKIN;
    Ok((
        pixels,
        UVec4::new(sw as u32, (sh + foot) as u32, place, what),
    ))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::Rounds;

    #[test]
    fn a_point_between_four_others_lies_between_them_on_the_skin() {
        let grid = Grid {
            lower: [-10., 0.],
            step: [10., 20.],
            count: [3, 2],
            points: vec![
                [0., 100.],
                [50., 100.],
                [90., 95.],
                [0., 20.],
                [50., 20.],
                [90., 10.],
            ],
        };
        assert_eq!(grid.at(Vec2::new(0., 10.)), Vec2::new(50., 60.));
        assert_eq!(grid.at(Vec2::new(-5., 0.)), Vec2::new(25., 100.));
        // Whoever has left the drawn land stands at its edge.
        assert_eq!(grid.at(Vec2::new(900., -40.)), Vec2::new(90., 95.));
    }

    #[test]
    fn every_place_lies_on_one_of_the_skins() {
        for place in Place::ALL {
            let on = SKINS.iter().filter(|it| it.places.contains_key(&place));
            assert!(on.count() > 0, "{place:?} is on no map");
        }
        for skin in SKINS.iter() {
            for (place, grid) in &skin.places {
                let [nx, ny] = grid.count;
                assert!(
                    nx > 1 && ny > 1 && grid.points.len() == nx * ny,
                    "{place:?}"
                );
                // The net may reach beyond the skin, but nobody goes there.
                let size = Vec2::from(skin.size);
                for spot in &Rounds::at(*place).places {
                    let at = grid.at(spot.at);
                    let on = at.cmpgt(Vec2::ZERO).all() && at.cmplt(size).all();
                    assert!(on, "{} in {place:?} lies beside the map", spot.id);
                }
            }
        }
    }

    #[test]
    fn his_mark_goes_east_when_he_does() {
        let at = |x: f32| {
            let him = (Place::York, Vec2::new(x, 0.), Vec2::X);
            Chart::new(him, None).marks[0].unwrap()
        };
        let ((sheet, west), (_, east)) = (at(-100.), at(100.));
        assert_eq!(sheet, 0);
        assert!(east.at[0] > west.at[0]);
        assert!((45..135).contains(&west.turn), "{west:?}");
    }

    #[test]
    fn a_skin_fits_into_every_picture() {
        let him = (Place::Wharram, Vec2::ZERO, Vec2::Y);
        let waits = [(goals::Kind::Story, Place::York, Vec2::ZERO)];
        let chart = Chart::new(him, waits);
        for size in [[1280, 720], [2560, 1440], [3440, 1440]] {
            for chart in [chart, chart.turned(), chart.turned().turned()] {
                let (pixels, rect) = raster(chart, size).unwrap();
                assert_eq!(pixels.len(), (rect.x * rect.y) as usize);
                let [x, y] = [rect.z & 0xffff, rect.z >> 16];
                assert!(x + rect.x <= size[0] && y + rect.y <= size[1]);
                assert!(pixels.len() as u64 * 4 <= crate::legend::bytes(size));
                let covered = pixels.iter().filter(|p| p[3] > 250).count();
                assert!(covered * 2 > pixels.len());
            }
        }
    }
}
