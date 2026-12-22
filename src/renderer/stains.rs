//! Mapped storage for the blood of an encounter, read through its address.
//! The fight hands over only what changed, and only after the last picture
//! has retired, so nothing is copied twice and no pass waits for it.
use super::*;
use crate::combat::Marks;

pub(super) struct Stains(Buffer);

impl Stains {
    pub fn new(g: &Rc<Gpu>) -> Result<Self> {
        let usage = Usage::STORAGE_BUFFER | Usage::SHADER_DEVICE_ADDRESS;
        let buffer = Buffer::new(g, Marks::BYTES as u64, usage, true)?;
        buffer.patch(Marks::blank)?;
        Ok(Self(buffer))
    }

    /// The row of the frame that leads a shader here: the address, one bit
    /// for every stained surface, and the time. Zero while nobody has bled.
    pub fn collect(&self, marks: Option<&Marks>) -> Result<UVec4> {
        let Some(marks) = marks else {
            return Ok(UVec4::ZERO);
        };
        let (mut stained, mut now) = (0, 0f32);
        self.0
            .patch(|write| (stained, now) = marks.deliver(write))?;
        let ptr = self.0.address();
        Ok(UVec4::new(
            ptr as u32,
            (ptr >> 32) as u32,
            stained,
            now.to_bits(),
        ))
    }
}
