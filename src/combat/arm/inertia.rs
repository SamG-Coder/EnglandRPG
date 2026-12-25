//! Joint-space inertia and free loads from three rigid links. The moving
//! clavicle supplies one boundary condition. A force at any pad can thus
//! change all seven angular velocities, including those of the shoulder.
use super::{Angles, Make, Matrix, dot};
use crate::people::sword::Links;
use glam::Vec3;

#[derive(Default, Clone, Copy)]
pub(super) struct Twist {
    pub linear: Vec3,
    pub angular: Vec3,
}

#[derive(Clone, Copy)]
pub(super) struct Mass {
    pub matrix: Matrix,
    pub loads: Angles,
}

impl Default for Mass {
    fn default() -> Self {
        Self {
            matrix: [[0.; 7]; 7],
            loads: [0.; 7],
        }
    }
}

const DOWN: Vec3 = Vec3::new(0., 0., -9.80665);

impl Mass {
    /// Inertia, gravity, gyroscopic and centripetal terms. CoM positions
    /// are fractions along each link, with finite radii about its axis.
    pub(super) fn limb(
        links: &Links,
        rate: Angles,
        mut acc: Twist,
        mut omega: Vec3,
    ) -> (Self, Twist, Vec3) {
        let mut m = Self::default();
        let mut begin = 0;
        for (end, tip, mass, fraction, radius) in [
            (3, links.pivot[3], 2.08, 0.44, 0.047),
            (5, links.pivot[5], 1.24, 0.43, 0.038),
            (7, links.palm, 0.47, 0.73, 0.047),
        ] {
            for (j, speed) in rate.iter().enumerate().take(end).skip(begin) {
                let spin = links.axis[j] * *speed;
                acc.angular += omega.cross(spin);
                omega += spin;
            }
            let origin = links.pivot[begin];
            let r = tip - origin;
            let axis = r.normalize_or_zero();
            let axial = 0.5 * mass * radius * radius;
            let transverse = mass
                * (r.length_squared() * if end == 7 { 0.18 } else { 0.092 }
                    + 0.25 * radius * radius);
            let inertia = |u: Vec3| u * transverse + axis * ((axial - transverse) * axis.dot(u));
            let centre = origin + r * fraction;
            let bias = acc.angular.cross(r) + omega.cross(omega.cross(r));
            let force = mass * (DOWN - acc.linear - bias * fraction);
            let torque = -inertia(acc.angular) - omega.cross(inertia(omega));
            let mut jv = [Vec3::ZERO; 7];
            for i in 0..end {
                let angular = links.axis[i];
                jv[i] = angular.cross(centre - links.pivot[i]);
                m.loads[i] += force.dot(jv[i]) + torque.dot(angular);
                let moment = inertia(angular);
                for k in 0..=i {
                    m.matrix[i][k] += mass * jv[i].dot(jv[k]) + moment.dot(links.axis[k]);
                }
            }
            acc.linear += bias;
            begin = end;
        }
        // Reflected inertia of tissue and the shoulder girdle also keeps
        // the system positive definite near a straight elbow.
        for (i, extra) in [0.023, 0.028, 0.012, 0.009, 0.002, 0.002, 0.002]
            .into_iter()
            .enumerate()
        {
            m.matrix[i][i] += extra;
            for k in 0..i {
                m.matrix[k][i] = m.matrix[i][k];
            }
        }
        (m, acc, omega)
    }

    pub(super) fn effort(&self, acc: Angles) -> Angles {
        std::array::from_fn(|i| dot(self.matrix[i], acc) - self.loads[i])
    }
}

/// Force on the middle of a tool and moment about it.
pub(super) struct Expected {
    force: Vec3,
    torque: Vec3,
    com: Vec3,
}

impl Expected {
    /// What joint `i` has to give for it.
    pub fn at(&self, links: &Links, i: usize) -> f32 {
        let axis = links.axis[i];
        axis.cross(self.com - links.pivot[i]).dot(self.force) + axis.dot(self.torque)
    }

    pub fn about_the_hand(&self, links: &Links) -> Vec3 {
        self.torque + (self.com - links.hilt.w_axis.truncate()).cross(self.force)
    }
}

/// The muscles anticipate a familiar tool. This affects recruitment only.
/// Actual reaction comes exclusively through the pads, so opening a hand,
/// striking a solid, or exhausting a muscle still changes the trajectory.
pub(super) fn expected_load(
    make: &Make,
    links: &Links,
    bias: Twist,
    spin: Vec3,
    target: Angles,
) -> Expected {
    let Make {
        transverse, axial, ..
    } = *make;
    let axis = links.hilt.z_axis.truncate();
    let arm = axis * make.centre;
    let com = links.hilt.w_axis.truncate() + arm;
    let offset = com - links.palm;
    let mut a = bias.linear + bias.angular.cross(offset) + spin.cross(spin.cross(offset));
    let mut alpha = bias.angular;
    for (i, rate) in target.into_iter().enumerate() {
        let (shift, turn) = links.carry(i, arm);
        a += shift * rate;
        alpha += turn * rate;
    }
    let inertia = |w: Vec3| w * transverse + axis * (axis.dot(w) * (axial - transverse));
    let force = make.mass * (a * 0.85 - 0.72 * DOWN);
    let torque = 0.85 * (inertia(alpha) + spin.cross(inertia(spin)));
    Expected { force, torque, com }
}

/// Cholesky factorisation. Form the small inverse once per substep for
/// all 16 opposed contact points and the free joint acceleration.
pub(super) fn inverse(mut a: Matrix) -> Matrix {
    for i in 0..7 {
        for j in 0..=i {
            let mut v = a[i][j];
            for (&left, &right) in a[i][..j].iter().zip(&a[j]) {
                v -= left * right;
            }
            a[i][j] = if i == j {
                1. / v.max(1e-6).sqrt()
            } else {
                v * a[j][j]
            };
        }
    }
    let mut result = [[0.; 7]; 7];
    for (col, x) in result.iter_mut().enumerate() {
        for i in col..7 {
            let mut v = if col == i { 1. } else { 0. };
            for j in col..i {
                v -= a[i][j] * x[j];
            }
            x[i] = v * a[i][i];
        }
        for i in (0..7).rev() {
            let mut v = x[i];
            for j in i + 1..7 {
                v -= a[j][i] * x[j];
            }
            x[i] = v * a[i][i];
        }
    }
    result
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn off_axis_load_recovers_in_all_axes() {
        let a: Matrix = std::array::from_fn(|i| {
            std::array::from_fn(|j| 0.15 + (i * j) as f32 * 0.014 + if i == j { 0.021 } else { 0. })
        });
        let inv = inverse(a);
        for (i, row) in inv.iter().enumerate() {
            for (j, column) in a.iter().enumerate() {
                let expected = if i == j { 1. } else { 0. };
                assert!((dot(*row, *column) - expected).abs() < 1e-4);
            }
        }
    }
}
