//! Material-space marks shared by the primary ray and secondary bounces.
mod droplet;
mod stains;
use super::{Anatomy, DROPS, Footing, Frame, Pose, STOWED, anatomy::Hit};
use droplet::Drop;
use glam::{Mat4, Vec3, Vec4};
use stains::{Charts, Patch};

#[repr(C)]
#[derive(Clone, Copy, Debug, bytemuck::Pod, bytemuck::Zeroable)]
pub(crate) struct Marks {
    bounds: [[Vec4; 2]; 5],
    rows: [[Vec4; 3]; 64],
}

struct Source {
    actor: usize,
    joint: usize,
    anchor: Vec3,
    normal: Vec3,
    flow: f32,
    delay: f32,
    age: f32,
}

pub(super) struct Effects {
    charts: Charts,
    sources: Vec<Source>,
    drops: [Option<Drop>; DROPS],
    next: usize,
    seed: u32,
    transferred: u32,
}

impl Default for Effects {
    fn default() -> Self {
        Self {
            charts: Charts::default(),
            sources: Vec::new(),
            drops: [None; DROPS],
            next: 0,
            seed: 1368,
            transferred: 0,
        }
    }
}

impl Effects {
    fn random(&mut self) -> f32 {
        self.seed = self.seed.wrapping_mul(1664525).wrapping_add(1013904223);
        (self.seed >> 8) as f32 / 16777216.
    }

    fn emit(&mut self, position: Vec3, velocity: Vec3) {
        self.drops[self.next] = Some(Drop {
            position,
            velocity,
            age: 0.,
        });
        self.next = (self.next + 1) % DROPS;
    }

    pub fn contact(
        &mut self,
        owner: usize,
        target: usize,
        hit: Hit,
        frame: &Frame,
        anatomy: &Anatomy,
        sword: Mat4,
    ) {
        if !hit.cuts() {
            return;
        }
        let bone = frame.placement(false) * frame.joints[hit.joint].matrix();
        let inverse = bone.inverse();
        let forward = hit.velocity.normalize_or(Vec3::X);
        let surface = anatomy.clothing(hit, inverse.transform_vector3(forward));
        let point = bone.transform_point3(surface);
        let spine = sword.z_axis.truncate();
        let normal = (-forward)
            .reject_from_normalized(spine)
            .normalize_or(-forward);
        let down = Vec3::NEG_Z.reject_from_normalized(normal);
        let length = 0.5 * hit.opening();
        let width = 0.009 + hit.loss() * 0.032;
        self.charts.add(
            1 + target,
            Patch::new(point, normal, spine * 0.74 + down * 0.26, length, width).local(inverse),
        );
        for _ in 0..3 {
            let fleck = 0.004 + self.random() * 0.009;
            let p = point
                + spine * (length * (self.random() * 2.8 - 1.4))
                + down * (width * self.random() * 2.1);
            self.charts.add(
                1 + target,
                Patch::new(p, normal, down, fleck, fleck * 0.61).local(inverse),
            );
        }
        let z = 0.051 + 0.695 * hit.along;
        let edge = if forward.dot(sword.x_axis.truncate()) > 0. {
            1.
        } else {
            -1.
        };
        let blade_centre = Vec3::new(edge * (1. - hit.along) * 0.014, 0., z);
        self.charts.add(
            3 + owner,
            Patch::new(
                blade_centre,
                Vec3::Y,
                Vec3::Z,
                1.4 * length,
                0.007 + 0.007 * hit.energy,
            ),
        );
        if self.sources.len() >= 8 {
            self.sources.remove(0);
        }
        self.sources.push(Source {
            actor: target,
            joint: hit.joint,
            anchor: surface,
            normal: inverse.transform_vector3(normal),
            flow: hit.loss(),
            delay: 0.19,
            age: 0.,
        });
        let count = (3. + hit.energy * 12.).round() as usize;
        for _ in 0..count {
            let aside = spine * (self.random() * 2. - 1.);
            let tangent = spine.cross(normal) * (self.random() * 2. - 1.);
            let lift = Vec3::Z * (self.random() - 0.45);
            let spray = (aside + tangent + lift) * (0.56 + hit.energy * 1.34);
            let drift = hit.velocity * (0.04 + self.random() * 0.18);
            let velocity = spray + drift + normal * (0.89 + self.random() * 1.58);
            self.emit(point + normal * 0.019 + aside * length * 0.58, velocity);
        }
    }

    pub fn advance(&mut self, frames: &[Frame; 2], flow: [f32; 2], dt: f32, floor: &Footing) {
        self.charts.tick(dt);
        for slot in &mut self.drops {
            if let Some(drop) = slot {
                if let Some(patch) = drop.advance(dt, floor) {
                    self.charts.add(0, patch);
                    self.transferred += 1;
                    *slot = None;
                } else if drop.age > 3. {
                    *slot = None;
                }
            }
        }
        for i in 0..self.sources.len() {
            let s = &mut self.sources[i];
            s.age += dt;
            s.delay -= dt;
            if s.delay > 0. || flow[s.actor] <= 0. {
                continue;
            }
            let joint = frames[s.actor].placement(false) * frames[s.actor].joints[s.joint].matrix();
            let n = joint.transform_vector3(s.normal);
            let p = joint.transform_point3(s.anchor) + n * 0.028;
            s.delay = (0.62 / (0.45 + s.flow * 4.)) * (1. + s.age * 0.075);
            let velocity = n * (0.18 + 0.23 * self.random()) - Vec3::Z * 0.13;
            self.emit(p, velocity);
        }
        self.sources.retain(|s| s.age < 18. && flow[s.actor] > 0.);
    }

    pub fn apply(&self, pose: &mut Pose, slots: &[usize], behind: f32) {
        for (drop, part) in self.drops.iter().zip(slots) {
            pose.transforms[*part] =
                drop.map_or_else(|| STOWED.matrix(), |drop| drop.transform(behind));
        }
        pose.marks = self.charts.pack();
    }

    pub fn report(&self) -> serde_json::Value {
        serde_json::json!({"sources":self.sources.len(),"patches":self.charts.len(),
            "in_flight":self.drops.iter().flatten().count(),"transfers":self.transferred})
    }
}
