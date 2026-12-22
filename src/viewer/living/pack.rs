//! What he has, his purse, and buying and selling.
use super::*;
use crate::parish::money;

#[derive(Default)]
pub(super) struct Pack;

impl System for Pack {
    fn press(&mut self, key: K, now: &mut Now) -> Result<bool> {
        if key != K::KeyI {
            return Ok(false);
        }
        let man = &now.parish.man;
        let load = man.load(now.kinds);
        let purse = money::written(man.purse.sum());
        now.say(format!("{purse} in your purse. You carry {load:.1} kg."));
        Ok(true)
    }
}
