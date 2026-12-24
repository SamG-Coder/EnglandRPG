//! The four days on the real ground, from the table to the smith and home.
use super::{
    super::super::{
        neighbours::Neighbours,
        understudy::Understudy,
        work::{PLACES, Place, Work},
    },
    *,
};
use crate::{scene::Scene, week::WORDS};

fn village() -> (Scene, Footing) {
    let name = env::var_os("ENGLANDRPG_SITE")
        .map_or_else(|| PathBuf::from("out/holding/village.json"), PathBuf::from);
    let scene = Scene::load(&name).expect("load the actual playable export");
    let mut floor = Footing::new(&scene).unwrap();
    floor.prepare_camera(&scene);
    (scene, floor)
}

/// The live view without a picture.
struct Stage {
    work: Work,
    man: Understudy,
    bout: Bout,
    player: Player,
    floor: Footing,
    gate: Gate,
    errand: Errand,
    others: Neighbours,
    view: Camera,
}

impl Stage {
    fn new((scene, mut floor): (Scene, Footing), duel: Duel) -> Self {
        let view = Work::home(&floor);
        let walk = duel.walk(0);
        let people = PLACES.map(|days| (walk.clone(), days[0]));
        let others = Neighbours::new(walk.clone(), people.into(), &mut floor).unwrap();
        Self {
            work: Work::new(),
            man: Understudy::new(),
            player: Player::standing(duel.walk(0), view),
            bout: Bout::new(Box::new(duel), view),
            gate: scene.site.as_ref().unwrap().gate.clone().unwrap(),
            errand: Errand::new(&scene).unwrap(),
            others,
            floor,
            view,
        }
    }

    /// One picture, as `Live::draw` makes it.
    fn draw(&mut self, dt: f32) {
        let place = Place {
            neighbours: Some(&mut self.others),
            bout: &mut self.bout,
            floor: &mut self.floor,
            gate: &mut self.gate,
            errand: &mut self.errand,
        };
        if let Some(now) = self.work.arrange(self.view, place).unwrap() {
            self.player = Player::standing(self.bout.duel.walk(0), now);
            self.view = now;
        }
        let smith = self.bout.duel.other().0;
        let (gate, errand) = (&self.gate, &self.errand);
        let (acts, press) = (self.man).play(&self.view, &self.work, gate, errand, smith, dt);
        if press && !self.work.week.press(self.work.seen) {
            let loaded = self.errand.busy();
            let msg = self.gate.interact(self.view, &self.floor, loaded, &[]);
            assert!(
                msg.is_none_or(str::is_empty),
                "{msg:?} {}",
                self.man.doing()
            );
            if msg.is_none() {
                let took = self.errand.interact(self.view, &self.floor);
                assert!(
                    took,
                    "nothing to take at {}  {}",
                    self.view.eye,
                    self.man.doing()
                );
            }
        }
        let eye = Some(self.view.eye);
        self.work.seen.neighbour = self.others.nearest(self.view.eye);
        let dt = (self.work).pass(dt, eye, &self.bout, &self.gate, &self.errand);
        for act in acts {
            self.bout.hear(act, Duration::from_secs_f32(dt), dt);
        }
        let world = World {
            player: &mut self.player,
            floor: &mut self.floor,
            gate: Some(&mut self.gate),
            errand: Some(&mut self.errand),
            kept: false,
            laden: false,
            way: None,
            tether: None,
            carried: None,
        };
        self.view = self
            .bout
            .advance(dt, self.view, Lead::Player, world)
            .control;
    }
}

/// From the table on Tuesday to his mother's door on Friday.
fn whole(duel: Duel) {
    const DT: f32 = 1. / 60.;
    let mut stage = Stage::new(village(), duel);
    let mut seconds = 0.;
    let mut lines = vec![];
    let mut days = vec![];
    let mut told = vec![];
    let mut stuck = (0., Vec3::ZERO);
    while lines.last() != Some(&"R   Begin the week again") {
        stage.draw(DT);
        seconds += DT;
        assert!(!stage.bout.duel.down(), "he fell at {}", stage.view.eye);
        if let Some((line, _)) = stage.work.week.line()
            && lines.last() != Some(&line)
        {
            println!("{seconds:6.1} s  {line}");
            lines.push(line);
        }
        let hint = stage.work.week.hint(stage.work.seen);
        if !hint.is_empty() && told.last() != Some(&hint) {
            println!("{seconds:6.1} s      {hint}");
            told.push(hint);
        }
        let part = stage.work.week.part();
        if part.is_some() && days.last() != Some(&part) {
            days.push(part);
        }
        if stage.view.eye.distance(stuck.1) > 0.02 || part.is_none() {
            stuck = (seconds, stage.view.eye);
        }
        let idle = seconds - stuck.0;
        assert!(
            idle < 9.,
            "stuck at {}  {}",
            stage.view.eye,
            stage.man.doing()
        );
        assert!(seconds < 1500.);
    }
    assert_eq!(days.len(), 5, "{days:?}");
    // Each has his say on every day, and Alan sees him go home with it.
    for (who, words) in WORDS.iter().enumerate() {
        let part = if who == 0 { 0..5 } else { 0..3 };
        for word in &words[part] {
            assert!(told.contains(word), "nobody heard: {word}");
        }
    }
}

#[test]
#[ignore = "requires a prepared Village"]
fn the_whole_week_can_be_played() {
    whole(mannequins().0);
}

#[test]
#[ignore = "requires a prepared Village and the two fitted residents"]
fn fitted_men_play_the_whole_week() {
    whole(fitted().0);
}
