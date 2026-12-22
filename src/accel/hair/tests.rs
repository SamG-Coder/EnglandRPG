use super::*;

#[test]
fn a_thread_is_as_wide_as_the_tube_that_it_replaces() {
    let way = |k: usize, of: usize| {
        let (y, x) = (std::f32::consts::TAU * k as f32 / of as f32).sin_cos();
        Vec3::new(x, y, 0.)
    };
    let ring: [Vec3; RING] = std::array::from_fn(|k| 0.00005 * way(k, RING));
    let ways = 720;
    let width = |k| {
        let across = ring.map(|p| p.dot(way(k, ways)));
        let far = across.into_iter().reduce(f32::max).unwrap();
        far - across.into_iter().reduce(f32::min).unwrap()
    };
    let mean = (0..ways).map(width).sum::<f32>() / ways as f32;
    let thread = middle(ring);
    assert!(thread.truncate().length() < 1e-9);
    assert!((2. * thread.w / mean - 1.).abs() < 1e-3);
}

#[test]
fn a_ring_keeps_its_colour_and_roughness() {
    for k in 0..=1000 {
        let shade = k as f32 / 1000.;
        let v = Vertex {
            position: Vec3::ZERO.extend(shade),
            color: Vec4::new(shade, 0.5 * shade, 0.1 * shade, 0.),
            ..Vertex::zeroed()
        };
        let [r, g, b, rough] = look(&[v; RING]).map(|x| f32::from(x) / 255.);
        // The steps are finer the darker it is.
        for (kept, was) in [(r, shade), (g, 0.5 * shade), (b, 0.1 * shade)] {
            assert!((kept * kept - was).abs() < 0.0040 * was.sqrt() + 1e-5);
        }
        assert!((rough - shade).abs() < 0.002);
    }
}
