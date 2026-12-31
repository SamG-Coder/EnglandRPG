//! What a blade of wood does to a man in a bout. It opens nothing and breaks
//! nothing here, and nobody dies of it, though a real one can break a head. A
//! knock hurts wherever it lands, one on the head takes his senses for a moment
//! as well, and some good ones put him on the ground.
use super::{HEAD, Response, Site, State, region};

/// Joules to the head that take all his senses. C
const SENSES: f32 = 26.;
/// Pain of each joule in the head, in the trunk and in a limb. C
const ACHES: [f32; 3] = [0.040, 0.040, 0.030];
/// He goes down with this share of his senses gone, and in pain sooner. C
const LOSES: f32 = 1.;
const SOONER: f32 = 1.2;
/// Whoever has so little strength left for pain goes down at the next one that
/// is no mere touch, wherever it meets him. C
const BEARS: f32 = 0.50;
const TOUCH: f32 = 3.;

impl Response {
    /// A blade of wood has met this joint and left so many joules there.
    pub fn knocked(&mut self, joint: usize, joules: f32) {
        let place = region(joint);
        let [head, trunk, limb] = ACHES;
        if place == HEAD || Site::at(joint) == Some(Site::Neck) {
            self.daze = (self.daze + joules / SENSES).min(1.);
            self.shock += head * joules;
        } else if place == 0 {
            self.shock += trunk * joules;
        } else {
            self.shock += limb * joules;
        }
        let dazed = self.daze > LOSES - SOONER * self.pain();
        let sore = self.pain() > BEARS && joules > TOUCH;
        if (dazed || sore) && !self.down() {
            self.state = State::Fallen;
        }
    }
}
