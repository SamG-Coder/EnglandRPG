//! One workgroup for sound. Read the results only after the normal frame
//! fence, so audio never submits extra work or waits for a GPU readback.
use super::*;

pub(super) fn soles(frame: Option<&crate::people::Frame>) -> [Vec4; 2] {
    let Some(frame) = frame.filter(|f| f.facing.is_some()) else {
        return [Vec4::ZERO; 2];
    };
    frame.foot_centres().map(|foot| foot.extend(1.))
}

pub(super) fn address(buffer: &Buffer) -> UVec4 {
    let ptr = buffer.address();
    UVec4::new(
        ptr as u32,
        (ptr >> 32) as u32,
        crate::footing::EYE.to_bits(),
        0,
    )
}

impl Renderer {
    pub fn listen(&mut self) -> Result<()> {
        ensure!(
            self.outdoor() && !self.q.pending(),
            "expected an idle outdoor renderer"
        );
        self.listener = Some(Buffer::new(
            &self.g,
            (crate::sound::SAMPLES * size_of::<Vec4>()) as u64,
            Usage::SHADER_DEVICE_ADDRESS,
            true,
        )?);
        Ok(())
    }

    pub fn sound_field(&self) -> Result<crate::sound::Field> {
        ensure!(!self.q.pending(), "acoustic samples still in flight");
        let sensor = self
            .listener
            .as_ref()
            .ok_or_else(|| anyhow::anyhow!("listener disabled"))?;
        let mut probes = [Vec4::ZERO; crate::sound::SAMPLES];
        sensor.read_into(&mut probes)?;
        Ok(crate::sound::Field::measure(
            &probes,
            self.place.pose.weather,
        ))
    }
}

pub(super) fn sample(q: &Queue, p: &Programs) {
    unsafe {
        let d = &p.g.dev;
        d.cmd_bind_pipeline(q.cmd, vk::PipelineBindPoint::COMPUTE, p.pipes[21]);
        d.cmd_dispatch(q.cmd, 1, 1, 1);
    }
    q.barrier(
        Stage::COMPUTE_SHADER,
        Stage::HOST,
        Access::SHADER_WRITE,
        Access::HOST_READ,
    );
}
