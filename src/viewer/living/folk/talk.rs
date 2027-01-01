//! What people say to the player: one short line that fits the hour and what
//! they are about, and now and then where somebody else is to be found. The
//! lines stand in `assets/life/words.json`.
use super::*;
use crate::parish::{PEOPLE, story::Talk, traders, words};

/// He speaks with somebody who is so near, in metres, and whom he has before
/// him: the cosine of how far to the side that one can be.
const NEAR: f32 = 2.2;
const BEFORE: f32 = 0.8;
/// Something to do in the story that is so near to somebody has to do with him.
const BY: f32 = 1.2;
/// Whoever is at least so far away from both of them can be looked for.
const ELSEWHERE: f32 = 15.;
/// The hours between which it is early, and the one from which it is late.
const EARLY: [f64; 2] = [4., 6.];
const LATE: f64 = 20.5;
/// Seconds of the village before he goes on in which he speaks of it, and
/// those until he asks for room again.
const SOON: f64 = 600.;
const ASKS: f64 = 300.;
/// How worn a sword is whose hilt rattles.
const LOOSE: f32 = 0.3;
/// Metres above his feet at which one looks when one speaks to him.
const FACE: f32 = 1.5;

/// So many questions he can ask somebody at the most.
const ASKED: usize = 3;

/// Something that he could speak of, and the words for the holes in the line.
type Subject = (&'static str, Vec<(&'static str, &'static str)>);

fn known(who: &str) -> &'static str {
    PEOPLE.get(who).map_or("somebody", |it| it.known())
}

/// For how long somebody stays who goes on in so many seconds, as a neighbour
/// would say it.
fn until(now: Moment, left: f64) -> Option<&'static str> {
    let ends = [
        (11.2..13., "until noon"),
        (16.5..20., "until evening"),
        (3.5..7., "until morning"),
    ];
    let then = now.after(left).hour();
    let ends = ends.into_iter().find(|(hours, _)| hours.contains(&then))?;
    (SOON..12. * 3600.).contains(&left).then_some(ends.1)
}

impl Village {
    /// Everybody whom the player could speak to from where he stands. With a
    /// blade in his hand he does not begin to talk, somebody who sells
    /// something wants to be asked about that, and whoever is needed elsewhere
    /// has no time.
    pub(super) fn offers(&self, now: &Now) -> Vec<Offer> {
        if !now.at_peace() {
            return vec![];
        }
        let eye = now.view.eye.truncate();
        let ahead = now.view.forward.truncate().normalize_or_zero();
        let offer = |i: usize| {
            let man = &self.all[i];
            let (at, ..) = self.stand(i, now)?;
            let way = at - eye;
            let far = way.length();
            // What he could say is worked out only for those who are near.
            if far >= NEAR || way.dot(ahead) <= BEFORE * far {
                return None;
            }
            let sells =
                traders().any(|house| house.seller() == man.who && now.parish.trades(house));
            let sent = man.errand.is_some_and(|it| it.post.is_none());
            let waits = now.parish.is_waited_for_by(&man.who);
            let speaks = speech::waits(now.parish, &man.who).is_some()
                || now.parish.speaks_of_favour(&man.who);
            let sells = sells && !speaks;
            let busy = sells || sent || waits || matches!(man.goes, Goes::Through(_));
            let it = now.parish.folk.get(&man.who)?;
            // Nobody speaks who is dead or lies on the ground.
            let down = |bout: &&mut Bout| bout.duel.lies(i + 1);
            let down = now.bout.as_ref().is_some_and(down) || now.parish.is_dead(&man.who);
            let hears = it.awake() && it.called.is_none() && !now.parish.hidden.contains(&man.who);
            // What the story wants from him there comes before a word about the
            // weather.
            let mut deeds = now.parish.deeds_of_the_story();
            let wanted = deeds.any(|(it, to)| to.distance(at) < BY && to.distance(eye) < it.reach);
            let hears = hears && !down && !wanted;
            (hears && !busy).then(|| Offer {
                at: at.extend(now.floor.ground_height(at) + FACE),
                reach: NEAR,
                line: legend::kept(format!("Talk to {}", known(&man.who))),
                id: i,
            })
        };
        (0..self.bodies).filter_map(offer).collect()
    }

