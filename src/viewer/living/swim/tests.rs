//! He goes into the pond with the same keys and the same village as in the
//! game.
use super::*;
use crate::{
    combat::tests::mannequins,
    parish::{Slot, Thing},
    people::joint::HEAD,
    viewer::{
        bout::{Lead, World},
        input::Act,
        player::Player,
    },
};
use std::time::Duration;

struct Pool {
    living: Living,
    floor: Footing,
    bout: Bout,
    player: Player,
    view: scene::Camera,
    /// How high his eyes are, as they are drawn.
    eyes: f32,
    hz: f32,
}

impl Pool {
    fn new(hz: f32) -> Self {
        let floor = Footing::basin();
        let at = Vec3::new(-62.9, -300.5, 0.);
        let view = chase::control(floor.step(at, Vec3::ZERO), Vec3::NEG_X);
        let mut bout = Bout::new(Box::new(mannequins().0), view);
        let away = Vec3::new(-64.8, -308., 0.);
        bout.duel.agree(Some(Truce {
            eye: floor.step(away, Vec3::ZERO),
            look: Vec2::NEG_X,
            armed: [false; 2],
            free: true,
        }));
        bout.restart(view, &floor).unwrap();
        let mut living = Living::new(vec!["william".into()], &[], None).unwrap();
        let man = &mut living.parish.man;
        (man.body.hunger, man.body.tired, man.drawn) = (0., 0., false);
        man.pack.clear();
        let walk = bout.duel.walk(0);
        living.systems.swim.man = Some(walk.clone());
        Self {
            living,
            floor,
            player: Player::standing(walk, view),
            bout,
            view: chase::control(view.eye, Vec3::X),
            eyes: 0.,
            hz,
        }
    }

    fn swim(&self) -> &Swim {
        &self.living.systems.swim
    }

    fn key(&mut self, key: K, down: bool) {
        self.bout.hear(Act::Key(key, down), Duration::ZERO, 0.);
    }

    /// One picture, as the viewer makes it.
    fn draw(&mut self) {
        let dt = self.living.pass(1. / self.hz);
        let world = World {
            player: &mut self.player,
            floor: &mut self.floor,
            gate: None,
            errand: None,
            kept: self.living.keeps_him(),
            laden: self.living.is_laden(),
            way: None,
            tether: None,
            carried: None,
        };
        let shown = self.bout.advance(dt, self.view, Lead::Player, world);
        assert!(!shown.cut || shown.control.eye == self.view.eye);
        self.view = shown.control;
        let mut frames = shown.frames;
        frames.truncate(1);
        let walk = self.bout.duel.walk(0);
        self.eyes = frames[0].joint(HEAD).point(walk.bridge()).z;
        let around = Around {
            floor: &mut self.floor,
            bout: Some(&mut self.bout),
            errand: None,
            gate: None,
            view: self.view,
            lens: self.view,
            weather: Default::default(),
            marvel: None,
        };
        self.living.advance(dt, around, &mut frames).unwrap();
    }

    fn goes(&mut self, seconds: f32) {
        self.key(K::KeyW, true);
        self.waits(seconds);
        self.key(K::KeyW, false);
    }

    fn waits(&mut self, seconds: f32) {
        for _ in 0..(seconds * self.hz) as usize {
            self.draw();
        }
    }

    fn turns(&mut self, way: Vec3) {
        self.view = chase::control(self.view.eye, way);
    }
}

#[test]
fn a_round_passes_each_of_its_points_once() {
    let count = |share: f32| {
        let at = |i: usize| 0.013 * i as f32;
        (0..231)
            .filter(|i| passes(at(*i), at(i + 1), share))
            .count()
    };
    assert_eq!([0.16, 0.57, 0.99].map(count), [3, 3, 3]);
}

#[test]
fn the_pond_puts_out_his_torch_spoils_his_bread_and_teaches_him() {
    let mut it = Pool::new(60.);
    let man = &mut it.living.parish.man;
    man.torch = Some(Thing {
        lit: true,
        ..Thing::new("torch")
    });
    man.pack = vec![Thing::new("loaf"), Thing::new("whetstone")];
    it.goes(1.);
    assert!(it.living.parish.man.torch.is_some());
    it.goes(14.);
    let man = &it.living.parish.man;
    assert!(it.bout.swim.floats() && it.living.wades());
    let names: Vec<_> = man.pack.iter().map(|it| it.kind.as_str()).collect();
    assert_eq!(names, ["whetstone", "torch"]);
    assert!(man.torch.is_none() && man.pack.iter().all(|it| !it.lit));
    let wet = man.wet.unwrap();
    assert_eq!((wet.to, wet.share), (NECK, 1.));
    assert!(man.skills.way(Skill::Swimming) > 0.);
    assert!(it.swim().surface.ripples.is_some());
    // He is well out in it, and his head over it.
    assert!((-54. ..-51.).contains(&it.view.eye.x), "{}", it.view.eye);
    let over = it.eyes - it.floor.water_level(it.view.eye.truncate()).unwrap();
    assert!((0.05..0.18).contains(&over), "{over}");
    it.turns(Vec3::NEG_X);
    it.goes(24.);
    assert!(!it.bout.swim.floats() && !it.living.wades());
    let left = it.living.parish.man.wet.unwrap();
    assert!(left.to == NECK && (0.9..1.).contains(&left.share));
}

#[test]
fn the_waves_and_drops_come_and_go_at_every_frame_rate() {
    for hz in [30., 60., 144.] {
        let mut it = Pool::new(hz);
        it.goes(4.);
        assert!(it.swim().surface.ripples.is_some(), "{hz}");
        let far = it.view.eye.x;
        assert!((-59.4..-58.7).contains(&far), "{hz}: {far}");
        it.turns(Vec3::NEG_X);
        it.goes(6.);
        it.waits(90.);
        assert!(it.swim().surface.ripples.is_none(), "{hz}");
    }
}

#[test]
fn whoever_drowns_goes_back_to_the_morning_with_all_his_breath() {
    let mut it = Pool::new(60.);
    let worn = &mut it.living.parish.man.worn;
    worn.insert(Slot::Aketon, Thing::new("aketon"));
    worn.insert(Slot::Mail, Thing::new("mail-shirt"));
    it.goes(12.);
    assert!(it.bout.swim.is_under() && !it.living.is_dead());
    it.goes(22.);
    assert!(it.living.has_drowned() && it.living.is_dead());
    assert_eq!(it.living.parish.fell, Some(Fell::Dead));
    it.waits(4.);
    assert_eq!(it.living.dark(), 1.);
    assert!(it.living.fallen().starts_with("You are dead"));
    it.living.goes_back();
    let place = chase::control(
        it.floor.step(Vec3::new(-62.9, -300.5, 0.), Vec3::ZERO),
        Vec3::NEG_X,
    );
    it.bout.restart(place, &it.floor).unwrap();
    it.view = place;
    it.waits(1.);
    assert!(!it.living.has_drowned() && it.bout.swim.air == 1.);
    assert!(it.living.parish.man.wet.is_none());
}

#[test]
fn whoever_has_a_load_on_his_shoulder_stays_where_he_can_stand() {
    let mut it = Pool::new(60.);
    it.living.parish.man.shoulder = Some(Thing::new("faggot"));
    it.goes(30.);
    assert!(it.living.parish.man.shoulder.is_some());
    assert_eq!(it.bout.swim.means.deepest, HANDS_FULL);
    let depth = it.floor.depth(it.view.eye.truncate());
    assert!((0.9..1.08).contains(&depth), "{depth}");
}
