//! Repeatable wounds and close cameras for reviews. Never used in play.
use super::{
    super::{Did, Duel, response::State, wound::Wound},
    shell::carrier,
};
use crate::{motion::Pose, people::Walk, scene::Camera};
use anyhow::Result;
use glam::Vec3;
use serde::Deserialize;

/// All places and directions are in the bind pose, in metres.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields, rename_all = "lowercase")]
pub(crate) enum Event {
    Open {
        man: usize,
        entry: [f32; 3],
        along: [f32; 3],
        inward: [f32; 3],
        length: f32,
        depth: f32,
    },
    /// Cut through the bone of `joint`, one of the numbers in people::joint.
    Sever {
        man: usize,
        joint: usize,
        point: [f32; 3],
        normal: [f32; 3],
        #[serde(default)]
        push: [f32; 3],
    },
    /// The far end of the bone goes the way of the blow by so many degrees.
    Fracture {
        man: usize,
        joint: usize,
        point: [f32; 3],
        inward: [f32; 3],
        degrees: f32,
        /// Whether the bone comes out through the skin.
        #[serde(default)]
        through: bool,
    },
}

/// A camera that stays with one bone.
#[derive(Clone, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct View {
    man: usize,
    point: [f32; 3],
    /// From the point to the camera.
    toward: [f32; 3],
    distance: f32,
    fov: f32,
    /// Keep the direction fixed in the world instead of on the bone.
    #[serde(default)]
    fixed: bool,
    /// Follow the part that came off here.
    #[serde(default)]
    loose: bool,
}

impl Event {
    /// The wound record that the fight would have made for an open cut.
    pub(super) fn wound(&self, walk: &Walk) -> Option<Wound> {
        let &Self::Open {
            entry,
            along,
            inward,
            length,
            depth,
            ..
        } = self
        else {
            return None;
        };
        Some(Wound {
            joint: carrier(entry.into(), walk),
            entry: entry.into(),
            along: Vec3::from(along).normalize(),
            inward: Vec3::from(inward).normalize(),
            length,
            depth,
            through: Default::default(),
            area: Default::default(),
            time: -1.,
        })
    }
}

impl Duel {
    pub(crate) fn injure(&mut self, event: &Event) {
        match *event {
            Event::Open { man, .. } => {
                let wound = event.wound(&self.fighters[man].walk).unwrap();
                self.flesh.inflict(man, super::Job::Open(man, wound));
            }
            Event::Sever {
                man,
                joint,
                point,
                normal,
                push,
            } => {
                let plane = [point.into(), normal.into()];
                self.sever(man, joint, plane, push.into());
            }
            Event::Fracture {
                man,
                joint,
                point,
                inward,
                degrees,
                through,
            } => {
                let turn = super::Flesh::yielding(joint, inward.into(), degrees);
                self.flesh.fracture(man, joint, point.into(), turn, through);
            }
        }
    }

    /// One man has struck another one down, or dead. Whoever is dead already
    /// does not come back from that.
    pub(crate) fn fells(&mut self, man: usize, by: usize, did: Did) {
        let Some(it) = self.man_mut(man) else {
            return;
        };
        it.response.state = match did {
            Did::Killed => State::Catastrophic,
            _ if it.response.down() => it.response.state,
            _ => State::Fallen,
        };
        self.tell(by, man, did);
    }

    pub(crate) fn watch(&mut self, view: &View) {
        self.flesh.view = Some(view.clone());
    }

    /// Show every opening on the frame of its blow, however long it takes.
    pub(crate) fn steady(&mut self) {
        self.flesh.steady = true;
    }

    /// The camera of the review in this pose.
    pub(in crate::combat) fn close_up(&self, pose: &Pose) -> Option<Result<Camera>> {
        let view = self.flesh.view.as_ref()?;
        let joint = carrier(view.point.into(), &self.fighters[view.man].walk);
        let base = pose.actors[view.man].placement(false);
        let own = self.flesh.moved(pose, view.man, joint, view.loose);
        let bone = base * own.matrix();
        let aim = bone.transform_point3(view.point.into());
        let with = if view.fixed { base } else { bone };
        let toward = with.transform_vector3(view.toward.into()).normalize();
        let mut eye = aim + toward * view.distance;
        // A part on the ground may show that side to the earth.
        eye.z = eye.z.max(base.w_axis.z + 0.13);
        Some(Camera::new(eye, aim, view.fov))
    }
}
