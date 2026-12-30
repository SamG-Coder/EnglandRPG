//! The watch in the lane at night and the lord's men at the barn. They see him
//! like everybody else: by day, by their lantern, or by what burns in his own
//! hand. They hear his steps too, at night from further away. They ask first,
//! then they send him away, and whoever stays or comes back is kept. With a
//! light in his hand and no sword at his side he is only greeted.
use super::*;
use crate::parish::{Errand, LORD, Post, from_barn};
use minds::{GOES, NEXT, STANDS, Sights, at, go, is_guard};

/// Seconds after which he is there and no longer only goes by. C
const STAYS: f32 = 0.8;
/// Metres from which they call to him in the dark, within which they have a
/// word for whoever goes by, and beyond which they raise their voices. C
pub(super) const HAILS: f32 = 16.;
const GREETS: f32 = 6.;
const CALLS: f32 = 5.;
/// Seconds that they wait for an answer. After the second time none is one
/// too.
pub(super) const SILENT: f32 = 8.;
/// Seconds of the village that he has to get home, and away from the barn, and
/// for which they remember that they have sent him away. C
const HOME: f64 = 1500.;
const AWAY: f64 = 240.;
const NIGHT: f64 = 12. * 3600.;
/// Metres to which the lord's men go away from the barn at the most. C
const CHASE: f32 = 25.;
/// Whoever is on his way to him already counts as so much nearer, in metres.
const SENT: f32 = 4.;
/// Seconds of the village for which they listen to his steps, and after which
/// they turn round for them again. C
const LISTENS: f64 = 45.;
const AGAIN: f64 = 900.;
/// Nobody hears him when he goes more slowly than this, in metres in a second,
/// and more than this is a change of place. His pace is taken over so many
/// seconds.
const CREEPS: f32 = 0.4;
const LEAPS: f32 = 9.;
const EVEN: f32 = 0.3;
/// Seconds of the village until the constable has been at the barn. C
const FETCHED: f64 = 2. * 3600.;
/// Where they let him go, and what he looks at there: at either end of the
/// lane, and in the yard of the barn. Metres east and north.
const ENDS: [[[f32; 2]; 2]; 2] = [[[-1.6, -63.], [-2.8, -45.]], [[11.8, 52.8], [5.6, 42.]]];
const YARD: [[f32; 2]; 2] = [[-60., 118.], [-52., 122.]];

/// What goes on between him and the watch.
#[derive(Default)]
pub(super) struct Watch {
    /// Seconds for which he has been out at night, and too near to the barn.
    stays: [f32; 2],
    /// Where he was in the last picture, and how fast he goes where.
    stood: Option<Vec2>,
    pub goes: Vec2,
    /// They have asked him for the second time.
    pub urged: bool,
    /// When each of them had a word for him, and turned round for his steps.
    greeted: BTreeMap<String, Moment>,
    turned: BTreeMap<String, Moment>,
}

/// Whose business it is, if it is not the constable's.
pub(super) fn post(deed: &Deed) -> Option<Post> {
    let near = || from_barn(Vec3::from(deed.at).truncate()) < CHASE;
    let barn = match deed.what {
        What::Roamed => return Some(Post::Lane),
        What::Trespassed => true,
        What::Took => deed.to.as_deref() == Some(LORD),
        _ => near(),
    };
    barn.then_some(Post::Barn)
}

/// Those with a body who keep watch there now.
pub(super) fn keepers<'a>(now: &'a Now, post: Post) -> impl Iterator<Item = &'a String> {
    let keeps = move |who: &&String| now.parish.keeps(who) == Some(post);
    now.cast.iter().skip(1).filter(keeps)
}

/// How loud somebody has to speak for him to hear it well.
fn loud(now: &Now, who: &str) -> f32 {
    let far = at(now, who).map_or(0., |at| at.distance(now.view.eye.truncate()));
    if far > CALLS { CALL } else { TALK }
}

fn armed(now: &Now) -> bool {
    now.parish.man.sword.is_some()
}

impl Law {
    /// One of the lines for this case in `assets/life/words.json`.
    pub(super) fn says(&mut self, case: &str, who: &str, now: &Now) {
        if let Some(line) = self.book.say(case, who, now.parish.now, &[]) {
            self.say(who, None, line, loud(now, who));
        }
    }

