//! What somebody puts on or takes off while the game runs. His parts are all
//! on the card. One that does not show stays out of the scene structure. It
//! has none of its own, and nothing is done for it until it comes back.
use super::*;
use crate::people::GONE;

/// How many updates hair stays away after the garment above it. The skin has
/// settled in the picture by then, so single hairs do not stand out as specks.
pub(super) const BARE: u32 = 6;

/// What everybody wears at the start.
pub(super) struct First(Vec<u32>);

/// What does not show at the start.
#[derive(Default)]
pub(super) struct Aside {
    /// Triangles of it.
    pub count: u64,
    /// What never comes off those who are away, and how it stands otherwise.
    pub away: Vec<(usize, Instance)>,
}

impl First {
    /// `absent` are away until a pose has them.
    pub fn new(s: &Scene, absent: &[usize]) -> Self {
        let mut all: Vec<_> = s.actors.iter().map(|a| a.dress).collect();
        absent.iter().for_each(|&actor| all[actor] = GONE);
        Self(all)
    }

    pub fn shows(&self, part: &Part) -> bool {
        let dress = self.0.get(owner(part));
        part.wear.shows(dress.copied().unwrap_or(0))
    }

    /// Take out what does not show.
    pub fn set_aside(&self, poses: &mut [Instance], s: &Scene) -> Aside {
        let mut aside = Aside::default();
        for (i, (pose, part)) in poses.iter_mut().zip(&s.parts).enumerate() {
            if self.shows(part) {
                continue;
            }
            if part.wear == Default::default() && !part.spare {
                aside.away.push((i, *pose));
            }
            pose.leave();
            // Those of a file are in no list of faces.
            aside.count += if part.lent { 0 } else { u64::from(part.count) };
        }
        aside
    }
}

impl Instance {
    /// No ray meets it any more.
    fn leave(&mut self) {
        self.blas = 0;
        self.triangle_and_mask &= FIRST;
    }
}

impl World {
    /// Let hair back whose time has come.
    fn grow(&mut self, sort: &mut Vec<usize>) -> Result<bool> {
        let mut due = vec![];
        self.moving.late.retain_mut(|(part, left)| {
            *left -= 1;
            if *left == 0 {
                due.push(*part);
            }
            *left != 0
        });
        for &i in &due {
            self.show(i, sort)?;
        }
        Ok(!due.is_empty())
    }

    fn show(&mut self, i: usize, sort: &mut Vec<usize>) -> Result<()> {
        if self.kinds[i].deforms() {
            self.appear(i)?;
            sort.push(i);
        } else {
            let own = self.bottom[i].as_ref();
            self.poses[i].blas = own.context("clothes share a structure")?.address();
        }
        self.poses[i].triangle_and_mask |= LOOSE;
        Ok(())
    }

    /// The lens looks past these people. Whatever comes back to them meanwhile
    /// follows in the next picture. Returns whether anything has changed.
    pub(super) fn veil(&mut self, unseen: &[usize]) -> bool {
        const BOTH: u32 = LOOSE | UNSEEN;
        let mut changed = false;
        for (pose, owner) in self.poses.iter_mut().zip(&self.owners) {
            // What is away has none of the bits and stays away.
            let to = match (pose.triangle_and_mask & RAYS, unseen.contains(owner)) {
                (LOOSE | BOTH, true) => UNSEEN,
                (UNSEEN | BOTH, false) => LOOSE,
                _ => continue,
            };
            pose.triangle_and_mask = pose.triangle_and_mask & !RAYS | to;
            changed = true;
        }
        changed
    }

    /// Copies whose place something else has taken, such as a door that turns.
    /// Returns whether anything has changed.
    pub(super) fn hide(&mut self, hidden: &[usize]) -> Result<bool> {
        if self.hidden == hidden {
            return Ok(false);
        }
        let before = std::mem::replace(&mut self.hidden, hidden.to_vec());
        let mut rows = vec![];
        for &i in before.iter().chain(hidden) {
            let slot = self.kinds.len() + i;
            let pose = self.poses.get_mut(slot).context("no such copy")?;
            pose.triangle_and_mask &= !RAYS;
            if !self.hidden.contains(&i) {
                pose.triangle_and_mask |= RAYS & !FIXED;
            }
            rows.push((slot * size_of::<Instance>(), *pose));
        }
        self.instances.patch(|put| {
            for (at, row) in &rows {
                put(*at, bytemuck::bytes_of(row));
            }
        })?;
        Ok(true)
    }

    /// Show what everybody has on in the pose that was handed over. Returns
    /// whether anything came or went. The scene structure cannot be refitted
    /// after that, and what came has to be built.
    pub(super) fn dress(&mut self, sort: &mut Vec<usize>) -> Result<bool> {
        let mut changed = self.grow(sort)?;
        for actor in 0..self.skin.len() {
            let Some(dress) = self.skin[actor].changed_into() else {
                continue;
            };
            let mut hair = 0;
            self.moving.late.retain(|l| self.owners[l.0] != actor);
            for i in 0..self.bottom.len() {
                let (wear, shown) = (self.wear[i], self.poses[i].blas != 0);
                if self.owners[i] != actor {
                    continue;
                }
                if wear == Default::default() {
                    changed |= self.goes_with_him(i, dress.shows(wear), sort)?;
                    continue;
                }
                if dress.shows(wear) == shown {
                    continue;
                }
                if !shown && self.hairy[i] && wear.under != 0 {
                    // One group at a time.
                    self.moving.late.push((i, BARE + hair));
                    hair += 1;
                    continue;
                }
                changed = true;
                if !shown {
                    self.show(i, sort)?;
                    continue;
                }
                self.poses[i].leave();
                if self.kinds[i].deforms() {
                    self.vanish(i);
                }
            }
        }
        Ok(changed)
    }

    /// Something that never comes off him is away while he is, and his wounds
    /// are. Whatever stands in the scene counts as the player's, who is always
    /// there.
    fn goes_with_him(&mut self, i: usize, here: bool, sort: &mut Vec<usize>) -> Result<bool> {
        let known = self.moving.away.iter().position(|it| it.0 == i);
        match known {
            None if !here && self.poses[i].blas != 0 => {
                self.moving.away.push((i, self.poses[i]));
                self.poses[i].leave();
                if self.kinds[i].deforms() {
                    self.vanish(i);
                }
                self.shows_wounds(self.owners[i], false);
                Ok(true)
            }
            Some(known) if here => {
                let (_, was) = self.moving.away.swap_remove(known);
                self.poses[i].triangle_and_mask = was.triangle_and_mask;
                self.poses[i].blas = was.blas;
                if self.kinds[i].deforms() {
                    self.appear(i)?;
                    sort.push(i);
                }
                self.shows_wounds(self.owners[i], true);
                Ok(true)
            }
            _ => Ok(false),
        }
    }

    /// The new surfaces of his wounds are there while he is.
    fn shows_wounds(&mut self, actor: usize, here: bool) {
        let base = self.bottom.len();
        for slot in (base..self.kinds.len()).filter(|&slot| self.owners[slot] == actor) {
            let pose = &mut self.poses[slot];
            match self.openings.built(slot - base).filter(|_| here) {
                Some(surface) => surface.shows(pose),
                None => pose.leave(),
            }
        }
    }
}
