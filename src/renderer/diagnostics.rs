//! Offline only. Capture the primary ray and the *actual* motion sent to
//! reconstruction at trace resolution. Readbacks must stay out of live timing.
use super::{Access, Buffer, Frame, Renderer, Stage, Usage, object_number};
use anyhow::{Result, ensure};
use flate2::{Compression, write::ZlibEncoder};
use glam::{UVec4, Vec4};
use std::{
    fs::File,
    io::{BufWriter, Write},
    path::Path,
};

pub(crate) struct Guides {
    file: ZlibEncoder<BufWriter<File>>,
    hits: Buffer,
    guide: Buffer,
    depth: Vec<u16>,
    layers: Vec<u8>,
    motion: Vec<u32>,
}

impl Guides {
    pub fn create(r: &Renderer, path: &Path) -> Result<Self> {
        ensure!(
            r.settings.temporal,
            "motion capture requires live temporal guides"
        );
        let (w, h) = (r.film.w, r.film.h);
        let len = w as usize * h as usize;
        let read = || Buffer::new(&r.g, 16 * len as u64, Usage::TRANSFER_DST, true);
        let mut file =
            ZlibEncoder::new(BufWriter::new(File::create_new(path)?), Compression::fast());
        file.write_all(b"EGD1")?;
        file.write_all(bytemuck::cast_slice(&[w, h]))?;
        Ok(Self {
            file,
            hits: read()?,
            guide: read()?,
            depth: vec![0; len],
            layers: vec![],
            motion: vec![],
        })
    }

    pub fn append(&mut self, r: &mut Renderer, index: u32) -> Result<()> {
        let f = &r.film;
        ensure!(
            r.valid && self.depth.len() == f.w as usize * f.h as usize,
            "capture changed resolution"
        );
        let frame = f.uniform.read::<Frame>()?[0];
        let cmd = r.q.begin()?;
        r.q.barrier(
            Stage::COMPUTE_SHADER,
            Stage::TRANSFER,
            Access::SHADER_WRITE,
            Access::TRANSFER_READ,
        );
        f.hits.copy_to(cmd, &self.hits);
        f.guide.copy_to(cmd, &self.guide);
        r.q.barrier(
            Stage::TRANSFER,
            Stage::HOST,
            Access::TRANSFER_WRITE,
            Access::HOST_READ,
        );
        r.q.finish(None)?;
        let hits = self.hits.read::<UVec4>()?;
        let guide = self.guide.read::<Vec4>()?;
        self.layers.clear();
        self.motion.clear();
        for ((depth, h), g) in self.depth.iter_mut().zip(hits).zip(guide) {
            let id = object_number(h.z);
            let flags = if id == 0 {
                0
            } else {
                r.place.objects[id as usize - 1].flags.w
            };
            let group = (flags >> 11) & 7;
            // 2 mm up to 16.382 m. Zero is a miss. Keep the far field
            // saturated, since its motion isn't used in this analysis.
            *depth = ((group as u16) << 13) | ((g.w * 500.).round().clamp(0., 8191.) as u16);
            if group != 0 {
                self.layers.push((flags >> 3) as u8);
                self.motion.push(h.x);
            }
        }
        let file = &mut self.file;
        file.write_all(bytemuck::cast_slice(&[index, self.motion.len() as u32]))?;
        file.write_all(bytemuck::cast_slice(&frame.camera))?;
        file.write_all(bytemuck::cast_slice(&frame.previous))?;
        file.write_all(bytemuck::bytes_of(&frame.jitter))?;
        file.write_all(bytemuck::cast_slice(&self.depth))?;
        file.write_all(&self.layers)?;
        file.write_all(bytemuck::cast_slice(&self.motion))?;
        Ok(())
    }

    pub fn finish(self) -> Result<()> {
        self.file.finish()?.flush()?;
        Ok(())
    }
}
