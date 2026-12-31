//! Whoever is far away and out of sight has no structures (dress.rs). If the
//! card is short of room, he gives back the memory for his corners in this
//! frame and in the last one as well. All that never changes about him stays,
//! so nothing has to be fetched when he comes back: the first picture with him
//! works out both places afresh (`Group::record`).
use super::{Buffer, Gpu, Staging, Usage, clerk::Clerk};
use crate::{
    gpu::pages::{Land, PAGE, Pages, Stretch, between},
    motion::Pose,
    people::{GONE, Piece},
    scene::Scene,
};
use anyhow::Result;
use bytemuck::Pod;
use std::{
    ops::Range,
    sync::Arc,
    time::{Duration, Instant},
};
#[cfg(test)]
mod tests;

/// If the card has more than this left, everybody keeps what he has. It is more
/// than the next place asks for (`viewer::locks::needs`), so that there is
/// always room for the road out of a village full of people.
const PLENTY: u64 = 7 << 30;
/// So many pictures after he was last shown nothing on the card reads it.
const UNSEEN: u32 = 2;
/// How long to wait before the next look at how much is left, or after the
/// card had no room.
const PATIENCE: Duration = Duration::from_millis(250);

/// What belongs to somebody who can be away, in one kind of buffer.
pub(super) struct Own {
    who: usize,
    items: Vec<Range<usize>>,
    /// He is there from the beginning.
    here: bool,
}

/// Of everybody who can be away. `of` says where a piece of him lies, if it is
/// of this kind.
pub(super) fn owners(
    s: &Scene,
    absent: &[usize],
    of: impl Fn(&Piece) -> Option<Range<u32>>,
) -> Vec<Own> {
    let own = |who: usize| {
        let items = s.actors[who].pieces.iter().filter_map(&of);
        Own {
            who,
            items: joined(items.map(|it| it.start as usize..it.end as usize).collect()),
            here: !absent.contains(&who),
        }
    };
    s.heavy().into_iter().map(own).collect()
}

/// Those that touch are one.
fn joined(mut all: Vec<Range<usize>>) -> Vec<Range<usize>> {
    all.sort_unstable_by_key(|it| it.start);
    let mut joined: Vec<Range<usize>> = vec![];
    for next in all {
        match joined.last_mut().filter(|last| last.end >= next.start) {
            Some(last) => last.end = last.end.max(next.end),
            None => joined.push(next),
        }
    }
    joined
}

/// The whole pages under these items.
fn pages(items: &Range<usize>, each: usize) -> Range<usize> {
    let page = PAGE as usize;
    let start = (items.start * each).next_multiple_of(page);
    start..(items.end * each / page * page).max(start)
}

/// The items that lie nowhere but in these bytes.
fn inside(bytes: &Range<usize>, each: usize) -> Range<usize> {
    let start = bytes.start.div_ceil(each);
    start..(bytes.end / each).max(start)
}

/// Somebody's memory in both buffers.
struct Share {
    who: usize,
    under: Vec<Stretch>,
    pages: Option<Pages>,
}

/// Two buffers that take turns: one for this frame, one for the last one.
pub(super) struct Turns {
    pub both: [Arc<Buffer>; 2],
    /// Under all that belongs to nobody who can be away.
    _rest: Option<Land>,
    shares: Vec<Share>,
}

impl Turns {
    /// The same in both. There is room for `all` items, of which some come and
    /// go with a crowd.
    #[track_caller]
    pub fn upload<T: Sync, U: Pod + Send>(
        stage: &mut Staging<'_>,
        (of, all): (&[T], usize),
        owners: &[Own],
        make: impl Fn(&T) -> U + Sync,
        extra: Usage,
    ) -> Result<Self> {
        if owners.is_empty() || !stage.g.has_pages() {
            return Ok(Self {
                both: [
                    stage.upload_open(of, all, &make, extra)?,
                    stage.upload_open(of, all, &make, extra)?,
                ],
                _rest: None,
                shares: vec![],
            });
        }
        let each = size_of::<U>();
        let bytes = (each * all.max(of.len())) as u64;
        let usage = Usage::STORAGE_BUFFER | Usage::TRANSFER_DST | extra;
        let paged = || Buffer::paged(stage.g, bytes, 0, usage).map(Arc::new);
        let both = [paged()?, paged()?];
        let under = |cuts: &[Range<usize>]| -> Vec<Stretch> {
            let one = |of: &Arc<Buffer>, it: &Range<usize>| Stretch {
                of: of.clone(),
                from: it.start as u64,
                bytes: it.len() as u64,
            };
            let all = both
                .iter()
                .flat_map(|of| cuts.iter().map(move |it| one(of, it)));
            all.collect()
        };
        let (mut cuts, mut missing, mut shares) = (vec![], vec![], vec![]);
        for own in owners {
            let mine = own.items.iter().map(|it| pages(it, each));
            let mine: Vec<_> = mine.filter(|it| !it.is_empty()).collect();
            if mine.is_empty() {
                continue;
            }
            let under = under(&mine);
            if !own.here {
                missing.extend(mine.iter().map(|it| inside(it, each)));
            }
            shares.push(Share {
                who: own.who,
                pages: own.here.then(|| Pages::lay(under.clone())).transpose()?,
                under,
            });
            cuts.extend(mine);
        }
        cuts.sort_unstable_by_key(|it| it.start);
        missing.sort_unstable_by_key(|it| it.start);
        let rest = under(&between(each * of.len(), &cuts));
        let land = (!rest.is_empty())
            .then(|| Land::enough(&rest))
            .transpose()?;
        if let Some(land) = &land {
            land.lay(&rest)?;
        }
        for to in &both {
            for some in between(of.len(), &missing) {
                let at = (some.start * each) as u64;
                stage.carry_each(&of[some], &make, to, at)?;
            }
        }
        Ok(Self {
            both,
            _rest: land,
            shares,
        })
    }
}

