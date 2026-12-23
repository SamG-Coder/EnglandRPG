//! Curves through measured values, for whatever moves in a rhythm.

/// A curve through uneven keys, smooth at each of them.
pub(crate) struct Curve<const N: usize>(pub [[f32; 2]; N]);

impl<const N: usize> Curve<N> {
    pub(crate) fn at(&self, t: f32) -> f32 {
        let key = &self.0;
        let rise = |i: usize| (key[i + 1][1] - key[i][1]) / (key[i + 1][0] - key[i][0]);
        // Between two keys the nearer one decides more.
        let inner = |i: usize| {
            let [before, after] = [key[i][0] - key[i - 1][0], key[i + 1][0] - key[i][0]];
            (rise(i - 1) * after + rise(i) * before) / (before + after)
        };
        let slope = |i: usize| match i {
            0 => 2. * rise(0) - inner(1),
            _ if i == N - 1 => 2. * rise(N - 2) - inner(N - 2),
            _ => inner(i),
        };
        let i = (1..N - 1).find(|&i| t < key[i][0]).unwrap_or(N - 1) - 1;
        let h = key[i + 1][0] - key[i][0];
        let u = ((t - key[i][0]) / h).clamp(0., 1.);
        let v = 1. - u;
        v * v * (1. + 2. * u) * key[i][1]
            + u * u * (1. + 2. * v) * key[i + 1][1]
            + u * v * h * (v * slope(i) - u * slope(i + 1))
    }
}
