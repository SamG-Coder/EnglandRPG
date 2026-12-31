//! The locks on the road (`parish::lock`). When he comes near to one, the place
//! behind it comes to the card, and in the lock he goes over between two
//! pictures. The place before stays until he is far away. If he is in the lock
//! before the other place is ready, he falls into a walk there, which gives it
//! some time. Only if the card or the memory has no room for both he goes over
//! in the dark like on every other road. Even then the place has been read by
//! the time he comes to the lock, if the memory can hold that much, and the dark
//! is short.
//!
//! On the journey to the north (`parish::journey`) the next leg comes in the same
//! way while he sees this one. Days lie between the two, so nothing goes on from
//! the one into the other. The last picture fades over the first ones instead.
use super::{
    grounds::Sky,
    stream::{Comes, Reads, Ready, Stream, beside, is_reading},
    *,
};
use crate::{
    heap,
    parish::{Lock, Parish, Place, Stage, Travels},
    renderer::Over,
};
use std::{thread::JoinHandle, time::Duration};

/// While the place behind a lock is on its way he goes no faster than that in
/// it, a walk in metres a second.
const WALKS: f32 = 1.4;
/// Whatever is left of the lock then takes him so many seconds, so he comes to
/// a stand little by little, so many metres before its end.
const LASTS: f32 = 6.;
const STANDS: f32 = 2.;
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
/// So much of the card has to be left when the other place is there.
pub(super) const LEFT: u64 = 5 << 28;
/// If other programs leave no more than this, a place that he comes to goes
/// again.
const TIGHT: u64 = 1 << 29;

/// What a place takes, each a little more than was measured on 27 December 2026.
struct Takes {
    /// Of the card. Windows gives the game about 1.2 GiB less once it holds two
    /// places, and that is in here.
    card: u64,
    /// Of the memory when it has been read.
    read: u64,
    /// Of the memory while it goes to the card, at the most. What lies on the
    /// card counts too.
    whole: u64,
}

