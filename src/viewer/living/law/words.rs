//! What people say about what he has done: short lines, one after the other, in
//! the words of neighbours. What those on watch say stands in
//! `assets/life/words.json`.
use super::*;
use crate::parish::{Court, How, LORD, Moment, Place, Reason, Sentence, is_officer};

/// How the others speak of somebody.
pub(in crate::viewer::living) fn name(id: &str) -> &'static str {
    PEOPLE.get(id).map_or("Somebody", |it| it.known())
}

/// Him, by what the others call him.
fn will() -> &'static str {
    PEOPLE.get(HIM).map_or("you", |it| it.called.as_str())
}

fn him(id: &str) -> &'static str {
    PEOPLE.get(id).map_or("him", |it| it.him())
}

/// Who speaks. Whoever comes in the constable's place says so.
pub(in crate::viewer::living) fn speaker(id: &str, serves: bool) -> String {
    if serves && id != constable() && !is_officer(id) {
        format!("{}, for the constable", name(id))
    } else {
        begins(name(id))
    }
}

/// The thing that he took, such as "whetstone".
pub(super) fn thing(deed: &Deed, kinds: &Kinds) -> String {
    let kind = deed.with.as_ref().and_then(|id| kinds.get(id));
    kind.map_or("thing".into(), |kind| pack::low(&kind.name))
}

/// To whom it was done, within a line.
fn owner(deed: &Deed) -> &'static str {
    match deed.to.as_deref() {
        Some(LORD) => "the lord",
        to => to.map_or("somebody", name),
    }
}

/// "my", or whose it is if somebody else speaks of it.
fn whose(deed: &Deed, speaker: &str) -> String {
    if deed.to.as_deref() == Some(speaker) {
        "my".into()
    } else {
        format!("{}'s", owner(deed))
    }
}

/// Somebody has seen him take what is not his.
pub(super) fn not_yours(deed: &Deed, kinds: &Kinds) -> String {
    let (owner, thing) = (owner(deed), thing(deed, kinds));
    format!(
        "That's {owner}'s {thing} you've got there, {}. Put it back.",
        will()
    )
}

/// Whoever looks after it finds that it is gone.
pub(super) fn gone(deed: &Deed, who: &str, kinds: &Kinds) -> String {
    let (whose, thing) = (whose(deed, who), thing(deed, kinds));
    begins(&format!("{whose} {thing} is gone! Who's taken it?"))
}

/// Somebody tells him.
pub(super) fn tells(deed: &Deed, to: &str, kinds: &Kinds) -> String {
    let own = deed.to.as_deref() == Some(to);
    let whose = if own { "your".into() } else { whose(deed, to) };
    format!("{} has taken {whose} {}!", will(), thing(deed, kinds))
}

/// He goes to the constable with it.
pub(super) fn complains(deed: &Deed, who: &str, kinds: &Kinds) -> String {
    let (whose, thing) = (whose(deed, who), thing(deed, kinds));
    format!(
        "{} has got {whose} {thing}, and he won't give it back.",
        will()
    )
}

/// Whoever sees a blade cries out, and those who hear it have to come.
pub(super) fn cries(deed: &Deed, who: &str) -> String {
    let own = deed.to.as_deref() == Some(who);
    match deed.what {
        What::Struck | What::Wounded if own => "Out, out! Help me!".into(),
        What::Struck => format!("Out, out! He's hit {}!", owner(deed)),
        What::Wounded => format!("Out, out! {} is bleeding!", name_of(deed)),
        _ => format!("Out, out! {} has drawn his sword!", will()),
    }
}

pub(in crate::viewer::living) fn begins(text: &str) -> String {
    let mut letters = text.chars();
    let first = letters.next().map(|c| c.to_uppercase().to_string());
    format!("{}{}", first.unwrap_or_default(), letters.as_str())
}

fn name_of(deed: &Deed) -> String {
    begins(owner(deed))
}

/// Somebody comes running to a cry, and it is over.
pub(super) fn over(deed: &Deed) -> String {
    match deed.what {
        What::Killed | What::Wounded => "It's over, and the constable's been told.",
        What::Struck if deed.with.is_none() => "It's over. They've let go of each other.",
        _ => "It's over. He's put it away.",
    }
    .into()
}

