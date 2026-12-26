//! The locks on the road (`parish::lock`). When he comes near to one, the place
//! behind it comes to the card, and in the lock he goes over between two
//! pictures. The place before stays until he is far away. If the card or the
//! memory has no room for both, he goes over in the dark like on every other
//! road. Even then the place has been read by the time he comes to the lock, if
//! the memory can hold that much, and the dark is short.
use super::{
    grounds::Sky,
    stream::{Comes, Reads, Ready, Stream, beside, is_reading},
    *,
};
use crate::{
    heap,
    parish::{Lock, Place, Stage},
    renderer::Over,
};
use std::{thread::JoinHandle, time::Duration};

/// He is so far from a lock when the place behind it goes again, in metres.
const LETS_GO: f32 = 400.;
/// Seconds that a place needs to come to the card beside a game, on a computer
/// that has much else to do.
const BUILDS: f32 = 30.;
/// He goes no faster than that, a little more than the canter of his horse.
const FASTEST: f32 = 5.5;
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

/// What a place takes, each a little more than was measured on 27 December 2026.
struct Takes {
    /// Of the card.
    card: u64,
    /// Of the memory when it has been read.
    read: u64,
    /// Of the memory while it goes to the card, at the most. What lies on the
    /// card counts too.
    whole: u64,
}

const fn takes(place: Place) -> Takes {
    let [card, read, whole] = match place {
        Place::Way => [42, 46, 70],
        Place::York => [82, 86, 115],
        Place::Wharram => [72, 98, 115],
    };
    const TENTH: u64 = (1 << 30) / 10;
    Takes {
        card: card * TENTH,
        read: read * TENTH,
        whole: whole * TENTH,
    }
}

pub(super) fn needs(place: Place) -> u64 {
    takes(place).card
}

/// So much has to be left of the memory for him and all other programs.
const OTHERS: u64 = 2 << 30;
/// If less than that is left, a place that has only been read goes again.
const SCARCE: u64 = 1 << 30;

/// The memory can take that place until it has been read.
fn may_read(place: Place, left: Option<u64>) -> bool {
    left.is_none_or(|left| left >= takes(place).read + OTHERS)
}

/// It has been read, and the memory can take the rest.
fn may_build(place: Place, left: Option<u64>) -> bool {
    let Takes { read, whole, .. } = takes(place);
    left.is_none_or(|left| left >= whole - read + OTHERS)
}

/// He is so near to a lock when the place behind it is fetched, in metres. The
/// way is small, and the village would hardly ever be without it if it were
/// fetched from as far as the other two.
fn fetches_from(place: Place) -> f32 {
    match place {
        Place::Way => 250.,
        Place::York | Place::Wharram => 350.,
    }
}

/// How fast he comes nearer to a lock.
#[derive(Default)]
struct Nears {
    last: Option<(Instant, f32)>,
    pace: Option<f32>,
}

impl Nears {
    /// He is so far from it now.
    fn is(&mut self, far: f32, now: Instant) {
        let (then, before) = *self.last.get_or_insert((now, far));
        let time = now.duration_since(then).as_secs_f32();
        if time >= 1. {
            let pace = ((before - far) / time).clamp(0., FASTEST);
            self.pace = Some(self.pace.map_or(pace, |old| 0.5 * (old + pace)));
            self.last = Some((now, far));
        }
    }

    /// A place that begins to come now is there before he is. Until his pace is
    /// known he counts as a rider.
    fn is_in_time(&self) -> bool {
        let far = self.last.map_or(0., |(_, far)| far);
        far > NEAR.max(BUILDS * self.pace.unwrap_or(FASTEST))
    }
}

#[derive(Default)]
pub(super) struct Locks {
    /// The place behind a lock, on its way or there.
    next: Option<(&'static Lock, Stream)>,
    nears: Nears,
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
        // If it begins too late, it is not there when he comes through the
        // lock, and nothing of it is of any use.
        let far = lock.far(r.camera.eye.truncate());
        self.nears.is(far, Instant::now());
        let in_time = self.nears.is_in_time();
        let room = || in_time && has_room(r, lock.to) && may_build(lock.to, heap::left());
        stream.goes_on(r, room)
    }

    /// He goes there in the dark. This is what has been read of it, or is being
    /// read.
    pub fn read_ahead(&mut self, to: Place) -> Option<Reads> {
        let (lock, stream) = self.next.take()?;
        (lock.to == to).then(|| stream.read_ahead()).flatten()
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
            if away < fetches_from(lock.to) {
                self.fetches(o, lock)?;
            }
            return self.goes_through(lock, at);
        };
        if to.to != lock.to && away < fetches_from(lock.to) || to.to == lock.to && away > LETS_GO {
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
        let scarce = || heap::left().is_some_and(|left| left < SCARCE);
        if stream.waits() && scarce() {
            eprintln!(
                "The memory is short of room, so {} goes again",
                to.to.name()
            );
            self.locks.waits = Some(Instant::now() + SHORT);
            return self.locks.lets_go();
        }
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

    /// The place behind this lock is read, if the memory has room for it.
    fn fetches(&mut self, o: &Options, lock: &'static Lock) -> Result<()> {
        let now = Instant::now();
        if self.locks.waits.is_some_and(|then| now < then) {
            return Ok(());
        }
        self.locks.waits = Some(now + AGAIN);
        if is_reading() || !may_read(lock.to, heap::left()) {
            return Ok(());
        }
        let sky = self.sky();
        let living = self.living.as_ref().context("nobody lives here")?;
        let player = self.player.as_ref().context("nobody goes anywhere")?;
        let comes = Comes {
            parish: living.waits_behind(lock),
            sky,
        };
        let walk = player.body();
        let (mut o, body) = (o.clone(), o.resident.clone());
        let options = move || {
            o.turns_to(lock.to)?;
            ensure!(o.resident == body, "he has another body there");
            Ok(o)
        };
        self.locks.nears = Nears::default();
        self.locks.next = Some((lock, Stream::begin(options, walk, comes)?));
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
fn a_place_begins_to_come_only_if_it_is_there_before_him() {
    let begins = |far: f32, pace: f32| {
        let (now, mut nears) = (Instant::now(), Nears::default());
        for k in 0..40 {
            let time = 0.25 * k as f32;
            let then = now + Duration::from_secs_f32(time);
            nears.is(far + pace * (9.75 - time), then);
        }
        nears.is_in_time()
    };
    // A rider needs more room than somebody who walks, stands or goes away.
    assert!(begins(200., 5.2) && !begins(120., 5.2));
    assert!(begins(120., 1.5) && !begins(50., 1.5));
    assert!(begins(70., 0.) && begins(70., -2.) && !begins(50., -2.));
    // Nobody knows yet how fast he is.
    let mut nears = Nears::default();
    nears.is(120., Instant::now());
    assert!(!nears.is_in_time());
}

#[test]
fn a_place_is_fetched_only_if_the_memory_has_room_for_it() {
    for place in [Place::Wharram, Place::Way, Place::York] {
        let Takes { read, whole, card } = takes(place);
        assert!(card < whole && read < whole);
        assert!(may_read(place, None) && may_build(place, None));
        assert!(may_read(place, Some(read + OTHERS)) && !may_read(place, Some(read)));
        assert!(may_build(place, Some(whole - read + OTHERS)));
        assert!(!may_build(place, Some(whole - read)));
    }
}
