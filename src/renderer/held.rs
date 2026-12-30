//! The last picture of one place lies over the first ones of the next and fades
//! away, when days have gone by between them and nothing goes on from the one
//! into the other. Meanwhile the new pictures become clear below it.
use super::*;

/// Seconds until nothing of it is left.
const FADES: f32 = 1.3;

pub(super) struct Held {
    picture: Buffer,
    left: f32,
}

/// How much of it is left after so many seconds less than all of them.
fn share(left: f32) -> f32 {
    let t = (left / FADES).clamp(0., 1.);
    t * t * (3. - 2. * t)
}

impl Held {
    /// Where the shaders find it, and how much of it they show.
    pub fn frame(held: Option<&Self>) -> UVec4 {
        held.map_or(UVec4::ZERO, |it| {
            let ptr = it.picture.address();
            let left = share(it.left).to_bits();
            UVec4::new(ptr as u32, (ptr >> 32) as u32, left, 0)
        })
    }
}

impl Renderer {
    /// What has just been shown stays over whatever comes next.
    pub fn holds(&mut self) -> Result<()> {
        ensure!(!self.q.pending(), "the last picture is not ready yet");
        let usage = Usage::STORAGE_BUFFER | Usage::SHADER_DEVICE_ADDRESS | Usage::TRANSFER_DST;
        let picture = Buffer::new(&self.g, self.film.encoded.size, usage, false)?;
        let cmd = self.q.begin()?;
        self.film.encoded.copy_to(cmd, &picture);
        self.q.barrier(
            Stage::TRANSFER,
            Stage::COMPUTE_SHADER,
            Access::TRANSFER_WRITE,
            Access::SHADER_READ,
        );
        self.q.finish(None)?;
        self.held = Some(Held {
            picture,
            left: FADES,
        });
        Ok(())
    }

    /// Something of the last place can still be seen, and with it the line that
    /// was written there.
    pub fn is_fading(&self) -> bool {
        self.held.as_ref().is_some_and(|it| it.left > 0.)
    }

    /// So many seconds more have gone by.
    pub fn fades(&mut self, seconds: f32) {
        let over = self.held.as_mut().is_some_and(|it| {
            let over = it.left <= 0. || it.picture.size != self.film.encoded.size;
            it.left -= seconds;
            over
        });
        if over && !self.q.pending() {
            self.held = None;
        }
    }
}

#[test]
fn it_goes_softly_and_to_nothing() {
    let all: Vec<_> = (0..=20).map(|k| share(FADES * k as f32 / 20.)).collect();
    assert!(all[0] == 0. && all[20] == 1. && all.is_sorted());
    assert!(share(-0.1) == 0. && share(2. * FADES) == 1.);
}