/// Those who stand round him tell him to put it away, each time in other
/// words.
pub(super) fn warns(n: usize) -> String {
    match n % 3 {
        0 => format!(
            "Put it away, {}. There's nobody here who wants to fight you.",
            will()
        ),
        1 => "There are children in this lane! Put that sword away.".into(),
        _ => "Put it away now, or the constable's going to take it off you.".into(),
    }
}

pub(super) const AWAY: &str = "That's better. Leave it at your side while you're in the village.";

/// To somebody who does not answer and does not go away.
pub(super) const ALONG: &str = "Then you'd better come along.";

/// What somebody wants who stands before him. `costs` is what they do to him
/// otherwise, or now, and for what.
pub(super) fn asks(asked: &Asked, deed: &Deed, costs: (Sentence, What), kinds: &Kinds) -> String {
    let thing = thing(deed, kinds);
    let own = deed.to.as_deref() == Some(asked.who.as_str());
    let or = match costs.0 {
        Sentence::Kept => None,
        _ if own => None,
        Sentence::Whipped => Some("you'll be whipped this time"),
        Sentence::Beheaded => Some("it'll be your head this time"),
    };
    let told = match deed.knows(&asked.who).map(|it| &it.how) {
        Some(How::Told(by)) => Some(name(by)),
        _ => None,
    };
    let court = Court::served_by(&asked.who);
    match asked.wants {
        Wants::Word => "Who goes there?".into(),
        Wants::Back if own => match told {
            Some(by) => format!("{by} says that you've got my {thing}. I want it back."),
            None => format!("That's my {thing}, {}. Give it back.", will()),
        },
        Wants::Back | Wants::Pay(_) if or.is_some() => {
            let gives = match asked.wants {
                Wants::Back => "Give me",
                _ => "Pay for",
            };
            let whose = whose(deed, &asked.who);
            format!("{gives} {whose} {thing}, or {}.", or.unwrap_or_default())
        }
        Wants::Back => format!(
            "{} wants the {thing} back, so you'd better give it to me.",
            name_of(deed)
        ),
        Wants::Pay(_) => {
            let whose = whose(deed, &asked.who);
            format!("Have you lost {whose} {thing}? Then pay for it.")
        }
        Wants::Fine(sum) => {
            let why = match deed.what {
                _ if deed.fled => "I know you. There's a price on your head.",
                What::Drew => court.map_or("Put that away.", |it| &it.drew),
                What::Struck => "You've broken the king's peace.",
                _ => court.map_or("You've shed blood.", |it| &it.blood),
            };
            let (sum, prison) = (written(sum), prison(court));
            format!("{why} You'll pay {sum} for it, or you'll sit in {prison}.")
        }
        Wants::Come if is_officer(&asked.who) => locks(costs, deed, court),
        Wants::Sword if deed.what >= What::Wounded => {
            "Give me that sword. There's blood on it.".into()
        }
        Wants::Sword => "Give me the sword. I'll keep it until somebody answers for you.".into(),
        Wants::Come | Wants::Account if deed.what == What::Killed && told_of(deed, asked) => {
            let why = deed.known.get(&asked.who).and_then(|it| it.why.first());
            let why = why.map_or(String::new(), |why| format!(" {}", because(deed, *why)));
            let end = match asked.wants {
                Wants::Account => "What do you know about it?",
                _ => "Give me your sword and come with us.",
            };
            format!("{} is dead.{why} {end}", name_of(deed))
        }
        Wants::Come => comes(deed, costs),
        Wants::Account => "What do you know about it?".into(),
        // Those who are after him have their own lines for it.
        Wants::Yield => "Give yourself up!".into(),
    }
}

/// He has not seen it himself, and nobody has told him who it was.
fn told_of(deed: &Deed, asked: &Asked) -> bool {
    deed.knows(&asked.who).is_none()
}

/// Why he thinks that it was he, said to him.
fn because(deed: &Deed, why: Reason) -> String {
    let to = deed.to.as_deref().unwrap_or_default();
    let him = him(to);
    match why {
        Reason::Wounded => format!("You cut {him} only a short while before."),
        Reason::Blood => "There's blood on you.".into(),
        Reason::Things => format!("You've got what was {}.", hers(to)),
        Reason::With => format!("You were with {him} before it happened."),
        Reason::Near => "Somebody saw you near there.".into(),
        Reason::Drew => "You had your sword out that day.".into(),
        Reason::Quarrel => format!("You'd done {him} wrong before."),
        Reason::Silent => "You're not telling me what you know.".into(),
    }
}

