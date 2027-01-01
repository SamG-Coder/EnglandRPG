//! The living village. One state, the parish, belongs to all systems. Each
//! system has a file of its own here and answers the same questions: what
//! could he do now, he does it, time passes, and how does it look.
//! docs/production/systems.md says what each of them has to do.
use super::{
    bout::Bout,
    input::Reins,
    player::{Carried, Tether, Way},
    *,
};
use crate::{
    combat::Truce,
    legend::{self, compass::Sign},
    menu,
    motion::Pose,
    parish::{self, Fell, Kinds, Lock, MORNING, Parish, Place},
    people::{Frame, Rigid},
    sound::{Strike, Swish},
};
use glam::Vec2;
use objects::Objects;
use std::path::PathBuf;

mod crafts;
pub(super) mod crossing;
mod debt;
mod doom;
pub(super) mod doors;
mod dress;
mod eat;
mod favours;
mod fight;
mod folk;
mod gossip;
mod hands;
mod herbs;
mod home;
mod horses;
mod hours;
mod labour;
mod law;
mod lying;
pub(super) mod objects;
mod pack;
mod quests;
mod rest;
pub(super) mod review;
mod road;
mod scenes;
mod service;
mod sight;
mod skills;
#[cfg(test)]
mod soles;
mod speech;
mod streets;
pub(super) mod swim;
mod today;
mod toil;
mod torch;
mod trade;
mod watching;
mod wood;

/// Seconds that a line about something he has done stays. What somebody says
/// stays for a while and a little longer for each letter.
const SAID: f32 = 2.6;
const LINE: f32 = 1.4;
const LETTER: f32 = 0.05;
/// The cosine of how far to the side something can be and still be before
/// him.
const ASIDE: f32 = 0.5;
/// Something so near is at his feet or in his hands.
const FEET: f32 = 0.25;
/// Metres at which he no longer sees who carries small things about.
const AWAY: f32 = 25.;
/// Seconds in which the picture goes dark, in which it stays so, and after
/// which the time in between has gone by.
const FADE: f32 = 0.8;
const DARK: f32 = 2.2;
/// The same after days that have gone by, so that he can read what came of them.
const LONG: f32 = 5.;
const JUMP: f32 = FADE + 0.3;
/// Seconds until the first picture is light, and in which it comes out of the
/// dark. In the dark before that the pictures become clear, and his eyes get
/// used to them.
const FIRST: f32 = 0.5;
const LIGHT: f32 = 0.2;
/// Where the second man stands in York, beside the way through Monk Bar, and
/// where he looks.
const PORTER: [Vec2; 2] = [Vec2::new(-1.05, -6.76), Vec2::new(0.18, 0.98)];
/// The same in the clearing of the colliers by the way.
const COLLIER: [Vec2; 2] = [Vec2::new(-119.5, 138.), Vec2::new(-0.95, 0.31)];
/// The same before the gate of Castle Urquhart.
const WARDEN: [Vec2; 2] = [Vec2::new(-41., 26.), Vec2::new(-0.8, 0.6)];
/// The same beside the road to the north, wherever a stretch of it is shown.
const ROADSIDE: [Vec2; 2] = [Vec2::new(11., 20.), Vec2::new(-0.9, -0.44)];
/// Where they carry him in York.
const INN: &str = "inn-hall";
/// Seconds until the game is saved again when that has not worked.
const TRIES: f32 = 60.;

/// Something he could do with whatever is before him.
#[derive(Clone, Copy, Debug)]
pub(super) struct Offer {
    /// Where it is, and how near his feet have to be, in metres.
    pub at: Vec3,
    pub reach: f32,
    /// What X does, such as "Sit down".
    pub line: &'static str,
    /// The system that made the offer knows it by this number.
    pub id: usize,
}

/// Time that goes by in the dark: a night, or an hour on the bench.
#[derive(Clone, Copy, Debug)]
struct Passage {
    seconds: f64,
    asleep: bool,
    /// He spends them in the village, one after the other.
    days: bool,
    /// Seconds in which he reads something first, while it is dark.
    reads: f32,
    age: f32,
    line: &'static str,
}

impl Passage {
    /// Seconds until the picture is light again.
    fn lasts(self) -> f32 {
        2. * FADE + self.reads + if self.days { LONG } else { DARK }
    }

    /// When the time goes by.
    fn jumps(self) -> f32 {
        JUMP + self.reads
    }

    fn dark(self) -> f32 {
        let end = self.lasts();
        (self.age / FADE).min((end - self.age) / FADE).clamp(0., 1.)
    }
}

/// The moment, as every system sees it.
pub(super) struct Now<'a> {
    pub parish: &'a mut Parish,
    pub kinds: &'a Kinds,
    /// Who each actor of the scene is. The first is the player.
    pub cast: &'a [String],
    pub floor: &'a mut Footing,
    objects: &'a Objects,
    pub bout: Option<&'a mut Bout>,
    /// The trough with the dough.
    pub errand: Option<&'a mut bread::Errand>,
    pub gate: Option<&'a mut gate::Gate>,
    /// His eyes and where he looks.
    pub view: scene::Camera,
    /// Where the picture is taken from. A system may move it.
    pub lens: scene::Camera,
    /// Seconds of this picture, and of the village during it. A night goes
    /// by in one picture.
    pub dt: f32,
    pub passed: f64,
    pub weather: crate::weather::Sample,
    cue: &'a mut Option<(&'static str, f32)>,
    passage: &'a mut Option<Passage>,
    /// Where he is from the next picture on, and what he looks at there. Only
    /// for the dark.
    moved: &'a mut Option<[Vec2; 2]>,
    /// The horse that he leads, for whoever comes their way.
    led: &'a mut Vec<crate::ways::Body>,
    /// The cart and its horse, for whoever looks for a way round them.
    stands: &'a mut Vec<crate::ways::Closed>,
    /// Somebody has something to say to him, or he to somebody.
    opens: &'a mut Option<speech::Opens>,
}

impl Now<'_> {
    /// One line at the foot of the picture.
    pub fn say(&mut self, text: impl Into<String>) {
        *self.cue = Some((legend::kept(text.into()), SAID));
    }

    /// The same for as long as it takes to read it.
    pub fn reads(&mut self, line: &str) {
        *self.cue = Some((legend::kept(line.to_owned()), lasts(line)));
    }

    /// Somebody says this and turns to him until the line is over. Returns its
    /// seconds.
    pub fn tell(&mut self, who: &str, line: &str) -> f32 {
        let name = parish::PEOPLE.get(who).map_or("Somebody", |it| it.known());
        let line = format!("{}: {line}", law::words::begins(name));
        let lasts = lasts(&line);
        let (him, seconds) = (self.view.eye.truncate(), f64::from(lasts) * hours::PACE);
        self.parish.call(who, him, seconds);
        *self.cue = Some((legend::kept(line), lasts));
        lasts
    }

    /// The picture goes dark, and so many seconds of the village go by.
    pub fn let_pass(&mut self, seconds: f64, asleep: bool) {
        self.passage.get_or_insert(Passage {
            seconds,
            asleep,
            days: false,
            reads: 0.,
            age: 0.,
            line: "",
        });
    }

    /// The same, and first there is something to read.
    pub fn let_pass_with(&mut self, line: &str, seconds: f64, asleep: bool) {
        if line.is_empty() {
            self.let_pass(seconds, asleep);
            return;
        }
        self.reads(line);
        let reads = lasts(line);
        self.let_pass(seconds, asleep);
        if let Some(it) = self.passage.as_mut().filter(|it| it.age == 0.) {
            it.reads = (reads - JUMP).max(0.);
        }
    }

    /// So many days go by at once, as he would spend them (`Parish::spends`).
    pub fn let_days_pass(&mut self, until: parish::Moment) {
        self.passage.get_or_insert(Passage {
            seconds: until.since(self.parish.now),
            asleep: true,
            days: true,
            reads: 0.,
            age: 0.,
            line: "",
        });
    }

    /// Nobody waits or sleeps while somebody is after him. Says so.
    fn is_held_up(&mut self) -> bool {
        let line = holds_up(self.parish);
        line.into_iter().for_each(|line| self.say(line));
        line.is_some()
    }

    /// So many seconds cannot go by, for the story needs him before. Says so.
    fn is_needed(&mut self, seconds: f64) -> bool {
        let needed = self.parish.can_pass() < seconds;
        if needed {
            self.say("Not now. There is something that you have to do first");
        }
        needed
    }

    /// He fights, or would have to.
    fn fights(&self) -> bool {
        (self.bout.as_ref()).is_some_and(|bout| bout.duel.on_guard() || bout.duel.down())
    }

    /// Things can change there without anybody who does it, because he is far
    /// away or everything is dark before his eyes.
    fn unseen(&self, at: Vec3) -> bool {
        self.is_dark() || at.distance(self.view.eye) > AWAY
    }

    /// Time goes by at once, and he sees nothing of it.
    fn is_dark(&self) -> bool {
        self.passage.is_some_and(|it| it.dark() >= 1.)
    }

    /// He cannot go on with his work: he fights, has a sword in his hand, or is
    /// led away or held.
    fn is_called_off(&self) -> bool {
        let bare = (self.bout.as_ref()).is_none_or(|bout| bout.duel.bare());
        let taken = self.parish.led.is_some() || self.parish.is_held();
        self.fights() || !bare || taken
    }

    /// He has no sword in his hand, no load and nobody against him.
    fn at_peace(&self) -> bool {
        let bare = (self.bout.as_ref()).is_none_or(|bout| bout.duel.bare());
        bare && !self.loaded() && !self.fights()
    }

    /// Both his hands are full, with the trough or with something else.
    fn loaded(&self) -> bool {
        let trough = self.errand.as_ref().is_some_and(|job| job.busy());
        trough || self.parish.laden.is_some()
    }
}

