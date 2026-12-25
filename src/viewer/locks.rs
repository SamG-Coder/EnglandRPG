//! The locks on the road (`parish::lock`). When he comes near to one, the place
//! behind it comes to the card, and in the lock he goes over between two
//! pictures. The place before stays until he is far away. If the card or the
//! memory has no room for both, he goes over in the dark like on every other
//! road.
use super::{
    grounds::Sky,
    stream::{Comes, Ready, Stream, beside},
    *,
};
use crate::{
    heap,
    parish::{Lock, Place, Stage},
    renderer::Over,
};
use std::{thread::JoinHandle, time::Duration};

/// He is so near to a lock when the place behind it is fetched, and so far from
/// it when that goes again, in metres.
const FETCHES: f32 = 250.;
const LETS_GO: f32 = 400.;
/// So near to it the people behind it are put where they belong by then, if
/// that has not been done for so many seconds.
const NEAR: f32 = 60.;
const OLD: f64 = 45.;
/// Seconds until it is tried again, and until then if something is wrong with
/// the place itself.
const AGAIN: Duration = Duration::from_secs(2);
const BROKEN: Duration = Duration::from_secs(60);
/// Somebody else has filled the card meanwhile. It takes him a while.
const SHORT: Duration = Duration::from_secs(30);
/// So much of the card has to be left when the other place is there. If there
/// is less than `lost::ROOM`, it goes again.
pub(super) const LEFT: u64 = 3 << 29;

/// What a place needs of the card, a little more than was measured.
pub(super) fn needs(place: Place) -> u64 {
    let tenths = match place {
        Place::Way => 34,
        Place::York => 63,
        Place::Wharram => 70,
    };
    tenths * (1 << 30) / 10
}

/// What a place takes of the memory until the card has it, again a little more
/// than was measured.
fn reads(place: Place) -> u64 {
    match place {
        Place::Way => 4 << 30,
        Place::York | Place::Wharram => 8 << 30,
    }
}

/// So much has to be left of the memory for him and all other programs.
const OTHERS: u64 = 2 << 30;

/// The memory can take that place as well. What lies on the card counts too.
fn has_memory(place: Place, left: Option<u64>) -> bool {
    left.is_none_or(|left| left >= needs(place) + reads(place) + OTHERS)
}

#[derive(Default)]
pub(super) struct Locks {
    /// The place behind a lock, on its way or there.
    next: Option<(&'static Lock, Stream)>,
    /// When it is tried again.
    waits: Option<Instant>,
    /// Places that go. They have to be gone before the card is.
    goes: Vec<JoinHandle<Result<()>>>,
}

impl Drop for Locks {
    fn drop(&mut self) {
        self.next = None;
        self.goes.drain(..).for_each(|it| drop(it.join()));
    }
}

impl Locks {
    /// Nobody needs the place behind that lock any more.
    fn lets_go(&mut self) -> Result<()> {
        if let Some((_, stream)) = self.next.take() {
            self.goes.retain(|it| !it.is_finished());
            self.goes
                .push(beside("lets go of the other place", move || {
                    crate::gpu::gentle::gently(|| drop(stream));
                    Ok(())
                })?);
        }
        Ok(())
    }

    /// Behind each picture that has gone to the card.
    pub fn goes_on(&mut self, r: &Renderer) -> Result<()> {
        let Some((lock, stream)) = &mut self.next else {
            return Ok(());
        };
        let room = || has_room(r, lock.to);
        stream.goes_on(r, room)
    }

    /// The place behind a lock that has come or is about to, and whether it is
    /// there.
    pub fn next(&self) -> Option<(Place, bool)> {
        let (lock, stream) = self.next.as_ref()?;
        Some((lock.to, matches!(stream.is_there(), Ok(Some(_)))))
    }
}

/// The card can take that place and has enough left for everything else.
fn has_room(r: &Renderer, place: Place) -> bool {
    r.g.room().is_none_or(|room| room >= needs(place) + LEFT)
}

impl Live {
    fn sky(&mut self) -> Sky {
        Sky {
            time: self.playback.advance(0.),
            fire: self.playback.fire as f32,
            weather: self.playback.conditions(),
        }
    }