    /// He turns to the player and says something. Whoever goes on asking hears
    /// of something else. Somebody who holds a death against him does not talk
    /// to him.
    pub(super) fn talk(&mut self, i: usize, now: &mut Now) {
        if let Some(line) = now.parish.turns_away(&self.all[i].who, &mut self.words) {
            now.tell(&self.all[i].who, &line);
            return;
        }
        if let Some(talk) = speech::waits(now.parish, &self.all[i].who) {
            let talk = Arc::new(talk.clone());
            *now.opens = Some(speech::Opens {
                talk,
                small: false,
                seated: false,
            });
            return;
        }
        if let Some(talk) = now.parish.favour_talk(&self.all[i].who) {
            *now.opens = Some(speech::Opens {
                talk: Arc::new(talk),
                small: true,
                seated: false,
            });
            return;
        }
        let subjects = self.subjects(i, now);
        let (new, open) = self.news(i, now);
        let man = &mut self.all[i];
        if man.said[0] != man.place {
            man.said = [man.place, 0];
        }
        let n = man.said[1];
        man.said[1] += 1;
        let (time, who) = (now.parish.now, man.who.clone());
        let mut said = vec![];
        for k in 0..subjects.len() {
            let (case, holes) = &subjects[(n + k) % subjects.len()];
            if said.len() > ASKED {
                break;
            }
            let asks = words::asks(case, holes);
            let old = |(ask, _): &(Option<String>, String)| *ask == asks;
            if said.iter().skip(1).any(old) {
                continue;
            }
            if let Some(line) = self.words.say(case, &who, time, holes) {
                said.push((asks, line));
            }
        }
        let mut said = said.into_iter();
        // What the story has made news of comes first, and goes out of the way
        // of the weather.
        let Some(first) = new.or_else(|| said.next().map(|(_, first)| first)) else {
            return;
        };
        let asks = said.filter_map(|(ask, line)| Some([ask?, line]));
        let asks = open.into_iter().chain(asks).take(ASKED).collect();
        let talk = Talk::small(&who, first, asks, words::ends());
        *now.opens = Some(speech::Opens {
            talk: Arc::new(talk),
            small: true,
            seated: false,
        });
    }

    /// What he says of the story by himself, once, and what one can ask him
    /// about it with the answer.
    fn news(&self, i: usize, now: &mut Now) -> (Option<String>, Vec<[String; 2]>) {
        let who = self.all[i].who.as_str();
        let first = now.parish.news_from(who);
        let open = now.parish.news_for(who);
        for it in first.iter().chain(open.iter().take(ASKED)) {
            now.parish.tells_news(it);
        }
        let asks = open.into_iter().take(ASKED);
        let asks = asks.filter_map(|it| Some([it.ask.clone()?, it.say.clone()]));
        (first.map(|it| it.say.clone()), asks.collect())
    }

    /// The player stands in his only way. He says so and waits for a moment.
    /// False if he has just done that.
    pub(super) fn asks_for_room(&mut self, i: usize, now: &mut Now) -> bool {
        let time = now.parish.now;
        let man = &mut self.all[i];
        if (man.asks).is_some_and(|last| time.since(last) < ASKS) {
            return false;
        }
        man.asks = Some(time);
        if let Some(line) = self.words.say("in the way", &man.who, time, &[]) {
            now.tell(&man.who, &line);
        }
        true
    }