/// Seconds for which a line of this length stays.
fn lasts(line: &str) -> f32 {
    LINE + LETTER * line.chars().count() as f32
}

/// How near a sound is to his ears that comes from there, and on which side. It
/// fades with this power of the metres.
fn near_and_side(at: Vec3, ears: scene::Camera, fades: f32) -> (f32, f32) {
    let (way, right) = (at - ears.eye, ears.forward.cross(Vec3::Z));
    let side = way.normalize_or_zero().dot(right.normalize_or_zero());
    (way.length().max(1.).powf(-fades), side)
}

/// Why no hours can go by now, if somebody is after him.
fn holds_up(parish: &Parish) -> Option<&'static str> {
    if parish.asked.is_some() {
        Some("Somebody waits for your answer")
    } else if parish.is_accused() {
        Some("They are looking for you")
    } else {
        (parish.sought()).then_some("You hear somebody coming")
    }
}

/// What he is bound to. Most of what he could do has to wait for that.
#[derive(Clone, Copy, Debug, PartialEq)]
enum Bound {
    Nothing,
    /// Somebody holds him.
    Law,
    /// He has both his arms full.
    Load,
    /// He has a load on his shoulder, and one hand free.
    Shoulder,
    /// He has a horse by the rope, or sits on one.
    Rope,
    Saddle,
}

impl Bound {
    fn of(now: &Now) -> Self {
        if now.parish.is_held() || now.parish.led.is_some() {
            Self::Law
        } else if now.parish.laden.is_some() {
            Self::Load
        } else if now.parish.man.shoulder.is_some() {
            Self::Shoulder
        } else if now.parish.mounted.is_some() || now.parish.sits_on_the_way() {
            Self::Saddle
        } else if now.parish.rope.is_some() {
            Self::Rope
        } else {
            Self::Nothing
        }
    }
}

pub(super) use hours::PACE;

trait System {
    /// Everything he could do from where he stands.
    fn offers(&self, _now: &Now) -> Vec<Offer> {
        vec![]
    }
    /// Is there something to mark at the offered place?
    fn has_target(&self, _id: usize) -> bool {
        true
    }
    /// Whether that has to wait as long as he is bound to this.
    fn waits(&self, bound: Bound) -> bool {
        bound != Bound::Nothing
    }
    /// He does one of them.
    fn take(&mut self, _id: usize, _now: &mut Now) -> Result<()> {
        Ok(())
    }
    /// He presses a key. Returns whether it was meant for this system.
    fn press(&mut self, _key: K, _now: &mut Now) -> Result<bool> {
        Ok(false)
    }
    /// The time of one picture passes. The frames are the poses of all men,
    /// his own first, as walking and fighting left them.
    fn advance(&mut self, _now: &mut Now, _frames: &mut Vec<Frame>) -> Result<()> {
        Ok(())
    }
    /// The scene follows the state, and small things are put in their places.
    fn show(&self, _parish: &Parish, _objects: &mut Objects, _pose: &mut Pose) {}
    /// He cannot walk now, though he can look round.
    fn keeps_him(&self) -> bool {
        false
    }
}

/// What of the scene the systems may use.
pub(super) struct Around<'a> {
    pub floor: &'a mut Footing,
    pub bout: Option<&'a mut Bout>,
    pub errand: Option<&'a mut bread::Errand>,
    pub gate: Option<&'a mut gate::Gate>,
    pub view: scene::Camera,
    pub lens: scene::Camera,
    pub weather: crate::weather::Sample,
}

impl Around<'_> {
    /// X does something at the trough or at the gate here.
    fn answered(&self) -> bool {
        let trough = self.errand.as_deref();
        let loaded = trough.is_some_and(bread::Errand::busy);
        trough.is_some_and(|job| job.hint(self.view).starts_with('X'))
            || (self.gate.as_deref())
                .is_some_and(|gate| gate.hint(self.view, loaded).starts_with('X'))
    }
}

