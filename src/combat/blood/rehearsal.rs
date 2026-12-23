//! Cuts on request, for repeatable pictures of blood. An edge parts the
//! fitted body at a chosen place, and injury and bleeding then follow from
//! the same code as in the fight.
use super::super::{
    Duel,
    anatomy::{Anatomy, BONE, SKIN},
    response::State,
    wound::{Depths, Hit},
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
    /// Metres per second at that place. A faster edge goes deeper.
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

/// What an edge parts that is drawn straight through `point`.
fn part(anatomy: &Anatomy, joint: usize, at: [Vec3; 3], half: f32, depth: f32) -> Option<Hit> {
    const LANE: f32 = 0.004;
    const STRIDE: f32 = 0.002;
    /// Clothing lies this far outside at most.
    const OUTSIDE: f32 = 0.045;
    let [point, along, inward] = at;
    let mut hit = Hit {
        joint,
        point: Vec3::ZERO,
        velocity: Vec3::ZERO,
        entry: point,
        along: 0.62,
        layers: 0,
        spine: along,
        inward,
        length: 0.,
        depth: 0.,
        through: Depths::default(),
        area: Depths::default(),
        joules: 0.,
        energy: 0.,
        age: 0.,
        again: false,
        held: 0,
    };
    let lanes = (half / LANE) as i32;
    for i in -lanes..=lanes {
        let mut entry = None;
        let mut through = Depths::default();
        let mut sunk = 0.;
        let mut far = -OUTSIDE;
        while far < 0.03 && sunk < depth {
            let p = point + along * (i as f32 * LANE) + inward * far;
            let layers = anatomy.layer(p, joint);
            if layers & BONE != 0 {
                break;
            }
            if layers & SKIN != 0 {
                entry.get_or_insert(p);
            }
            hit.layers |= layers;
            through.add(layers, STRIDE);
            hit.area.add(layers, STRIDE * LANE);
            sunk += if entry.is_some() { STRIDE } else { 0. };
            far += STRIDE;
        }
        if let Some(entry) = entry {
            hit.length += LANE;
            if sunk > hit.depth {
                (hit.depth, hit.through) = (sunk, through);
            }
            if i == 0 {
                hit.entry = entry;
            }
        }
    }
    hit.cuts().then_some(hit)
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
        let place = frame.joint(joint);
        let along = along.normalize();
        let inward = inward.reject_from_normalized(along).normalize();
        let energy = (pass.speed / 11.).min(1.2);
        let at = [point, along, inward];
        let mut hit = part(
            &man.anatomy,
            joint,
            at,
            0.02 + 0.045 * energy,
            0.032 * energy,
        )
        .with_context(|| format!("nothing to cut at {point}"))?;
        hit.point = place.point(hit.entry);
        hit.velocity = place.rotation * inward * pass.speed;
        hit.energy = energy;
        hit.joules = 30. * energy;
        println!(
            "cut      joint {}  {:.0} mm long  {:.0} mm deep  {:?}",
            hit.joint,
            hit.length * 1000.,
            hit.depth * 1000.,
            hit.area
        );
        let make = self.fighters[owner].sword.make;
        let z = place.rotation * along;
        let x = place.rotation * inward;
        let grip = hit.point - z * make.reach(hit.along);
        let sword = Mat4::from_cols(
            x.extend(0.),
            z.cross(x).extend(0.),
            z.extend(0.),
            grip.extend(1.),
        );
        self.effects
            .contact(Some(owner), pass.actor, hit, &frame, (sword, make));
        let man = &mut self.fighters[pass.actor];
        if pass.hurt {
            man.response.hit(hit, &man.anatomy);
            man.response.jolt(hit.velocity, hit.joules);
            man.support.knock(hit.velocity * make.mass, man.burden);
        }
        Ok(())
    }

    /// Where a place on a man is now, by its bone or, without one, relative
    /// to the ground he stands on.
    pub(crate) fn spot(&self, frames: &[Frame], actor: usize, point: Vec3, bound: bool) -> Vec3 {
        let frame = &frames[actor];
        let man = &self.fighters[actor];
        if bound {
            let j = weights(point, &man.walk, Region::Body, None).dominant();
            frame.joint(j).point(point)
        } else {
            frame.placement(false).transform_point3(point)
        }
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
