//! Where a new game can begin: the places stand beside each other on a wide
//! sheet, as pictures that the game itself has made, each with its person in it
//! and a frame of the pen round it. Below them stand the name of the place and
//! one line. The one that he has before him is wider, the others are pale.
use super::{Align, Canvas, Mark, Soft, Word, title::View};
use anyhow::{Context, Result};
use std::{
    collections::HashMap,
    path::{Path, PathBuf},
    sync::{Arc, Mutex},
};

/// The one before him is so many times as wide as another one.
const WIDER: f32 = 1.55;
/// How much of the others has faded.
const FADED: f32 = 0.55;
/// What is left free on both sides, as a share of the width, and between two
/// of them, in steps.
const ASIDE: f32 = 0.055;
const APART: f32 = 30.;
/// From the top of the sheet to the pictures and to their feet, in steps of
/// which the window has 1000.
const PICTURES: [f32; 2] = [186., 724.];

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
    let free = ASIDE * wide as f32;
    let mut from = free;
    (0..count)
        .map(|i| {
            let start = from;
            from += share(i) / all * (wide as f32 - 2. * free);
            [start.round() as u32, from.round() as u32]
        })
        .collect()
}

/// The whole sheet, which covers the window.
pub(super) fn write(view: &View, it: &mut Canvas, [w, _]: [u32; 2]) {
    let unit = it.brush.unit;
    let columns = columns(view.pictures.len(), view.focus, w);
    it.picture("sunrise", [136., 114.], 62.);
    it.heading("Where it begins", [188, 138], 36., 900.);
    for (i, (column, line)) in columns.iter().zip(&view.lines).enumerate() {
        let hot = i == view.focus;
        let half = (0.5 * APART * unit) as u32;
        let [left, right] = [column[0] + half, column[1] - half];
        let [top, foot] = PICTURES.map(|y| (y * unit) as u32);
        let (path, middle) = &view.pictures[i];
        if let Some(own) = picture(path) {
            let gone = if hot { 0. } else { FADED };
            let [iw, ih] = own.size.map(|n| n as f32);
            let (wide, high) = ((right - left) as f32, (foot - top) as f32);
            // As high as its frame, and round the person as far as that goes.
            let step = (ih / high).min(iw / wide);
            let x0 = (middle * iw - 0.5 * wide * step).clamp(0., iw - wide * step);
            let y0 = 0.5 * (ih - high * step);
            let at =
                |x: usize, y: usize, k: usize| f32::from(own.data[3 * (y * own.size[0] + x) + k]);
            it.brush.miniature([left, top, right, foot], gone, |x, y| {
                let u = (x0 + (x as f32 + 0.5) * step - 0.5).clamp(0., iw - 1.);
                let v = (y0 + (y as f32 + 0.5) * step - 0.5).clamp(0., ih - 1.);
                let (col, row) = (u as usize, v as usize);
                let (next, below) = (
                    (col + 1).min(own.size[0] - 1),
                    (row + 1).min(own.size[1] - 1),
                );
                [0, 1, 2].map(|k| {
                    let high = at(col, row, k) * (1. - u.fract()) + at(next, row, k) * u.fract();
                    let low = at(col, below, k) * (1. - u.fract()) + at(next, below, k) * u.fract();
                    high * (1. - v.fract()) + low * v.fract()
                })
            });
        }
        let [x0, x1] = [left, right].map(|x| (x as f32 / unit) as i32);
        let [y0, y1] = PICTURES.map(|y| y as i32);
        let tone = if hot { Mark } else { Soft };
        let round =
            |more: i32| super::Rect(x0 - more, y0 - more, x1 - x0 + 2 * more, y1 - y0 + 2 * more);
        it.frame(round(0), if hot { 3. } else { 1.6 }, tone);
        if hot {
            it.frame(round(7), 1.3, tone);
        }
        let room = (x1 - x0) as f32;
        let high = if hot { 36. } else { 27. };
        it.heading(&line.label, [x0 + 12, 796], high, room - 8.);
        if !hot {
            continue;
        }
        for (k, row) in it.lines(&line.value, 27., room).iter().enumerate() {
            let y = 834 + 32 * k as i32;
            it.text(row, [x0 + 4, y], 27., Word, Align::Left);
        }
    }
}