    /// Between two pictures: he comes near to a lock, goes over it or away
    /// from it.
    pub(super) fn passes_locks(&mut self, o: &mut Options) -> Result<()> {
        let Some(living) = &self.living else {
            return Ok(());
        };
        let at = self.renderer.camera.eye.truncate();
        let far = |lock: &&'static Lock| lock.far(at);
        let open = |lock: &&'static Lock| living.reaches(lock.to);
        let nearest = Lock::out_of(living.parish.place)
            .filter(open)
            .min_by(|a, b| far(a).total_cmp(&far(b)));
        let Some(lock) = nearest else {
            return Ok(());
        };
        let away = far(&lock);
        let Some((to, stream)) = &self.locks.next else {
            if away < FETCHES {
                self.fetches(o, lock)?;
            }
            return self.goes_through(lock, at);
        };
        if to.to != lock.to && away < FETCHES || to.to == lock.to && away > LETS_GO {
            return self.locks.lets_go();
        }
        let there = match stream.is_there() {
            Ok(there) => there,
            Err(reason) => {
                eprintln!("{} was not fetched: {reason:#}", to.to.name());
                self.locks.waits = Some(Instant::now() + BROKEN);
                return self.locks.lets_go();
            }
        };
        let Some(ready) = there.filter(|_| to.to == lock.to) else {
            return self.goes_through(lock, at);
        };
        // What he sees now comes first.
        let short = (self.renderer.g.room()).is_some_and(|room| room < lost::ROOM);
        if short || self.pause.has_lost_presentation() {
            eprintln!(
                "The card is short of room, so {} goes again",
                lock.to.name()
            );
            self.locks.waits = Some(Instant::now() + SHORT);
            return self.locks.lets_go();
        }
        let stage = lock.stage(at);
        let now = living.parish.now;
        let since = ready.grounds.since().map_or(0., |then| now.since(then));
        let old = since.abs() > OLD * living::PACE;
        if stage == Stage::Open
            && self.may_cross(ready)
            && (lock.ends(at) || !self.sees_anybody(ready, lock))
        {
            return self.crosses(o);
        }
        if old && away < NEAR && stage != Stage::Open {
            let (parish, sky) = (living.waits_behind(lock), self.sky());
            let g = self.renderer.g.clone();
            let (_, stream) = self.locks.next.as_mut().context("a place")?;
            return stream.renews(&g, parish, sky);
        }
        self.goes_through(lock, at)
    }

    /// The place behind this lock is read, if the card has room for it.
    fn fetches(&mut self, o: &Options, lock: &'static Lock) -> Result<()> {
        let now = Instant::now();
        if self.locks.waits.is_some_and(|then| now < then) {
            return Ok(());
        }
        self.locks.waits = Some(now + AGAIN);
        if !has_room(&self.renderer, lock.to) || !has_memory(lock.to, heap::left()) {
            return Ok(());
        }
        let sky = self.sky();
        let living = self.living.as_ref().context("nobody lives here")?;
        let player = self.player.as_ref().context("nobody goes anywhere")?;
        let comes = Comes {
            parish: living.waits_behind(lock),
            sky,
            walk: player.body(),
        };
        let (mut o, body) = (o.clone(), o.resident.clone());
        let options = move || {
            o.turns_to(lock.to)?;
            ensure!(o.resident == body, "he has another body there");
            Ok(o)
        };
        self.locks.next = Some((lock, Stream::begin(options, comes)?));
        Ok(())
    }

    /// Everything that he does can go on there.
    fn may_cross(&self, ready: &Ready) -> bool {
        let there = ready.grounds.living.as_ref();
        let living = self.living.as_ref().zip(there);
        let trough = self.errand.as_ref().is_some_and(bread::Errand::busy);
        let swings = self.gate.as_ref().is_some_and(gate::Gate::busy);
        self.grounded
            && !trough
            && !swings
            && !self.pause.open()
            && living.is_some_and(|(here, there)| here.may_cross(there))
            && self.bout.as_ref().is_some_and(|bout| bout.may_cross())
    }

    /// Somebody would be gone before his eyes, or would be there at once.
    fn sees_anybody(&self, ready: &Ready, lock: &Lock) -> bool {
        let here = [(&self.living, &self.footing, Vec3::ZERO)];
        let there = &ready.grounds;
        let all = here
            .into_iter()
            .chain([(&there.living, &there.footing, lock.shift())]);
        all.into_iter().any(|(living, floor, by)| {
            let mut view = self.renderer.camera;
            view.eye += by;
            let both = living.as_ref().zip(floor.as_ref());
            both.is_some_and(|(living, floor)| living.sees_anybody(floor, view))
        })
    }

    /// He goes over. The next picture shows him in the other place, and goes on
    /// from the last one of this place like any other picture.
    fn crosses(&mut self, o: &mut Options) -> Result<()> {
        let (lock, stream) = self.locks.next.take().context("a lock")?;
        let mut ready = stream.take().context("the other place")?;
        let Ready { place, grounds } = &mut *ready;
        let (along, first) = grounds.takes_over(self, lock, place)?;
        grounds.changes(self, o);
        if let Some(player) = &mut self.player {
            player.shift(lock.shift());
        }
        let over = Over {
            by: lock.shift(),
            who: along.who,
        };
        self.renderer.goes_over(place, first, &over)?;
        let back = Lock::between(lock.to, lock.from).context("no lock leads back")?;
        self.locks.next = Some((back, Stream::there(ready)));
        crate::clock::lap("crossing");
        crate::load_mark(format!("he is over in {}", lock.to.name()));
        Ok(())
    }

    /// He has come out of the lock on the other side, and is still here. Then
    /// he goes over in the dark.
    fn goes_through(&mut self, lock: &'static Lock, at: glam::Vec2) -> Result<()> {
        let through = lock.stage(at) == Stage::Through;
        let fights = |bout: &bout::Bout| bout.duel.on_guard() || bout.duel.down();
        let busy = self.bout.as_ref().is_none_or(|bout| fights(bout));
        let living = self.living.as_mut().context("nobody lives here")?;
        if !through {
            living.is_before_the_locks();
        } else if !busy {
            living.goes_over_in_the_dark(lock);
        }
        Ok(())
    }
}

#[test]
fn a_place_is_fetched_only_if_the_memory_has_room_for_it() {
    for place in [Place::Wharram, Place::Way, Place::York] {
        assert!(has_memory(place, None) && has_memory(place, Some(20 << 30)));
        assert!(!has_memory(place, Some(needs(place) + OTHERS)));
    }
}
