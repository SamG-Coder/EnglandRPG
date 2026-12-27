//! What two places have in common lies on the card once. Whoever has brought
//! something there leaves a mark of it here, and the next one who needs the
//! very same bytes puts that memory under a buffer of his own. It goes when
//! nobody uses it any more.
use super::pages::Land;
use sha2::{Digest, Sha256};
use std::{
    collections::HashMap,
    sync::{Arc, Mutex, MutexGuard, PoisonError, Weak},
};

/// It tells what the bytes are, wherever they come from.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Hash)]
pub struct Mark([u8; 32]);

impl Mark {
    pub fn of(bytes: &[u8]) -> Self {
        Self(Sha256::digest(bytes).into())
    }
}

#[derive(Default)]
pub struct Shelf(Mutex<HashMap<Mark, Weak<Land>>>);

impl Shelf {
    fn all(&self) -> MutexGuard<'_, HashMap<Mark, Weak<Land>>> {
        self.0.lock().unwrap_or_else(PoisonError::into_inner)
    }

    pub fn find(&self, mark: Mark) -> Option<Arc<Land>> {
        self.all().get(&mark)?.upgrade()
    }

    /// All of it has arrived, and nobody writes there again.
    pub fn put(&self, fresh: &[(Mark, Arc<Land>)]) {
        let mut all = self.all();
        all.retain(|_, land| land.strong_count() > 0);
        let fresh = fresh
            .iter()
            .map(|(mark, land)| (*mark, Arc::downgrade(land)));
        all.extend(fresh);
    }
}
