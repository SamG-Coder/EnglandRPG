//! The light of the hour and waiting for another one.
use super::*;

/// Seconds of the village in one second: an hour takes four minutes.
pub(super) const PACE: f64 = 15.;

#[derive(Default)]
pub(super) struct Hours;

impl Hours {
    pub fn pace(&self, _parish: &Parish) -> f64 {
        PACE
    }
}

impl System for Hours {
    fn press(&mut self, key: K, now: &mut Now) -> Result<bool> {
        if key == K::KeyT {
            now.let_pass(3600., false);
        }
        Ok(key == K::KeyT)
    }
}