/// Where a system works. All of them do in the village.
enum Works {
    /// It needs nothing but people, horses and the ground.
    Anywhere,
    /// It knows its places in the village, and in these ones.
    AlsoIn(&'static [Place]),
}

impl Works {
    fn at(&self, place: Place) -> bool {
        match self {
            Self::Anywhere => true,
            Self::AlsoIn(places) => place == Place::Wharram || places.contains(&place),
        }
    }
}

const VILLAGE: Works = Works::AlsoIn(&[]);
const YORK: Works = Works::AlsoIn(&[Place::York]);
const URQUHART: Works = Works::AlsoIn(&[Place::Urquhart]);
/// Where somebody sells something, and where there is a law.
const BOTH: Works = Works::AlsoIn(&[Place::York, Place::Urquhart]);

/// The systems, each with its kind and where it works.
macro_rules! systems {
    ($($name:ident: $kind:ty, $works:expr;)*) => {
        #[derive(Default)]
        struct Systems {
            /// Not all of them work everywhere.
            place: Place,
            $($name: $kind,)*
        }

        impl Systems {
            /// Those that work here, each with its number.
            fn all(&self) -> impl Iterator<Item = (usize, &dyn System)> {
                let all = [$(($works, &self.$name as &dyn System)),*];
                here(self.place, all)
            }

            fn all_mut(&mut self) -> impl Iterator<Item = (usize, &mut dyn System)> {
                let all = [$(($works, &mut self.$name as &mut dyn System)),*];
                here(self.place, all)
            }
        }
    };
}

fn here<S, const N: usize>(place: Place, all: [(Works, S); N]) -> impl Iterator<Item = (usize, S)> {
    let all = all.into_iter().enumerate();
    all.filter_map(move |(i, (works, it))| works.at(place).then_some((i, it)))
}

// In the order in which they go on. The people come first, so that all the
// others find a pose for everybody.
systems! {
    folk: folk::Folk, Works::Anywhere;
    fight: fight::Fight, Works::Anywhere;
    hours: hours::Hours, Works::Anywhere;
    rest: rest::Rest, Works::Anywhere;
    dress: dress::Dress, Works::Anywhere;
    hands: hands::Hands, Works::Anywhere;
    torch: torch::Torch, Works::Anywhere;
    eat: eat::Eat, Works::Anywhere;
    pack: pack::Pack, Works::Anywhere;
    home: home::Home, VILLAGE;
    lying: lying::Things, Works::Anywhere;
    trade: trade::Trade, BOTH;
    service: service::Service, VILLAGE;
    law: law::Law, BOTH;
    horses: horses::Horses, Works::Anywhere;
    herbs: herbs::Herbs, VILLAGE;
    labour: labour::Labour, VILLAGE;
    wood: wood::Wood, URQUHART;
    watching: watching::Watching, VILLAGE;
    doom: doom::Doom, YORK;
    swim: swim::Swim, Works::Anywhere;
    doors: doors::Doors, YORK;
    speech: speech::Speech, Works::Anywhere;
    crafts: crafts::Crafts, VILLAGE;
    toil: toil::Toil, VILLAGE;
    gossip: gossip::Gossip, Works::Anywhere;
    favours: favours::Favours, VILLAGE;
    scenes: scenes::Scenes, Works::Anywhere;
}

pub(super) struct Living {
    pub parish: Parish,
    kinds: Kinds,
    /// Who each actor is, and who else has that body at times.
    cast: Vec<String>,
    doubles: Vec<Vec<String>>,
    systems: Systems,
    objects: Objects,
    /// What X would do now, and which system would do it.
    before: Option<(usize, Offer)>,
    hint: &'static str,
    cue: Option<(&'static str, f32)>,
    passage: Option<Passage>,
    /// Seconds until the first picture is light, here or on a page.
    wakes: f32,
    /// Seconds of the village during the picture that is being made, and
    /// whether they went by in the dark.
    passed: f64,
    jumped: bool,
    moved: Option<[Vec2; 2]>,
    led: Vec<crate::ways::Body>,
    stands: Vec<crate::ways::Closed>,
    opens: Option<speech::Opens>,
    /// He has just come over a lock.
    came: bool,
    /// A morning has come since the one that is kept for him (`Parish`).
    dawned: bool,
    /// Where it is kept. A review keeps nothing.
    file: Option<PathBuf>,
    /// Seconds until it is saved again, because the last time has not worked,
    /// and what he still has to hear of that.
    unsaved: Option<f32>,
    trouble: Option<&'static str>,
    /// What went wrong at a key. The next picture reports it.
    failed: Option<anyhow::Error>,
    /// Small things that a review shows.
    review: Vec<(String, glam::Mat4)>,
    /// A review's own lens, and where it was in the last picture.
    pub lens: Option<review::Lens>,
    /// A film shows the compass too.
    pub shows_points: bool,
    /// He has asked for his map.
    looks: bool,
    stood: Option<scene::Camera>,
    /// The head of the man before the lens of a review.
    sitter: Option<Rigid>,
    /// What a review keeps of everybody's movements.
    trace: Option<review::Trace>,
    /// Where the scene begins.
    start: Option<scene::Camera>,
    /// The roads that leave this place.
    ways: road::Ways,
    streets: streets::Streets,
    sight: sight::Sight,
}

/// The one he means: near enough, and nearest to the middle of his view.
fn choose(
    view: &scene::Camera,
    offers: impl Iterator<Item = (usize, Offer)>,
) -> Option<(usize, Offer)> {
    let ahead = view.forward.truncate().normalize_or_zero();
    let worth = |offer: &Offer| {
        let way = offer.at - view.eye;
        let far = way.truncate().length();
        // Something at his feet is before him on every side.
        let facing = if far < FEET {
            1.
        } else {
            way.truncate().dot(ahead) / far
        };
        let straight = way.normalize_or_zero().dot(view.forward);
        (far <= offer.reach && facing > ASIDE).then_some(straight - 0.35 * far / offer.reach)
    };
    offers
        .filter_map(|(who, offer)| Some((worth(&offer)?, who, offer)))
        .max_by(|a, b| a.0.total_cmp(&b.0))
        .map(|(_, who, offer)| (who, offer))
}

/// What the systems see, out of the fields of the village itself.
macro_rules! now {
    ($it:ident, $around:ident, $dt:expr) => {
        Now {
            parish: &mut $it.parish,
            kinds: &$it.kinds,
            cast: &$it.cast,
            floor: $around.floor,
            objects: &$it.objects,
            bout: $around.bout,
            errand: $around.errand,
            gate: $around.gate,
            view: $around.view,
            lens: $around.lens,
            dt: $dt,
            passed: $it.passed,
            weather: $around.weather,
            cue: &mut $it.cue,
            passage: &mut $it.passage,
            moved: &mut $it.moved,
            led: &mut $it.led,
            stands: &mut $it.stands,
            opens: &mut $it.opens,
        }
    };
}

impl Living {
    /// `items` are the fitted items of the player. Without a file it begins
    /// on the first morning. A file that cannot be read stays as it is, and
    /// nothing begins in its place.
    pub fn new(cast: Vec<String>, items: &[String], file: Option<PathBuf>) -> Result<Self> {
        let kinds = Kinds::read()?;
        let saved = file.as_deref().map(|path| {
            let what = || format!("The saved game {} cannot be read", path.display());
            Parish::load(path, &kinds).with_context(what)
        });
        let parish = saved.transpose()?.flatten();
        let parish = parish.unwrap_or_else(|| Parish::begin(&kinds, items));
        Ok(Self::with(parish, cast, items, file, kinds))
    }

    /// He comes from another place, and everything is as he brings it.
    pub fn comes(
        parish: Parish,
        cast: Vec<String>,
        items: &[String],
        file: Option<PathBuf>,
    ) -> Result<Self> {
        Ok(Self::with(parish, cast, items, file, Kinds::read()?))
    }

    fn with(
        mut parish: Parish,
        cast: Vec<String>,
        items: &[String],
        file: Option<PathBuf>,
        kinds: Kinds,
    ) -> Self {
        if parish.morning.is_none() {
            parish.dawns();
            // It is too late already, and he goes back to the first one.
            let first = || Box::new(Parish::begin(&kinds, items));
            parish.morning.get_or_insert_with(first);
        }
        let mut it = Self {
            parish,
            dawned: false,
            kinds,
            cast,
            doubles: vec![],
            systems: Systems::default(),
            objects: Objects::default(),
            before: None,
            hint: "",
            cue: None,
            passage: None,
            wakes: 0.,
            passed: 0.,
            jumped: false,
            moved: None,
            led: vec![],
            stands: vec![],
            opens: None,
            came: false,
            file,
            unsaved: None,
            trouble: None,
            failed: None,
            review: vec![],
            lens: None,
            shows_points: false,
            looks: false,
            stood: None,
            sitter: None,
            trace: None,
            start: None,
            ways: road::Ways::default(),
            streets: Default::default(),
            sight: Default::default(),
        };
        it.systems.place = it.parish.goes_on_in();
        it.comes_to();
        it
    }

    /// The places that this start can show besides this one.
    pub fn may_reach(&mut self, places: Vec<Place>) {
        self.ways.open = places;
        self.knows_the_places();
        self.systems.horses.may_reach(&self.parish);
    }

    /// No file has them, for they belong to the start and not to the game.
    fn knows_the_places(&mut self) {
        self.parish.open = self.ways.open.iter().copied().collect();
        self.parish.open.insert(self.systems.place);
    }

    /// These have the bodies of the cast too, in the same order.
    pub fn look_alike(&mut self, doubles: Vec<Vec<String>>) {
        self.doubles = doubles;
    }

    /// Whether this start can show that place.
    pub fn reaches(&self, place: Place) -> bool {
        self.ways.open.contains(&place)
    }

    /// He lay on the ground when it was saved. What he was waiting for there has
    /// happened by now.
    fn comes_to(&mut self) {
        match self.parish.fell.take() {
            Some(Fell::Dead) => self.goes_back(),
            Some(Fell::Struck) if self.parish.led.is_some() => {}
            Some(Fell::Struck) if self.parish.is_hunted() => {
                let lay = self.parish.stood.map(|[eye, _]| Vec3::from(eye).truncate());
                self.systems.law.has_him(lay);
            }
            Some(Fell::Struck) => self.carried_home(),
            None => {}
        }
    }

    /// Everybody finds his place in the scene.
    pub fn settle(&mut self, scene: &Scene, herd: &[String], floor: &mut Footing) -> Result<()> {
        self.furnish(scene, herd, floor)?;
        // Wherever people judge him they can also do what they say.
        let place = self.systems.place;
        let ready = !place.has_pillory() || self.systems.doom.is_ready();
        ensure!(ready, "nobody can be punished in {place:?}");
        Ok(())
    }