    /// Nobody speaks, and nobody waits for an answer.
    fn is_quiet(&self, now: &Now) -> bool {
        self.lines.is_empty() && self.speaks <= 0. && now.parish.asked.is_none()
    }

    /// Of those on watch who know of it the one who is nearest to where he was
    /// last seen.
    pub(super) fn keeper_of(now: &Now, post: Post, d: usize) -> Option<String> {
        let deed = &now.parish.deeds[d];
        let far = |who: &String| {
            let there = Vec2::from(deed.known.get(who)?.there);
            let sent = (now.parish.errands.get(who)).is_some_and(|it| it.post.is_none());
            Some(at(now, who)?.distance(there) - if sent { SENT } else { 0. })
        };
        keepers(now, post)
            .filter_map(|who| Some((far(who)?, who)))
            .min_by(|a, b| a.0.total_cmp(&b.0))
            .map(|(_, who)| who.clone())
    }

    /// How fast he goes, and where.
    pub(super) fn paces(&mut self, now: &Now) {
        let here = now.view.eye.truncate();
        let was = self.watch.stood.replace(here).filter(|_| now.dt > 0.);
        let goes = was.map_or(Vec2::ZERO, |was| (here - was) / now.dt);
        let goes = Some(goes).filter(|it| it.length() <= LEAPS);
        self.watch.goes += (goes.unwrap_or_default() - self.watch.goes) * (now.dt / EVEN).min(1.);
    }

    /// He is where he should not be now, or he no longer is.
    pub(super) fn stays(&mut self, now: &mut Now) {
        let at = now.view.eye - EYE * Vec3::Z;
        let (here, time) = (at.truncate(), now.parish.now);
        let dark = now.parish.is_dark();
        let lit = now.parish.man.torch.as_ref().is_some_and(|it| it.lit);
        let hides = dark && (armed(now) || !lit) && is_village(here, now);
        let is = [
            (What::Roamed, None, hides && !now.parish.is_his_night()),
            (What::Trespassed, Some(LORD), now.parish.is_shut(here)),
        ];
        for (i, (what, whose, is)) in is.into_iter().enumerate() {
            let on = |it: &Deed| it.what == what && it.over.is_none();
            let deed = now.parish.deeds.iter().rposition(on);
            let stays = &mut self.watch.stays[i];
            *stays = if is { *stays + now.dt } else { 0. };
            match deed {
                Some(d) if !is => self.goes(d, now),
                None if *stays > STAYS => {
                    now.parish.did(what, whose, None, at);
                }
                _ => {}
            }
        }
        // Whoever has given no answer is no longer looked for once it is over.
        for it in &mut now.parish.deeds {
            let over = it.over.filter(|_| it.what.is_stay() && it.is_open());
            let day = it.what == What::Roamed && !dark;
            if over.is_some_and(|over| day || time.since(over) > NIGHT) {
                it.settled = Some(time);
            }
        }
    }

    /// He has gone, or he has a light in his hand now.
    fn goes(&mut self, d: usize, now: &mut Now) {
        let asked = now.parish.asked.take_if(|it| it.deed == d);
        if d + 1 == now.parish.deeds.len() && now.parish.deeds[d].known.is_empty() {
            // Nobody has noticed him there.
            now.parish.deeds.pop();
            return;
        }
        let time = now.parish.now;
        let deed = &mut now.parish.deeds[d];
        deed.over = Some(time);
        if deed.refused.is_empty() {
            deed.settled = Some(time);
        }
        let barn = deed.what == What::Trespassed;
        if let Some(asked) = asked.filter(|it| barn && it.wants == Wants::Word) {
            self.lines.clear();
            self.says("he goes", &asked.who, now);
        }
    }

    /// Those on watch hear his steps behind them and turn round. In the dark they
    /// ask who it is.
    pub(super) fn steps(&mut self, sights: &Sights, now: &mut Now) {
        let (him, time) = (now.view.eye.truncate(), now.parish.now);
        let pace = self.watch.goes.length();
        let walks = now.dt > 0. && pace > CREEPS;
        let dark = now.parish.is_dark();
        if !walks || dark && now.parish.is_his_night() {
            return;
        }
        for it in now.parish.who_hears_steps(now.floor, him, pace) {
            let lately = |last: &Moment| time.since(*last) < AGAIN;
            if sights.contains_key(&it.who)
                || !now.cast.contains(&it.who)
                || now.parish.keeps(&it.who).is_none()
                || self.watch.turned.get(&it.who).is_some_and(lately)
            {
                continue;
            }
            now.parish.call(&it.who, him, LISTENS);
            if dark && self.is_quiet(now) {
                self.says("steps in the dark", &it.who, now);
            }
            self.watch.turned.insert(it.who, time);
        }
    }

