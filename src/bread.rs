//! Carry one finished load between two real work tops. Keep the rest
//! mesh in its authored world pose and move its members as one rigid body.
use crate::{
    footing::{EYE, Footing},
    motion::{Kind, Pose},
    scene::{Camera, Scene},
};
use anyhow::{Context, Result, ensure};
use glam::{Mat4, Vec2, Vec3};
use serde::Deserialize;

#[derive(Clone, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Trough {
    parts: [String; 3],
    origin: [f32; 3],
    counter: [f32; 3],
    reach: f32,
    worktop: f32,
    forward: f32,
    lift: f32,
    half_width: f32,
    half_depth: f32,
    height: f32,
    #[serde(skip)]
    members: [usize; 3],
}

impl Trough {
    pub fn bind(&mut self, scene: &mut Scene) -> Result<()> {
        for p in self.boards() {
            ensure!(
                p.is_finite() && p.abs().max_element() < 10000.,
                "invalid serving position"
            );
        }
        ensure!(
            (0.35..=0.75).contains(&self.reach)
                && (0.25..self.reach).contains(&self.forward)
                && (0.55..=0.85).contains(&self.worktop)
                && (0.1..=0.4).contains(&self.lift)
                && (0.18..=0.55).contains(&self.half_width)
                && (0.1..=0.35).contains(&self.half_depth)
                && (0.08..=0.32).contains(&self.height),
            "invalid two-handed load dimensions"
        );
        for (member, name) in self.members.iter_mut().zip(&self.parts) {
            let mut parts = scene
                .parts
                .iter_mut()
                .enumerate()
                .filter(|(_, p)| &p.name == name);
            let (id, part) = parts.next().context("missing carried mesh")?;
            ensure!(
                parts.next().is_none() && part.kind == Kind::Static,
                "invalid carried mesh {name}"
            );
            *member = id;
            part.kind = Kind::Interactive;
        }
        Ok(())
    }

    fn boards(&self) -> [Vec3; 2] {
        [self.origin.into(), self.counter.into()]
    }
    fn stance(&self, end: bool) -> Vec2 {
        self.boards()[end as usize].truncate() - self.reach * Vec2::X
    }
    fn held(&self, eye: Vec3, along: Vec2) -> Load {
        Load {
            base: eye
                + along.extend(0.) * self.forward
                + Vec3::Z * (self.lift + self.worktop - EYE),
            along,
        }
    }
    fn admits(&self, floor: &Footing, load: Load) -> bool {
        floor.admits(
            load.base,
            load.along,
            Vec2::new(self.half_depth, self.half_width),
            self.boards(),
        )
    }
}

#[cfg(test)]
pub fn verify_route(scene: &Scene, floor: &Footing) {
    use crate::motion::Time;
    let mut job = Errand::new(scene).unwrap();
    let mut camera = crate::visits::Visits::new(scene, Some(floor))
        .at(winit::keyboard::KeyCode::Digit3)
        .unwrap();
    assert!(!job.interact(scene.camera, floor));
    assert!(job.interact(camera, floor));
    let mut pose = scene.pose(Time::default()).unwrap();
    let step = |job: &mut Errand, c: &mut Camera, delta: Vec3| {
        let before = c.eye;
        c.eye = floor.step(before, delta);
        job.advance(floor, before, c, 1. / 30.);
        assert!(floor.clear(c.eye.truncate()));
        assert!(job.item.admits(floor, job.load));
    };
    for _ in 0..50 {
        step(&mut job, &mut camera, Vec3::ZERO);
    }
    assert!(matches!(job.stage, Stage::Carrying));
    // A shut gate is a reason to turn back. Carry the load away, return
    // to the same table and leave the item available for a second lift.
    let first = camera.eye;
    for dir in [-1., 1.] {
        for _ in 0..23 {
            step(&mut job, &mut camera, Vec3::X * dir * 0.022);
        }
    }
    assert!(camera.eye.abs_diff_eq(first, 0.0001));
    assert!(job.hint(camera).contains("Put it back"));
    assert!(job.interact(camera, floor));
    for _ in 0..50 {
        step(&mut job, &mut camera, Vec3::ZERO);
    }
    assert!(!job.busy() && matches!(job.stage, Stage::Waiting));
    job.apply(&mut pose);
    assert!(
        job.item
            .members
            .iter()
            .all(|&i| pose.transforms[i] == Mat4::IDENTITY)
    );
    assert!(job.interact(camera, floor));
    for _ in 0..50 {
        step(&mut job, &mut camera, Vec3::ZERO);
    }
    assert!(matches!(job.stage, Stage::Carrying));
    let mut length = 0.;
    let route = [
        [-5.973, 15.806],
        [-7.35, 15.806],
        [-7.35, 9.70],
        [1.35, 9.70],
        [2.50, 9.70],
        [2.25, 3.],
        [2.55, -5.],
        [2.4, -14.],
        [2.24, -19.8],
        [1.78, -24.],
        [-0.31, -31.],
        [-1.8, -39.],
        [-2.8, -45.],
        [-1.6, -53.],
        [-1.6, -55.],
        [9.34, -55.],
        [9.34, -53.04],
        [10.603, -53.04],
    ];
    for (i, xy) in route.into_iter().enumerate() {
        let goal = Vec2::from(xy);
        let distance = camera.eye.truncate().distance(goal);
        length += distance;
        if i > 0 {
            let direction = (goal - camera.eye.truncate()).normalize();
            camera.forward = direction.extend(-0.32).normalize();
            for _ in 0..40 {
                step(&mut job, &mut camera, Vec3::ZERO);
            }
            assert!(job.load.along.dot(direction) > 0.999, "blocked turn at {i}");
        }
        let steps = (distance * 30.).ceil() as u32;
        for r in (1..=steps).rev() {
            let delta = (goal - camera.eye.truncate()) / (r as f32);
            step(&mut job, &mut camera, delta.extend(0.));
        }
        assert!(
            camera.eye.truncate().abs_diff_eq(goal, 0.001),
            "blocked at {i} {:?} for {goal}",
            camera.eye
        );
    }
    assert!(job.interact(camera, floor));
    for _ in 0..50 {
        step(&mut job, &mut camera, Vec3::ZERO);
    }
    assert!(matches!(job.stage, Stage::Delivered));
    assert!(!job.interact(camera, floor));
    job.apply(&mut pose);
    for i in job.item.members {
        assert!(
            pose.transforms[i]
                .transform_point3(job.item.origin.into())
                .abs_diff_eq(job.item.counter.into(), 0.00002)
        );
    }
    job.reset();
    job.apply(&mut pose);
    assert!(
        job.item
            .members
            .iter()
            .all(|&i| pose.transforms[i] == Mat4::IDENTITY)
    );
    println!("Delivered and reset the trough over {length:.2} m");
}

