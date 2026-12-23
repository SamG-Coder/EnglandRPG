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
    /// The share of the picture that is as bright as each step, and the part
    /// of this share that a fire lights. Each is half a stop brighter than
    /// the one before.
    pub steps: [[f32; 2]; STEPS],
}

pub(super) struct Meter {
    amounts: Buffer,
    /// The first step of the last picture.
    from: Option<f32>,
}

impl Meter {
    pub fn new(g: &Rc<Gpu>) -> Result<Self> {
        let size = (2 * STEPS * size_of::<u32>()) as u64;
        Ok(Self {
            amounts: Buffer::new(g, size, Usage::SHADER_DEVICE_ADDRESS, true)?,
            from: None,
        })
    }

    pub fn address(&self) -> UVec4 {
        let at = self.amounts.address();
        UVec4::new(at as u32, (at >> 32) as u32, 0, 0)
    }

    /// `shown` is what turns the light of the picture into the light of the
    /// screen for eyes that have not opened, in stops.
    pub fn record(&mut self, q: &Queue, p: &Programs, shown: f32) {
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
        self.from = Some(LEAST + shown);
    }

    fn read(&self) -> Result<Option<Seen>> {
        let Some(from) = self.from else {
            return Ok(None);
        };
        let mut amounts = [0_u32; 2 * STEPS];
        self.amounts.read_into(&mut amounts)?;
        let whole = amounts[..STEPS].iter().sum::<u32>().max(1) as f32;
        let steps = std::array::from_fn(|i| [i, STEPS + i].map(|k| amounts[k] as f32 / whole));
        Ok(Some(Seen { from, steps }))
    }
}

impl Renderer {
    /// How bright the last picture was. None outside the living village.
    pub fn seen(&self) -> Result<Option<Seen>> {
        ensure!(!self.q.pending(), "the last picture is still being made");
        self.meter.as_ref().map_or(Ok(None), Meter::read)
    }
}
