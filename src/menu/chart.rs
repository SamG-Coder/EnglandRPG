//! The map that he carries, some skins on which somebody has drawn the country
//! round York, the road to the north and the land at Loch Ness (tools/map). It lies over the picture
//! with a mark for the place where he is and one for whatever waits for him.
use super::{
    Action,
    scale::{Picture, Size, packed, scaled},
};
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
const HINTS: [&str; 2] = ["M   Close", "Space   Next map"];
/// The same for the pad, by the keys that its buttons stand for.
const PAD_HINTS: [&str; 2] = ["N   Close", "L   Next map"];
/// Between the two of them, against the height of the letters.
const APART: f32 = 2.4;
/// How large a seal is, and how large if he points at it.
const SEALS: [f32; 2] = [1.12, 1.55];
/// So near to the middle of a mark he points at it.
const NEAR: f32 = 27.;
const RED: [f32; 3] = [0.69, 0.13, 0.08];
const INK: [f32; 3] = [0.16, 0.10, 0.06];
const PALE: [f32; 3] = [1., 0.957, 0.864];
const GOLD: [f32; 3] = [0.965, 0.745, 0.330];

/// One of them, on the skin in shares of its sides.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Mark {
    /// Nothing for himself. The same seal as on the compass.
    pub kind: Option<goals::Seal>,
    at: [u16; 2],
    /// Where he looks, in degrees from the top to the right.
    turn: u16,
    name: &'static str,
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
        kind: Option<goals::Seal>,
        place: Place,
        at: Vec2,
        looks: Option<Vec2>,
        name: &'static str,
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
        let mark = Self {
            kind,
            at,
            turn,
            name,
        };
        Some((sheet as u8, mark))
    }
}

impl Chart {
    /// Whether anybody has drawn this place. Of Spain he has no map.
    pub fn shows(place: Place) -> bool {
        SKINS.iter().any(|it| it.places.contains_key(&place))
    }

