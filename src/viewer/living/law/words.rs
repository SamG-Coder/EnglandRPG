//! What people say about what he has done, all in one place: short lines, one
//! after the other, in the words of neighbours.
use super::*;
use crate::parish::How;

/// What the others call somebody, at the beginning of a line.
pub(super) fn name(id: &str) -> String {
    let called = neighbour(id).map_or("somebody", |it| it.called.as_str());
    let mut letters = called.chars();
    let first = letters.next().map(|c| c.to_uppercase().to_string());
    format!("{}{}", first.unwrap_or_default(), letters.as_str())
}

fn called(id: &str) -> &'static str {
    neighbour(id).map_or("somebody", |it| it.called.as_str())
}

/// Him, by what the others call him.
fn will() -> &'static str {
    called(HIM)
}

fn him(id: &str) -> &'static str {
    if neighbour(id).is_none_or(|it| it.is_man()) {
        "him"
    } else {
        "her"
    }
}

/// Who speaks. Whoever comes in the constable's place says so.
pub(super) fn speaker(id: &str, serves: bool) -> String {
    if serves && id != constable() {
        format!("{}, for the constable", name(id))
    } else {
        name(id)
    }
}

/// The thing that he took, such as "whetstone".
fn thing(deed: &Deed, kinds: &Kinds) -> String {
    let kind = deed.with.as_ref().and_then(|id| kinds.get(id));
    kind.map_or("thing".into(), |kind| pack::low(&kind.name))
}

fn owner(deed: &Deed) -> &'static str {
    deed.to.as_deref().map_or("somebody", called)
}

/// Somebody has seen him take what is not his.
pub(super) fn not_yours(deed: &Deed, kinds: &Kinds) -> String {
    let (owner, thing) = (owner(deed), thing(deed, kinds));
    format!("That is {owner}'s {thing}, {}. Put it back.", will())
}

/// The owner looks for it.
pub(super) fn gone(deed: &Deed, kinds: &Kinds) -> String {
    format!("My {} is gone. Who has taken it?", thing(deed, kinds))
}

/// Somebody tells the owner.
pub(super) fn tells(deed: &Deed, kinds: &Kinds) -> String {
    format!("{} has taken your {}.", will(), thing(deed, kinds))
}

/// The owner goes to the constable with it.
pub(super) fn complains(deed: &Deed, kinds: &Kinds) -> String {
    let thing = thing(deed, kinds);
    format!("{} has my {thing} and does not give it back.", will())
}

/// Whoever sees a blade cries out, and those who hear it have to come.
pub(super) fn cries(deed: &Deed, who: &str) -> String {
    let own = deed.to.as_deref() == Some(who);
    match deed.what {
        What::Struck | What::Wounded if own => "Out, out. Help me.".into(),
        What::Struck => format!("Out, out. He has struck {}.", owner(deed)),
        What::Wounded => format!("Out, out. {} is bleeding.", name_of(deed)),
        What::Killed => format!("Out, out. He has killed {}.", owner(deed)),
        What::Took | What::Drew => format!("Out, out. {} has drawn his sword.", will()),
    }
}

fn name_of(deed: &Deed) -> String {
    deed.to.as_deref().map_or("Somebody".into(), name)
}

/// Somebody comes running to a cry, and it is over.
pub(super) fn over(deed: &Deed) -> String {
    match deed.what {
        What::Killed | What::Wounded => "It is over. The constable knows of it.",
        _ => "It is over. He has put it away.",
    }
    .into()
}

/// Those who stand round him tell him to put it away, each time in other
/// words.
pub(super) fn warns(n: usize) -> String {
    match n % 3 {
        0 => format!("Put it away, {}. Nobody here wants to fight you.", will()),
        1 => "There are children in this lane. Put the sword away.".into(),
        _ => "Put it away, or the constable takes it from you.".into(),
    }
}

pub(super) const AWAY: &str = "That is better. Leave it at your side in the village.";

/// What somebody wants who stands before him.
pub(super) fn asks(asked: &Asked, deed: &Deed, kinds: &Kinds) -> String {
    let thing = thing(deed, kinds);
    let own = deed.to.as_deref() == Some(asked.who.as_str());
    let told = match deed.knows(&asked.who).map(|it| &it.how) {
        Some(How::Told(by)) => Some(name(by)),
        _ => None,
    };
    match asked.wants {
        Wants::Back if own => match told {
            Some(by) => format!("{by} says that you have my {thing}. Give it back."),
            None => format!("That is my {thing}, {}. Give it back.", will()),
        },
        Wants::Back => format!("{} wants the {thing} back. Give it to me.", name_of(deed)),
        Wants::Pay(_) => {
            let whose = if own {
                "my".into()
            } else {
                format!("{}'s", owner(deed))
            };
            format!("You no longer have {whose} {thing}. Then pay for it.")
        }
        Wants::Sword => "Give me the sword. I keep it until somebody answers for you.".into(),
        Wants::Come if deed.what == What::Took => "Then you come with me.".into(),
        Wants::Come => "Come with me now. You stay until somebody answers for you.".into(),
    }
}

/// What X and the other key do then.
pub(super) fn answers(wants: Wants, asks: &str) -> String {
    let [yes, no] = match wants {
        Wants::Back => ["Give it back", "Keep it"].map(String::from),
        Wants::Pay(sum) => [
            format!("Pay {} {}", him(asks), written(sum)),
            "Refuse".into(),
        ],
        Wants::Sword => ["Give up the sword", "Keep it"].map(String::from),
        Wants::Come => [format!("Go with {}", him(asks)), "Refuse".into()],
    };
    format!("{yes}       N   {no}")
}

/// What he hears after his answer. After a no the constable asks for the next
/// thing.
pub(super) fn replies(asked: &Asked, deed: &Deed, yes: bool) -> Option<String> {
    let own = deed.to.as_deref() == Some(asked.who.as_str());
    let to = deed.to.as_deref().map_or("him", him);
    let line = match (asked.wants, yes) {
        (Wants::Back, true) if own => "Good. Then we say no more about it.".into(),
        (Wants::Pay(_), true) if own => "Then it is paid. Do not do it again.".into(),
        (Wants::Back | Wants::Pay(_), true) => {
            format!("Good. I will take it to {to}. That is the end of it.")
        }
        (Wants::Back | Wants::Pay(_), false) if own => "Then the constable will ask you.".into(),
        (Wants::Sword, true) => {
            "Good. Come for it when somebody answers for you. Go home now.".into()
        }
        (Wants::Come, true) => "This way.".into(),
        (Wants::Come, false) => "Hold him.".into(),
        (_, false) => return None,
    };
    Some(line)
}

/// He asks the constable for his sword, and somebody answers for him or nobody
/// does.
pub(super) fn keeps(by: Option<&str>) -> String {
    match by {
        Some(by) => format!(
            "{} answers for you. Take it, and leave it at your side.",
            name(by)
        ),
        None => "Somebody you have worked for has to answer for you first.".into(),
    }
}

/// How it ends, after the dark.
pub(super) fn free(what: What, vouched: Option<&str>) -> String {
    match (what, vouched) {
        (What::Killed, _) => {
            "The coroner has written it down. You have to answer for it at York.".into()
        }
        (_, Some(who)) => {
            format!(
                "{} has given {} word for you. They let you go.",
                name(who),
                his(who)
            )
        }
        (What::Wounded, None) => {
            "Your mother has found two men who answer for you. They let you go.".into()
        }
        _ => "Nobody has given his word for you. In the morning they let you go.".into(),
    }
}

fn his(id: &str) -> &'static str {
    if him(id) == "him" { "his" } else { "her" }
}
