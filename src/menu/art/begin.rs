//! Where a new game can begin: the places stand beside each other as pictures
//! that the game itself has made, each with its person in it, and below them
//! the name of the place and one line. The one that he has before him is wider
//! and light, the others wait in the shade.
use super::{Align, Canvas, GOLD, PAPER, Rect, SOFT, title::View};
use anyhow::{Context, Result};
use std::{
    collections::HashMap,
    path::{Path, PathBuf},
    sync::{Arc, Mutex},
};

/// The one before him is so many times as wide as another one.
const WIDER: f32 = 1.55;
/// How much light the others keep.
const SHADE: f32 = 0.34;

struct Picture {
    size: [usize; 2],
    data: Vec<u8>,
}

/// Each picture is read once. One that cannot be read is dark.
fn picture(path: &Path) -> Option<Arc<Picture>> {
    static KEPT: Mutex<Option<HashMap<PathBuf, Option<Arc<Picture>>>>> = Mutex::new(None);
    let mut kept = KEPT.lock().unwrap_or_else(|e| e.into_inner());
    let kept = kept.get_or_insert_default();
    if let Some(it) = kept.get(path) {
        return it.clone();
    }
    let read = || -> Result<Picture> {
        let file = std::io::BufReader::new(std::fs::File::open(path)?);
        let mut decoder = png::Decoder::new(file);
        decoder.set_transformations(png::Transformations::normalize_to_color8());
        let mut reader = decoder.read_info()?;
        let mut data = vec![0; reader.output_buffer_size().context("too large")?];
        let info = reader.next_frame(&mut data)?;
        let each = match info.color_type {
            png::ColorType::Rgb => 3,
            png::ColorType::Rgba => 4,
            other => anyhow::bail!("{other:?} is no colour"),
        };
        let data = data
            .chunks_exact(each)
            .flat_map(|p| [p[0], p[1], p[2]])
            .collect();
        let size = [info.width, info.height].map(|n| n as usize);
        Ok(Picture { size, data })
    };
    let it = read()
        .inspect_err(|reason| eprintln!("{}: {reason:#}", path.display()))
        .ok()
        .map(Arc::new);
    kept.insert(path.to_owned(), it.clone());
    it
}

/// From where to where each of them goes across the window, in pixels.
pub(super) fn columns(count: usize, focus: usize, wide: u32) -> Vec<[u32; 2]> {
    let share = |i: usize| if i == focus { WIDER } else { 1. };
    let all: f32 = (0..count).map(share).sum();
    let mut from = 0.;
    (0..count)
        .map(|i| {
            let start = from;
            from += share(i) / all * wide as f32;
            [start.round() as u32, from.round() as u32]
        })
        .collect()
}

/// What lies behind the words.
pub(super) fn ground(view: &View, [w, h]: [u32; 2]) -> Vec<[u8; 4]> {
    let mut pixels = vec![[14, 17, 16, 255]; (w * h) as usize];
    let columns = columns(view.pictures.len(), view.focus, w);
    for (i, ([left, right], (path, middle))) in columns.into_iter().zip(&view.pictures).enumerate()
    {
        let Some(it) = picture(path) else { continue };
        let light = if i == view.focus { 1. } else { SHADE };
        let [iw, ih] = it.size;
        // As high as the window, and round the person as far as the column
        // goes. Where a picture ends it is drawn larger.
        let across = (right - left).max(1) as f32;
        let step = (ih as f32 / h as f32).min(iw as f32 / across);
        let x0 = (middle * iw as f32 - 0.5 * across * step).clamp(0., iw as f32 - across * step);
        let y0 = 0.5 * (ih as f32 - h as f32 * step);
        let at = |x: usize, y: usize, k: usize| f32::from(it.data[3 * (y * iw + x) + k]);
        for y in 0..h {
            let v = (y0 + (y as f32 + 0.5) * step - 0.5).clamp(0., (ih - 1) as f32);
            let (row, fy) = (v as usize, v.fract());
            let below = (row + 1).min(ih - 1);
            // Darker towards the foot, where the words stand.
            let down = y as f32 / h as f32;
            let dark = light * (1. - 0.78 * ((down - 0.55) / 0.45).clamp(0., 1.).powf(1.4));
            for x in left..right {
                let u = (x0 + ((x - left) as f32 + 0.5) * step - 0.5).clamp(0., (iw - 1) as f32);
                let (col, fx) = (u as usize, u.fract());
                let next = (col + 1).min(iw - 1);
                let mix = |k| {
                    let top = at(col, row, k) * (1. - fx) + at(next, row, k) * fx;
                    let low = at(col, below, k) * (1. - fx) + at(next, below, k) * fx;
                    ((top * (1. - fy) + low * fy) * dark) as u8
                };
                pixels[(y * w + x) as usize] = [mix(0), mix(1), mix(2), 255];
            }
        }
    }
    pixels
}

/// The names, the lines and the edges between two pictures.
pub(super) fn words(view: &View, it: &mut Canvas, [w, h]: [u32; 2]) {
    let scale = it.area.scale;
    let tall = (h as f32 / scale) as i32;
    let columns = columns(view.pictures.len(), view.focus, w);
    for (i, (column, line)) in columns.iter().zip(&view.lines).enumerate() {
        let [left, right] = column.map(|x| (x as f32 / scale) as i32);
        let hot = i == view.focus;
        if i > 0 {
            it.fill(Rect(left - 1, 0, 2, tall), [8, 9, 8], 0.9);
        }
        let inside = left + 34;
        let y = tall - 186;
        let size = if hot { 46. } else { 30. };
        it.heading(&line.label, inside, y, size, if hot { PAPER } else { SOFT });
        if !hot {
            continue;
        }
        it.rule(inside, y + 42, right - 46);
        it.diamond((right - 40) as f32, (y + 42) as f32, 4., GOLD);
        let wide = (right - left - 80) as f32;
        for (k, row) in it.lines(&line.value, 21., wide).iter().enumerate() {
            it.text(
                row,
                [inside, y + 74 + 29 * k as i32],
                21.,
                PAPER,
                Align::Left,
            );
        }
    }
    it.caption("WHERE IT BEGINS", 34, 44);
}
