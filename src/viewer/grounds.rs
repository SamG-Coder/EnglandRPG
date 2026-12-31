//! All that the game has of one place beside the card: the ground, the people
//! who live there and what moves in the pictures. The place at the other end
//! of a lock (`parish::lock`) has the same, made by another thread, and when he
//! goes over the two of them change places.
use super::*;
use crate::{gpu::Queue, parish::Parish, renderer::Place};
use living::{Living, crossing::Along};

/// From this somebody can come to live in a place at any time.
pub(super) struct Base {
    /// Without what the card has, see `Scene::slims`.
    pub scene: Scene,
    /// As it is before anybody has put something there.
    pub floor: Footing,
}

/// What the clock and the weather are when people come to a place.
#[derive(Clone, Copy)]
pub(super) struct Sky {
    pub time: Time,
    pub fire: f32,
    pub weather: crate::weather::Sample,
}

pub(super) struct Grounds {
    pub o: Options,
    pub base: Option<Base>,
    pub rig: motion::Rig,
    pub footing: Option<Footing>,
    pub bout: Option<Box<bout::Bout>>,
    pub visits: visits::Visits,
    pub errand: Option<bread::Errand>,
    pub gate: Option<gate::Gate>,
    pub living: Option<Box<Living>>,
    pub home: scene::Camera,
}

/// What there is to know of a scene before the card has it. All of it takes two
/// seconds, so whoever reads the scene beside a game does that as well.
pub(super) struct Plan {
    pub o: Options,
    pub footing: Footing,
    pub home: scene::Camera,
    pub duel: Box<crate::combat::Duel>,
    pub visits: visits::Visits,
}

impl Plan {
    pub fn new(o: Options, scene: &Scene) -> Result<Self> {
        let mut footing = Footing::new(scene).context("nobody can stand at the start")?;
        let (_, home) = player::Player::prepare(scene, &mut footing)?;
        crate::load_mark("collision");
        let men = [&o.resident, &o.opponent].into_iter().flatten();
        let men: Vec<_> = (men.chain(&o.neighbours).zip(&scene.actors))
            .map(|(file, man)| man.fights.then_some(file.as_path()))
            .collect();
        let (eye, forward) = (home.eye, home.forward);
        let duel = crate::combat::Duel::new(scene, &men, &footing, eye, forward, o.combat)?;
        let duel = Box::new(duel);
        let visits = visits::Visits::new(scene, Some(&footing));
        Ok(Self {
            o,
            footing,
            home,
            duel,
            visits,
        })
    }

    /// The card has the scene. Nobody lives there yet.
    pub fn goes_on(self, mut scene: Scene) -> Grounds {
        let Self {
            o,
            footing,
            home,
            duel,
            visits,
        } = self;
        let rig = scene.slims();
        Grounds {
            o,
            rig,
            bout: Some(Box::new(bout::Bout::new(duel, home))),
            visits,
            errand: bread::Errand::new(&scene),
            gate: scene.site.as_ref().and_then(|site| site.gate.clone()),
            living: None,
            home,
            footing: None,
            base: Some(Base {
                scene,
                floor: footing,
            }),
        }
    }
}