    /// What he can speak of now. What fits best comes first.
    fn subjects(&self, i: usize, now: &Now) -> Vec<Subject> {
        let man = &self.all[i];
        let place = &self.rounds.places[man.place];
        let stands = matches!(man.goes, Goes::Nowhere);
        if stands && place.does == Act::Pray {
            return vec![(words::case(&place.id, place.does, &man.who), vec![])];
        }
        let (time, hour) = (now.parish.now, now.parish.now.hour());
        let to = |place: usize| words::place(&self.rounds.places[place].id).map(|[to, _]| to);
        let goes = |place: usize| to(place).map(|to| vec![("to", to)]);
        let mut all: Vec<Subject> = vec![];
        // A death comes before the weather.
        all.extend(now.parish.lately_buried().map(|it| {
            let he = if it.is_man() { "he" } else { "she" };
            let holes = vec![("who", it.known()), ("he", he), ("him", it.him())];
            ("buried", holes)
        }));
        if (EARLY[0]..EARLY[1]).contains(&hour) {
            all.push(("early", vec![]));
        } else if !(EARLY[1]..LATE).contains(&hour) {
            all.push(("late", vec![]));
        }
        if stands {
            let next = (man.next).filter(|next| man.left < SOON && to(*next) != to(man.place));
            all.extend(next.and_then(goes).map(|holes| ("soon", holes)));
            all.push((words::case(&place.id, place.does, &man.who), vec![]));
        } else {
            all.extend(goes(man.place).map(|holes| ("way", holes)));
        }
        // Of what has come for sale, and of the sword at his side, some have
        // something to say.
        let sword = now.parish.man.sword.as_ref();
        let news = now.parish.new_wares().map(|kind| (kind, "for sale"));
        let side = sword.map(|it| (it.kind.as_str(), "at his side"));
        let about = |(kind, how)| words::about(kind, how, &man.who);
        let about = news.chain(side).filter_map(about);
        all.extend(about.map(|case| (case, vec![])));
        // Whoever lives beside a long road knows it, and some have a bed.
        let road = ["bed", "road-north", "road-south"];
        let road = road.into_iter().filter(|it| words::has(it, &man.who));
        all.extend(road.map(|case| (case, vec![])));
        all.extend(self.somebody_else(i, now));
        // The watch at night has nothing to do with it.
        if let Some(day) = time.rest_day().filter(|_| (EARLY[1]..19.).contains(&hour)) {
            all.push(("feast", vec![("feast", words::feast(day))]));
        }
        if now.weather.rate >= RAIN {
            all.push(("rain", vec![]));
        }
        if sword.is_some_and(|it| it.worn > LOOSE) && words::has("sword", &man.who) {
            all.push(("sword", vec![]));
        }
        all
    }

    /// Where another one is whom the player could look for. He knows it of
    /// those with whom he lives, and of everybody who is at the same place at
    /// this hour of every such day.
    fn somebody_else(&self, i: usize, now: &Now) -> Option<Subject> {
        let (at, ..) = self.stand(i, now)?;
        let him = now.view.eye.truncate();
        let place = |k: usize| &self.rounds.places[self.all[k].place];
        let knows = |k: usize| {
            let man = &self.all[k];
            if now.parish.is_dead(&man.who) {
                return None;
            }
            let (there, ..) = self.stand(k, now)?;
            let [own, his] = [self.all[i].round?, man.round?].map(|n| &self.rounds.rounds[n].home);
            let due = (self.rounds).due_in(&self.days, man.round?, now.parish.now, man.wet);
            let far = there.distance(at).min(there.distance(him)) > ELSEWHERE;
            let stays = matches!(man.goes, Goes::Nowhere) && place(k).does != Act::Away;
            (far && stays && (own == his || due.sure)).then_some(k)
        };
        let all: Vec<usize> = (0..self.bodies)
            .filter(|k| *k != i)
            .filter_map(knows)
            .collect();
        let k = *all.get(self.all[i].said[1] / 2 % all.len().max(1))?;
        let other = PEOPLE.get(&self.all[k].who)?;
        let [_, at] = words::place(&place(k).id)?;
        let mut holes = vec![
            ("who", other.known()),
            ("he", if other.is_man() { "he" } else { "she" }),
            ("him", other.him()),
            ("at", at),
        ];
        holes.extend(until(now.parish.now, self.all[k].left).map(|it| ("until", it)));
        Some(("where", holes))
    }
}
