//! How he holds his sword when he does not strike: before a man who is out of
//! reach and before one who is not, as he covers himself, and at peace. The
//! arm is given by its joints. What the hand and the blade do then is only
//! written beside it.
use crate::people::Guard;
use glam::Vec3;

pub(in super::super) struct Holds {
    pub open: Guard,
    /// Upright before the shoulder. At arm's length a level point would foul
    /// the other blade or rest on his chest, and every cut starts from here.
    pub close: Guard,
    /// He covers himself against nothing in particular.
    pub cover: Guard,
    pub carry: Guard,
    /// Against a cut from the left, then every 45 degrees over the head to
    /// the right and back underneath, as the arm by its joints and how far the
    /// body turns. A search over simulated blows between the fitted men found
    /// where each one stops the cut on an easy wrist. They are not taken from
    /// a fight book.
    pub wards: [[f32; 8]; 8],
}

/// With one hand.
pub(in super::super) const ONE: Holds = Holds {
    open: Guard {
        joints: Some([0.099, 0.408, 0.040, 1.168, 0.022, -0.029, 0.017]),
        ..Guard::READY
    },
    close: Guard {
        grip: Vec3::new(-0.369, -0.348, 1.358),
        blade: Vec3::new(-0.060, 0.150, 0.987),
        edge: Vec3::new(0.09, -0.961, 0.265),
        turn: 0.100,
        lean: 0.050,
        bank: 0.,
        brace: 0.22,
        drive: 0.,
        hips: Vec3::ZERO,
        ease: 0.,
        joints: Some([0.038, 0.346, -0.417, 1.866, 0.142, -0.216, 0.097]),
        cut: false,
    },
    cover: Guard {
        grip: Vec3::new(-0.30, -0.442, 1.142),
        blade: Vec3::new(0.733, -0.193, 0.652),
        edge: Vec3::NEG_Y,
        turn: 0.235,
        lean: -0.059,
        bank: -0.065,
        brace: 1.,
        drive: 0.,
        hips: Vec3::ZERO,
        ease: 0.,
        joints: Some([-0.011, 0.385, -0.079, 1.291, -0.783, -0.302, 0.005]),
        cut: false,
    },
    carry: CARRY,
    wards: [
        [0.446, 0.174, 1.38, 1.432, 0.73, -0.468, 0.072, 0.179],
        [0.587, 0.704, 0.387, 1.175, -1.001, -0.371, -0.047, 0.536],
        [0.506, 0.435, 0.104, 1.068, -0.626, -0.368, 0.091, 0.093],
        [0.039, 0.787, 0.095, 1.131, -0.697, -0.408, -0.0, 0.235],
        [0.263, 0.556, 0.262, 0.64, -0.095, -0.44, 0.098, -0.118],
        [-0.201, 0.204, 0.095, 0.863, -0.29, -0.397, -0.016, -0.087],
        [0.429, 0.129, 1.002, 0.749, -0.622, -0.258, -0.059, 0.55],
        [0.467, 0.129, 1.273, 0.201, -0.055, -0.214, 0.077, 0.463],
    ],
};

/// The sword of a man who does not fight. His arm hangs, and the blade
/// points ahead of him and down on a straight wrist, clear of his leg and of
/// the ground.
pub(in super::super) const CARRY: Guard = Guard {
    grip: Vec3::new(-0.300, -0.026, 0.758),
    blade: Vec3::new(-0.150, -0.860, -0.487),
    edge: Vec3::new(-0.098, -0.477, 0.873),
    turn: 0.,
    lean: 0.,
    bank: 0.,
    brace: 0.,
    drive: 0.,
    hips: Vec3::ZERO,
    ease: 1.,
    joints: Some([-0.12, 0.17, 0.06, 0.13, -0.02, -0.05, 0.13]),
    cut: false,
};

/// With both, the second one just behind the first. What little is written
/// of that time puts both hands between the cross and the pommel. Everything
/// else here was found for this body.
pub(in super::super) const BOTH: Holds = Holds {
    open: Guard {
        grip: Vec3::new(-0.078, -0.328, 1.076),
        blade: Vec3::new(-0.07, -0.83, 0.56),
        turn: 0.10,
        lean: 0.05,
        joints: Some([-0.101, 0.291, 0.576, 1.476, 0.512, -0.171, -0.036]),
        ..Guard::READY
    },
    close: Guard {
        grip: Vec3::new(-0.236, -0.319, 1.311),
        blade: Vec3::new(-0.09, 0.19, 0.98),
        edge: Vec3::new(0.05, -0.98, 0.18),
        turn: -0.05,
        lean: 0.04,
        joints: Some([-0.005, 0.364, 0.185, 1.915, 0.067, -0.320, 0.053]),
        ..ONE.close
    },
    cover: Guard {
        grip: Vec3::new(-0.049, -0.419, 1.182),
        blade: Vec3::new(0.21, -0.35, 0.91),
        turn: 0.10,
        lean: -0.02,
        joints: Some([0.292, 0.303, 0.689, 1.356, 0.150, -0.202, -0.010]),
        ..ONE.cover
    },
    // A longer blade needs more bend of the elbow to stay off the ground.
    carry: Guard {
        grip: Vec3::new(-0.303, -0.063, 0.765),
        blade: Vec3::new(-0.149, -0.914, -0.375),
        edge: Vec3::new(-0.098, -0.363, 0.926),
        joints: Some([-0.12, 0.17, 0.06, 0.255, -0.02, -0.05, 0.13]),
        ..CARRY
    },
    wards: [
        [0.449, 0.166, 1.307, 0.979, 0.678, -0.37, 0.07, 0.44],
        [0.512, 0.129, 1.38, 0.983, 0.922, -0.514, 0.008, 0.484],
        [0.062, 0.294, 0.644, 1.669, 0.095, -0.122, -0.163, 0.036],
        [0.24, 0.129, 0.662, 1.584, -0.297, -0.119, -0.079, -0.426],
        [0.142, 0.297, 0.827, 1.339, 0.398, -0.274, -0.145, -0.079],
        [0.197, 0.129, 1.096, 0.615, 1.35, -0.5, 0.034, -0.008],
        [0.283, 0.187, 1.049, 0.651, 1.35, -0.214, -0.061, 0.6],
        [0.511, 0.129, 1.38, 0.565, 1.27, -0.087, -0.139, 0.575],
    ],
};