/// Where the trough is.
#[derive(Clone, Copy, Debug)]
pub struct Load {
    base: Vec3,
    along: Vec2,
}

impl Load {
    pub fn between(self, end: Self, t: f32) -> Self {
        Self {
            base: self.base.lerp(end.base, t),
            along: self.along.lerp(end.along, t).normalize_or(end.along),
        }
    }

    fn transform(self, origin: Vec3) -> Mat4 {
        // Both boards face west. The stored trough points straight east.
        let x = self.along.extend(0.);
        let y = self.along.perp().extend(0.);
        Mat4::from_cols(
            x.extend(0.),
            y.extend(0.),
            Vec3::Z.extend(0.),
            (self.base - x * origin.x - y * origin.y - Vec3::Z * origin.z).extend(1.),
        )
    }
}

#[derive(Clone, Copy, Debug)]
enum Transfer {
    Lift,
    Return,
    Deliver,
}

#[derive(Clone, Copy, Debug)]
enum Stage {
    Waiting,
    Handling {
        transfer: Transfer,
        elapsed: f32,
        from: Camera,
        load: Load,
    },
    Carrying,
    Delivered,
}

pub struct Errand {
    item: Trough,
    stage: Stage,
    load: Load,
    obstructed: bool,
}

fn ease(t: f32) -> f32 {
    let s = t.clamp(0., 1.);
    s * s * (3. - 2. * s)
}
fn rotate(a: Vec2, b: Vec2, t: f32) -> Vec2 {
    Vec2::from_angle(a.perp_dot(b).atan2(a.dot(b)) * t)
        .rotate(a)
        .normalize()
}

impl Errand {
    pub fn new(scene: &Scene) -> Option<Self> {
        let item = scene.site.as_ref()?.trough.clone()?;
        let load = Load {
            base: item.origin.into(),
            along: Vec2::X,
        };
        Some(Self {
            stage: Stage::Waiting,
            load,
            item,
            obstructed: false,
        })
    }

    pub fn reset(&mut self) {
        self.stage = Stage::Waiting;
        self.load = Load {
            base: self.item.origin.into(),
            along: Vec2::X,
        };
        self.obstructed = false;
    }
    pub fn busy(&self) -> bool {
        matches!(self.stage, Stage::Handling { .. } | Stage::Carrying)
    }
    pub fn load(&self) -> Load {
        self.load
    }
    #[cfg(test)]
    pub fn apply(&self, pose: &mut Pose) {
        self.show(pose, self.load);
    }
    pub fn show(&self, pose: &mut Pose, load: Load) {
        let transform = load.transform(self.item.origin.into());
        for id in self.item.members {
            pose.transforms[id] = transform;
        }
    }

    fn near(&self, c: Camera, end: bool) -> bool {
        let goal = self.item.boards()[end as usize] + 0.1 * Vec3::Z;
        let v = goal - c.eye;
        (0.32..=1.3).contains(&v.x)
            && v.y.abs() < 0.68
            && v.z.abs() < 1.15
            && c.forward.dot(v.normalize_or_zero()) > 0.42
    }