    fn furnish(&mut self, scene: &Scene, herd: &[String], floor: &mut Footing) -> Result<()> {
        ensure!(
            scene.men().len() == self.cast.len(),
            "everybody in a cast has to be fitted with --walk"
        );
        self.wakes = FIRST;
        self.systems.place = scene
            .site
            .as_ref()
            .map_or(Place::Wharram, |site| site.place);
        self.start = Some(scene.camera);
        let streets = scene.site.as_ref().map_or(&[][..], |it| &it.streets);
        self.streets = streets::Streets::new(streets);
        self.parish.arrives(self.systems.place);
        self.systems.torch.settle(scene, floor);
        self.objects = Objects::new(scene);
        self.systems.hours.settle(scene);
        self.systems.rest.settle(scene);
        self.systems.eat.settle(scene);
        self.systems.swim.settle(scene);
        self.systems.doors.settle(scene);
        (self.systems.dress).settle(scene, &self.cast, &self.kinds, &self.parish);
        self.sight.settle(scene);
        if let Some(player) = scene.actors.first() {
            self.parish.lend(&self.kinds, &player.items);
            if let Some(morning) = &mut self.parish.morning {
                morning.lend(&self.kinds, &player.items);
            }
        }
        let walks: Vec<_> = scene.men().iter().map(|a| a.walk.clone()).collect();
        self.systems.pack.walks.clone_from(&walks);
        self.systems.gossip.settle(walks.clone());
        let (place, now) = (self.systems.place, self.parish.now);
        (self.systems.horses).settle(scene, [&self.cast, herd], place, floor)?;
        self.systems.doom.settle(walks.clone(), place, floor);
        self.systems.law.settle(walks.clone());
        self.systems.speech.settle(walks.clone());
        self.systems.lying.settle(walks.first().cloned());
        if place == Place::Urquhart {
            self.systems
                .wood
                .settle(walks.first().cloned(), place, floor);
        }
        if place != Place::Wharram {
            let (cast, doubles) = (&self.cast, &self.doubles);
            (self.systems.folk).settle(place, walks, cast, doubles, now, floor)?;
            if matches!(place, Place::Urquhart | Place::Camp) {
                let seats = scene.site.as_ref().map_or(&[][..], |it| &it.seats);
                self.systems.folk.has_seats(seats);
            }
            return Ok(());
        }
        // The work and the herbs of the village are nowhere else.
        self.systems.labour.settle(walks.clone(), floor);
        self.systems
            .wood
            .settle(walks.first().cloned(), place, floor);
        self.systems.watching.settle(walks.clone(), floor);
        self.systems.crafts.settle(walks.clone());
        self.systems.toil.settle(walks.first().cloned());
        self.systems.favours.settle(walks.first().cloned());
        self.systems.watching.hang(scene);
        self.systems.herbs.settle(walks.clone(), scene, floor);
        (self.systems.folk).settle(place, walks, &self.cast, &[], now, floor)
    }

    /// Where he begins: at home, or where the road comes to another place.
    pub fn home(&self, floor: &Footing) -> scene::Camera {
        let away = self.systems.place != Place::Wharram;
        match self.start.filter(|_| away) {
            Some(at) => chase::control(floor.step(at.eye, Vec3::ZERO), at.forward),
            None => work::Work::home(floor),
        }
    }

    /// Where he goes on: where they hold him, where he last stood, or at home.
    pub fn stands(&self, floor: &Footing) -> scene::Camera {
        if let Some(doom) = self.parish.doom.as_ref().filter(|it| !it.over) {
            return Self::there(floor, doom::before(self.parish.place, doom.sentence));
        }
        let Some([eye, look]) = self.parish.stood.map(|it| it.map(Vec3::from)) else {
            return self.home(floor);
        };
        let eye = floor.step(eye.truncate().extend(0.), Vec3::ZERO);
        chase::control(eye, look)
    }

    /// Nobody wants to fight, and no sword is out. The player could begin.
    pub fn truce(&self, floor: &Footing) -> Truce {
        let [at, look] = match self.systems.place {
            Place::Wharram => [work::SMITH, work::TO_THE_GATE],
            Place::York => PORTER,
            Place::Way => COLLIER,
            Place::Urquhart => WARDEN,
            // the legs of the journey and the pieces of the road
            _ => ROADSIDE,
        };
        Truce {
            eye: floor.step(at.extend(0.), Vec3::ZERO),
            look,
            armed: [false; 2],
            free: true,
        }
    }

    /// The clock goes on by one picture. Returns how much of it the scene
    /// goes on by.
    pub fn pass(&mut self, dt: f32) -> f32 {
        let works = self.systems.labour.haste() * self.systems.wood.haste();
        let works = works * self.systems.toil.haste();
        let haste = works * self.systems.watching.haste(&self.parish);
        let pace = PACE * haste;
        let dawn = self.parish.now.next(MORNING);
        let (mut left, mut asleep) = (dt, false);
        let mut spent = None;
        self.passed = pace * f64::from(dt);
        if let Some(it) = &mut self.passage {
            let before = it.age;
            it.age += dt;
            if it.dark() >= 1. {
                (self.passed, left) = (0., 0.);
            }
            if (before..it.age).contains(&it.jumps()) {
                (self.passed, asleep) = (it.seconds, it.asleep);
                let then = self.parish.now.after(it.seconds);
                if it.days {
                    spent = Some(self.parish.spends(then));
                }
                let mut line = format!(
                    "{}. {}.",
                    then.day_name(),
                    then.hour_name(self.parish.place)
                );
                let days = self.parish.days_owed();
                if it.asleep && days > 0 && it.seconds > f64::from(days) * parish::DAY {
                    line = format!("{days} days on the road. {line}");
                }
                if let Some(spent) = &spent {
                    line = format!("{} {}.", spent.told(), then.day_name());
                }
                it.line = legend::kept(line);
                self.jumped = true;
            }
            if it.age > it.lasts() {
                self.passage = None;
            }
        }
        if self.ways.goes_on(dt) {
            (self.passed, left) = (0., 0.);
        }
        if self.parish.open.is_empty() {
            self.knows_the_places();
        }
        if spent.is_none() {
            self.parish.pass(self.passed, asleep);
        }
        self.dawned |= dawn.since(self.parish.now) <= 0.;
        left
    }

    /// Whether the last pass went over a night or an hour in the dark, once.
    pub fn jumped(&mut self) -> bool {
        std::mem::take(&mut self.jumped)
    }

    /// He stands at the first point and looks at the second one.
    fn there(floor: &Footing, [at, look]: [Vec2; 2]) -> scene::Camera {
        let eye = floor.step(at.extend(0.), Vec3::ZERO);
        chase::control(eye, (look - at).extend(0.))
    }

    /// Where he stands after they have led him away in the dark, once.
    fn moved(&mut self, floor: &Footing) -> Option<scene::Camera> {
        Some(Self::there(floor, self.moved.take()?))
    }

    /// He does nothing until the picture is light again.
    pub fn still(&self) -> bool {
        let still = |it: Passage| it.age < it.lasts() - FADE;
        self.passage.is_some_and(still) || self.ways.dark() >= 1.
    }

    /// Time goes by in the dark, and then it is quiet too.
    pub fn quiet(&self) -> f32 {
        self.passage.map_or(0., Passage::dark).max(self.ways.dark())
    }

    /// The longest time without music, in seconds. While people speak, and in the
    /// days with which the story begins, it is never quiet for long.
    pub fn rest(&self) -> f32 {
        match self.parish.place {
            _ if self.systems.speech.is_on() => 2.,
            Place::Camp => 20.,
            _ => f32::INFINITY,
        }
    }

    /// What music would suit where he is and what he does.
    pub fn mood(&self, fights: bool) -> crate::sound::Mood {
        use crate::sound::Mood;
        let hour = self.parish.now.hour();
        match self.parish.place {
            _ if fights => Mood::Fight,
            _ if !(4.5..21.5).contains(&hour) => Mood::Night,
            Place::Wharram => Mood::Village,
            Place::York => Mood::Town,
            Place::Way | Place::Galtres | Place::Border => Mood::Road,
            Place::Vale | Place::Wear | Place::Tweed | Place::Camp => Mood::Road,
            Place::Drumochter | Place::Urquhart => Mood::Highlands,
            Place::Tay | Place::Mounth | Place::Ness => Mood::Highlands,
        }
    }

    pub fn dark(&self) -> f32 {
        let wakes = (self.wakes / LIGHT).min(1.);
        let ends = self.systems.doom.dark().max(self.systems.law.dark());
        let ends = ends
            .max(self.systems.swim.dark())
            .max(self.systems.scenes.dark());
        self.quiet().max(wakes).max(ends)
    }

    /// What the card saw in the last picture, and the seconds since then, for
    /// his eyes.
    pub fn sees(&mut self, seen: Option<crate::renderer::Seen>, seconds: f32) {
        self.wakes = (self.wakes - seconds).max(0.);
        self.systems.hours.look = hours::Look {
            seen,
            seconds,
            black: self.dark() >= 1.,
        };
    }

    /// The day and the hour that come after the dark, or where he goes.
    pub fn line(&self) -> Option<(&'static str, f32)> {
        if let Some(line) = self.ways.line() {
            return Some(line);
        }
        let it = self.passage.filter(|it| !it.line.is_empty())?;
        let alpha = ((it.age - it.jumps()) / 0.3).min((it.lasts() - FADE - it.age) / 0.3);
        (alpha > 0.).then_some((it.line, alpha.min(1.)))
    }