    /// He is at this point of a place and looks this way. The others are what
    /// waits for him, each in its own place.
    pub fn new(
        him: (Place, Vec2, Vec2),
        waits: impl IntoIterator<Item = (goals::Seal, Place, Vec2, &'static str)>,
    ) -> Self {
        let (place, at, looks) = him;
        let own = Mark::new(None, place, at, Some(looks), "You are here");
        let rest = (waits.into_iter())
            .filter_map(|(seal, place, at, name)| Mark::new(Some(seal), place, at, None, name));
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

    /// The mark to which this point of the picture is nearest, or one of the
    /// lines at the foot of the map.
    pub fn under(self, output: [u32; 2], point: [u32; 2]) -> Option<Action> {
        let plan = Plan::new(self.sheet, output);
        let p = Vec2::from(point.map(|v| v as f32 + 0.5)) - Vec2::from(plan.corner);
        let far = |mark: &Mark| plan.at(mark).distance(p);
        let marks = self.marks.iter().enumerate();
        let near = marks
            .filter_map(|(i, it)| it.as_ref().map(|(on, mark)| (i, *on, far(mark))))
            .filter(|(_, on, far)| *on == self.sheet && *far < NEAR * plan.unit)
            .min_by(|a, b| a.2.total_cmp(&b.2));
        if let Some((i, ..)) = near {
            return Some(Action::Look(i as u8));
        }
        let at = plan.hints(face()?).into_iter().position(|hint| {
            let [from, to] = hint.across;
            (from..to).contains(&p.x) && (plan.size[1] as f32..plan.high() as f32).contains(&p.y)
        })?;
        Some([Action::Back, Action::Turn][at])
    }
}

/// For a try, which points by names.
impl Chart {
    pub(super) fn named(self, label: &str) -> Option<Action> {
        let lines = HINTS.iter().position(|hint| hint.ends_with(label));
        if let Some(i) = lines {
            return Some([Action::Back, Action::Turn][i]);
        }
        let own = |it: &Option<(u8, Mark)>| {
            it.is_some_and(|(on, mark)| on == self.sheet && mark.name == label)
        };
        let i = self.marks.iter().position(own)?;
        Some(Action::Look(i as u8))
    }

    pub(super) fn center(self, size: [u32; 2], action: Action) -> [u32; 2] {
        let plan = Plan::new(self.sheet, size);
        let low = plan.size[1] as f32 + 0.5 * plan.foot as f32;
        let line = |i: usize| {
            let hints = face().map(|font| plan.hints(font));
            hints.map(|it| Vec2::new(0.5 * (it[i].across[0] + it[i].across[1]), low))
        };
        let at = match action {
            Action::Look(i) => self.marks[usize::from(i)].map(|(_, mark)| plan.at(&mark)),
            Action::Turn => line(1),
            _ => line(0),
        };
        let at = at.unwrap_or_default() + Vec2::from(plan.corner);
        at.to_array().map(|v| v as u32)
    }
}

/// How the map lies in a picture.
struct Plan {
    unit: f32,
    /// The skin, without the line below it.
    size: Size,
    foot: usize,
    corner: [f32; 2],
}

/// One of the lines at the foot, with its ink.
struct Hint {
    across: [f32; 2],
    cells: Vec<(i32, i32, f32)>,
}

impl Plan {
    fn new(sheet: u8, [w, h]: [u32; 2]) -> Self {
        let unit = (h as f32 / 1440.).min(w as f32 / 2000.);
        let foot = (FOOT * unit) as usize;
        let own = Vec2::from(SKINS[usize::from(sheet)].size);
        let room = Vec2::new(w as f32 * FILLS[0], h as f32 * FILLS[1] - foot as f32);
        let scale = (room / own).min_element().min(LARGER);
        let size @ [sw, sh] = (own * scale).round().to_array().map(|v| v.max(1.) as usize);
        let corner = [
            (w as usize - sw) / 2,
            (h as usize).saturating_sub(sh + foot) / 2,
        ];
        Self {
            unit,
            size,
            foot,
            corner: corner.map(|v| v as f32),
        }
    }

    fn high(&self) -> usize {
        self.size[1] + self.foot
    }

    fn at(&self, mark: &Mark) -> Vec2 {
        let size = Vec2::from(self.size.map(|v| v as f32));
        Vec2::from(mark.at.map(|v| f32::from(v) / FINE)) * size
    }

    /// They end at the right edge of the skin.
    fn hints(&self, font: &fontdue::Font) -> [Hint; 2] {
        let hints = if crate::pad::hints() {
            PAD_HINTS
        } else {
            HINTS
        };
        let size = 28. * self.unit;
        let apart = (APART * size) as i32;
        let mut wide = 0;
        let mut all = hints.map(|hint| {
            let (from, mut cells) = (wide, vec![]);
            crate::legend::prompt(font, hint, size, |x, y, ink, _| {
                wide = wide.max(from + x);
                cells.push((from + x, y, ink));
            });
            let across = [from as f32, wide as f32];
            wide += apart;
            Hint { across, cells }
        });
        let left = self.size[0] as i32 - wide;
        for hint in &mut all {
            let more = 0.3 * apart as f32;
            let [from, to] = hint.across.map(|x| x + left as f32);
            hint.across = [from - more, to + more];
            hint.cells.iter_mut().for_each(|cell| cell.0 += left);
        }
        all
    }
}

/// The skin in this size. It is kept while he looks at it.
fn skin(sheet: usize, size: Size) -> Result<Vec<[u8; 4]>> {
    use std::sync::Mutex;
    type Kept = Option<((usize, Size), Vec<[u8; 4]>)>;
    static KEPT: Mutex<Kept> = Mutex::new(None);
    let mut kept = KEPT.lock().unwrap_or_else(|e| e.into_inner());
    if let Some((_, pixels)) = kept.as_ref().filter(|(what, _)| *what == (sheet, size)) {
        return Ok(pixels.clone());
    }
    let skin = Picture::read(PICTURES[sheet])?;
    let cells = scaled(skin.size, size, |x, y| skin.at(x, y));
    let pixels: Vec<_> = cells.into_iter().map(packed).collect();
    *kept = Some(((sheet, size), pixels.clone()));
    Ok(pixels)
}

/// One of the skins as it is, no larger than this, for whoever waits.
pub(super) fn bare(sheet: usize, [wide, high]: [f32; 2]) -> Result<(Vec<[u8; 4]>, [u32; 2])> {
    let own = Vec2::from(SKINS[sheet].size);
    let scale = (Vec2::new(wide, high) / own).min_element().min(LARGER);
    let size = (own * scale).round().to_array().map(|v| v.max(1.) as usize);
    Ok((skin(sheet, size)?, size.map(|n| n as u32)))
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

/// The name of a mark on a strip of skin beside it, with a red edge.
fn label(name: &str, at: Vec2, unit: f32, [sw, sh]: Size, put: &mut impl FnMut(i32, i32, Vec4)) {
    if name.is_empty() {
        return;
    }
    let high = 30. * unit;
    let (words, feet) = compass::words(name, high, INK);
    let (wide, tall) = (words.w as f32 + 22. * unit, 2.2 * high);
    // To the right of it, or to the left where the skin ends.
    let far = 32. * unit;
    let right = at.x + far + wide < sw as f32;
    let x = if right { at.x + far } else { at.x - far - wide };
    let y = (at.y - 0.5 * tall).clamp(0., (sh as f32 - tall).max(0.));
    let corner = Vec2::new(x, y).round();
    let size = Vec2::new(wide, tall).round();
    let edge = (2. * unit).max(1.);
    for v in 0..size.y as i32 {
        for u in 0..size.x as i32 {
            let p = Vec2::new(u as f32, v as f32) + 0.5;
            let to_edge = p.min(size - p).min_element();
            let [r, g, b] = if to_edge < edge {
                RED
            } else {
                [0.955, 0.905, 0.790]
            };
            let share = if to_edge < edge { 0.85 } else { 0.94 };
            put(
                corner.x as i32 + u,
                corner.y as i32 + v,
                Vec4::new(r, g, b, 1.) * share,
            );
        }
    }
    let from = corner + Vec2::new(11. * unit, 1.62 * high - feet as f32).round();
    for (i, cell) in words.cells.iter().enumerate() {
        let [u, v] = [i % words.w, i / words.w].map(|v| v as i32);
        put(from.x as i32 + u, from.y as i32 + v, *cell);
    }
}

pub(super) fn raster(
    chart: Chart,
    hover: Option<Action>,
    output: [u32; 2],
) -> Result<(Vec<[u8; 4]>, UVec4)> {
    let plan = Plan::new(chart.sheet, output);
    let Plan {
        unit,
        size: [sw, sh],
        foot,
        ..
    } = plan;
    let mut pixels = skin(usize::from(chart.sheet), plan.size)?;
    pixels.resize(sw * (sh + foot), [0; 4]);
    let mut put = |x: i32, y: i32, over: Vec4| {
        if over.w > 0. && (0..sw as i32).contains(&x) && (0..(sh + foot) as i32).contains(&y) {
            lay(&mut pixels[y as usize * sw + x as usize], over);
        }
    };
    let font = face().context("a map requires a system typeface")?;
    // His own mark comes after the others, so that nothing hides it, and last
    // of all the one at which he points.
    let marks = || chart.marks.iter().enumerate().rev();
    let shown = |i: usize| hover == Some(Action::Look(i as u8));
    let order = marks()
        .filter(|(i, _)| !shown(*i))
        .chain(marks().filter(|(i, _)| shown(*i)));
    let here = order.filter_map(|(i, it)| Some((i, it.as_ref()?)));
    for (i, (_, mark)) in here.filter(|(_, (on, _))| *on == chart.sheet) {
        let at = plan.at(mark);
        let over = shown(i);
        if over {
            label(mark.name, at, unit, [sw, sh], &mut put);
        }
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
        let seal = compass::seal(SEALS[usize::from(over)] * unit, kind, false);
        let corner = (at - 0.5 * seal.w as f32).round();
        for (i, cell) in seal.cells.iter().enumerate() {
            let [x, y] = [i % seal.w, i / seal.w].map(|v| v as i32);
            put(corner.x as i32 + x, corner.y as i32 + y, *cell);
        }
    }
    // What the colours mean stands on the left below it.
    let row = sh as f32 + 0.62 * foot as f32;
    let mut at = 0.01 * sw as f32;
    for kind in goals::Kind::ALL {
        let (small, high) = (0.72 * unit, 20. * unit);
        let dot = compass::colour(small, kind);
        let corner = Vec2::new(at, row - 0.34 * high - 0.5 * dot.h as f32).round();
        for (i, cell) in dot.cells.iter().enumerate() {
            let [x, y] = [i % dot.w, i / dot.w].map(|v| v as i32);
            put(corner.x as i32 + x, corner.y as i32 + y, *cell);
        }
        at += dot.w as f32 + 3. * unit;
        let (name, feet) = compass::words(kind.name(), high, compass::SKIN);
        for (i, cell) in name.cells.iter().enumerate() {
            let [x, y] = [i % name.w, i / name.w].map(|v| v as i32);
            put(at as i32 + x, row as i32 - feet + y, *cell);
        }
        at += name.w as f32 + 20. * unit;
    }
    let line = sh as i32 + (0.58 * foot as f32) as i32;
    for (hint, action) in (plan.hints(font).into_iter()).zip([Action::Back, Action::Turn]) {
        let over = hover == Some(action);
        let [r, g, b] = if over { GOLD } else { PALE };
        for (x, y, ink) in hint.cells {
            put(x, line + y, Vec4::new(r, g, b, 1.) * ink);
        }
        if over {
            let [from, to] = hint.across.map(|x| x as i32);
            let thick = (2. * unit).max(1.) as i32;
            let below = (sh + foot) as i32 - thick;
            for (x, y) in (from..to).flat_map(|x| (0..thick).map(move |y| (x, below + y))) {
                put(x, y, Vec4::new(r, g, b, 1.) * 0.9);
            }
        }
    }
    let [x, y] = plan.corner.map(|v| v as u32);
    let place = x | (y << 16);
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
            assert_eq!(Chart::shows(place), place != Place::Camp, "{place:?}");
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

    /// Wherever he is, a mark stays where its own place lies.
    #[test]
    fn the_marks_keep_their_place_when_he_goes_to_another_one() {
        let waits = [
            (
                goals::Seal::of(goals::Kind::Story),
                Place::York,
                Vec2::ZERO,
                "The first",
            ),
            (
                goals::Seal::of(goals::Kind::Home),
                Place::Wharram,
                Vec2::ZERO,
                "The second",
            ),
        ];
        let marks = |place| Chart::new((place, Vec2::ZERO, Vec2::Y), waits).marks;
        let first = marks(Place::Wharram);
        for place in Place::ALL.into_iter().filter(|it| Chart::shows(*it)) {
            let all = marks(place);
            assert!(all[0].unwrap().1.kind.is_none(), "his own comes first");
            assert_eq!(all[1..], first[1..], "seen from {place:?}");
        }
        assert_ne!(first[1].unwrap().1.at, first[2].unwrap().1.at);
    }

    #[test]
    fn a_skin_fits_into_every_picture() {
        let him = (Place::Wharram, Vec2::ZERO, Vec2::Y);
        let story = goals::Seal::of(goals::Kind::Story);
        let waits = [(story, Place::York, Vec2::ZERO, "To the sheriff")];
        let chart = Chart::new(him, waits);
        for size in [[1280, 720], [2560, 1440], [3440, 1440]] {
            for chart in [chart, chart.turned(), chart.turned().turned()] {
                let (pixels, rect) = raster(chart, None, size).unwrap();
                assert_eq!(pixels.len(), (rect.x * rect.y) as usize);
                let [x, y] = [rect.z & 0xffff, rect.z >> 16];
                assert!(x + rect.x <= size[0] && y + rect.y <= size[1]);
                assert!(pixels.len() as u64 * 4 <= crate::legend::bytes(size));
                let covered = pixels.iter().filter(|p| p[3] > 250).count();
                assert!(covered * 2 > pixels.len());
            }
        }
    }

    /// Each mark and each line at the foot is found where it is drawn, and is
    /// drawn in another way while he points at it.
    #[test]
    fn the_map_answers_the_pointer() {
        let size = [2560, 1440];
        let him = (Place::Wharram, Vec2::ZERO, Vec2::Y);
        let story = goals::Seal::of(goals::Kind::Story);
        let chart = Chart::new(him, [(story, Place::York, Vec2::ZERO, "To the sheriff")]);
        let plain = raster(chart, None, size).unwrap().0;
        for name in ["You are here", "To the sheriff", "Close", "Next map"] {
            let action = chart.named(name).unwrap();
            let at = chart.center(size, action);
            assert_eq!(chart.under(size, at), Some(action), "{name}");
            let lit = raster(chart, Some(action), size).unwrap().0;
            let other = plain.iter().zip(&lit).filter(|(a, b)| a != b).count();
            assert!(other > 300, "{action:?} changes only {other} pixels");
        }
        assert_eq!(chart.under(size, [3, 3]), None);
    }
}