    /// A word for whoever goes by and has nothing to hide.
    pub(super) fn greets(&mut self, sights: &Sights, now: &Now) {
        let stays = |it: &Deed| it.what != What::Took && it.over.is_none() && it.is_open();
        if !self.is_quiet(now) || now.fights() || now.parish.deeds.iter().any(stays) {
            return;
        }
        let time = now.parish.now;
        let lately = |who: &String| {
            let last = self.watch.greeted.get(who);
            last.is_some_and(|last| time.since(*last) < NIGHT)
        };
        // The constable has other things to say to his own watchman.
        let his = now.parish.follows().filter(|it| it.by_night());
        let near = |(who, seen): &(&String, &crate::parish::Witness)| {
            let serves = his.is_some_and(|it| it.master == **who);
            let after = hunt::is_after(who, now);
            seen.knows && seen.far < GREETS && !lately(who) && !serves && !after
        };
        let whom = (sights.iter().filter(near))
            .find_map(|(who, _)| Some((who.clone(), now.parish.keeps(who)?)));
        let Some((who, post)) = whom else {
            return;
        };
        let case = match post {
            Post::Barn => "barn by day",
            Post::Lane if now.parish.is_his_night() => "your night",
            Post::Lane => "good night",
        };
        self.says(case, &who, now);
        self.watch.greeted.insert(who, time);
    }

    /// By day they do not ask him who he is. They tell him to come out.
    pub(super) fn orders(&mut self, open: &[usize], sights: &Sights, now: &mut Now) {
        if now.parish.is_dark() || !self.is_quiet(now) {
            return;
        }
        let new = |d: &&usize| {
            let deed = &now.parish.deeds[**d];
            let new = deed.over.is_none() && deed.told.is_none();
            new && deed.what == What::Trespassed && Self::minds(**d, now).is_none()
        };
        let whom = open.iter().filter(new).find_map(|&d| {
            let who = Self::officer(now, d)?;
            sights.contains_key(&who).then_some((d, who))
        });
        if let Some((d, who)) = whom {
            now.parish.deeds[d].told = Some(now.parish.now);
            self.says("not in there", &who, now);
        }
    }

    /// What one of them wants from him who is where he should not be.
    pub(super) fn minds(d: usize, now: &Now) -> Option<(String, Wants)> {
        let deed = &now.parish.deeds[d];
        let who = Self::officer(now, d)?;
        let (time, dark) = (now.parish.now, now.parish.is_dark());
        let left = if deed.what == What::Roamed {
            HOME
        } else {
            AWAY
        };
        let is = deed.over.is_none();
        let late = is && deed.told.is_some_and(|told| time.since(told) > left);
        let same = |it: &&Deed| {
            let lately = deed.when.since(it.when) < NIGHT;
            it.what == deed.what && it.told.is_some() && lately && it.knows(&who).is_some()
        };
        // By day they send him away twice.
        let often = now.parish.deeds[..d].iter().filter(same).count();
        let again = is && deed.knows(&who).is_some() && often > usize::from(!dark);
        if !deed.refused.is_empty() || late || again {
            Some((who, Wants::Come))
        } else {
            (is && dark && deed.told.is_none()).then_some((who, Wants::Word))
        }
    }

    /// Whether he was last seen so near to the barn that its men go there.
    pub(super) fn reaches(deed: &Deed, who: &str) -> bool {
        let known = deed.known.get(who);
        known.is_some_and(|it| from_barn(it.there.into()) < CHASE)
    }

    /// The lord's men never both leave the barn.
    pub(super) fn can_leave(now: &Now, who: &str) -> bool {
        let there = |it: &String| at(now, it).is_some_and(|at| from_barn(at) < CHASE);
        !is_guard(who) || keepers(now, Post::Barn).any(|it| it != who && there(it))
    }

