//! The people of the village and their daily rounds.
use super::*;
use crate::viewer::neighbours::Neighbours;

#[derive(Default)]
pub(super) struct Folk {
    /// All but the two who can fight. Each stands in his place so far.
    others: Option<Neighbours>,
}

impl Folk {
    pub fn settle(&mut self, scene: &Scene, floor: &mut Footing) -> Result<()> {
        let mut walks = scene.actors.iter().map(|a| a.walk.clone());
        let player = walks.next().context("nobody lives here")?;
        let others: Vec<_> = (walks.skip(1))
            .zip(work::PLACES.map(|days| days[0]))
            .collect();
        ensure!(
            others.len() + 2 == scene.actors.len(),
            "a cast has {} men at the most",
            2 + work::PLACES.len()
        );
        self.others = Some(Neighbours::new(player, others, floor)?);
        Ok(())
    }
}

impl System for Folk {
    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        if let Some(others) = &mut self.others {
            let theirs = others.advance(&frames[0], &now.lens, now.floor, now.dt);
            frames.extend(theirs);
        }
        Ok(())
    }
}