    /// Whether this key does something here that it does not do elsewhere.
    pub fn takes(k: K) -> bool {
        matches!(
            k,
            K::KeyI | K::KeyJ | K::KeyL | K::KeyM | K::KeyN | K::KeyT | K::KeyZ
        )
    }

    pub fn press(&mut self, k: K, around: Around) -> bool {
        if self.passage.is_some() || self.ways.trip.is_some() {
            return k == K::KeyX || Self::takes(k);
        }
        self.answer(k, around).unwrap_or_else(|reason| {
            self.failed = Some(reason);
            true
        })
    }

    fn answer(&mut self, k: K, around: Around) -> Result<bool> {
        let mut now = now!(self, around, 0.);
        if self.systems.speech.is_on() {
            return self.systems.speech.press(k, &mut now);
        }
        if k == K::KeyX {
            let Some((who, offer)) = self.before.take() else {
                return Ok(false);
            };
            let mut all = self.systems.all_mut();
            if let Some((_, system)) = all.find(|(i, _)| *i == who) {
                system.take(offer.id, &mut now)?;
            }
            return Ok(true);
        }
        if now.parish.is_held() {
            return Ok(Self::takes(k));
        }
        if k == K::KeyT && (self.systems.rest.longer(&now) || self.systems.horses.dozes(&mut now)) {
            return Ok(true);
        }
        if let Some(why) = pack::full(now.parish).filter(|_| matches!(k, K::KeyL | K::KeyT)) {
            now.say(why);
            return Ok(true);
        }
        // Whoever rides or carries something can look at it as well.
        if k == K::KeyM {
            let fights = now
                .bout
                .as_ref()
                .is_some_and(|it| it.duel.on_guard() || it.duel.down());
            if fights {
                now.say("Not in a fight");
            } else if !menu::Chart::shows(now.parish.place) {
                now.say("You have no map of this country. The compass shows the way");
            } else {
                self.looks = true;
            }
            return Ok(true);
        }
        let sits = self.systems.horses.holds_up();
        let other = matches!(k, K::KeyI | K::KeyJ | K::KeyL | K::KeyT | K::KeyZ);
        if let Some(why) = sits.filter(|_| other) {
            now.say(why);
            return Ok(true);
        }
        for (_, system) in self.systems.all_mut() {
            if system.press(k, &mut now)? {
                return Ok(true);
            }
        }
        Ok(Self::takes(k))
    }

    /// All systems go on by one picture. Returns the lens for it.
    pub fn advance(
        &mut self,
        dt: f32,
        around: Around,
        frames: &mut Vec<Frame>,
    ) -> Result<scene::Camera> {
        if let Some(reason) = self.failed.take() {
            return Err(reason);
        }
        let answered = around.answered();
        let mut now = now!(self, around, dt);
        if self.lens.is_some() {
            now.lens = self.stood.unwrap_or(now.lens);
        }
        self.systems.watching.sits = self.systems.rest.keeps_him();
        let kept = self.systems.all().any(|(_, s)| s.keeps_him());
        self.systems.fight.kept = kept;
        self.systems.lying.kept = kept && !self.systems.lying.keeps_him();
        let riders = self.systems.horses.riders(&self.cast, now.floor);
        self.systems.folk.ridden(riders);
        for (_, system) in self.systems.all_mut() {
            system.advance(&mut now, frames)?;
        }
        self.ways.advance(&mut now);
        if let Some(bout) = now.bout.as_ref().filter(|_| self.systems.horses.up() > 0.) {
            self.systems.hands.astride(bout);
        }
        let brings = [
            self.systems.doom.brings(),
            self.systems.watching.brings(),
            self.systems.horses.calls_out(),
        ];
        for (who, place) in brings.into_iter().flatten() {
            self.systems.folk.bring(&who, place);
        }
        for (who, place) in self.systems.scenes.brings() {
            self.systems.folk.bring_if_free(&who, place);
        }
        for who in self.systems.horses.sends_away() {
            self.systems.folk.sends_away(who);
        }
        // Whoever is held has only that left to him, and whoever has his arms
        // full only what he can do with it.
        let bound = Bound::of(&now);
        let all = self.systems.all();
        let offers = (all.filter(|(_, s)| !s.waits(bound)))
            .flat_map(|(who, s)| s.offers(&now).into_iter().map(move |offer| (who, offer)))
            .collect::<Vec<_>>();
        let (view, mut lens, fights) = (now.view, now.lens, now.fights());
        if let Some(own) = self.lens {
            lens = own.camera(frames).context("nobody to look at")?;
            self.stood = Some(lens);
            self.sitter = own.sitter(frames);
        }
        if let Some(trace) = &mut self.trace {
            trace.take(&lens, frames);
        }
        let men: Vec<_> = frames.iter().map(|it| it.root).collect();
        self.sight.advance(dt, &lens, now.floor, &men);
        let duel = now.bout.as_ref().map(|bout| &bout.duel);
        let lies = duel.is_some_and(|duel| duel.down());
        let stays = duel.is_some_and(|duel| duel.helpless());
        // What he has in his hands can wait, but he can always get up, he gets
        // an answer when he has asked how long to wait, and so does whoever
        // asks him something.
        let asks = self.systems.hours.asks() || self.parish.asked.is_some();
        let wait = answered && !self.keeps_him() && !asks;
        self.before = choose(&view, offers.into_iter()).filter(|(_, offer)| {
            let feet = (offer.at - view.eye).truncate().length() < FEET;
            !self.systems.speech.is_on()
                && self.passage.is_none()
                && self.ways.trip.is_none()
                && !(wait && feet)
        });
        // Whatever X does on a seat, he can get up, and at his work he can let
        // go of it.
        let sits = self.systems.rest.keeps_him();
        let works = self.systems.labour.keeps_him()
            || self.systems.wood.holds_on()
            || self.systems.toil.holds_on();
        self.hint = (self.before.as_ref()).map_or("", |(_, Offer { line, .. })| {
            let up = if works {
                labour::OFF
            } else if sits && !line.ends_with("Get up") {
                rest::UP
            } else {
                ""
            };
            legend::kept(format!("X   {line}{up}"))
        });
        // What he has learnt can wait until he has lowered his guard.
        let quiet = self.cue.is_none() && !fights && !self.systems.speech.is_on();
        if let Some((skill, level)) = self.parish.grown.pop_if(|_| quiet) {
            let line = format!("{}: level {level}", skill.about().name);
            self.cue = Some((legend::kept(line), SAID));
        }
        let quiet = quiet && self.cue.is_none() && self.passage.is_none();
        let at = view.eye.truncate();
        if let Some(name) = self.streets.enters(at, dt, quiet) {
            self.cue = Some((legend::kept(name), SAID));
        }
        self.parish.fell = if self.is_dead() {
            Some(Fell::Dead)
        } else {
            stays.then_some(Fell::Struck)
        };
        if !lies && !self.keeps_him() {
            self.parish.stood = Some([view.eye, view.forward].map(Into::into));
        }
        if std::mem::take(&mut self.came) {
            // Some of them go by another clock from now on.
            frames.iter_mut().for_each(|it| it.again = true);
        }
        for (i, who) in self.systems.folk.names() {
            self.cast[i] = who;
        }
        if self.dawned && self.passage.is_none() && !fights {
            self.parish.dawns();
            self.dawned = false;
        }
        if self.passage.is_none() && !fights {
            self.unsaved = self.unsaved.map(|left| left - dt);
            if self.unsaved.is_some_and(|left| left <= 0.) {
                self.keep();
            }
        }
        if self.systems.horses.is_asleep() {
            self.sleeps_on_the_way();
        }
        if self.ways.trip.is_none()
            && let Some(id) = self.parish.story.begins.take()
            && let Some(next) = self.parish.begins_again(&self.kinds, &id)
        {
            let ends = self.cue.take().map_or("", |(line, _)| line);
            self.ways.goes_on_at(&id, ends, next);
        }
        if self.passage.is_none() && self.cue.is_none() {
            self.cue = self.trouble.take().map(|line| (line, SAID));
        }
        Ok(lens)
    }