    /// Who else goes to him: at the barn whoever has told him something keeps
    /// near him until he has gone, and in the lane the second one of the round
    /// comes along with the first one.
    pub(super) fn beside(&self, d: usize, first: Option<&str>, now: &Now) -> Vec<(String, Errand)> {
        let deed = &now.parish.deeds[d];
        if deed.over.is_some() || !deed.is_open() {
            return vec![];
        }
        let goes = |who: &String, near: f32| {
            let known = deed.known.get(who).filter(|it| it.lost.is_none())?;
            Some((who.clone(), go(known.there.into(), near, GOES)))
        };
        let round = |who: &&String| {
            let it = now.parish.folk.get(*who);
            Some(who.as_str()) != first && it.is_some_and(|it| it.place.starts_with("watch-round"))
        };
        match (post(deed), first) {
            (Some(Post::Barn), None) => (Self::officer(now, d).into_iter())
                .filter(|who| is_guard(who) && Self::reaches(deed, who))
                .filter_map(|who| goes(&who, STANDS))
                .collect(),
            (Some(Post::Lane), Some(_)) => (keepers(now, Post::Lane).filter(round))
                .filter_map(|who| goes(who, STANDS + NEXT))
                .collect(),
            _ => vec![],
        }
    }

    /// How those on watch put what they want from him, and how loud. Nothing
    /// if it is the constable or the owner who asks.
    pub(super) fn question(&mut self, asked: &Asked, now: &Now) -> Option<(String, f32)> {
        let deed = &now.parish.deeds[asked.deed];
        let (guard, dark) = (is_guard(&asked.who), now.parish.is_dark());
        let case = match asked.wants {
            Wants::Word if self.watch.urged => "no answer",
            Wants::Word if deed.knows(&asked.who).is_none() => "who goes there",
            Wants::Word if guard => "barn at night",
            Wants::Word if armed(now) => "out with a sword",
            Wants::Word => "out without a light",
            Wants::Come if guard && dark => "kept at the barn at night",
            Wants::Come if guard => "kept at the barn by day",
            Wants::Come if deed.what != What::Roamed => return None,
            Wants::Come if deed.refused.is_empty() => "kept after a warning",
            Wants::Come => "kept without an answer",
            Wants::Sword if guard => "sword at the barn",
            Wants::Back if guard => "a thing of the lord",
            Wants::Pay(_) if guard => "a thing of the lord is gone",
            _ => return None,
        };
        let thing = words::thing(deed, now.kinds);
        let holes = [("thing", thing.as_str())];
        let line = (self.book).say(case, &asked.who, now.parish.now, &holes)?;
        Some((line, loud(now, &asked.who)))
    }

    /// He gives no answer. They ask once more, and then that is one too.
    pub(super) fn urges(&mut self, asked: Asked, now: &mut Now) {
        if self.watch.urged {
            self.answer(false, now);
        } else {
            self.watch.urged = true;
            self.puts(asked, now);
        }
    }

    /// He has said who he is and what he is about, and they send him away. Or
    /// he says nothing.
    pub(super) fn sends(&mut self, d: usize, who: &str, yes: bool, now: &mut Now) {
        let time = now.parish.now;
        let sword = armed(now);
        let deed = &mut now.parish.deeds[d];
        if !yes {
            deed.refused.insert(who.into());
            return;
        }
        deed.told = Some(time);
        if let Some(known) = deed.known.get_mut(who) {
            known.who = true;
        }
        let case = match deed.what {
            What::Trespassed => "away from the barn",
            _ if sword => "take the sword home",
            _ => "go home",
        };
        self.says(case, who, now);
    }

    /// Until when those on watch keep him, and where they let him go. Nothing
    /// if the constable does it.
    pub(super) fn holds(who: &str, what: What, now: &Now) -> Option<Led> {
        let (time, him) = (now.parish.now, now.view.eye.truncate());
        let dawn = time.next(now.parish.place.daylight(time)[0]);
        let far = |end: &[[f32; 2]; 2]| him.distance(end[0].into());
        let (until, at, line) = if is_guard(who) && now.parish.is_dark() {
            let line = "They have kept you at the barn until it is light. Now you can go.";
            (dawn, YARD, line)
        } else if is_guard(who) {
            let line = "The constable has been here and has spoken with them. You can go.";
            (time.after(FETCHED), YARD, line)
        } else if what == What::Roamed {
            let ends = ENDS.into_iter().min_by(|a, b| far(a).total_cmp(&far(b)))?;
            let line = "The watch has kept you until it is light. Now you can go home.";
            (dawn, ends, line)
        } else {
            return None;
        };
        let line = line.into();
        let then = None;
        Some(Led {
            until,
            at,
            line,
            then,
        })
    }
}
