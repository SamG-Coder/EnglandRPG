//! Joint poses kept in a file, in the form the fight writes them. A route
//! can then show any recorded movement again without the fight itself.
use super::{Frame, JOINTS, Rigid};
use anyhow::{Result, ensure};
use glam::{Quat, Vec3};
use serde::{Deserialize, Serialize};

#[derive(Deserialize, Serialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct Recorded {
    time: f32,
    root: [f32; 3],
    facing: [f32; 4],
    /// Rotation, then offset, of every joint from the bind pose.
    joints: Vec<[f32; 7]>,
    /// The height of the water over his root, if he is in it.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    bath: Option<f32>,
}

impl Recorded {
    pub(crate) fn frame(&self) -> Result<Frame> {
        let turn = |q: [f32; 4]| -> Result<Quat> {
            let q = Quat::from_array(q);
            ensure!(
                (q.length() - 1.).abs() < 0.01,
                "recorded turn is not a unit"
            );
            Ok(q.normalize())
        };
        ensure!(
            self.joints.len() == JOINTS
                && self.time.is_finite()
                && self.root.iter().all(|x| x.is_finite())
                && self.joints.iter().flatten().all(|x| x.is_finite()),
            "incomplete recorded pose"
        );
        let mut joints = [Rigid::ID; JOINTS];
        for (joint, &[x, y, z, w, a, b, c]) in joints.iter_mut().zip(&self.joints) {
            *joint = Rigid {
                rotation: turn([x, y, z, w])?,
                offset: Vec3::new(a, b, c),
            };
        }
        Ok(Frame {
            time: self.time,
            root: self.root.into(),
            facing: Some(turn(self.facing)?),
            joints,
            press: None,
            bath: self.bath,
            again: false,
        })
    }
}

#[cfg(test)]
impl From<&Frame> for Recorded {
    fn from(frame: &Frame) -> Self {
        Self {
            time: frame.time,
            root: frame.root.into(),
            facing: frame.facing.unwrap_or_default().to_array(),
            joints: frame
                .joints
                .iter()
                .map(|j| {
                    let ([x, y, z, w], [a, b, c]) = (j.rotation.to_array(), j.offset.to_array());
                    [x, y, z, w, a, b, c]
                })
                .collect(),
            bath: frame.bath,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_recorded_pose_comes_back_as_it_was() {
        let turn = |k: usize| Quat::from_rotation_x(0.1 * k as f32) * Quat::from_rotation_z(0.7);
        let frame = Frame {
            time: 1.25,
            root: Vec3::new(3., -2., 0.5),
            facing: Some(turn(3)),
            joints: std::array::from_fn(|i| Rigid {
                rotation: turn(i),
                offset: Vec3::new(i as f32, 0.25, -1.5),
            }),
            press: None,
            bath: Some(1.2),
            again: false,
        };
        let text = serde_json::to_string(&Recorded::from(&frame)).unwrap();
        let mut back: Recorded = serde_json::from_str(&text).unwrap();
        let got = back.frame().unwrap();
        assert_eq!((got.time, got.root), (frame.time, frame.root));
        assert_eq!(got.bath, frame.bath);
        assert!(got.facing.unwrap().angle_between(turn(3)) < 1e-3);
        for (a, b) in got.joints.iter().zip(&frame.joints) {
            assert!(a.rotation.angle_between(b.rotation) < 1e-3);
            assert_eq!(a.offset, b.offset);
        }
        // A pose with a missing joint or a broken turn is refused.
        back.joints[4][3] += 0.2;
        assert!(back.frame().is_err());
        back.joints.pop();
        assert!(back.frame().is_err());
    }
}
