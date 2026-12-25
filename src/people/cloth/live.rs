//! Fitted garments follow the measured path of the player, including turns,
//! blocked steps and changes in ground height. Keep positions near zero:
//! subtracting two village coordinates at every node costs visible precision.
use super::{
    Air, Frame, Garment, Quat, RATE, Rigid, Sample, Simulation, Vec2, Vec3,
    hung::{BEGIN, Ground, SETTLE},
    saddle::Saddle,
    solve_panels,
};
use crate::people::{JOINTS, Press, skeleton::carrier};

/// Hanging cloth meets the skin afresh at least once in so many steps.
const STRIDE: usize = 3;
/// Steps from one pose to the next for whoever is seen again. To let a gown
/// come to rest anew takes six times as long, and the picture waits for it.
const AGAIN: f32 = 6.;

impl Rigid {
    /// The first part of the turn about its own axis, with its slide.
    fn part(self, t: f32) -> Self {
        let q = self.rotation * self.rotation.w.signum();
        let size = q.xyz().length();
        if size < 1e-5 {
            return Self {
                rotation: Quat::IDENTITY.lerp(q, t),
                offset: self.offset * t,
            };
        }
        let axis = q.xyz() / size;
        let half = size.atan2(q.w);
        let turn = |angle: f32| Quat::from_axis_angle(axis, angle);
        let slide = axis * self.offset.dot(axis);
        let across = turn((t - 1.) * half) * (self.offset - slide);
        Self {
            rotation: turn(2. * t * half),
            offset: slide * t + across * ((t * half).sin() / size),
        }
    }
}

/// The saddle below him.
pub(super) fn saddle(frame: &Frame) -> Option<Saddle> {
    match frame.press {
        Some(Press::Saddle(it)) => Some(it),
        _ => None,
    }
}

/// The way from one pose to the next. Every limb turns about its own joint.
/// A straight line between two poses would pull an arm out of its sleeve.
pub(super) struct Way {
    /// Joint against its carrier at first, and the movement of that.
    links: [[Rigid; 2]; JOINTS],
}

impl Way {
    pub fn new(from: &[Rigid; JOINTS], to: &[Rigid; JOINTS]) -> Self {
        let local = |all: &[Rigid; JOINTS], j: usize| match carrier(j) {
            Some(k) => all[k].undo().then(all[j]),
            None => all[j],
        };
        Self {
            links: std::array::from_fn(|j| {
                let first = local(from, j);
                [first, first.undo().then(local(to, j))]
            }),
        }
    }

    pub fn at(&self, t: f32) -> [Rigid; JOINTS] {
        let mut all = [Rigid::ID; JOINTS];
        for (j, [first, moved]) in self.links.iter().enumerate() {
            let own = first.then(moved.part(t));
            all[j] = carrier(j).map_or(own, |k| all[k].then(own));
        }
        all
    }
}

impl Simulation {
    /// The ground under the wearer as a plane in his own frame.
    fn footing(&self, frame: &Frame, facing: Quat) -> Option<Ground> {
        const REACH: f32 = 0.4;
        let height = self.ground.as_ref()?;
        let centre = frame.root + facing * frame.joints[0].point(Vec3::Z);
        let at = |x: f32, y: f32| height(centre.truncate() + REACH * Vec2::new(x, y));
        let sides = [at(-1., 0.), at(1., 0.), at(0., -1.), at(0., 1.)];
        let slope = Vec2::new(sides[1] - sides[0], sides[3] - sides[2]) / (2. * REACH);
        let normal = Vec3::new(-slope.x, -slope.y, 1.).normalize();
        let level = 0.25 * sides.iter().sum::<f32>();
        Some(Ground {
            normal: facing.conjugate() * normal,
            height: normal.dot(centre.truncate().extend(level) - frame.root),
        })
    }

    pub(crate) fn pose(&mut self, frame: &Frame, weather: Sample) -> &[super::Correction] {
        let Some(facing) = frame.facing else {
            return self.sample(frame.time, weather);
        };
        self.tick = None;
        let inverse = facing.conjugate();
        let mut air = Air {
            velocity: inverse * Vec3::new(1., 0.33, 0.) * (weather.drift * 6.5),
            moisture: weather.wetness,
            water: frame.bath.unwrap_or(super::DRY),
            ticks: 1.,
        };
        let follows = |last: &Frame| {
            let dt = frame.time - last.time;
            (0.0..=0.15).contains(&dt) && last.root.distance_squared(frame.root) < 0.81
        };
        if let Some(last) = self
            .previous
            .as_mut()
            .filter(|it| frame.again && !follows(it))
        {
            (last.root, last.facing) = (frame.root, frame.facing);
            last.time = frame.time - AGAIN / RATE;
        }
        let previous = self.previous.as_ref().filter(|last| follows(last));
        self.substeps.clear();
        let mut transport = None;
        let mut still = false;
        if let Some(last) = previous {
            still =
                frame.time == last.time && frame.root == last.root && frame.facing == last.facing;
            if still && !self.worn.contains(&super::Worn::Fresh) {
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
            let from = last.joints.map(|a| Rigid {
                rotation: basis.rotation * a.rotation,
                offset: basis.rotation * a.offset,
            });
            let way = Way::new(&from, &frame.joints);
            let turned = Rigid {
                offset: Vec3::ZERO,
                ..basis
            };
            let saddle = saddle(frame);
            let past = self::saddle(last).map_or(saddle, |it| Some(it.seen(turned)));
            for i in 1..steps {
                let t = i as f32 / steps as f32;
                self.substeps.push(Frame {
                    root: basis.offset * (1. - t),
                    joints: way.at(t),
                    time: last.time + t * (frame.time - last.time),
                    facing: None,
                    press: saddle
                        .zip(past)
                        .map(|(now, was)| Press::Saddle(was.between(now, t))),
                    bath: None,
                    again: false,
                });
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
        let ground = self.footing(frame, facing);
        let solve = |garment: &mut Garment, fresh: bool, out: &mut [super::Correction]| {
            // What has just gone on has no past.
            let past = transport.filter(|_| !fresh);
            let (reset, air) = match past {
                Some(_) if still => return,
                Some(_) => (false, air),
                None => (true, Air { ticks: 1., ..air }),
            };
            let substeps = if reset { &[] } else { &self.substeps[..] };
            match garment {
                Garment::Close(garment) => {
                    if let Some(basis) = past {
                        garment.change_basis(basis);
                    }
                    if !garment.still {
                        for step in substeps {
                            garment.integrate(step, false, air, None);
                        }
                    }
                    garment.integrate(&local, reset, air, Some(out));
                }
                Garment::Hung(garment) => {
                    if let Some(basis) = past {
                        garment.change_basis(basis);
                    }
                    let mut left = substeps.len() + 1;
                    for steps in substeps.chunks_exact(STRIDE) {
                        if left > STRIDE {
                            let next = &steps[STRIDE - 1];
                            garment.integrate(next, STRIDE as u32, false, air, ground, None);
                            left -= STRIDE;
                        }
                    }
                    let steps = match (past, transport) {
                        (Some(_), _) => left as u32,
                        (None, None) => SETTLE,
                        // He has just put it on. It settles in the pictures
                        // that follow, unless the clock stands still.
                        (None, Some(_)) => {
                            garment.renew();
                            if still { SETTLE } else { BEGIN }
                        }
                    };
                    garment.integrate(&local, steps, reset, air, ground, Some(out));
                }
            }
        };
        solve_panels(&mut self.garments, &mut self.worn, &mut self.next, &solve);
        self.previous = Some(frame.clone());
        &self.next
    }
}
