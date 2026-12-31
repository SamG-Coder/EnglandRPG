//! A man without a sword against another one without. They are neighbours and
//! no boxers: he comes in, strikes once or twice, steps back and gets his
//! breath. Whoever has had enough of it gives up, some sooner than others.
use super::{super::target::Zone, Fighter, Opponent, RUNS};
use crate::people::Walk;
use glam::Vec2;

/// Seconds until he strikes back after the first blow. He has to understand
/// it first. C
const UNDERSTANDS: f32 = 0.55;
/// Metres from which he strikes, and where he waits between two blows.
const NEAR: f32 = 0.95;
const WAITS: f32 = 1.30;
/// Seconds before a blow in which he comes in, and after which he leaves it to
/// somebody else if he has not got at him.
pub(super) const COMES: f32 = 0.35;
const TRIES: f32 = 1.2;
/// The share of his strength that pain has taken when a timid man has had
/// enough, and how much more a stubborn one takes. C
const ENOUGH: f32 = 0.36;
const STUBBORN: f32 = 0.18;
/// He bears only so much of that where it is sport. C
const SPORT: f32 = 0.85;
/// Each time that a fist has felled him he bears only so much of that. C
const WISER: f32 = 0.5;

/// How stubborn he is, up to one. It is his own and always the same.
fn stubborn(walk: &Walk) -> f32 {
    let own = walk.stature.to_bits().wrapping_mul(2654435761);
    (own >> 16) as f32 / 65535.
}

/// He has taken more from the other man's fists than he likes, or from a blade
/// of wood.
pub(super) fn has_enough(man: &Fighter) -> bool {
    let most = (ENOUGH + STUBBORN * stubborn(&man.walk)) * WISER.powi(man.fists.felled);
    let most = most * if man.waster.is_some() { SPORT } else { 1. };
    (man.fists.taken > 0 || man.waster.is_some()) && man.response.pain() > most
}

impl Opponent {
    /// Nothing keeps him here before this man. One who only looks askance at
    /// bare hands lets somebody else have the place.
    pub fn lets_go(&self, player: &Fighter) -> bool {
        !self.ready || player.bare && !self.engaged
    }

    /// He goes in at the other man, or has a stroke on its way.
    pub fn comes(&self, man: &Fighter) -> bool {
        let strikes = man.fists.busy() || self.winding || man.stroke.attacking();
        self.boxes() && (strikes || self.may && self.wait < COMES)
    }

    /// He has got his breath back.
    pub fn wants_in(&self) -> bool {
        self.boxes() && self.wait <= COMES
    }

    /// He has his fists up, or would like to.
    pub fn boxes(&self) -> bool {
        self.ready && self.engaged
    }

    /// Where his blows go.
    pub fn means(&self) -> Zone {
        if self.last.is_multiple_of(3) {
            Zone::Breast
        } else {
            Zone::Head
        }
    }

    /// He comes in, strikes and goes out again. Where he goes, with the other
    /// man along X.
    pub(super) fn brawl(
        &mut self,
        player: &Fighter,
        rival: &mut Fighter,
        distance: f32,
        dt: f32,
    ) -> Vec2 {
        self.wait -= dt;
        self.turn -= dt;
        if self.turn <= 0. {
            self.turn = 0.9 + 1.6 * self.chance();
            self.aside = [-0.28, 0., 0.24][(self.chance() * 3.) as usize % 3];
        }
        if self.met != rival.fists.taken {
            // A blow that he has just taken holds him up, the first the most.
            let shaken = 0.12 + 0.5 * rival.response.pain();
            let first = self.met == 0;
            self.met = rival.fists.taken;
            self.wait = self.wait.max(if first { UNDERSTANDS } else { shaken });
        }
        if rival.response.stagger > 0. || distance > 6. {
            return Vec2::new(-0.55, 0.) * f32::from(u8::from(distance < 6.));
        }
        let strength = rival.response.capacity();
        let strikes = rival.fists.busy();
        if self.wait < -TRIES && !self.crowd.is_empty() {
            self.wait = 0.4 + 0.5 * self.chance();
        }
        if self.wait <= 0. && self.now && !strikes && distance < NEAR + 0.12 {
            rival.fists.press(true);
            rival.fists.press(false);
            self.begins = true;
            self.last = self.last.wrapping_add(1);
            // Often a second one comes right after the first.
            let more = self.last.is_multiple_of(2) && self.chance() < 0.75 * strength;
            self.wait = if more {
                0.30
            } else {
                0.95 + 1.2 * self.chance() + 1.4 * (1. - strength)
            };
            self.wait += self.spares_him(super::EASY[0]);
        }
        let near = strikes || self.wait < COMES;
        // He keeps farther off from hands that are just coming at him.
        let back = if player.fists.strikes() { -1.1 } else { -0.8 };
        let gap = distance - if near { NEAR } else { WAITS };
        let most = if self.hunts { RUNS } else { 1.35 };
        let along = (gap * if gap < 0. { 4. } else { 3.2 }).clamp(back, most);
        Vec2::new(along, self.aside) * strength.max(0.4)
    }
}
