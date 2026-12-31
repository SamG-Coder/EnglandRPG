//! What a driver says on the road and before he sets out. The files of the
//! roads name a case of `words.json`, and he takes another line of it each time.
use super::*;
use crate::parish::words::Words;

#[derive(Default)]
pub(super) struct Voice(Words);

impl Voice {
    /// `what` is a case, or a line of its own if there is no such case. Whoever
    /// has no lines for a case says nothing.
    pub fn tells(&mut self, who: &str, what: &str, now: &mut Now) {
        if let Some(line) = self.0.say(what, who, now.parish.now, &[]) {
            now.tell(who, &line);
        } else if what.contains(' ') {
            now.tell(who, what);
        }
    }
}
