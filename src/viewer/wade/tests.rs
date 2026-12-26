use super::*;
use crate::{sound::Blow, viewer::chase};
use std::path::PathBuf;

/// Somebody at the western shore of the mill pond who looks across it.
struct Bather {
    floor: Footing,
    it: Wader,
    view: Camera,
    lens: Camera,
    heard: Vec<Blow>,
    told: usize,
}

impl Bather {
    fn new(mut floor: Footing, it: Wader, at: Vec3, look: Vec3) -> Self {
        floor.wades = true;
        let view = chase::control(floor.step(at, Vec3::ZERO), look);
        Self {
            floor,
            it,
            view,
            lens: view,
            heard: vec![],
            told: 0,
        }
    }

    fn step(&mut self, axes: [f32; 2], hz: f32) {
        let (dt, was) = (1. / hz, self.view.eye);
        let mut keys = CameraKeys::pressed(axes, false);
        let (eye, _) = self.it.goes(&mut keys, &self.floor, self.view, dt);
        self.view.eye = eye;
        let (lens, word) = self.it.stirs(&self.floor, self.view, dt);
        assert!(
            (lens.eye - self.lens.eye).length() < 6. * dt + 0.01,
            "{was}"
        );
        self.lens = lens;
        self.told += usize::from(word.is_some());
        self.heard
            .extend(self.it.heard(self.view).map(|it| it.blow));
        if self.depth() > 0. {
            let level = self.floor.water_level(eye.truncate()).unwrap();
            assert!(lens.eye.z > level + 0.03, "{} under {level}", lens.eye);
        }
    }

    fn goes(&mut self, axes: [f32; 2], seconds: f32, hz: f32) {
        (0..(seconds * hz) as usize).for_each(|_| self.step(axes, hz));
    }

    fn depth(&self) -> f32 {
        self.floor.depth(self.view.eye.truncate())
    }
}

#[test]
fn whoever_has_no_body_goes_in_swims_and_comes_out_again() {
    for hz in [30., 144.] {
        let at = Vec3::new(-62.9, -300.5, 0.);
        let pond = Footing::basin();
        let wader = Wader::among(Objects::default());
        let mut it = Bather::new(pond, wader, at, Vec3::X);
        let bank = it.view.eye;
        it.goes([0., 1.], 1.2, hz);
        assert!(it.depth() > 0. && it.it.wades() && !it.it.swim.floats());
        assert!(it.heard.contains(&Blow::Wade), "{hz}: {:?}", it.heard);
        it.goes([0., 1.], 14., hz);
        assert!(it.it.swim.floats() && it.told == 1, "{hz}: {}", it.told);
        assert!(it.heard.contains(&Blow::Stroke), "{hz}: {:?}", it.heard);
        assert!(it.it.surface.ripples.is_some());
        // He stays where he is for ten minutes, and is tired but alive.
        if hz == 30. {
            it.goes([0., 0.], 600., hz);
        }
        assert!(it.it.swim.floats() && it.it.swim.air >= 1.);
        assert!(it.it.swim.breath >= LEFT);
        it.view.forward = Vec3::NEG_X;
        let mut seconds = 0.;
        while it.depth() > 0. {
            it.goes([0., 1.], 0.5, hz);
            seconds += 0.5;
            assert!(seconds < 60., "{hz}: at {}", it.view.eye);
        }
        it.goes([0., 1.], 0.3, hz);
        assert!(!it.it.wades() && it.view.eye.distance(bank) < 3.);
        assert_eq!(it.view.eye, it.floor.step(it.view.eye, Vec3::ZERO));
        it.goes([0., 0.], 1., hz);
        assert!(it.lens.eye.distance(it.view.eye) < 0.01);
    }
}

#[test]
fn a_closed_place_keeps_him_on_the_bank() {
    let scene = Scene::load("fixtures/room/room.json".as_ref()).unwrap();
    let mut floor = Footing::basin();
    assert!(Wader::new(&scene, &mut floor).is_none() && !floor.wades);
}

/// ENGLANDRPG_PLACE is the scene and ENGLANDRPG_WAY the points through which he
/// goes, as `x,y x,y`.
#[test]
#[ignore = "needs a prepared place with open water"]
fn he_goes_a_way_through_a_place_and_its_water() {
    let of = |name: &str| std::env::var(name).unwrap_or_else(|_| panic!("{name}"));
    let scene = Scene::load(&PathBuf::from(of("ENGLANDRPG_PLACE"))).unwrap();
    let mut floor = Footing::new(&scene).unwrap();
    let wader = Wader::new(&scene, &mut floor).expect("open water");
    let mut it = Bather::new(floor, wader, scene.camera.eye, scene.camera.forward);
    let (hz, mut seconds, mut steepest) = (60., 0., 0f32);
    for point in of("ENGLANDRPG_WAY").split_whitespace() {
        let to: Vec<f32> = point.split(',').map(|v| v.parse().unwrap()).collect();
        let (to, mut left) = (Vec2::new(to[0], to[1]), 400.);
        loop {
            let way = to - it.view.eye.truncate();
            if way.length() < 0.45 {
                break;
            }
            it.view.forward = way.normalize().extend(0.);
            let was = it.view.eye;
            it.step([0., 1.], hz);
            let far = it.view.eye.truncate().distance(was.truncate());
            if it.depth() <= 0. && far > 0.01 {
                steepest = steepest.max((it.view.eye.z - was.z).abs() / far);
            }
            (seconds, left) = (seconds + 1. / hz, left - 1. / hz);
            assert!(left > 0., "stuck at {} on the way to {to}", it.view.eye);
        }
        let (at, depth, swims) = (it.view.eye, it.depth(), it.it.swim.floats());
        println!("{seconds:6.1} s  {at:.2}  water {depth:.2} m  swims {swims}");
    }
    println!("steepest {steepest:.2}, told {}", it.told);
}
