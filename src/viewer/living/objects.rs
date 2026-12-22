//! Where the small things are. A system says in every picture what it shows
//! and at which place. Whatever nobody shows is out of sight.
use crate::{
    motion::{AWAY, Pose},
    scene::objects::Object,
};
use glam::Mat4;
use std::ops::Range;

/// Who shows something: the name of the system and a number of its choice.
pub(super) type Holder = (&'static str, u64);

struct Copy {
    name: String,
    parts: Range<usize>,
    holder: Option<Holder>,
    at: Option<Mat4>,
}

#[derive(Default)]
pub(super) struct Objects(Vec<Copy>);

impl Objects {
    pub fn new(objects: &[Object]) -> Self {
        let copy = |it: &Object| Copy {
            name: it.name.clone(),
            parts: it.parts.clone(),
            holder: None,
            at: None,
        };
        Self(objects.iter().map(copy).collect())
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

    /// The picture is complete.
    pub fn show(&mut self, pose: &mut Pose) {
        for copy in &mut self.0 {
            let at = copy.at.take();
            copy.holder = copy.holder.filter(|_| at.is_some());
            pose.transforms[copy.parts.clone()].fill(at.unwrap_or(AWAY));
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{motion::Time, scene::Scene};
    use glam::Vec3;

    #[test]
    fn a_thing_keeps_its_copy_and_goes_away_when_nobody_shows_it() {
        let models = crate::scene::objects::list().unwrap();
        let room = "fixtures/room/room.json".as_ref();
        let scene = Scene::load_for_view(room, None, None, &[], &[], &models).unwrap();
        let name = models[0].name.as_str();
        let mut objects = Objects::new(&scene.objects);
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
}