    pub fn show(&mut self, pose: &mut Pose) {
        for (_, system) in self.systems.all() {
            system.show(&self.parish, &mut self.objects, pose);
        }
        self.systems.dress.look(pose);
        self.sight.show(pose);
        if self.systems.speech.is_filmed() {
            hours::Hours::keeps_colours(pose);
        }
        if let Some(face) = self.systems.speech.face() {
            self.systems.hours.favours(face, pose);
        }
        if let Some(him) = self.systems.pack.looks_at(pose)
            && !self.systems.hours.show_him(him, pose)
        {
            // The first picture of a page is for the eyes alone.
            self.wakes = LIGHT;
        }
        for (i, (name, at)) in self.review.iter().enumerate() {
            self.objects.put(name, ("review", i as u64), *at);
        }
        self.objects.show(pose);
    }

    /// What goes through the air here, and what has just come down.
    pub fn strikes(&mut self, ears: scene::Camera) -> (Swish, Option<Strike>) {
        let doom = self.systems.doom.heard(ears);
        let work = self.systems.labour.heard(ears);
        let fight = self.systems.fight.heard(ears);
        // One of them is louder.
        let loud = |it: &Swish| it.near * it.speed.powi(3);
        let all = [doom.0, work.0, fight.0].into_iter();
        let swish = all.max_by(|a, b| loud(a).total_cmp(&loud(b)));
        let watch = self.systems.watching.heard(ears);
        let wood = self.systems.wood.heard(ears);
        let swims = self.systems.swim.heard(ears);
        let hoof = self.systems.horses.heard(ears);
        let strike = doom.1.or(work.1).or(watch).or(fight.1).or(wood);
        let door = self.systems.doors.heard(ears);
        let strike = strike.or(swims).or(hoof).or(door);
        (swish.unwrap_or_default(), strike)
    }

    /// The flames that he hears from here.
    /// Who speaks now, if there is a recording of what he says.
    pub fn says(&self) -> Option<crate::sound::voice::Speaker> {
        self.systems.speech.says()
    }

    pub fn heard(&self, ears: scene::Camera) -> crate::sound::Flame {
        self.systems.torch.heard(ears, self.systems.labour.burns())
    }

    pub fn keeps_him(&self) -> bool {
        self.systems.all().any(|(_, s)| s.keeps_him())
    }

    /// The horse below him goes on by one picture, before he does. Returns
    /// where she has him then.
    pub fn rides(
        &mut self,
        dt: f32,
        reins: Reins,
        eye: Vec3,
        floor: &mut Footing,
    ) -> Option<Carried> {
        let Self {
            parish, systems, ..
        } = self;
        // She stands while they speak.
        let reins = if systems.speech.is_on() {
            // A cart goes on, but whoever speaks in a lock does so to the end.
            let at = eye.truncate();
            let near = Lock::out_of(parish.place).any(|it| it.left(at).is_some());
            Reins {
                way: None,
                fast: false,
                back: false,
                limit: if near { Some(0.) } else { reins.limit },
                ..reins
            }
        } else {
            reins
        };
        (systems.horses).rides(parish, (dt, reins), eye, floor)
    }

    /// How far up on a horse he is, from nothing to one.
    pub fn up(&self) -> f32 {
        self.systems.horses.up()
    }

    /// The rope that he has in his hand.
    pub fn tether(&self) -> Option<Tether> {
        self.systems.horses.tether()
    }

    /// He has something in both arms or on his shoulder, and walks slowly.
    pub fn is_laden(&self) -> bool {
        pack::full(&self.parish).is_some()
    }

    /// Where he goes by himself.
    pub fn way(&self) -> Option<Way> {
        let it = &self.systems;
        let own = it.law.way().or(it.torch.way());
        let own = own.or(it.rest.way()).or(it.labour.way()).or(it.toil.way());
        let own = own.or(it.favours.way());
        let own = own.or(it.wood.way()).or(it.watching.way());
        let own = own.or(it.herbs.way()).or(it.lying.way());
        own.or(it.horses.way()).or(it.speech.way())
    }

    /// They speak with each other, and the lens is on whoever speaks.
    pub fn speaks(&self) -> bool {
        self.systems.speech.is_on()
    }

    /// Whether this key means something while they speak.
    pub fn answers(&self, k: K) -> bool {
        self.speaks() && speech::Speech::answers(k)
    }

    /// The line that is spoken now, or what he could say, and which of it he
    /// has before him.
    pub fn spoken(&self) -> Option<(&'static str, u8)> {
        self.systems.speech.page()
    }

    /// The lens has gone to another place at once. Asks only once.
    pub fn cuts(&mut self) -> bool {
        self.systems.speech.cut()
    }

    /// How far his body is from where he would stand. The lens goes with it.
    pub fn aside(&self) -> Vec3 {
        let it = &self.systems;
        let work = it.labour.aside() + it.wood.aside() + it.herbs.aside();
        let work = work + it.lying.aside() + it.toil.aside() + it.favours.aside();
        it.rest.aside() + work + it.doom.aside() + it.horses.aside()
    }

    /// What waits for him, as the compass shows it to somebody who is here.
    pub fn signs(&self, eye: Vec3) -> Vec<Sign> {
        let here = eye.truncate();
        let all = self.parish.signs(here);
        // Only what neighbours ask for has to look for a letter.
        let looks = |(goal, _): &(parish::goals::Goal, Vec2)| {
            goal.stage.as_ref().is_some_and(|it| it.letter.is_none())
        };
        let letters = (all.iter().any(looks)).then(|| self.parish.letters());
        let letters = letters.unwrap_or_default();
        let all = all.into_iter();
        all.map(|(goal, at)| {
            let way = at - here;
            Sign {
                seal: self.parish.seal(&goal, &letters),
                bearing: way.x.atan2(way.y).to_degrees().rem_euclid(360.),
                name: goal.name,
            }
        })
        .collect()
    }

    /// The map that he has asked for, once, with himself and what waits for
    /// him on it.
    fn chart(&mut self, view: scene::Camera) -> Option<menu::Chart> {
        std::mem::take(&mut self.looks).then(|| {
            let it = &self.parish;
            let him = (it.place, view.eye.truncate(), view.forward.truncate());
            let named = |(seal, place, at, name)| (seal, place, at, crate::legend::kept(name));
            menu::Chart::new(him, it.all_there().into_iter().map(named))
        })
    }

    /// What X does now, for the foot of the picture.
    pub fn hint(&self) -> &'static str {
        self.hint
    }

    pub fn dot(&self, eye: Vec3, last: Option<(Vec3, f32)>, dt: f32) -> Option<(Vec3, f32)> {
        if self.systems.rest.keeps_him() || self.lens.is_some() || self.dark() > 0. {
            return None;
        }
        let step = dt / 0.15;
        if let Some((who, offer)) = self.before {
            // An action he can do facing any way is put at his feet or
            // within two centimetres of his eyes.
            let at = offer.at;
            let (_, system) = self.systems.all().find(|(i, _)| *i == who)?;
            if at.truncate() == eye.truncate()
                || at.distance(eye) < 0.03
                || !system.has_target(offer.id)
            {
                return None;
            }
            let share = last.map_or(0., |(_, share)| share);
            return Some((at, (share + step).min(1.)));
        }
        let (at, share) = last?;
        (share > step).then_some((at, share - step))
    }

    /// Something that has just been said, once.
    pub fn cue(&mut self) -> Option<(&'static str, f32)> {
        self.cue.take()
    }

    /// The day goes on to this hour while nobody looks.
    pub fn go_on_to(&mut self, hour: f64) {
        self.pass_unseen(hour, false);
    }

    fn pass_unseen(&mut self, hour: f64, asleep: bool) {
        let seconds = self.parish.now.next(hour).since(self.parish.now);
        self.parish.pass(seconds, asleep);
        torch::burn_down(&mut self.parish, seconds, &self.kinds);
    }

    /// They have him, or they find him where he lies because he has killed
    /// somebody. Nobody carries him home then.
    pub fn is_taken(&mut self) -> bool {
        let hunted = self.parish.is_hunted();
        if hunted {
            self.systems.law.finds_him();
        }
        hunted || self.parish.led.is_some()
    }

    /// They call on him to give up, whether he fights or not.
    pub fn is_called(&self) -> bool {
        let called = |it: &parish::Asked| it.wants == parish::Wants::Yield;
        self.parish.asked.as_ref().is_some_and(called)
    }

    /// He was struck down. Somebody has carried him home, or to the inn if it
    /// was in York, and he wakes in the morning.
    pub fn carried_home(&mut self) {
        self.pass_unseen(MORNING, true);
        // Whoever is badly hurt cannot get up yet.
        while self.parish.keeps_his_bed() {
            self.pass_unseen(MORNING, true);
        }
        self.parish.man.drawn = false;
        self.parish.fight = Default::default();
        self.parish.fell = None;
        self.parish.stood = match self.parish.place {
            // Nobody carries him all the way to the village from there.
            Place::York => self
                .parish
                .spot_of(INN)
                .map(|[at, to]| [at.extend(0.), (to - at).extend(0.)].map(Into::into)),
            _ => None,
        };
        (self.parish.mounted, self.parish.paid) = (None, None);
        self.passage = None;
        self.wakes = FIRST;
    }