enum State {
    Here(Vec<Pages>),
    Coming,
    Away,
}

struct Guest {
    who: usize,
    under: Vec<Vec<Stretch>>,
    state: State,
    /// In how many pictures he has not been shown.
    unseen: u32,
}

enum Errand {
    Lay(usize, Vec<Vec<Stretch>>),
    Clear(Vec<Pages>),
}

type Answer = (usize, Result<Vec<Pages>>);

/// Everybody whose places come and go.
pub(super) struct Away {
    // It ends first. What it holds lies under the buffers of the others.
    clerk: Clerk<Errand, Answer>,
    g: Arc<Gpu>,
    guests: Vec<Guest>,
    /// Nothing is asked of the card before this.
    pause: Option<Instant>,
    /// If more than this is left, nobody gives anything back.
    plenty: u64,
}

fn does(errand: Errand) -> Option<Answer> {
    match errand {
        Errand::Lay(k, under) => Some((k, under.into_iter().map(Pages::lay).collect())),
        Errand::Clear(pages) => {
            drop(pages);
            None
        }
    }
}

impl Away {
    /// Nothing for a card on which all of it stays.
    pub fn new(g: &Arc<Gpu>, turns: Vec<&mut Turns>) -> Result<Option<Self>> {
        let mut guests: Vec<Guest> = vec![];
        for share in turns.into_iter().flat_map(|it| it.shares.drain(..)) {
            let known = guests.iter().position(|it| it.who == share.who);
            let k = known.unwrap_or_else(|| {
                guests.push(Guest {
                    who: share.who,
                    under: vec![],
                    state: State::Away,
                    unseen: UNSEEN,
                });
                guests.len() - 1
            });
            guests[k].under.push(share.under);
            if let Some(pages) = share.pages {
                match &mut guests[k].state {
                    State::Here(all) => all.push(pages),
                    state => *state = State::Here(vec![pages]),
                }
            }
        }
        if guests.is_empty() {
            return Ok(None);
        }
        Ok(Some(Self {
            clerk: Clerk::new("places", does)?,
            g: g.clone(),
            guests,
            pause: None,
            plenty: PLENTY,
        }))
    }

    /// Before each picture, once the last one is done. Whoever should show but
    /// has no memory yet stays away until it is there. Returns whether somebody
    /// is on his way.
    pub fn turn(&mut self, pose: &mut Pose) -> Result<bool> {
        while let Some((k, pages)) = self.clerk.done() {
            self.guests[k].state = match pages {
                Ok(pages) => State::Here(pages),
                Err(err) => {
                    eprintln!("Somebody has to wait until there is room: {err:#}");
                    self.pause = Some(Instant::now() + PATIENCE);
                    State::Away
                }
            };
        }
        let waits = self.pause.is_some_and(|until| Instant::now() < until);
        let mut coming = false;
        for (k, guest) in self.guests.iter_mut().enumerate() {
            let dress = &mut pose.dress[guest.who];
            if *dress == GONE {
                guest.unseen += 1;
                continue;
            }
            if matches!(guest.state, State::Away) && !waits {
                self.clerk.send(Errand::Lay(k, guest.under.clone()))?;
                guest.state = State::Coming;
            }
            if matches!(guest.state, State::Here(_)) {
                guest.unseen = 0;
            } else {
                *dress = GONE;
                coming = true;
            }
        }
        if !waits && !coming {
            self.clear()?;
        }
        Ok(coming)
    }

    /// One of those who are away gives back what he has, if the card needs it.
    fn clear(&mut self) -> Result<()> {
        let idle = |it: &&mut Guest| it.unseen >= UNSEEN && matches!(it.state, State::Here(_));
        let Some(guest) = self.guests.iter_mut().find(idle) else {
            return Ok(());
        };
        self.pause = Some(Instant::now() + PATIENCE);
        if self.g.room().is_none_or(|room| room > self.plenty) {
            return Ok(());
        }
        if let State::Here(pages) = std::mem::replace(&mut guest.state, State::Away) {
            self.clerk.send(Errand::Clear(pages))?;
        }
        Ok(())
    }
}