/// The same, said to another.
pub(super) fn against(deed: &Deed, why: Reason) -> String {
    let (will, dead) = (will(), owner(deed));
    match why {
        Reason::Wounded => format!("{will} cut {dead} only a short while before."),
        Reason::Blood => format!("{will} has blood on him."),
        Reason::Things => format!("{will} has got what belonged to {dead}."),
        Reason::With => format!("{will} was with {dead} before it happened."),
        Reason::Near => format!("I saw {will} near there."),
        Reason::Drew => format!("{will} had his sword out that day."),
        Reason::Quarrel => format!("{will} had done {dead} wrong before."),
        Reason::Silent => format!("{will} won't say what he knows."),
    }
}

/// Somebody tells him why he wants nothing to do with him.
pub(super) fn shuns(deed: &Deed, why: Reason) -> String {
    let (dead, why) = (name_of(deed), because(deed, why));
    format!("{dead} is dead. {why} You keep away from me.")
}

/// He has to come along, and hears what they do to him.
fn comes(deed: &Deed, costs: (Sentence, What)) -> String {
    match costs {
        (Sentence::Kept, What::Took) => "Then you'll have to come with me.",
        (Sentence::Kept, _) => "Come with me now. You'll stay until somebody answers for you.",
        (Sentence::Whipped, What::Wounded) => {
            "You've shed blood, and you'll be whipped for it at the pillory."
        }
        (Sentence::Whipped, _) => {
            "You were let off once. This time you'll be whipped at the pillory."
        }
        (Sentence::Beheaded, What::Killed) => {
            return format!(
                "You've killed {}, and it's going to cost you your head.",
                owner(deed)
            );
        }
        (Sentence::Beheaded, _) => "You've been whipped and learned nothing. Now it's your head.",
    }
    .into()
}