    /// He has lost his head or drowned, or those who were after him have killed
    /// him, and there is no way on from here.
    pub fn is_dead(&self) -> bool {
        self.systems.doom.is_dead() || self.systems.law.is_slain() || self.ends_here()
    }

    /// He has drowned, or somebody is dead without whom there is no story. He
    /// need not lie on the ground for that.
    pub fn ends_here(&self) -> bool {
        self.has_drowned() || self.systems.scenes.lost().is_some()
    }

    /// He goes on where he stood last, and not at the beginning of the place.
    pub fn is_away(&self) -> bool {
        self.parish.stood.is_some()
    }

    /// What is left to him who lies on the ground.
    pub fn fallen(&self) -> &'static str {
        if self.parish.led.is_some() {
            return "";
        }
        if !self.is_dead() {
            return if self.parish.is_hunted() {
                "You fell     /     R   Let them find you"
            } else {
                match self.parish.place {
                    Place::Wharram => "You fell     /     R   Wake up at home",
                    Place::York => "You fell     /     R   Wake up in the inn",
                    Place::Way => "You fell     /     R   Wake up beside the road",
                    Place::Urquhart => "You fell     /     R   Wake up by the gate",
                    _ => "You fell     /     R   Wake up on the road",
                }
            };
        }
        if self.dark() < 1. {
            return "";
        }
        let morning = self.parish.morning.as_ref();
        let day = morning.map_or_else(String::new, |it| it.now.day_name());
        let why = self.systems.scenes.lost().unwrap_or("You are dead");
        legend::kept(format!("{why}     /     R   Go back to {day}"))
    }

    /// Nothing of it has happened yet. It is the last morning again.
    pub fn goes_back(&mut self) {
        let morning = self.parish.morning.as_ref();
        if let Some(there) = morning.map(|it| it.place)
            && there != self.systems.place
            && self.ways.open.contains(&there)
        {
            let mut parish = self.parish.clone();
            parish.goes_back();
            self.ways.wake(parish);
            return;
        }
        self.parish.goes_back();
        self.parish.arrives(self.systems.place);
        (self.before, self.cue, self.passage, self.moved) = Default::default();
        (self.passed, self.dawned, self.wakes) = (0., false, FIRST);
        // Nobody has cried out about any of it.
        self.systems.law.anew();
        self.systems.herbs.forget();
        self.systems.horses.forget();
        self.systems.watching.anew();
        self.systems.swim.forget();
        self.systems.scenes.forget();
    }

    /// Nothing that happens from now on is written to the file.
    pub fn keep_file(&mut self) {
        self.file = None;
    }

    pub fn save(&self) -> Result<()> {
        let parish = self.ways.wakes().unwrap_or(&self.parish);
        (self.file.as_deref()).map_or(Ok(()), |path| parish.save(path))
    }

    /// Saves it while the game goes on. If that does not work he hears of it,
    /// and after a while it is tried again.
    pub fn keep(&mut self) {
        let before = self.unsaved.take().is_some();
        if let Err(reason) = self.save() {
            eprintln!("The village was not saved: {reason:#}");
            self.unsaved = Some(TRIES);
            self.trouble = Some("The game could not be saved. It will be tried again soon");
        } else if before {
            self.trouble = Some("The game is saved again");
        }
    }
}

impl Live {
    /// He is where they have led him.
    pub(super) fn go_where_led(&mut self) {
        let living = self.living.as_mut().zip(self.footing.as_ref());
        if let Some(place) = living.and_then(|(living, floor)| living.moved(floor)) {
            self.visit(place);
        }
    }

