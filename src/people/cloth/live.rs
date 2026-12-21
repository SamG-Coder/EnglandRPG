//! Fitted garments follow the measured path of the player, including turns,
//! blocked steps and changes in ground height. Keep positions near zero:
//! subtracting two village coordinates at every node costs visible precision.
use super::{Air, Frame, Garment, Quat, RATE, Rigid, Sample, Simulation, Vec3, solve_panels};

impl Garment {
    fn change_basis(&mut self, previous: Rigid) {
        for p in &mut self.positions {
            *p = previous.point(*p);
        }
        for p in &mut self.goal {
            *p = previous.point(*p);
        }
        for v in &mut self.velocity {
            *v = previous.rotation * *v;
        }
    }
}

impl Simulation {
    pub(crate) fn pose(&mut self, frame: &Frame, weather: Sample) -> &[super::Correction] {
        let Some(facing) = frame.facing else {
            return self.sample(frame.time, weather);
        };
        self.tick = None;
        let inverse = facing.conjugate();
        let mut air = Air {
            velocity: inverse * Vec3::new(1., 0.33, 0.) * (weather.drift * 6.5),
            moisture: weather.wetness,
            ticks: 1.,
        };
        let previous = self.previous.as_ref().filter(|last| {
            let dt = frame.time - last.time;
            (0.0..=0.15).contains(&dt) && last.root.distance_squared(frame.root) < 0.81
        });
        self.substeps.clear();
        let mut transport = None;
        if let Some(last) = previous {
            if frame.time == last.time && frame.root == last.root && frame.facing == last.facing {
                return &self.next;
            }
            // Transport the old state once. Translation and angular inertia
            // then emerge from the same support motion as fabric on a limb.
            let basis = Rigid {
                rotation: inverse * last.facing.expect("live frame"),
                offset: inverse * (last.root - frame.root),
            };
            transport = Some(basis);
            let elapsed = (frame.time - last.time) * RATE;
            let steps = (elapsed.round() as u32).max(1);
            air.ticks = (elapsed / steps as f32).max(0.02);
            for i in 1..steps {
                let t = i as f32 / steps as f32;
                let turn = basis.rotation.lerp(Quat::IDENTITY, t);
                let intermediate = Frame {
                    root: basis.offset * (1. - t),
                    joints: std::array::from_fn(|j| {
                        let a = last.joints[j];
                        let b = frame.joints[j];
                        Rigid {
                            rotation: turn * a.rotation.lerp(b.rotation, t),
                            offset: turn * a.offset.lerp(b.offset, t),
                        }
                    }),
                    time: last.time + t * (frame.time - last.time),
                    facing: None,
                };
                self.substeps.push(intermediate);
            }
        }
        // Always finish on the actual rendered pose. Extrapolating even one
        // substep on a quick stop would slide the cuff past the wrist.
        let local = Frame {
            root: Vec3::ZERO,
            ..frame.clone()
        };
        // A panel needs all integration ticks in order, but only its last
        // surface is drawn. Send each garment to a worker just once per frame.
        solve_panels(&mut self.garments, &mut self.next, &|garment, out| {
            if let Some(basis) = transport {
                garment.change_basis(basis);
            }
            for step in &self.substeps {
                garment.integrate(step, false, air, None);
            }
            garment.integrate(&local, transport.is_none(), air, Some(out));
        });
        self.previous = Some(frame.clone());
        &self.next
    }
}