fn prison(court: Option<&'static Court>) -> &'static str {
    court.map_or("prison", |it| &it.prison)
}

/// He has to come along to it.
fn locks(costs: (Sentence, What), deed: &Deed, court: Option<&'static Court>) -> String {
    let prison = prison(court);
    match costs {
        (Sentence::Kept, What::Killed) => format!(
            "You've killed {}. You'll lie in {prison} for it, and what you have goes to the kin.",
            owner(deed)
        ),
        (Sentence::Kept, _) if deed.fled => {
            format!("There's a price on your head, so you're coming to {prison}.")
        }
        (Sentence::Kept, _) => format!("Then you'll have to come with me to {prison}."),
        (Sentence::Whipped, _) => format!(
            "You've sat in {prison} before, and it hasn't helped. This time you'll be whipped."
        ),
        (Sentence::Beheaded, _) => {
            "You've been whipped and learned nothing. Now it's your head.".into()
        }
    }
}

/// The door has been shut behind him.
pub(super) fn locked(court: &'static Court, until: Moment, then: Option<Sentence>) -> String {
    let (day, prison) = (until.day_name(), begins(&court.prison));
    match then {
        None => format!("{prison}. They keep you here until {day}."),
        Some(Sentence::Beheaded) => format!("{prison}. {} they take your head.", on(day)),
        Some(_) => format!("{prison}. {} they whip you at the pillory.", on(day)),
    }
}

/// The door has been shut and opened again, and he has seen neither.
pub(super) fn was_locked(court: &'static Court, armed: bool) -> String {
    format!("They have kept you in {}. {}", court.prison, let_out(armed))
}

fn on(day: String) -> String {
    format!("On {day}")
}

/// He is outside again.
pub(super) fn let_out(armed: bool) -> String {
    let sword = if armed { " Here's your sword." } else { "" };
    format!("You can go.{sword} Next time you'll be in here for longer.")
}

/// The same line where officers keep the peace: nobody there has ever heard his
/// name, there is no constable, and it is no village.
pub(in crate::viewer::living) fn by_place(line: &str, place: Place) -> String {
    const OTHER: [(&str, &str); 10] = [
        (", Will", ""),
        ("It was Will", "It was that man"),
        ("I saw Will ", "I saw him "),
        ("Will has", "That man has"),
        ("Will was", "That man was"),
        ("Will had", "That man had"),
        ("Will won't", "That man won't"),
        ("Will cut", "That man cut"),
        ("Go home. Next", "You can go. Next"),
        ("Go home now.", "Go now."),
    ];
    let Some(court) = Court::of(place) else {
        return line.to_owned();
    };
    let own = court
        .says
        .iter()
        .map(|[from, to]| (from.as_str(), to.as_str()));
    let change = |line: String, (from, to): (&str, &str)| line.replace(from, to);
    OTHER.into_iter().chain(own).fold(line.to_owned(), change)
}

/// What X and the other key do then.
pub(super) fn answers(asked: &Asked, deed: &Deed) -> String {
    let who = asked.who.as_str();
    let [yes, no] = match asked.wants {
        Wants::Word if deed.knows(who).is_none() => {
            ["Say who you are", "Say nothing"].map(Into::into)
        }
        Wants::Word => ["Say what you are doing", "Say nothing"].map(Into::into),
        Wants::Back => ["Give it back", "Keep it"].map(String::from),
        Wants::Pay(sum) => [
            format!("Pay {} {}", him(who), written(sum)),
            "Refuse".into(),
        ],
        Wants::Fine(sum) => [format!("Pay {}", written(sum)), "Refuse".into()],
        Wants::Sword => ["Give up the sword", "Keep it"].map(String::from),
        Wants::Come => [format!("Go with {}", him(who)), "Refuse".into()],
        Wants::Account => ["Say that you know nothing", "Say nothing"].map(String::from),
        Wants::Yield => return "Give up".into(),
    };
    format!("{yes}       N   {no}")
}

/// What he hears after his answer. After a no the constable asks for the next
/// thing.
pub(super) fn replies(asked: &Asked, deed: &Deed, yes: bool) -> Option<String> {
    let own = deed.to.as_deref() == Some(asked.who.as_str());
    let to = deed.to.as_deref().map_or("him", him);
    let line = match (asked.wants, yes) {
        (Wants::Back, true) if own => "Good. Then we won't say any more about it.".into(),
        (Wants::Pay(_), true) if own => "Then it's paid. But don't do it again.".into(),
        (Wants::Back | Wants::Pay(_), true) => {
            format!("Good. I'll take it to {to}, and that's the end of it.")
        }
        (Wants::Back | Wants::Pay(_), false) if own => {
            "Then the constable's going to ask you about it.".into()
        }
        // He is not done with him.
        (Wants::Sword, true) if deed.what >= What::Wounded => return None,
        (Wants::Sword, true) => {
            "Good. You can come for it when somebody answers for you. Go home now.".into()
        }
        (Wants::Account, true) => {
            "Then I'll have to ask the others. Stay in the village until I've done that.".into()
        }
        (Wants::Account, false) => "Then I know what to think of that.".into(),
        (Wants::Fine(_), true) => {
            "Good, that's the end of it. Keep the peace while you're here.".into()
        }
        (Wants::Come, true) => "This way.".into(),
        (Wants::Come, false) => "Hold him!".into(),
        (Wants::Word | Wants::Yield, _) | (_, false) => return None,
    };
    Some(line)
}

/// He asks the constable for his sword, and somebody answers for him or nobody
/// does.
pub(super) fn keeps(by: Option<&str>) -> String {
    match by {
        Some(by) => format!(
            "{} is answering for you. Take it, and leave it at your side.",
            name(by),
        ),
        None => "Somebody you've worked for has got to answer for you first.".into(),
    }
}

/// How it ends, after the dark, and what comes of the next time.
pub(super) fn free(vouched: Option<&str>) -> String {
    let word = match vouched {
        Some(who) => format!(
            "{} has given {} word for you, so you can go.",
            name(who),
            his(who)
        ),
        None => "Nobody's given his word for you. They'll let you go in the morning.".into(),
    };
    format!("{word} Next time it's the whip.")
}

fn his(id: &str) -> &'static str {
    if him(id) == "him" { "his" } else { "her" }
}

fn hers(id: &str) -> &'static str {
    if him(id) == "him" { "his" } else { "hers" }
}