impl Grounds {
    /// Everybody goes about there as this state has it, and the card shows it.
    pub fn lives(
        &mut self,
        parish: Parish,
        sky: Sky,
        place: &mut Place,
        q: &mut Queue,
    ) -> Result<()> {
        let Base { scene, floor } = self.base.as_ref().context("a scene to live in")?;
        let cast = self.o.cast.as_ref().context("nobody lives there")?;
        let bout = self.bout.as_mut().context("nobody to fight with")?;
        let mut floor = floor.clone();
        let (names, doubles) = cast.names();
        let mut living = Living::comes(parish, names, &scene.worn_by(0), None)?;
        living.look_alike(doubles);
        let herd: Vec<_> = cast.beasts.iter().map(|it| it.who.clone()).collect();
        living.settle(scene, &herd, &mut floor)?;
        living.may_reach(self.o.reaches());
        let camera = living.stands(&floor);
        bout.duel.agree(Some(living.truce(&floor)));
        bout.restart(camera, &floor)?;
        self.home = living.home(&floor);

        // The first picture of it.
        let mut player = player::Player::standing(scene.actors[0].walk.clone(), camera);
        let carried = living.rides(0., input::Reins::default(), camera.eye, &mut floor);
        let world = bout::World {
            player: &mut player,
            floor: &mut floor,
            gate: self.gate.as_mut(),
            errand: self.errand.as_mut(),
            kept: false,
            laden: false,
            way: None,
            tether: None,
            carried,
        };
        let shown = bout.advance(0., camera, bout::Lead::Player, world);
        let mut frames = shown.frames;
        let around = living::Around {
            view: shown.control,
            lens: player.follow(shown.control, &floor, 0., 16. / 9.),
            floor: &mut floor,
            bout: Some(&mut *bout),
            errand: self.errand.as_mut(),
            gate: self.gate.as_mut(),
            weather: sky.weather,
            marvel: None,
        };
        let lens = living.advance(0., around, &mut frames)?;
        let mut pose = (self.rig).compose(sky.time, 0., sky.fire, lens, Some(frames))?;
        pose.weather = sky.weather;
        if self.rig.has_fires {
            pose.fire = sky.fire;
        }
        bout.apply(&mut pose);
        if let Some(job) = &self.errand {
            job.show(&mut pose, bout.load().unwrap_or(job.load()));
        }
        if let Some(gate) = &self.gate {
            gate.show(&mut pose, bout.shut().unwrap_or(gate.shut()));
        }
        living.show(&mut pose);
        self.living = Some(Box::new(living));
        self.footing = Some(floor);
        place.poses(q, pose)
    }

    /// When its people have been put where they belong, by their own clock.
    pub fn since(&self) -> Option<crate::parish::Moment> {
        Some(self.living.as_ref()?.parish.now)
    }

    /// He comes here out of the place that the window shows. All that is his
    /// comes along. Returns who that is, and the last picture as it would have
    /// been here.
    pub fn takes_over(
        &mut self,
        live: &mut Live,
        lock: &crate::parish::Lock,
        place: &Place,
    ) -> Result<(Along, motion::Pose)> {
        let (own, his) = (self.living.as_mut(), live.living.as_mut());
        let (own, his) = own.zip(his).context("nobody lives there")?;
        let floor = self.footing.as_mut().context("nobody can stand there")?;
        let along = own.takes_over(his, lock, floor);
        let last = live.renderer.shown();
        let mut first = place.pose().clone();
        own.follows(his, &along, lock, last, &mut first);
        for [_, here] in along.who.iter().copied() {
            self.rig.follow(&mut first, here);
        }
        let bouts = self.bout.as_mut().zip(live.bout.as_mut());
        let (own, his) = bouts.context("nobody to fight with")?;
        own.takes_over(his, lock.shift());
        own.apply(&mut first);
        Ok((along, first))
    }

    /// Days have gone by since the last picture, and he is on the next leg of his
    /// journey. All that he has on him comes along. Returns how this place looks
    /// as it was made ready for him.
    pub fn goes_on_from(
        &mut self,
        live: &mut Live,
        next: crate::parish::Travels,
        change: &crate::parish::Change,
        place: &Place,
    ) -> Result<motion::Pose> {
        let (own, his) = (self.living.as_mut(), live.living.as_mut());
        let (own, his) = own.zip(his).context("nobody lives there")?;
        own.goes_on_from(his, next, change.shift);
        let mut first = place.pose().clone();
        let bouts = self.bout.as_mut().zip(live.bout.as_mut());
        let (own, his) = bouts.context("nobody to fight with")?;
        own.takes_over(his, change.shift);
        own.apply(&mut first);
        Ok(first)
    }

    /// The window shows this place from now on, and what it had is here.
    pub fn changes(&mut self, live: &mut Live, o: &mut Options) {
        use std::mem::swap;
        swap(&mut self.o, o);
        swap(&mut self.base, &mut live.base);
        swap(&mut self.rig, &mut live.rig);
        swap(&mut self.footing, &mut live.footing);
        swap(&mut self.bout, &mut live.bout);
        swap(&mut self.visits, &mut live.visits);
        swap(&mut self.errand, &mut live.errand);
        swap(&mut self.gate, &mut live.gate);
        swap(&mut self.living, &mut live.living);
        swap(&mut self.home, &mut live.home);
        // Its sounds are read beside the game and fade in.
        if let Some(audio) = &live.audio {
            audio.enters(&o.path);
        }
    }
}