    /// Keys that belong to the living village. True if it was one of them.
    pub(super) fn press_living(&mut self, k: K) -> bool {
        let Some(living) = &mut self.living else {
            return false;
        };
        // He goes where he has to on his own feet.
        let elsewhere = !living.answers(k) && self.visits.at(k).is_some();
        if elsewhere || matches!(k, K::KeyC | K::KeyP | K::KeyR | K::F8) {
            return true;
        }
        let Some(floor) = self.footing.as_mut().filter(|_| self.grounded) else {
            return false;
        };
        let around = Around {
            floor,
            bout: self.bout.as_deref_mut(),
            errand: self.errand.as_mut(),
            gate: self.gate.as_mut(),
            view: self.renderer.camera,
            lens: self.renderer.camera,
            weather: self.playback.conditions(),
        };
        let done = living.press(k, around);
        let page = living.wants_page().map(menu::Page::Pack);
        let page = page.or(living.chart(self.renderer.camera).map(menu::Page::Map));
        if done {
            self.playback.follow = false;
            self.input.clear_pending();
        }
        if let Some(page) = page {
            self.show_page(page);
        }
        done
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn offer(at: [f32; 3], reach: f32, id: usize) -> (usize, Offer) {
        let line = "Do it";
        let at = Vec3::from(at);
        (
            0,
            Offer {
                at,
                reach,
                line,
                id,
            },
        )
    }

    fn shirt() -> [String; 2] {
        ["short-linen", "linen-shirt"].map(str::to_owned)
    }

    #[test]
    fn the_menu_names_every_key_that_means_something_here() {
        use K::*;
        let letters = [
            KeyA, KeyB, KeyC, KeyD, KeyE, KeyF, KeyG, KeyH, KeyI, KeyJ, KeyK, KeyL, KeyM, KeyN,
            KeyO, KeyP, KeyQ, KeyR, KeyS, KeyT, KeyU, KeyV, KeyW, KeyX, KeyY, KeyZ,
        ];
        for k in letters {
            let name = format!("{k:?}");
            let letter = name.trim_start_matches("Key");
            assert!(
                !Living::takes(k) || crate::menu::named(letter),
                "{letter} is missing on the page of keys in src/menu/keys.rs"
            );
        }
        assert!(crate::menu::named("X") && !crate::menu::named("Y"));
    }

    #[test]
    fn the_dot_fades_at_the_chosen_thing_and_never_marks_his_own_position() {
        let mut it = Living::new(vec![], &shirt(), None).unwrap();
        let eye = Vec3::Z * 1.6;
        let mut at = Vec3::Y;
        it.before = Some(offer(at.to_array(), 2., 0));
        it.wakes = FIRST;
        assert_eq!(it.dot(eye, None, 0.15), None);
        it.sees(None, FIRST);
        let half = it.dot(eye, None, 0.075);
        assert_eq!(half, Some((at, 0.5)));
        at.x += 0.1;
        it.before = Some(offer(at.to_array(), 2., 0));
        let full = it.dot(eye, half, 0.075);
        assert_eq!(full, Some((at, 1.)));
        it.lens = Some(review::Lens::Place {
            eye: eye.to_array(),
            to: at.to_array(),
            fov: 60.,
        });
        assert_eq!(it.dot(eye, full, 0.01), None);
        it.lens = None;
        it.before = None;
        let fading = it.dot(eye, full, 0.075);
        assert_eq!(fading, Some((at, 0.5)));
        assert_eq!(it.dot(eye, fading, 0.075), None);
        for place in [eye, eye + Vec3::Y * 0.02, Vec3::ZERO] {
            it.before = Some(offer(place.to_array(), 1., 0));
            assert_eq!(it.dot(eye, full, 0.01), None);
        }
    }

    #[test]
    fn x_means_what_is_near_and_before_him() {
        let eye = Vec3::new(0., 0., 1.6);
        let view = scene::Camera::new(eye, Vec3::new(0., 5., 0.6), 60.).unwrap();
        let pick = |offers: &[(usize, Offer)]| {
            choose(&view, offers.iter().copied()).map(|(_, offer)| offer.id)
        };
        assert_eq!(pick(&[]), None);
        // One behind him, one too far away, one to the side of another.
        let behind = offer([0., -0.8, 0.5], 1.5, 1);
        let far = offer([0., 3., 0.5], 1.5, 2);
        let side = offer([0.8, 0.9, 0.5], 1.5, 3);
        let front = offer([0.1, 1.2, 0.5], 1.5, 4);
        let feet = offer([0.05, -0.1, 0.], 1., 5);
        assert_eq!(pick(&[behind, far]), None);
        assert_eq!(pick(&[behind, side]), Some(3));
        assert_eq!(pick(&[behind, side, far, front]), Some(4));
        assert_eq!(pick(&[feet]), Some(5));
    }

    #[test]
    fn the_first_picture_comes_out_of_the_dark() {
        for hz in [30., 60., 144.] {
            let mut it = Living::new(vec![], &shirt(), None).unwrap();
            it.wakes = FIRST;
            let mut dark = vec![];
            for _ in 0..(FIRST * hz) as usize + 1 {
                it.sees(None, 1. / hz);
                assert_eq!(it.systems.hours.look.black, it.dark() >= 1.);
                dark.push(it.dark());
            }
            // The card has seen at least two pictures by then.
            assert!(dark[2] == 1. && dark.is_sorted_by(|a, b| a >= b));
            assert_eq!(dark.last(), Some(&0.));
        }
    }

    #[test]
    fn an_hour_in_the_dark_goes_by_once_at_any_rate() {
        for hz in [20., 60., 165.] {
            let mut it = Living::new(vec!["william".into()], &shirt(), None).unwrap();
            let start = it.parish.now;
            for _ in 0..(60. * hz) as usize {
                assert_eq!(it.pass(1. / hz), 1. / hz);
            }
            // One minute is a quarter of an hour.
            assert!((it.parish.now.since(start) - 900.).abs() < 1.);
            it.passage = Some(Passage {
                seconds: 3600.,
                asleep: false,
                days: false,
                reads: 0.,
                age: 0.,
                line: "",
            });
            let (mut dark, mut jumps, mut shown, mut lines) = (0., 0, 0., 0);
            for _ in 0..(10. * hz) as usize {
                let left = it.pass(1. / hz);
                assert_eq!(left == 0., it.dark() >= 1.);
                jumps += usize::from(it.jumped());
                dark = it.dark().max(dark);
                shown += left;
                lines += usize::from(it.line().is_some_and(|(_, alpha)| alpha >= 1.));
            }
            assert_eq!((dark, jumps, it.dark(), it.still()), (1., 1, 0., false));
            // The line can be read, and the world stands still behind it.
            assert!(
                lines as f32 / hz > 0.9 && (shown - 7.8).abs() < 0.2,
                "{shown}"
            );
            let gone = it.parish.now.since(start) - 900. - 3600.;
            assert!((gone - 15. * f64::from(shown)).abs() < 1.);
            assert!(it.hint().is_empty() && !it.keeps_him());
        }
    }

    #[test]
    fn he_goes_on_where_he_stood() {
        let folder = std::env::temp_dir().join(format!("englandrpg-stood-{}", std::process::id()));
        let file = Some(folder.join("start.json"));
        let mut floor = Footing::level([Vec2::splat(-9.), Vec2::splat(9.)], Vec2::ZERO).unwrap();
        let view = chase::control(floor.step(Vec3::new(3., -2., 0.), Vec3::ZERO), Vec3::Y);
        let mut first = Living::new(vec!["william".into()], &shirt(), file.clone()).unwrap();
        assert_eq!(first.stands(&floor), work::Work::home(&floor));
        let around = Around {
            floor: &mut floor,
            bout: None,
            errand: None,
            gate: None,
            view,
            lens: view,
            weather: Default::default(),
        };
        let walk = crate::people::tests::level(0.);
        first
            .advance(0., around, &mut vec![walk.sample(0.)])
            .unwrap();
        first.save().unwrap();
        let mut again = Living::new(vec![], &shirt(), file.clone()).unwrap();
        let there = again.stands(&floor);
        assert!(there.eye.distance(view.eye) < 1e-4 && there.forward.dot(view.forward) > 0.9999);
        // Whoever only looks at it changes nothing in the file.
        again.keep_file();
        again.go_on_to(12.);
        again.save().unwrap();
        let kept = Living::new(vec![], &shirt(), file).unwrap();
        assert_eq!(kept.parish, first.parish);
        fs::remove_dir_all(&folder).unwrap();
    }

    #[test]
    fn in_york_he_begins_at_the_gate_and_the_village_rests() {
        let floor = Footing::level([Vec2::splat(-9.), Vec2::splat(9.)], Vec2::ZERO).unwrap();
        let mut it = Living::new(vec!["william".into()], &shirt(), None).unwrap();
        let numbers =
            |it: &mut Living| -> Vec<usize> { it.systems.all_mut().map(|(who, _)| who).collect() };
        // Everything works in the village.
        let all = numbers(&mut it);
        assert!(all.iter().copied().eq(0..all.len()));
        assert_eq!(it.systems.all().count(), all.len());
        let gate = chase::control(floor.step(Vec3::new(3., -2., 0.), Vec3::ZERO), Vec3::Y);
        it.start = Some(gate);
        assert_eq!(it.stands(&floor), work::Work::home(&floor));
        it.systems.place = Place::York;
        it.parish.arrives(Place::York);
        assert_eq!(it.stands(&floor), gate);
        // Each keeps its number, by which an offer finds it again.
        let york = numbers(&mut it);
        it.systems.place = Place::Way;
        let way = numbers(&mut it);
        assert!(way.len() < york.len() && york.len() < all.len());
        assert!(way.iter().all(|it| york.contains(it)));
        let [porter, smith] = [Place::York, Place::Wharram].map(|place| {
            it.systems.place = place;
            it.truce(&floor).eye.truncate()
        });
        assert!(porter == PORTER[0] && smith == work::SMITH);
    }

    #[test]
    fn nothing_begins_in_the_place_of_a_game_that_cannot_be_read() {
        let folder = std::env::temp_dir().join(format!("englandrpg-living-{}", std::process::id()));
        fs::create_dir_all(&folder).unwrap();
        let file = folder.join("parish.json");
        fs::write(&file, "{}").unwrap();
        let reason = Living::new(vec![], &shirt(), Some(file.clone())).err();
        assert!(format!("{:#}", reason.unwrap()).contains("parish.json cannot be read"));
        assert_eq!(fs::read(&file).unwrap(), b"{}");
        assert_eq!(fs::read_dir(&folder).unwrap().count(), 1);
        fs::remove_file(&file).unwrap();
        let first = Living::new(vec![], &shirt(), Some(file.clone())).unwrap();
        first.save().unwrap();
        let mut again = Living::new(vec![], &shirt(), Some(file)).unwrap();
        assert_eq!(again.parish, first.parish);
        again.carried_home();
        assert_eq!(again.parish.now.hour(), MORNING);
        assert_ne!(again.parish, first.parish);
        assert!(Living::new(vec![], &shirt(), None).unwrap().save().is_ok());
        fs::remove_dir_all(&folder).unwrap();
    }

    #[test]
    fn a_game_that_is_not_saved_goes_on_and_is_saved_later() {
        let folder =
            std::env::temp_dir().join(format!("englandrpg-unsaved-{}", std::process::id()));
        fs::create_dir_all(&folder).unwrap();
        let file = folder.join("001.json");
        let mut floor = Footing::level([Vec2::splat(-9.), Vec2::splat(9.)], Vec2::ZERO).unwrap();
        let view = work::Work::home(&floor);
        let mut it = Living::new(vec!["william".into()], &shirt(), Some(file.clone())).unwrap();
        let walk = crate::people::tests::level(0.);
        let mut goes_on = |it: &mut Living, seconds: f32| {
            let mut said = vec![];
            for _ in 0..(2. * seconds) as usize {
                let around = Around {
                    floor: &mut floor,
                    bout: None,
                    errand: None,
                    gate: None,
                    view,
                    lens: view,
                    weather: Default::default(),
                };
                let mut frames = vec![walk.sample(0.)];
                it.advance(0.5, around, &mut frames).unwrap();
                said.extend(it.cue().map(|(line, _)| line));
            }
            said
        };
        // A folder lies where the new file would be written.
        let blocks = file.with_extension("new");
        fs::create_dir(&blocks).unwrap();
        it.keep();
        let fails = "The game could not be saved. It will be tried again soon";
        assert_eq!(goes_on(&mut it, 50.), [fails]);
        assert_eq!(goes_on(&mut it, 20.), [fails]);
        assert!(!file.exists());
        fs::remove_dir(&blocks).unwrap();
        assert_eq!(goes_on(&mut it, 60.), ["The game is saved again"]);
        assert!(file.exists() && goes_on(&mut it, 120.).is_empty());
        // Whoever saves again without trouble hears nothing.
        it.keep();
        assert!(goes_on(&mut it, 2.).is_empty());
        fs::remove_dir_all(&folder).unwrap();
    }
}