const fn takes(place: Place) -> Takes {
    let [card, read, whole] = match place {
        // measured again on 1 January 2027: 38 with what Windows takes back
        Place::Way => [38, 46, 70],
        Place::Urquhart => [55, 60, 95],
        Place::Galtres | Place::Border | Place::Drumochter => [26, 28, 44],
        // the pieces of the road north
        Place::Vale | Place::Wear | Place::Tweed | Place::Tay | Place::Mounth | Place::Ness => {
            [34, 38, 58]
        }
        Place::Camp => [20, 22, 34],
        Place::York => [61, 76, 110],
        // with 63 people, their corn and their rick
        Place::Wharram => [73, 96, 115],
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

/// So much has to be left of the memory for him and all other programs when a
/// place has been read.
const OTHERS: u64 = 2 << 30;
/// And so much while it goes to the card, which soon gives back more than it
/// takes. If less is left, a place that has only been read goes again.
const SCARCE: u64 = 1 << 30;

/// The memory can take that place until it has been read.
fn may_read(place: Place, left: Option<u64>) -> bool {
    left.is_none_or(|left| left >= takes(place).read + OTHERS)
}

/// It has been read, and the memory can take the rest.
fn may_build(place: Place, left: Option<u64>) -> bool {
    let Takes { read, whole, .. } = takes(place);
    left.is_none_or(|left| left >= whole - read + SCARCE)
}

/// A place that is there may stay. The one that he comes to can cost him the
/// pictures of Streamline for a while, for otherwise he would go there in the
/// dark. The one behind him goes first.
fn may_stay(behind: bool, room: Option<u64>, lost: bool) -> bool {
    let least = if behind { lost::ROOM } else { TIGHT };
    room.is_none_or(|room| room >= least) && !(behind && lost)
}

/// He is so near to a lock when the place behind it is fetched, in metres, and
/// so far from it when it goes again. A rider at full speed leaves about a
/// minute for the two large ones. On the way one of them has room to go before
/// the other one comes, about half way between them. The way itself takes a
/// quarter of that time. It comes when he has left the people of the village
/// behind him, and the card has most of what they took (`living/sight.rs`).
const fn reach(place: Place) -> [f32; 2] {
    match place {
        Place::Way => [290., 350.],
        _ if place.is_on_the_road_north() => [290., 350.],
        _ => [480., 520.],
    }
}

fn fetches_from(place: Place) -> f32 {
    reach(place)[0]
}

/// The card and the memory can take a place that has been read.
fn may_come(r: &Renderer, place: Place) -> bool {
    has_room(r, place) && may_build(place, heap::left())
}

/// How fast he goes with so many metres of the lock before him, if the other
/// place is still on its way.
fn waits(left: f32) -> f32 {
    ((left - STANDS) / LASTS).clamp(0., WALKS)
}

/// What leads into another place.
#[derive(Clone, Copy)]
enum Gate {
    Lock(&'static Lock),
    /// The next leg of his journey begins there.
    Leg(Travels),
}

impl Gate {
    fn to(self) -> Place {
        match self {
            Self::Lock(lock) => lock.to,
            Self::Leg(next) => next.here().place,
        }
    }
}

#[derive(Default)]
pub(super) struct Locks {
    /// The place behind a lock, or the next leg, on its way or there.
    next: Option<(Gate, Stream)>,
    /// He has come from there.
    behind: bool,
    /// He goes no faster than that, so that it is there when he is.
    limit: Option<f32>,
    /// When it is tried again.
    waits: Option<Instant>,
    /// The weather that he had before he set out on a journey.
    pub before: Option<crate::weather::Weather>,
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
        let Some((gate, stream)) = &mut self.next else {
            return Ok(());
        };
        stream.goes_on(r, || may_come(r, gate.to()))
    }

    /// He goes no faster than that now, on foot or on a horse.
    pub fn limit(&self) -> Option<f32> {
        self.limit
    }

    /// The place behind that lock is not there yet, but it will be soon.
    fn comes(&self, r: &Renderer, to: Place) -> bool {
        let next = self.next.as_ref().filter(|it| it.0.to() == to);
        let room = || may_come(r, to) || !self.goes.iter().all(JoinHandle::is_finished);
        next.is_some_and(|(_, stream)| match stream.is_there() {
            Ok(there) => there.is_none() && (stream.builds() || room()),
            Err(_) => false,
        })
    }

    /// He goes there in the dark. This is what has been read of it, or is being
    /// read.
    pub fn read_ahead(&mut self, to: Place) -> Option<Reads> {
        let (gate, stream) = self.next.take()?;
        (gate.to() == to).then(|| stream.read_ahead()).flatten()
    }

    /// The place behind a lock that has come or is about to, and whether it is
    /// there.
    pub fn next(&self) -> Option<(Place, bool)> {
        let (gate, stream) = self.next.as_ref()?;
        Some((gate.to(), matches!(stream.is_there(), Ok(Some(_)))))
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
        self.locks.limit = None;
        let Some(living) = &self.living else {
            return Ok(());
        };
        if let Some(next) = living.parish.travels.and_then(Travels::next) {
            return self.goes_along(o, next);
        }
        if let Some((Gate::Leg(_), _)) = &self.locks.next {
            return self.locks.lets_go();
        }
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
        let Some((Gate::Lock(to), stream)) = &self.locks.next else {
            if away < fetches_from(lock.to) {
                self.fetches(o, Gate::Lock(lock))?;
            }
            return self.goes_through(lock, at);
        };
        if to.to != lock.to && away < fetches_from(lock.to)
            || to.to == lock.to && away > reach(to.to)[1]
        {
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
        let lost = self.pause.has_lost_presentation();
        if !may_stay(self.locks.behind, self.renderer.g.room(), lost) {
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

    /// He is on a journey. The place of the next leg is fetched as soon as this
    /// one is there, and takes its turn once he has seen enough of this one.
    fn goes_along(&mut self, o: &mut Options, next: Travels) -> Result<()> {
        let to = next.here().place;
        let living = self.living.as_ref().context("nobody lives here")?;
        if !living.reaches(to) {
            return Ok(());
        }
        let Some((gate, stream)) = &self.locks.next else {
            self.fetches(o, Gate::Leg(next))?;
            return self.waits_no_longer(next);
        };
        if gate.to() != to || matches!(gate, Gate::Lock(_)) {
            return self.locks.lets_go();
        }
        let there = match stream.is_there() {
            Ok(there) => there.is_some(),
            Err(reason) => {
                eprintln!("{} was not fetched: {reason:#}", to.name());
                self.locks.waits = Some(Instant::now() + BROKEN);
                return self.locks.lets_go();
            }
        };
        if !there {
            return self.waits_no_longer(next);
        }
        let calm = self.bout.as_ref().is_some_and(|bout| bout.may_cross());
        if living.may_change() && calm && self.grounded && !self.pause.open() {
            return self.changes_leg(o, next);
        }
        Ok(())
    }

    /// They stand at the end of this leg, and the next one will not come by
    /// itself. Then it is dark until it is there.
    fn waits_no_longer(&mut self, next: Travels) -> Result<()> {
        let comes = self.locks.comes(&self.renderer, next.here().place) || is_reading();
        let living = self.living.as_mut().context("nobody lives here")?;
        if !comes && living.has_waited() {
            living.changes_in_the_dark(next);
        }
        Ok(())
    }

    /// Days go by between this picture and the next one, which shows him on the
    /// next leg. Nobody needs the place that he leaves any more.
    fn changes_leg(&mut self, o: &mut Options, next: Travels) -> Result<()> {
        let (_, stream) = self.locks.next.take().context("a leg")?;
        let mut ready = stream.take().context("the next leg")?;
        let living = self.living.as_ref().context("nobody lives here")?;
        let change = living.parish.travels.and_then(Travels::change);
        let change = change.context("this was the last leg")?;
        self.renderer.holds()?;
        let Ready { place, grounds } = &mut *ready;
        let first = grounds.goes_on_from(self, next, &change, place)?;
        grounds.changes(self, o);
        self.figures = None;
        let over = Over {
            by: change.shift,
            who: vec![],
        };
        self.renderer.goes_over(place, first, &over)?;
        let mut view = self.renderer.camera;
        view.forward = glam::Quat::from_rotation_z(change.turn) * view.forward;
        let seat = self.living.as_ref().and_then(|living| living.seat());
        view.eye = seat.unwrap_or(view.eye);
        player::cut(&mut self.renderer, &mut self.player, view);
        self.weather_of(next);
        if let Some(living) = &mut self.living {
            living.keep();
        }
        self.locks.next = Some((Gate::Leg(next), Stream::there(ready)));
        self.locks.lets_go()?;
        crate::clock::lap("next leg");
        crate::load_mark(format!("he is on the leg in {}", change.to.name()));
        Ok(())
    }

    /// Each stretch of the road has the weather of its own day. At its two ends
    /// it is as it was before.
    pub(super) fn weather_of(&mut self, leg: Travels) {
        let now = &mut self.playback.weather;
        match leg.here().weather {
            Some(weather) => {
                self.locks.before.get_or_insert(*now);
                *now = weather;
            }
            None => *now = self.locks.before.take().unwrap_or(*now),
        }
    }

    /// He begins or arrives in the dark, on a leg of the journey or at its end.
    pub(super) fn finds_the_weather(&mut self) {
        let leg = self.living.as_ref().and_then(|it| it.parish.travels);
        if let Some(leg) = leg {
            self.weather_of(leg);
        } else if let Some(weather) = self.locks.before.take() {
            self.playback.weather = weather;
        }
    }

    /// What lies there is read, if the memory has room for it.
    fn fetches(&mut self, o: &Options, gate: Gate) -> Result<()> {
        let now = Instant::now();
        if self.locks.waits.is_some_and(|then| now < then) {
            return Ok(());
        }
        self.locks.waits = Some(now + AGAIN);
        if is_reading() || !may_read(gate.to(), heap::left()) {
            return Ok(());
        }
        let sky = self.sky();
        let living = self.living.as_ref().context("nobody lives here")?;
        let player = self.player.as_ref().context("nobody goes anywhere")?;
        let parish: Parish = match gate {
            Gate::Lock(lock) => living.waits_behind(lock),
            Gate::Leg(next) => living.parish.waits_on(next),
        };
        let then = parish.now;
        let comes = Comes { parish, sky };
        let walk = player.body();
        let (mut o, body) = (o.clone(), o.resident.clone());
        let options = move || {
            o.turns_to(gate.to(), then)?;
            ensure!(o.resident == body, "he has another body there");
            Ok(o)
        };
        self.locks.next = Some((gate, Stream::begin(options, walk, comes)?));
        self.locks.behind = false;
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
        let here = [(&self.living, &self.footing, Vec3::ZERO, lock.to)];
        let there = &ready.grounds;
        let all =
            here.into_iter()
                .chain([(&there.living, &there.footing, lock.shift(), lock.from)]);
        all.into_iter().any(|(living, floor, by, to)| {
            let mut view = self.renderer.camera;
            view.eye += by;
            let both = living.as_ref().zip(floor.as_ref());
            both.is_some_and(|(living, floor)| living.sees_anybody(floor, view, to))
        })
    }

    /// He goes over. The next picture shows him in the other place, and goes on
    /// from the last one of this place like any other picture.
    fn crosses(&mut self, o: &mut Options) -> Result<()> {
        let (gate, stream) = self.locks.next.take().context("a lock")?;
        let Gate::Lock(lock) = gate else {
            anyhow::bail!("nobody goes over there on a journey");
        };
        let mut ready = stream.take().context("the other place")?;
        let Ready { place, grounds } = &mut *ready;
        let (along, first) = grounds.takes_over(self, lock, place)?;
        grounds.changes(self, o);
        self.figures = None;
        if let Some(player) = &mut self.player {
            player.shift(lock.shift());
        }
        let over = Over {
            by: lock.shift(),
            who: along.who,
        };
        self.renderer.goes_over(place, first, &over)?;
        let back = Lock::between(lock.to, lock.from).context("no lock leads back")?;
        self.locks.next = Some((Gate::Lock(back), Stream::there(ready)));
        self.locks.behind = true;
        crate::clock::lap("crossing");
        crate::load_mark(format!("he is over in {}", lock.to.name()));
        Ok(())
    }

    /// He is in the lock before the other place is there. If he has come out of
    /// it on the other side, he goes over in the dark.
    fn goes_through(&mut self, lock: &'static Lock, at: glam::Vec2) -> Result<()> {
        if let Some(left) = lock.left(at)
            && self.locks.comes(&self.renderer, lock.to)
        {
            self.locks.limit = Some(waits(left));
        }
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
fn he_never_leaves_a_lock_before_the_other_place_is_there() {
    const STEP: f32 = 1. / 60.;
    let (mut left, mut time) = (Lock::out_of(Place::Way).next().unwrap().long(), 0.);
    let whole = left;
    while time < 120. {
        let pace = waits(left);
        assert!((0. ..=WALKS).contains(&pace));
        // Until then he goes on, and it does not look as if he were stuck.
        assert!(time > 30. || pace > 0.5 * WALKS, "{time} s, {left} m");
        left -= pace * STEP;
        time += STEP;
    }
    assert!(left >= STANDS && left < 0.1 * whole);
}

#[test]
fn a_place_is_fetched_only_if_the_memory_has_room_for_it() {
    for place in [Place::Wharram, Place::Way, Place::York] {
        let Takes { read, whole, card } = takes(place);
        assert!(card < whole && read < whole);
        assert!(may_read(place, None) && may_build(place, None));
        assert!(may_read(place, Some(read + OTHERS)) && !may_read(place, Some(read)));
        assert!(may_build(place, Some(whole - read + SCARCE)));
        assert!(!may_build(place, Some(whole - read)));
    }
}

#[test]
fn a_full_card_never_makes_it_dark_before_him() {
    for (room, lost, [comes, behind]) in [
        (lost::ROOM, false, [true, true]),
        (lost::ROOM, true, [true, false]),
        (lost::ROOM - 1, false, [true, false]),
        (TIGHT, true, [true, false]),
        (TIGHT - 1, false, [false, false]),
    ] {
        assert_eq!(may_stay(false, Some(room), lost), comes);
        assert_eq!(may_stay(true, Some(room), lost), behind);
    }
    assert!(may_stay(false, None, true) && may_stay(true, None, false));
}

#[test]
fn whoever_rides_on_never_gets_ahead_of_the_places() {
    /// A little more than his horse can do.
    const FASTEST: f32 = 7.6;
    /// So long each of them took to be read and to come to the card, on a
    /// computer that had much else to do.
    const COMES: [(Place, f32); 3] = [(Place::Wharram, 55.), (Place::Way, 30.), (Place::York, 55.)];
    for (place, seconds) in COMES {
        let [comes, goes] = reach(place);
        assert!(comes > FASTEST * seconds + NEAR && goes > comes);
    }
    // Half way between two places the way never needs both of them.
    let locks: Vec<_> = Lock::out_of(Place::Way).collect();
    let apart = |lock: &&Lock| {
        let others = locks.iter().filter(|it| it.to != lock.to);
        let points = (0..=lock.long() as u32).map(|k| lock.at(k as f32));
        let far = points.map(|at| others.clone().map(|it| it.far(at)).fold(f32::MAX, f32::min));
        far.fold(f32::MAX, f32::min)
    };
    let least = locks.iter().map(apart).fold(f32::MAX, f32::min);
    assert!(least > 2. * 480., "{least}");
}