    pub fn hint(&self, c: Camera) -> &'static str {
        match self.stage {
            Stage::Waiting if self.near(c, false) => "X   Lift the dough trough",
            Stage::Carrying if self.near(c, true) => "X   Set the dough on the oven board",
            Stage::Carrying if self.near(c, false) => {
                "Back away towards the door       X   Put it back"
            }
            Stage::Carrying if self.obstructed => "Leave room for the trough",
            Stage::Carrying if c.eye.y > 12. => "Back away and turn towards the open door",
            Stage::Carrying if c.eye.x < 0. && c.eye.y > 1. => {
                "Go through the yard gate to the lane"
            }
            Stage::Carrying if c.eye.y > -47. => "Follow the lane downhill to the oven",
            Stage::Carrying if c.eye.y < -63. => "Head back up the lane to the oven",
            Stage::Carrying => "Set the trough on the left as you face the oven",
            Stage::Delivered if self.near(c, true) => "The dough is ready for the oven",
            _ => "",
        }
    }

    pub fn interact(&mut self, c: Camera, floor: &Footing) -> bool {
        let transfer = match self.stage {
            Stage::Waiting if self.near(c, false) => Transfer::Lift,
            Stage::Carrying if self.near(c, true) => Transfer::Deliver,
            Stage::Carrying if self.near(c, false) => Transfer::Return,
            _ => return false,
        };
        // Resolve the last small alignment before lifting. Reject a reach
        // through a blocked corner even if both endpoints are clear.
        let mut prev = c.eye;
        for i in 1..=160 {
            let (eye, load) = self.handling(floor, c, self.load, transfer, i as f32 / 160.);
            let walk = floor.step(prev, eye.eye - prev);
            if !walk.abs_diff_eq(eye.eye, 0.0002) || !self.item.admits(floor, load) {
                return false;
            }
            prev = walk;
        }
        self.stage = Stage::Handling {
            transfer,
            elapsed: 0.,
            from: c,
            load: self.load,
        };
        self.obstructed = false;
        true
    }

    fn handling(
        &self,
        floor: &Footing,
        from: Camera,
        start: Load,
        transfer: Transfer,
        t: f32,
    ) -> (Camera, Load) {
        let end = matches!(transfer, Transfer::Deliver);
        let put_down = !matches!(transfer, Transfer::Lift);
        let align = ease(t / 0.33);
        let extend = ease((t - 0.33) / 0.26);
        let vertical = ease((t - 0.59) / 0.41);
        let top = self.item.boards()[end as usize];
        let xy = from.eye.truncate().lerp(self.item.stance(end), align);
        let eye = floor.step(xy.extend(0.), Vec3::ZERO);
        let mut camera = from;
        camera.eye = eye;
        let along = if put_down && align < 1. {
            rotate(start.along, Vec2::X, align)
        } else {
            Vec2::X
        };
        let swing = self.item.held(eye, along);
        let base = if put_down && t >= 1. {
            top
        } else if put_down {
            let over = swing.base.lerp(top.truncate().extend(swing.base.z), extend);
            over.lerp(top, vertical)
        } else {
            let raised = top.lerp(top.truncate().extend(swing.base.z), ease((t - 0.33) / 0.41));
            raised.lerp(swing.base, ease((t - 0.74) / 0.26))
        };
        let aim = (top + Vec3::Z * 0.1 - eye).normalize();
        camera.forward = from.forward.lerp(aim, align).normalize();
        (camera, Load { base, along })
    }

    /// Use separate body and load headings. The player can look through
    /// the doorway before there is room for the load to turn.
    pub fn advance(&mut self, floor: &Footing, old_eye: Vec3, c: &mut Camera, dt: f32) {
        match self.stage {
            Stage::Handling {
                transfer,
                elapsed,
                from,
                load,
            } => {
                let elapsed = elapsed + dt;
                let t = (elapsed / 1.57).min(1.);
                (*c, self.load) = self.handling(floor, from, load, transfer, t);
                self.stage = if t < 1. {
                    Stage::Handling {
                        transfer,
                        elapsed,
                        from,
                        load,
                    }
                } else {
                    match transfer {
                        Transfer::Lift => Stage::Carrying,
                        Transfer::Return => Stage::Waiting,
                        Transfer::Deliver => Stage::Delivered,
                    }
                };
            }
            Stage::Carrying => {
                let target = c.forward.truncate().normalize_or_zero();
                let yaw = self
                    .load
                    .along
                    .perp_dot(target)
                    .atan2(self.load.along.dot(target));
                let angle = yaw.clamp(-2.65 * dt, 2.65 * dt);
                let distance = old_eye.distance(c.eye);
                let steps = ((distance + 0.8 * angle.abs()) / 0.009).ceil().max(1.) as u32;
                let turn = Vec2::from_angle(angle / steps as f32);
                let delta = (c.eye - old_eye) / steps as f32;
                c.eye = old_eye;
                self.obstructed = false;
                for _ in 0..steps {
                    let heading = turn.rotate(self.load.along).normalize();
                    let turned = self.item.held(c.eye, heading);
                    if self.item.admits(floor, turned) {
                        self.load = turned;
                    } else {
                        self.obstructed = true;
                    }
                    let next = floor.step(c.eye, delta);
                    let moved = self.item.held(next, self.load.along);
                    if self.item.admits(floor, moved) {
                        self.load = moved;
                        c.eye = next;
                    } else {
                        self.obstructed = true;
                    }
                }
            }
            _ => {}
        }
    }
}
