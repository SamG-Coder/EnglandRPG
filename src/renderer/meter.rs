//! How bright the lit picture is, before anything is done to show it. One
//! small group on the card looks at it in a few places, in the living
//! village only. The result is read after the fence of its own frame, so
//! nothing ever waits for it.
use super::*;

/// Steps of half a stop, from the first one on. See shaders/meter.comp.
const STEPS: usize = 64;
const LEAST: f32 = -20.;
/// Its place among the programs.
pub(super) const PASS: usize = 23;

/// What there was to see in one picture.
#[derive(Clone, Debug, PartialEq)]
pub struct Seen {
    /// How bright the first step is to eyes that have not opened, in stops.
    pub from: f32,
    /// Only the man on a page has counted.
    pub him: bool,
    /// The share of the picture that is as bright as each step, the part of
    /// this share that a fire lights, that part times the stops by which its
    /// light has more of red than of green, and what of the share belongs to
    /// the player. Each step is half a stop brighter than the one before.
    pub steps: [[f32; 4]; STEPS],
}

pub(super) struct Meter {
    amounts: Buffer,
    /// The first step of the last picture, and whether it was of a man.
    last: Option<(f32, bool)>,
}

impl Meter {
    pub fn new(g: &Arc<Gpu>) -> Result<Self> {
        let size = (4 * STEPS * size_of::<u32>()) as u64;
        Ok(Self {
            amounts: Buffer::new(g, size, Usage::SHADER_DEVICE_ADDRESS, true)?,
            last: None,
        })
    }

    /// The word of the frame that says where the result goes and which part
    /// of the picture counts.
    pub fn word(&self, him: Option<[f32; 2]>) -> UVec4 {
        let at = self.amounts.address();
        let [middle, wide] = him.unwrap_or_default().map(f32::to_bits);
        UVec4::new(at as u32, (at >> 32) as u32, middle, wide)
    }

    /// `shown` is what turns the light of the picture into the light of the
    /// screen for eyes that have not opened, in stops.
    pub fn record(&mut self, q: &Queue, p: &Programs, shown: f32, him: bool) {
        unsafe {
            let d = &p.g.dev;
            d.cmd_bind_pipeline(q.cmd, vk::PipelineBindPoint::COMPUTE, p.pipes[PASS]);
            d.cmd_dispatch(q.cmd, 1, 1, 1);
        }
        q.barrier(
            Stage::COMPUTE_SHADER,
            Stage::HOST,
            Access::SHADER_WRITE,
            Access::HOST_READ,
        );
        self.last = Some((LEAST + shown, him));
    }

    fn read(&self) -> Result<Option<Seen>> {
        let Some((from, him)) = self.last else {
            return Ok(None);
        };
        let mut amounts = [0_u32; 4 * STEPS];
        self.amounts.read_into(&mut amounts)?;
        let whole = amounts[..STEPS].iter().sum::<u32>().max(1) as f32;
        let steps = std::array::from_fn(|i| {
            let part = [1., 1., 1. / 16., 1.];
            std::array::from_fn(|k| amounts[k * STEPS + i] as f32 * part[k] / whole)
        });
        Ok(Some(Seen { from, him, steps }))
    }
}

impl Renderer {
    /// How bright the last picture was. None outside the living village.
    pub fn seen(&self) -> Result<Option<Seen>> {
        ensure!(!self.q.pending(), "the last picture is still being made");
        self.meter.as_ref().map_or(Ok(None), Meter::read)
    }
}
