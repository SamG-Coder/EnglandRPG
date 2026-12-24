//! The waves and the foam that somebody makes in the pond. The slopes of the
//! surface lie in mapped storage that the shaders read through its address
//! (`waterSlopes` in visibility.glsl, `waterFoam` in foam.glsl). Nobody has them outside the living
//! village, or while the water is still.
use super::*;
use std::sync::Arc;

/// Slopes of the water in square cells.
#[derive(Clone, Debug, PartialEq)]
pub struct Ripples {
    /// Where the first cell begins.
    pub corner: [f32; 2],
    /// `ROW` rows of as many cells, from south to north, and behind them how
    /// much of each is foam, with four cells in a word.
    pub cells: Arc<Vec<u32>>,
}

impl Ripples {
    /// The same are in visibility.glsl.
    pub const ROW: usize = 256;
    pub const CELL: f32 = 0.05;
    /// Where the foam begins, and all of it.
    pub const FOAM: usize = Self::ROW * Self::ROW;
    pub const WORDS: usize = Self::FOAM + Self::FOAM / 4;
    const STEEPEST: f32 = 2.;

    /// Two slopes in a word, as `unpackSnorm2x16` reads them.
    pub fn pack(slopes: [f32; 2]) -> u32 {
        let word = |x: f32| {
            let share = (x / Self::STEEPEST).clamp(-1., 1.);
            u32::from((share * 32767.).round() as i16 as u16)
        };
        word(slopes[0]) | word(slopes[1]) << 16
    }
}

pub(super) struct Water {
    storage: Buffer,
}

impl Water {
    pub fn new(g: &Rc<Gpu>) -> Result<Self> {
        let bytes = 4 * Ripples::WORDS;
        let usage = Usage::STORAGE_BUFFER | Usage::SHADER_DEVICE_ADDRESS;
        let storage = Buffer::new(g, bytes as u64, usage, true)?;
        Ok(Self { storage })
    }

    /// Where the shaders find the slopes, and the corner of the first cell.
    /// Zero while the water is still.
    pub fn collect(&self, ripples: Option<&Ripples>) -> Result<UVec4> {
        let Some(it) = ripples else {
            return Ok(UVec4::ZERO);
        };
        ensure!(
            it.cells.len() == Ripples::WORDS,
            "waves of another size"
        );
        self.storage.write_prefix(&it.cells)?;
        let (ptr, [x, y]) = (self.storage.address(), it.corner);
        Ok(UVec4::new(
            ptr as u32,
            (ptr >> 32) as u32,
            x.to_bits(),
            y.to_bits(),
        ))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn slopes_keep_their_sign_and_do_not_wrap() {
        let open = |word: u32| {
            [word as u16, (word >> 16) as u16]
                .map(|it| f32::from(it as i16) / 32767. * Ripples::STEEPEST)
        };
        let back = open(Ripples::pack([0.25, -0.5]));
        assert!((back[0] - 0.25).abs() < 1e-4 && (back[1] + 0.5).abs() < 1e-4);
        assert_eq!(open(Ripples::pack([-9., 9.])), [-2., 2.]);
    }
}
