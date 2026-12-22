//! What somebody puts on or takes off while the game runs. His parts are all
//! on the card. One that does not show stays out of the scene structure, and
//! nothing is done for it until it comes back.
use super::*;

/// Take out what nobody wears at the start. Returns how many triangles that
/// leaves aside.
pub(super) fn set_aside(poses: &mut [Instance], s: &Scene) -> u64 {
    let mut aside = 0;
    for (pose, part) in poses.iter_mut().zip(&s.parts) {
        let dress = s.actors.get(part.actor).map_or(0, |a| a.dress);
        if !part.wear.shows(dress) {
            pose.leave();
            aside += u64::from(part.count);
        }
    }
    aside
}

impl Instance {
    /// No ray meets it any more.
    fn leave(&mut self) {
        self.blas = 0;
        self.triangle_and_mask &= 0x00ff_ffff;
    }
}

impl World {
    /// Show what everybody has on in the pose that was handed over. Returns
    /// whether anything came or went. The scene structure cannot be refitted
    /// after that, nor can a part whose faces a wound changed meanwhile.
    pub(super) fn dress(&mut self, sort: &mut Vec<usize>) -> Result<bool> {
        let mut changed = false;
        for (actor, skin) in self.skin.iter().enumerate() {
            let Some(dress) = skin.changed_into() else {
                continue;
            };
            for (i, structure) in self.bottom.iter().enumerate() {
                let (wear, pose) = (self.wear[i], &mut self.poses[i]);
                if self.owners[i] != actor
                    || wear == Default::default()
                    || wear.shows(dress) == (pose.blas != 0)
                {
                    continue;
                }
                changed = true;
                if pose.blas != 0 {
                    pose.leave();
                    continue;
                }
                let structure = structure.as_ref().context("clothes share a structure")?;
                pose.blas = structure.address();
                pose.triangle_and_mask |= LOOSE;
                if self.openings.cut.contains(&i) {
                    sort.push(i);
                }
            }
        }
        if changed {
            self.instances
                .write_prefix(&self.poses[..self.kinds.len()])?;
        }
        Ok(changed)
    }
}
