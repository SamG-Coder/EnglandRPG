//! Display-space neural rendering. NGX owns its temporal state. Keep the
//! render-resolution depth and motion images alive through EvaluateFeature.
use super::{Driver, Image};
use crate::nvidia::{Neural, runtime};
use anyhow::{Context, Result, ensure};
use ash::vk;
use std::{ffi::c_void, os::windows::ffi::OsStrExt, path::Path, ptr};

#[repr(C)]
struct Controls {
    style: u32,
    auto_mask: u32,
    reset: u32,
    intensity: f32,
    tone: f32,
    structure: f32,
    skin: f32,
}

#[repr(C)]
struct Source {
    colour: Image,
    output: Image,
    depth: Image,
    motion: Image,
    mask: Image,
}

unsafe extern "C" {
    fn er_neural_create(
        device: vk::Device,
        cmd: vk::CommandBuffer,
        w: u32,
        h: u32,
        preset: u32,
        file: *const u16,
        result: *mut *mut c_void,
    ) -> i32;
    fn er_neural_evaluate(
        handle: *mut c_void,
        cmd: vk::CommandBuffer,
        source: *const Source,
        options: *const Controls,
    ) -> i32;
    fn er_neural_destroy(handle: *mut c_void);
}

pub(super) struct Pass {
    handle: *mut c_void,
    preset: u8,
    pub(super) offset: usize,
    path: Vec<u16>,
    dir: Vec<u16>,
}

pub(super) const FORMATS: [vk::Format; 3] =
    [super::COLOR, super::COLOR, vk::Format::R8G8B8A8_UNORM];

fn wide(path: &Path) -> Vec<u16> {
    path.as_os_str().encode_wide().chain(Some(0)).collect()
}

impl Pass {
    pub fn prepare(options: Neural, offset: usize) -> Result<Option<Self>> {
        if !options.enabled {
            return Ok(None);
        }
        options.validate()?;
        let file = runtime::neural_file();
        ensure!(
            file.is_absolute()
                && file
                    .file_name()
                    .is_some_and(|name| name.eq_ignore_ascii_case("nvngx_dlssnr.dll")),
            "Neural Rendering requires the absolute path to nvngx_dlssnr.dll"
        );
        let version = runtime::inspect(&file);
        ensure!(
            matches!(version, runtime::Runtime::Signed(_)),
            "NVIDIA Neural Rendering runtime {version:?} at {}",
            file.display()
        );
        let dir = file
            .parent()
            .context("no Neural Rendering runtime directory")?;
        println!("Neural Rendering   {version:?}");
        Ok(Some(Self {
            handle: ptr::null_mut(),
            preset: options.preset,
            offset,
            path: wide(&file),
            dir: wide(dir),
        }))
    }

    pub fn directory(&self) -> *const u16 {
        self.dir.as_ptr()
    }

    pub fn create(&mut self, device: vk::Device, cmd: vk::CommandBuffer, [w, h]: [u32; 2]) -> i32 {
        unsafe {
            er_neural_create(
                device,
                cmd,
                w,
                h,
                self.preset.into(),
                self.path.as_ptr(),
                &mut self.handle,
            )
        }
    }

    pub fn evaluate(
        &self,
        driver: &Driver,
        cmd: vk::CommandBuffer,
        reset: bool,
        options: Neural,
    ) -> Result<()> {
        let image = |i: usize| driver.images[i].0;
        let n = self.offset;
        let source = Source {
            colour: image(n),
            output: image(n + 1),
            depth: image(1),
            motion: image(2),
            mask: if options.uses_mask() {
                image(n + 2)
            } else {
                Image::default()
            },
        };
        let percent = |v: u8| f32::from(v) * 0.01;
        let controls = Controls {
            style: options.style.into(),
            auto_mask: options.auto_mask.into(),
            reset: reset.into(),
            intensity: percent(options.intensity),
            tone: percent(options.tone),
            structure: percent(options.structure),
            skin: percent(options.skin),
        };
        let result = unsafe { er_neural_evaluate(self.handle, cmd, &source, &controls) };
        ensure!(
            result == 0,
            "NGX Neural Rendering evaluation failed ({result:#010x})"
        );
        Ok(())
    }
}

impl Drop for Pass {
    fn drop(&mut self) {
        unsafe { er_neural_destroy(self.handle) }
    }
}
