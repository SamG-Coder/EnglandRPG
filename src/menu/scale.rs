//! Drawn skins and pictures in the size that the screen needs: each pixel is
//! the mean of what it covers.
use anyhow::{Context, Result, ensure};
use glam::Vec4;

/// Cells along the rows and below each other.
pub type Size = [usize; 2];

/// A PNG with colour and cover, eight bits each. A table of colours stays one.
pub struct Picture {
    pub size: Size,
    pub cells: Vec<u8>,
    /// Bytes for one cell.
    pub deep: usize,
    /// Red, green and blue one after the other, if the cells are numbers.
    pub table: Vec<u8>,
}

impl Picture {
    pub fn read(data: &[u8]) -> Result<Self> {
        let decoder = png::Decoder::new(std::io::Cursor::new(data));
        let mut reader = decoder.read_info()?;
        let mut cells = vec![0; reader.output_buffer_size().context("a drawing")?];
        let info = reader.next_frame(&mut cells)?;
        ensure!(info.bit_depth == png::BitDepth::Eight, "eight bits a cell");
        let deep = info.color_type.samples();
        let table = reader.info().palette.as_deref().unwrap_or_default();
        Ok(Self {
            size: [info.width as usize, info.height as usize],
            cells,
            deep,
            table: table.to_vec(),
        })
    }

    /// Colour times share, up to one.
    pub fn at(&self, x: usize, y: usize) -> Vec4 {
        let at = self.deep * (y * self.size[0] + x);
        let v = |i: usize| f32::from(self.cells[at + i]) / 255.;
        match self.deep {
            4 => (Vec4::new(v(0), v(1), v(2), 0.) * v(3)).with_w(v(3)),
            3 => Vec4::new(v(0), v(1), v(2), 1.),
            _ if self.table.is_empty() => Vec4::splat(v(0)),
            _ => {
                let at = 3 * usize::from(self.cells[at]);
                let v = |i: usize| f32::from(self.table[at + i]) / 255.;
                Vec4::new(v(0), v(1), v(2), 1.)
            }
        }
    }
}

/// So many cells, `w` by `h`, out of `iw` by `ih` others.
pub fn scaled([iw, ih]: Size, [w, h]: Size, cell: impl Fn(usize, usize) -> Vec4) -> Vec<Vec4> {
    // Along the rows first, then along the columns.
    let mut rows = Vec::with_capacity(w * ih);
    for y in 0..ih {
        rows.extend((0..w).map(|x| mean(x, w, iw, |i| cell(i, y))));
    }
    let mut cells = Vec::with_capacity(w * h);
    for y in 0..h {
        cells.extend((0..w).map(|x| mean(y, h, ih, |i| rows[i * w + x])));
    }
    cells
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

pub fn packed(cell: Vec4) -> [u8; 4] {
    (cell * 255.).round().to_array().map(|v| v as u8)
}
