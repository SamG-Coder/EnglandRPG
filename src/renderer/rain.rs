//! Project the scene into the direction of fall, then expose only the
//! unsheltered segments whose depth precedes the visible surface.
use super::*;

// Each cell stores a vec4 in the outdoor sky table (sky.rs). Descending
// drops and surface shading must query the same two world-aligned grids. A third
// one as fine as the first holds what drips from the eaves.
pub(super) const SIDE: u32 = 384;
pub(super) const CELLS: u32 = 3 * SIDE * SIDE;

pub(super) fn catch(q: &Queue, p: &Programs, frame: &Frame) {
    if frame.storm.y == 0. && frame.storm.z == 0. {
        return;
    }
    // First what every column meets, then where the roofs among that end.
    for layers in [3, 1] {
        p.run(q.cmd, Pass::RainCatch, [SIDE / 8, SIDE / 8, layers]);
        q.barrier(
            Stage::COMPUTE_SHADER,
            Stage::COMPUTE_SHADER,
            Access::SHADER_WRITE,
            Access::SHADER_READ | Access::SHADER_WRITE,
        );
    }
}

pub(super) fn expose(q: &Queue, p: &Programs, frame: &Frame, film: &Buffer) {
    // The eaves go on dripping after the rain.
    if frame.storm.y == 0. && frame.storm.z == 0. || frame.mode.w != 0 {
        return;
    }
    // Coverage has finished using the display buffer. Reuse each output
    // word for optical thickness and scattered light until tone mapping.
    let compute = Stage::COMPUTE_SHADER;
    let rw = Access::SHADER_READ | Access::SHADER_WRITE;
    q.barrier(compute, Stage::TRANSFER, rw, Access::TRANSFER_WRITE);
    unsafe { (p.g.dev).cmd_fill_buffer(q.cmd, film.raw, 0, film.size, 0) };
    q.barrier(
        compute | Stage::TRANSFER,
        compute,
        Access::SHADER_WRITE | Access::TRANSFER_WRITE,
        rw,
    );
    p.run(q.cmd, Pass::RainFall, [SIDE / 8, SIDE / 8, 2]);
    q.barrier(compute, compute, Access::SHADER_WRITE, rw);
}
