//! Cuts on request, for repeatable pictures of blood. A blade passes through
//! the fitted body at a chosen place, and contact, injury and bleeding then
//! follow from the same code as in the fight.
use super::super::{
    Blade, Duel,
    response::State,
    wound::{self, Wound},
};
use crate::people::{Frame, Region, weights};
use anyhow::{Context, Result, ensure};
use glam::{Mat4, Vec3};

#[derive(Clone, serde::Deserialize)]
pub(crate) struct Pass {
    /// Seconds from the start of the rehearsal.
    pub time: f32,
    /// Who is cut: 0 for the player, 1 for the opponent.
    pub actor: usize,
    /// A place on the body in its relaxed bind pose, with the direction of
    /// the blade there and the direction in which the edge travels.
    point: [f32; 3],
    along: [f32; 3],
    inward: [f32; 3],
    /// Metres per second at that place.
    #[serde(default = "brisk")]
    speed: f32,
    /// Let the man react to it, and not only bleed.
    #[serde(default)]
    hurt: bool,
    /// Let him fall at this moment. Without a speed there is no cut.
    #[serde(default)]
    fall: bool,
}

fn brisk() -> f32 {
    8.
}

impl Duel {
    pub(crate) fn rehearse(&mut self, pass: &Pass) -> Result<()> {
        ensure!(pass.actor < 2, "there are two men");
        self.await_blood();
        let owner = 1 - pass.actor;
        let man = &mut self.fighters[pass.actor];
        if pass.fall {
            man.response.state = State::Fallen;
            man.response.impact = Vec3::new(0.2, 0.5, 0.);
        }
        if pass.speed <= 0. {
            return Ok(());
        }
        let frame = man.last.clone().context("the rehearsal has not begun")?;
        let [point, along, inward] = [pass.point, pass.along, pass.inward].map(Vec3::from_array);
        let joint = weights(point, &man.walk, Region::Body, None).dominant();
        let place = frame.placement(false) * frame.joints[joint].matrix();
        let along = along.normalize();
        let inward = inward.reject_from_normalized(along).normalize();
        // From well outside to a little below the skin, 0.62 up the blade.
        let blade = |depth: f32| {
            let at = point + inward * depth;
            let base = at - along * (0.62 * 0.695);
            Blade {
                base: place.transform_point3(base),
                tip: place.transform_point3(base + along * 0.695),
                edge: place.transform_vector3(inward),
            }
        };
        let (from, to) = (blade(-0.045), blade(0.035));
        let hit = man
            .anatomy
            .sweep((&frame, from), (&frame, to), 0.08 / pass.speed, 1.)
            .filter(|h| h.cuts())
            .with_context(|| format!("nothing to cut at {point}"))?;
        if pass.hurt {
            man.response.hit(hit);
            man.support.knock(hit.velocity * super::super::sword::MASS);
        }
        wound::keep(
            &mut man.wounds,
            Wound {
                joint: hit.joint,
                entry: hit.entry,
                along: hit.spine,
                inward: hit.inward,
                length: hit.opening(),
                depth: hit.depth,
                through: hit.through,
                time: self.elapsed,
            },
        );
        println!(
            "cut      joint {}  {:.0} mm long  {:.0} mm deep  {:?}",
            hit.joint,
            hit.opening() * 1000.,
            hit.depth * 1000.,
            hit.through
        );
        let edge = hit
            .velocity
            .reject_from_normalized(place.transform_vector3(along));
        let z = place.transform_vector3(along);
        let x = edge.normalize();
        let grip = hit.point - z * (0.051 + 0.695 * hit.along);
        let sword = Mat4::from_cols(
            x.extend(0.),
            z.cross(x).extend(0.),
            z.extend(0.),
            grip.extend(1.),
        );
        self.effects.contact(owner, pass.actor, hit, &frame, sword);
        Ok(())
    }

    /// Where a place on a man is now, by its bone or, without one, relative
    /// to the ground he stands on.
    pub(crate) fn spot(&self, frames: &[Frame], actor: usize, point: Vec3, bound: bool) -> Vec3 {
        let frame = &frames[actor];
        let man = &self.fighters[actor];
        let local = if bound {
            let j = weights(point, &man.walk, Region::Body, None).dominant();
            frame.joints[j].point(point)
        } else {
            point
        };
        frame.placement(false).transform_point3(local)
    }

    /// The sword in his hand, as the pictures of this moment show it.
    pub(crate) fn held(&self, actor: usize) -> Mat4 {
        self.fighters[actor].sword.transform()
    }

    /// Wait until blood can flow and has reached this moment, so that a
    /// repeated run is the same and a single picture complete.
    pub(crate) fn await_blood(&self) {
        self.effects.ready();
    }

    pub(crate) fn stains(&self) -> serde_json::Value {
        self.effects.report()
    }
}
