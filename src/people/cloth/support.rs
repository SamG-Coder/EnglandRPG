//! Support for fitted trousers, a sewn armhole and a free hanging hem.
//! Distances are metres in the common fitting pose. The inner garment and
//! the loose panel move together without a per-vertex collision query.
use super::{
    Fabric, Frame, Node, Pattern, Rigid, Vec3, Walk,
    sleeve::{Arm, Sleeve},
};
use crate::people::{
    ramp,
    skeleton::{Leg, PELVIS, THIGH, limb},
    stride::side,
};

pub(super) fn fitted_nodes(pattern: &Pattern, walk: &Walk) -> Vec<Node> {
    let mut nodes = pattern.nodes.clone();
    for (i, node) in nodes.iter_mut().enumerate() {
        let p = node.point;
        if let Some(&sleeve) = pattern.sleeves.get(i) {
            // Shorten the free travel on the torso side of a sewn gusset.
            // The sleeve side remains free to swing away from the ribs.
            let z = p.z - 0.674 * walk.stature;
            let height = ramp(0.935, 1.06, z) * ramp(1.293, 1.15, z);
            let side = ramp(0.246, 0.165, p.x.abs()) * ramp(0.104, 0.148, p.x.abs());
            let rib = 1. - f32::from(sleeve) / 255.;
            node.travel *= 1. - 0.65 * height * side * rib;
            node.clearance = node.clearance.min(node.travel);
        } else if matches!(pattern.fabric, Fabric::Wool) {
            // Close hose stretch over a knee. Their tangential travel and
            // inward allowance both decrease where the two bones blend.
            let z = p.z - 0.414 * walk.stature;
            let knee = ramp(0.27, 0.42, z) * ramp(0.721, 0.609, z);
            let freedom = 1. - 0.72 * knee;
            node.travel *= freedom;
            node.clearance *= freedom;
        } else if matches!(pattern.fabric, Fabric::Linen) {
            // A close tie can slide sideways over the lining even when
            // normal motion is blocked. Bound slip by the local fit.
            let slack = ramp(0., 0.002, node.clearance);
            node.travel = node.travel.min(0.0009 + node.travel * slack);
            node.clearance = node.clearance.min(node.travel);
        }
    }
    nodes
}

/// Dimensionless weights in the cut, evaluated just once at load time.
pub(super) struct Tailoring {
    legs: [Leg; 2],
    panels: Vec<Panel>,
}

enum Panel {
    Sleeve { side: usize, fit: Sleeve },
    Skirt { drop: f32, front: f32 },
    Fixed,
}

impl Tailoring {
    pub fn new(pattern: &Pattern, walk: &Walk) -> Option<Self> {
        if pattern.sleeves.is_empty() {
            return None;
        }
        // Horizontal clearance at a nominal 31 cm upper arm. The fitter
        // opens the arms to make room for a second sleeve. Spend that
        // clearance once, keeping the two layers together on a bent arm.
        let room = ramp(0.018, 0.030, 0.31 * walk.spread.sin());
        let panels = pattern
            .nodes
            .iter()
            .zip(&pattern.sleeves)
            .map(|(node, &sleeve)| {
                let p = node.point;
                let z = p.z - 0.674 * walk.stature;
                if z < 0.903 && sleeve == 0 {
                    Panel::Skirt {
                        drop: 0.56 * ramp(0.886, 0.595, z),
                        front: ramp(0., -0.096, p.y) * ramp(0.896, 0.810, z),
                    }
                } else if let Some(fit) = Sleeve::fit(p, walk.stature, sleeve != 0, room) {
                    Panel::Sleeve {
                        side: usize::from(p.x > 0.),
                        fit,
                    }
                } else {
                    Panel::Fixed
                }
            })
            .collect();
        Some(Self {
            legs: [0, 1].map(|i| Leg::new(side(i), walk.stature)),
            panels,
        })
    }

    pub fn pose(&self, frame: &Frame) -> Support<'_> {
        let pelvis = frame.joints[PELVIS];
        let sides = [0, 1].map(|i| {
            let k = limb(i);
            let leg = &self.legs[i];
            let hip = pelvis.point(leg.hip);
            let knee = frame.joints[k + THIGH].point(leg.knee);
            let advance = (hip.y - knee.y - (leg.hip.y - leg.knee.y)).max(0.);
            Limb {
                arm: Arm::pose(frame, i),
                knee,
                span: hip - knee,
                inverse_height: (hip.z - knee.z).max(0.12).recip(),
                swing: 0.425 * advance * ramp(0.07, 0.195, advance),
            }
        });
        // A hanging panel needs vertical space under the pelvis. Fade just
        // the standing drape as the wearer tips over or both knees tuck up.
        // The sewn panel still follows the skinned thighs and the cloth sim.
        let upright = ramp(0.94, 0.997, (pelvis.rotation * Vec3::Z).z);
        let [a, b] = sides.each_ref().map(|side| side.span.z);
        let thigh = self.legs[0].hip.z - self.legs[0].knee.z;
        let tucked =
            ramp(0.89 * thigh, 0.69 * thigh, a.max(b)) * ramp(0.85 * thigh, 0.62 * thigh, a.min(b));
        let standing = upright.min(1. - tucked);
        // A wide stance stretches the hem between the two thighs.
        let tension = ramp(0.209, 0.254, sides[1].knee.x - sides[0].knee.x);
        Support {
            pelvis,
            standing,
            sides,
            panels: &self.panels,
            tension,
        }
    }
}

struct Limb {
    arm: Arm,
    knee: Vec3,
    span: Vec3,
    inverse_height: f32,
    swing: f32,
}

impl Limb {
    // The raised knee pulls the front of the shirt over the thigh. Taper
    // the effect across the leg and back to the hip. Both knees can support
    // the centre seam, even when the wearer changes direction.
    fn reach(&self, p: Vec3) -> f32 {
        let along = ((p.z - self.knee.z) * self.inverse_height).clamp(0., 1.);
        let centre = self.knee.x + along * self.span.x;
        let radius = 0.115 + 0.099 * along;
        let lateral = (p.x - centre) / radius;
        self.swing * (1. - along) * (1. - lateral * lateral).max(0.)
    }
}

pub(super) struct Support<'a> {
    pelvis: Rigid,
    tension: f32,
    standing: f32,
    sides: [Limb; 2],
    panels: &'a [Panel],
}

impl Support<'_> {
    pub fn point(&self, i: usize, skin: Rigid, node: Node, mut p: Vec3, outward: Vec3) -> Vec3 {
        match self.panels[i] {
            Panel::Skirt { drop, front } => {
                if self.standing <= 0. {
                    return p;
                }
                let attached = p;
                let hanging = self.pelvis.point(node.point);
                let on_leg = p - (skin.rotation * Vec3::Z) * ((p.z - hanging.z) * drop);
                let suspended = p + (hanging - p) * Vec3::new(0., 1.19, 1.58) * drop;
                p = on_leg.lerp(suspended, self.tension * front * 0.85);
                if front > 0. {
                    p.y -= front
                        * (1. + 0.46 * self.tension)
                        * self.sides[0].reach(p).max(self.sides[1].reach(p));
                }
                if self.standing < 1. {
                    p = attached.lerp(p, self.standing);
                }
            }
            Panel::Sleeve { side, fit } => p += fit.offset(&self.sides[side].arm, outward),
            Panel::Fixed => {}
        }
        p
    }
}
