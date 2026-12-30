//! Where the small things are. A system says in every picture what it shows
//! and at which place. Whatever nobody shows is out of sight.
use crate::{
    motion::{AWAY, Pose},
    scene::Scene,
};
use glam::{Mat4, Quat, Vec2, Vec3};
use std::{f32::consts::FRAC_PI_2, ops::Range};

/// Who shows something: the name of the system and a number of its choice.
pub(in crate::viewer) type Holder = (&'static str, u64);

struct Copy {
    name: String,
    parts: Range<usize>,
    /// The two corners of the box round it.
    low: Vec3,
    high: Vec3,
    holder: Option<Holder>,
    at: Option<Mat4>,
    /// Parts that are somewhere else in this picture.
    apart: Vec<(usize, Mat4)>,
}

impl Copy {
    /// How it rests on its broadest side, or on its foot, and its size then.
    /// The long side goes from south to north.
    fn rest(&self, upright: bool) -> (Quat, Vec3) {
        let size = self.high - self.low;
        let thin = [(size.z, Vec3::Z), (size.y, Vec3::Y), (size.x, Vec3::X)]
            .into_iter()
            .take(if upright { 1 } else { 3 })
            .min_by(|a, b| a.0.total_cmp(&b.0));
        let down = Quat::from_rotation_arc(thin.map_or(Vec3::Z, |it| it.1), Vec3::Z);
        let size = (down * size).abs();
        if size.x > size.y {
            let turn = Quat::from_rotation_z(FRAC_PI_2);
            (turn * down, Vec3::new(size.y, size.x, size.z))
        } else {
            (down, size)
        }
    }
}

/// Where something lies.
#[derive(Clone, Copy, Debug)]
pub(in crate::viewer) struct Spot {
    pub at: Vec3,
    /// Its long side lies across this direction, in radians from east.
    pub turn: f32,
    /// The ground there looks this way.
    pub up: Vec3,
}

#[derive(Default)]
pub(in crate::viewer) struct Objects(Vec<Copy>);

impl Objects {
    pub fn new(scene: &Scene) -> Self {
        let mut all: Vec<Copy> = vec![];
        for it in &scene.objects {
            // The copies of one model follow each other.
            let last = all.last().filter(|last| last.name == it.name);
            let [low, high] = last.map_or_else(
                || {
                    let parts = scene.parts[it.parts.clone()].iter();
                    let corners = parts.flat_map(|part| {
                        let [first, count] = [part.first, part.count].map(|n| 3 * n as usize);
                        &scene.indices[first..first + count]
                    });
                    let points = corners.map(|&i| scene.vertices[i as usize].position.truncate());
                    points.fold([Vec3::MAX, Vec3::MIN], |[low, high], p| {
                        [low.min(p), high.max(p)]
                    })
                },
                |last| [last.low, last.high],
            );
            all.push(Copy {
                name: it.name.clone(),
                parts: it.parts.clone(),
                low,
                high,
                holder: None,
                at: None,
                apart: vec![],
            });
        }
        Self(all)
    }

    /// How many of these can be seen at once.
    pub fn count(&self, name: &str) -> usize {
        self.0.iter().filter(|copy| copy.name == name).count()
    }

    fn model(&self, name: &str) -> Option<&Copy> {
        self.0.iter().find(|copy| copy.name == name)
    }

    /// Half the width and half the length of what one of these covers.
    pub fn covers(&self, name: &str, upright: bool) -> Option<Vec2> {
        let copy = self.model(name)?;
        Some(0.5 * copy.rest(upright).1.truncate())
    }

    /// The two corners of the box round one of these.
    pub fn size(&self, name: &str) -> Option<[Vec3; 2]> {
        self.model(name).map(|copy| [copy.low, copy.high])
    }

    /// Lays one of these down there on its broadest side, or stands it up.
    pub fn lay(&mut self, name: &str, holder: Holder, spot: Spot, upright: bool) -> bool {
        (self.laid(name, spot, upright)).is_some_and(|at| self.put(name, holder, at))
    }

    /// Where it is then.
    pub fn laid(&self, name: &str, spot: Spot, upright: bool) -> Option<Mat4> {
        let copy = self.model(name)?;
        let (rest, size) = copy.rest(upright);
        let base = rest * (0.5 * (copy.low + copy.high)) - 0.5 * size.z * Vec3::Z;
        let turn = Quat::from_rotation_arc(Vec3::Z, spot.up) * Quat::from_rotation_z(spot.turn);
        Some(Mat4::from_rotation_translation(
            turn * rest,
            spot.at - turn * base,
        ))
    }

    /// Shows one of these there. The same holder gets the same copy as in the
    /// last picture, so that its movement is known. False when all copies are
    /// somewhere else.
    pub fn put(&mut self, name: &str, holder: Holder, at: Mat4) -> bool {
        let of = |held: Option<Holder>| {
            let mut copies = self.0.iter();
            copies.position(|c| c.name == name && c.holder == held)
        };
        let Some(i) = of(Some(holder)).or_else(|| of(None)) else {
            return false;
        };
        let copy = &mut self.0[i];
        (copy.holder, copy.at) = (Some(holder), Some(at));
        true
    }

    /// Where the first one is that anybody shows in this picture.
    #[cfg(test)]
    pub fn anywhere(&self, name: &str) -> Option<Vec3> {
        let mut all = self.0.iter().filter(|copy| copy.name == name);
        all.find_map(|copy| copy.at.map(|at| at.w_axis.truncate()))
    }

    /// What one holder had in the last picture another one has from now on.
    pub fn passes(&mut self, name: &str, from: Holder, to: Holder) {
        let has = |it: &Copy, who| it.name == name && it.holder == Some(who);
        if !self.0.iter().any(|it| has(it, to))
            && let Some(copy) = self.0.iter_mut().find(|it| has(it, from))
        {
            copy.holder = Some(to);
        }
    }

    fn held(&mut self, name: &str, holder: Holder) -> Option<&mut Copy> {
        let mut copies = self.0.iter_mut();
        copies.find(|c| c.name == name && c.holder == Some(holder) && c.at.is_some())
    }

    /// Where the one is that this holder shows in this picture.
    pub fn place(&mut self, name: &str, holder: Holder) -> Option<Mat4> {
        self.held(name, holder)?.at
    }

    /// Which part of the scene this part of it is.
    pub fn number(&mut self, name: &str, holder: Holder, part: usize) -> Option<usize> {
        self.held(name, holder)?.parts.clone().nth(part)
    }

    /// One part of it is somewhere else in this picture, or out of sight.
    pub fn part(&mut self, name: &str, holder: Holder, part: usize, at: Mat4) {
        if let Some(copy) = self.held(name, holder)
            && part < copy.parts.len()
        {
            copy.apart.push((part, at));
        }
    }

    /// Whatever goes with him into the place of these is seen here where it was
    /// there. Then the first picture knows how it moves. `last` is the last
    /// picture of the other place, and `first` the same in this one. `goes`
    /// says how far the one has to be moved for the other, and `number` who
    /// holds it here.
    pub fn takes_over(
        &mut self,
        from: &Self,
        last: &Pose,
        first: &mut Pose,
        goes: impl Fn(Holder, Vec3) -> Option<Vec3>,
        number: impl Fn(Holder) -> Holder,
    ) {
        for copy in &from.0 {
            let at = last.transforms[copy.parts.start];
            let by = |holder| goes(holder, at.w_axis.truncate());
            let Some((holder, by)) = copy.holder.and_then(|it| Some((number(it), by(it)?))) else {
                continue;
            };
            let of = |held: Option<Holder>| {
                let mut copies = self.0.iter();
                copies.position(|c| c.name == copy.name && c.holder == held)
            };
            let Some(i) = of(Some(holder)).or_else(|| of(None)) else {
                continue;
            };
            let own = &mut self.0[i];
            own.holder = Some(holder);
            for (to, from) in own.parts.clone().zip(copy.parts.clone()) {
                let at = last.transforms[from];
                first.transforms[to] = if at == AWAY {
                    at
                } else {
                    Mat4::from_translation(by) * at
                };
            }
        }
    }

    /// The picture is complete.
    pub fn show(&mut self, pose: &mut Pose) {
        for copy in &mut self.0 {
            let at = copy.at.take();
            copy.holder = copy.holder.filter(|_| at.is_some());
            pose.transforms[copy.parts.clone()].fill(at.unwrap_or(AWAY));
            for (part, at) in copy.apart.drain(..) {
                pose.transforms[copy.parts.start + part] = at;
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::motion::Time;

    #[test]
    fn a_thing_keeps_its_copy_and_goes_away_when_nobody_shows_it() {
        let models = crate::scene::objects::list().unwrap();
        let room = "fixtures/room/room.json".as_ref();
        let scene = Scene::load_for_view(room, None, None, &[], &[], &models).unwrap();
        let name = models[0].name.as_str();
        let mut objects = Objects::new(&scene);
        let mut pose = scene.pose(Time::default()).unwrap();
        let at = |x: f32| Mat4::from_translation(Vec3::new(x, 0., 1.));
        let place = |pose: &Pose, copy: usize| {
            let parts = scene.objects[copy].parts.clone();
            let first = pose.transforms[parts.start];
            assert!(pose.transforms[parts].iter().all(|m| *m == first));
            first
        };
        assert!(objects.put(name, ("table", 0), at(1.)) && objects.put(name, ("hand", 7), at(2.)));
        objects.show(&mut pose);
        assert_eq!((place(&pose, 0), place(&pose, 1)), (at(1.), at(2.)));
        // The other way round, and each still has its own.
        assert!(objects.put(name, ("hand", 7), at(3.)) && objects.put(name, ("table", 0), at(4.)));
        objects.show(&mut pose);
        assert_eq!((place(&pose, 0), place(&pose, 1)), (at(4.), at(3.)));
        assert!(objects.put(name, ("hand", 7), at(5.)));
        objects.show(&mut pose);
        assert_eq!((place(&pose, 0), place(&pose, 1)), (AWAY, at(5.)));
        for copy in 1..models[0].copies {
            assert!(objects.put(name, ("ground", copy as u64), at(6.)));
        }
        assert!(objects.put(name, ("hand", 7), at(7.)));
        assert!(!objects.put(name, ("ground", 99), at(8.)));
        assert!(!objects.put("a crown", ("hand", 7), at(9.)));
    }

    #[test]
    fn everything_lies_on_the_ground_on_its_broadest_side() {
        let models = crate::scene::objects::list().unwrap();
        let room = "fixtures/room/room.json".as_ref();
        let scene = Scene::load_for_view(room, None, None, &[], &[], &models).unwrap();
        let mut objects = Objects::new(&scene);
        let at = Vec3::new(3., -2., 0.5);
        for model in &models {
            assert_eq!(objects.count(&model.name), model.copies);
            for (upright, turn) in [(false, 0.7), (true, 2.)] {
                let up = Vec3::Z;
                assert!(objects.lay(&model.name, ("ground", 1), Spot { at, turn, up }, upright));
                let copy = objects
                    .0
                    .iter()
                    .find(|copy| copy.name == model.name)
                    .unwrap();
                let pose = copy.at.unwrap();
                let mut box_ = [Vec3::MAX, Vec3::MIN];
                for part in &scene.parts[copy.parts.clone()] {
                    let [first, count] = [part.first, part.count].map(|n| 3 * n as usize);
                    for &i in &scene.indices[first..first + count] {
                        let p = scene.vertices[i as usize].position.truncate();
                        let p = pose.transform_point3(p);
                        box_ = [box_[0].min(p), box_[1].max(p)];
                    }
                }
                let ([low, high], size) = (box_, copy.high - copy.low);
                let tall = if upright { size.z } else { size.min_element() };
                assert!((low.z - at.z).abs() < 1e-3, "{} {low}", model.name);
                assert!((high.z - at.z - tall).abs() < 1e-3, "{} {high}", model.name);
                let middle = 0.5 * (low + high) - at;
                assert!(middle.truncate().length() < 0.35 * size.max_element());
                let half = objects.covers(&model.name, upright).unwrap();
                assert!(half.x <= half.y && half.y <= 0.5 * size.max_element() + 1e-4);
            }
        }
        // It lies across the way he looks, and on a slope as the slope does.
        let long = models
            .iter()
            .find(|model| model.name == "long-bundle")
            .unwrap();
        for (turn, up) in [(0.4, Vec3::Z), (2., Vec3::new(0.1, -0.2, 1.).normalize())] {
            assert!(objects.lay(&long.name, ("ground", 1), Spot { at, turn, up }, false));
            let pose = objects.model(&long.name).unwrap().at.unwrap();
            let along = pose.transform_vector3(Vec3::Z);
            assert!(along.dot(up).abs() < 1e-3);
            let ahead = glam::Vec2::from_angle(turn);
            assert!(
                along.truncate().normalize().dot(ahead).abs() < 0.03,
                "{along}"
            );
        }
        let up = Vec3::Z;
        assert!(!objects.lay("a crown", ("ground", 1), Spot { at, turn: 0., up }, false));
        assert!(objects.covers("a crown", false).is_none());
        assert_eq!(objects.count("a crown"), 0);
    }
}
