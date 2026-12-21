//! Upper-body response to the support cycle. Trailing elbows, relaxed hands
//! and a stabilized gaze use the same anatomical pivots as the fitted walk.
use super::*;

impl Locomotion {
    pub(super) fn upper_body(&self, rig: &Walk, j: &mut [Rigid; JOINTS], time: f32) {
        let h = rig.stature;
        let g = &self.gait;
        let yaw = Quat::from_rotation_z;
        let pitch = Quat::from_rotation_x;
        let roll = Quat::from_rotation_y;
        let steering = (self.turn * 0.12).clamp(-1., 1.);
        let twist = g.swing * (1. + 0.29 * g.run);
        let breath = 0.008 * (1.45 * time).sin();
        let lean = g.amount * (0.042 + 0.109 * g.run);
        let bank = steering * (0.04 + 0.09 * g.run) * g.amount;
        j[WAIST] = j[PELVIS].child(
            Vec3::Z * (0.965 + 0.69 * h),
            yaw(-0.061 * twist + 0.046 * steering)
                * roll(0.047 * g.shift + 0.52 * bank)
                * pitch(0.62 * lean),
        );
        j[CHEST] = j[WAIST].child(
            Vec3::Z * (1.175 + 0.79 * h),
            yaw(-0.098 * twist + 0.062 * steering)
                * roll(-0.008 * g.shift + 0.48 * bank)
                * pitch(0.38 * lean + breath),
        );
        j[NECK] = j[CHEST].child(
            Vec3::Z * (1.443 + 0.956 * h),
            yaw(0.035 * twist + 0.058 * steering)
                * roll(-0.33 * bank)
                * pitch(-0.52 * lean - breath),
        );
        let attention = 0.18 * steering + 0.017 * (time * 0.87).sin();
        j[HEAD] = j[NECK].child(
            Vec3::Z * (1.524 + h),
            yaw(0.026 * twist + 0.55 * attention) * roll(-0.34 * bank) * pitch(0.018 - 0.28 * lean),
        );
        let bridge = Vec3::new(0., -0.095, 1.600 + h);
        let head = j[HEAD];
        let focus = yaw(1.85 * attention) * pitch(0.032 + 0.036 * g.amount) * Vec3::NEG_Y;
        let target = head.point(bridge) + 7. * focus;
        for i in 0..2 {
            let s = side(i);
            let point = bridge + Vec3::X * (0.0317 * s);
            let ray = head.rotation.conjugate() * (target - head.point(point)).normalize();
            let (axis, angle) = Quat::from_rotation_arc(Vec3::NEG_Y, ray).to_axis_angle();
            j[EYE + i] = head.child(point, Quat::from_axis_angle(axis, angle.min(0.122)));

            let cycle = -s * (0.993 * g.swing - 0.12 * g.shift);
            let lag = -s * (0.88 * g.swing - 0.475 * g.shift);
            let swing = (0.321 + 0.224 * g.run) * cycle;
            let active = g.run * g.amount;
            let lift = 0.066 * g.amount + 0.218 * active;
            let clearance = 0.024 + rig.spread + 0.024 * g.amount + 0.057 * active;
            let arm = Arm {
                collar: yaw(-0.024 * twist),
                upper: pitch(swing + lift) * roll(-s * clearance),
                elbow: yaw(-s * 0.11 * active)
                    * pitch((0.134 + 0.045 * active) * lag - 0.20 * g.amount - 0.95 * active),
                wrist: pitch(-0.081 * lag + 0.047 * s * g.shift)
                    * yaw(s * (0.034 * g.amount + 0.047 * active)),
                lag: lag + 0.82 * active,
            };
            rig.pose_arm(j, i, arm, time);
        }
    }
}
