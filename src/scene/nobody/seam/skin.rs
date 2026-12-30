//! Read both skin charts in linear light to match their colour at the neck.
//! The join itself carries the native head's UV chart and normal field.
use crate::scene::{Vertex, fold};
use anyhow::{Context, Result, ensure};
use glam::Vec4;

fn linear(byte: u8) -> f32 {
    let x = f32::from(byte) / 255.;
    if x <= 0.04045 {
        x / 12.92
    } else {
        ((x + 0.055) / 1.055).powf(2.4)
    }
}

/// Repeat and filter in linear space as in visibility.glsl. Folded maps
/// carry roughness in colour alpha, full maps in the green channel of ORM.
fn coating(uv: Vec4, maps: &[u32]) -> Result<Vec4> {
    let record = maps.get(uv.z as usize..).context("missing skin chart")?;
    let (w, h, planes) = fold::shape(record.get(..2).context("short skin header")?);
    ensure!(
        w > 0 && h > 0 && w <= (record.len() - 2) / planes / h,
        "invalid skin chart"
    );
    let axis = |u: f32, n: usize| {
        let p = (u - u.floor()) * n as f32 - 0.5;
        let a = (p.floor() as isize).rem_euclid(n as isize) as usize;
        (a, (a + 1) % n, p - p.floor())
    };
    let (x0, x1, u) = axis(uv.x, w);
    let (y0, y1, v) = axis(uv.y, h);
    let sample = |x, y| {
        let i: usize = 2 + y * w + x;
        let [r, g, b, a] = record[i].to_le_bytes();
        let rough = if planes == 2 {
            a
        } else {
            record[i + 2 * w * h].to_le_bytes()[1]
        };
        Vec4::new(linear(r), linear(g), linear(b), f32::from(rough) / 255.)
    };
    let row = |y| sample(x0, y).lerp(sample(x1, y), u);
    Ok(row(y0).lerp(row(y1), v))
}

pub(super) fn plain(mut v: Vertex, maps: &[u32]) -> Result<Vertex> {
    if v.uv.z >= 0. {
        let paint = coating(v.uv, maps)?;
        v.color = (v.color.truncate() * paint.truncate())
            .min(glam::Vec3::ONE)
            .extend(v.color.w);
        v.position.w *= paint.w;
    }
    // Invert the village's x,-z,y mapping, then use packed() in
    // tools/people/skin.py with the head's skin part (2).
    let q = |m: f32, shift: f32, scale: f32, limit: f32| {
        ((m * 1000. + shift) * scale)
            .round_ties_even()
            .clamp(0., limit) as u32
    };
    let x = q(v.position.x, 1024., 32., 65535.);
    let y = q(v.position.z, 64., 32., 65535.);
    let z = q(-v.position.y, 512., 16., 16383.);
    v.uv = Vec4::new(
        (x | ((y & 255) << 16)) as f32,
        (z | (2 << 14) | ((y >> 8) << 16)) as f32,
        -1.,
        0.,
    );
    Ok(v)
}
