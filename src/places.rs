//! The other places of the game that a road leads to, each with its scene and
//! the people who live there, as the start names them (`--place`). Somebody who
//! travels goes on with the same options, turned to the place where he comes.
use crate::{
    Options,
    parish::{Cast, Horse, JOURNEY, Kinds, Moment, Parish, Place, Role, route::ROUTES},
};
use anyhow::{Context, Result, ensure};
use std::path::{Path, PathBuf};

/// What has to be read for a place.
#[derive(Clone, Debug, PartialEq)]
pub struct Site {
    pub place: Place,
    pub scene: PathBuf,
    pub plantings: Option<PathBuf>,
    pub cast: PathBuf,
    /// The same place without its leaves, for the months in which it has none.
    pub winter: Option<PathBuf>,
}

/// The plantings lie beside the scene, if it has any.
fn plantings(scene: &Path) -> Option<PathBuf> {
    let plants = scene.with_extension("plants.json");
    plants.is_file().then_some(plants)
}

/// From the first of November until the end of March the birches are bare.
fn is_winter(now: Moment) -> bool {
    !(4..11).contains(&now.date().month)
}

impl Site {
    pub fn new(place: &str, scene: PathBuf, cast: PathBuf) -> Result<Self> {
        Ok(Self {
            place: Place::of(place).with_context(|| format!("no place is called {place}"))?,
            plantings: plantings(&scene),
            scene,
            cast,
            winter: None,
        })
    }

    /// Everything that it takes is there, and here are its people.
    fn opens(&self) -> Result<Cast> {
        let cast = Cast::read(&self.cast)?;
        let scenes = [&self.scene].into_iter().chain(&self.winter);
        let scene = scenes.flat_map(|it| [it.clone(), it.with_extension("bin")]);
        let bodies = cast.men.iter().map(|it| it.body.clone());
        for file in scene.chain(self.plantings.clone()).chain(bodies) {
            ensure!(file.is_file(), "{} is missing", file.display());
        }
        Ok(cast)
    }
}

impl Options {
    /// The people of the scene that is read now.
    pub fn lives(&mut self, cast: Cast) {
        let mut men = cast.men.iter().map(|m| m.body.clone());
        (self.resident, self.opponent) = (men.next(), men.next());
        self.neighbours = men.collect();
        self.cast = Some(cast);
    }

    /// The place that this start shows, if there are others.
    pub fn here(&self) -> Place {
        let listed = |place: &Place| self.places.iter().any(|it| it.place == *place);
        let mut all = Place::ALL.into_iter();
        all.find(|place| !listed(place)).unwrap_or_default()
    }

    /// The places that he can come to from here.
    pub fn reaches(&self) -> Vec<Place> {
        self.places.iter().map(|it| it.place).collect()
    }

    /// Whether everything is there that he needs in that place.
    pub fn opens(&self, place: Place) -> Result<()> {
        self.site(place)?.opens().map(drop)
    }

    fn site(&self, place: Place) -> Result<&Site> {
        let site = self.places.iter().find(|it| it.place == place);
        site.with_context(|| format!("no --place names {}", place.name()))
    }

    /// From now on these are the options for that place, and this one is among
    /// the others. The horses that are there come from the cast that has them.
    pub fn goes_to(&mut self, place: Place, parish: &Parish) -> Result<()> {
        self.turns_to(place, parish.now)?;
        let cast = self.cast.as_mut().context("nobody lives here")?;
        if place != Place::Wharram {
            let theirs = |who: &str| Horse::of(who).is_some_and(Horse::is_on_the_road);
            // A carrier can come with any of his.
            let drawn = |who: &str| ROUTES.iter().any(|it| it.takes(who, place));
            let there = |who: &str| theirs(who) || drawn(who) || parish.is_there(who, place);
            cast.beasts.retain(|it| there(&it.who));
        }
        Ok(())
    }

    /// Whoever drives through this place has the same body there as in the
    /// others, and the same horses, whichever cast names them.
    fn brings_carriers(&self, cast: &mut Cast, place: Place, old: &Cast) {
        let mut others = vec![];
        for route in ROUTES.iter().filter(|it| it.goes_through(place)) {
            if others.is_empty() {
                let sites = self
                    .places
                    .iter()
                    .filter_map(|it| Cast::read(&it.cast).ok());
                others = std::iter::once(old.clone()).chain(sites).collect();
            }
            let named = |all: &[Role], who: &str| all.iter().find(|it| it.who == who).cloned();
            if named(&cast.men, &route.driver).is_none() {
                let mut all = others.iter();
                cast.men
                    .extend(all.find_map(|it| named(&it.men, &route.driver)));
            }
            for horse in route.horses() {
                if named(&cast.beasts, horse).is_none() {
                    let mut all = others.iter();
                    cast.beasts
                        .extend(all.find_map(|it| named(&it.beasts, horse)));
                }
            }
        }
    }

    /// The same with all horses. He can still come with any of them.
    pub fn turns_to(&mut self, place: Place, now: Moment) -> Result<()> {
        let mut cast = self.site(place)?.opens()?;
        let old = self.cast.as_ref().context("nobody lives here")?;
        // Nobody takes a horse along on the journey to the north, and those of
        // the people there stay with them.
        let alone = JOURNEY.is_only_seen(place) || JOURNEY.is_only_seen(self.here());
        let theirs = |who: &str| Horse::of(who).is_some_and(Horse::is_on_the_road);
        let along = old.beasts.iter().filter(|it| !alone && !theirs(&it.who));
        for beast in along {
            if cast.beasts.iter().all(|it| it.who != beast.who) {
                cast.beasts.push(beast.clone());
            }
        }
        self.brings_carriers(&mut cast, place, old);
        let here = self.here();
        let at = self.places.iter().position(|it| it.place == place);
        let site = self.places.remove(at.context("a place")?);
        let seasons = site.winter.map(|winter| [site.scene.clone(), winter]);
        let old = std::mem::replace(&mut self.path, site.scene);
        let plantings = std::mem::replace(&mut self.plantings, site.plantings);
        let [scene, winter] = match std::mem::replace(&mut self.seasons, seasons) {
            Some([summer, winter]) => [Some(summer), Some(winter)],
            None => [Some(old), None],
        };
        self.places.push(Site {
            place: here,
            scene: scene.context("a scene")?,
            plantings,
            cast: (self.cast_file.replace(site.cast)).context("a cast has a file")?,
            winter,
        });
        self.goes_by_season(now);
        self.lives(cast);
        self.hour = None;
        Ok(())
    }

    /// This place has the scene of that time of the year, if it has two.
    fn goes_by_season(&mut self, now: Moment) {
        if let Some(seasons) = &self.seasons {
            self.path = seasons[usize::from(is_winter(now))].clone();
            self.plantings = plantings(&self.path);
        }
    }

    /// The same place in winter, for this start or for one of the others.
    pub fn has_winter(&mut self, place: &str, scene: PathBuf) -> Result<()> {
        let place = Place::of(place).with_context(|| format!("no place is called {place}"))?;
        match self.places.iter_mut().find(|it| it.place == place) {
            Some(site) => site.winter = Some(scene),
            None => {
                ensure!(place == self.here(), "no --place names {}", place.name());
                self.seasons = Some([self.path.clone(), scene]);
            }
        }
        Ok(())
    }

    /// Whoever has saved his game in another place goes on there. `file` is
    /// where it lies.
    pub fn go_on_where_saved(&mut self) -> Result<()> {
        if self.places.is_empty() && self.seasons.is_none() {
            return Ok(());
        }
        if let Some(old) = self.cast.clone() {
            let mut cast = old.clone();
            self.brings_carriers(&mut cast, self.here(), &old);
            self.lives(cast);
        }
        let Some(file) = crate::viewer::saved_in(self) else {
            return Ok(());
        };
        // What is wrong with a file he hears where it is read for the game.
        let Ok(Some(parish)) = Kinds::read().and_then(|kinds| Parish::load(&file, &kinds)) else {
            return Ok(());
        };
        let there = parish.goes_on_in();
        if there == self.here() {
            self.goes_by_season(parish.now);
        }
        if there == self.here() || !self.reaches().contains(&there) {
            return Ok(());
        }
        let hour = self.hour;
        let what = || format!("You are in {}, and it cannot be shown", there.name());
        self.goes_to(there, &parish).with_context(what)?;
        self.hour = hour;
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::Road;
    use std::fs;

    fn cast(folder: &Path, name: &str, men: &[&str], beasts: &[&str]) {
        let all = |names: &[&str], file: &str| {
            let role = |who: &&str| {
                fs::write(folder.join(format!("{who}-{file}")), "{}").unwrap();
                serde_json::json!({ "who": who, "body": format!("{who}-{file}") })
            };
            names.iter().map(role).collect::<Vec<_>>()
        };
        let text = serde_json::json!({
            "version": 1, "men": all(men, "man.json"), "beasts": all(beasts, "horse.json"),
        });
        fs::write(folder.join(format!("{name}-cast.json")), text.to_string()).unwrap();
        for end in ["json", "bin"] {
            fs::write(folder.join(format!("{name}.{end}")), "").unwrap();
        }
    }

    #[test]
    fn whoever_takes_him_along_is_known_in_every_place_on_her_road() {
        let name = format!("englandrpg-carriers-{}", std::process::id());
        let folder = std::env::temp_dir().join(name);
        fs::create_dir_all(&folder).unwrap();
        // Only one of the casts has her, and her ponies.
        cast(
            &folder,
            "tay",
            &["william", "road-boy", "bethoc"],
            &["bethocs", "garron"],
        );
        cast(&folder, "mounth", &["william", "road-hutman"], &["brown"]);
        cast(&folder, "vale", &["william", "road-forester"], &["brown"]);
        cast(&folder, "village", &["william", "nicholas"], &["brown"]);
        let at = |name: &str| folder.join(name).display().to_string();
        let mut start = vec![at("village.json"), "--view".into(), "--live".into()];
        start.push(at("village-cast.json"));
        for it in ["tay", "mounth", "vale"] {
            start.extend(["--place".into(), it.into(), at(&format!("{it}.json"))]);
            start.push(at(&format!("{it}-cast.json")));
        }
        let parish = Parish::begin(&Kinds::read().unwrap(), &[]);
        // She does not come as far south as the Vale.
        for (place, wish) in [
            (Place::Tay, true),
            (Place::Mounth, true),
            (Place::Vale, false),
        ] {
            let mut o = Options::parse(start.iter().cloned()).unwrap();
            o.goes_to(place, &parish).unwrap();
            let cast = o.cast.unwrap();
            let has = |all: &[Role], who: &str| all.iter().any(|it| it.who == who);
            assert_eq!(has(&cast.men, "bethoc"), wish, "{place:?}");
            for pony in ["bethocs", "garron"] {
                assert_eq!(has(&cast.beasts, pony), wish, "{place:?}");
            }
        }
        fs::remove_dir_all(&folder).unwrap();
    }

    #[test]
    fn a_start_goes_on_in_york_and_back_again() {
        let folder = std::env::temp_dir().join(format!("englandrpg-places-{}", std::process::id()));
        fs::create_dir_all(&folder).unwrap();
        let village = ["william", "nicholas", "alan"];
        cast(&folder, "village", &village, &["bay", "brown"]);
        cast(&folder, "york", &["william", "john-carter"], &[]);
        fs::write(folder.join("york.plants.json"), "").unwrap();
        let at = |name: &str| folder.join(name);
        let parse = |tail: &[String]| {
            let [scene, cast] = ["village.json", "village-cast.json"].map(&at);
            let live = format!("{} --view --live {}", scene.display(), cast.display());
            let live = live.split(' ').map(str::to_owned);
            Options::parse(live.chain(tail.iter().cloned()))
        };
        let york = ["--place".to_owned(), "york".to_owned()]
            .into_iter()
            .chain(["york.json", "york-cast.json"].map(|it| at(it).display().to_string()));
        let york: Vec<String> = york.collect();
        let mut o = parse(&york).unwrap();
        assert_eq!((o.here(), o.reaches()), (Place::Wharram, vec![Place::York]));
        assert!(parse(&[york.clone(), york.clone()].concat()).is_err());
        let mut unknown = york.clone();
        unknown[1] = "london".into();
        assert!(parse(&unknown).is_err());
        assert!(parse(&[]).unwrap().reaches().is_empty());

        // He rides there on the brown mare, and she is there with the one that
        // draws the cart.
        let kinds = Kinds::read().unwrap();
        let mut parish = Parish::begin(&kinds, &[]);
        let brown = crate::parish::Horse::of("brown").unwrap();
        parish.leaves(brown, [glam::Vec2::ZERO, glam::Vec2::X], None, true);
        parish.mounted = Some("brown".into());
        parish.travels(Road::between(Place::Wharram, Place::York).unwrap());
        o.opens(Place::York).unwrap();
        o.goes_to(Place::York, &parish).unwrap();
        assert_eq!((o.here(), o.reaches()), (Place::York, vec![Place::Wharram]));
        assert!(o.path == at("york.json") && o.plantings == Some(at("york.plants.json")));
        assert_eq!(o.opponent, Some(at("john-carter-man.json")));
        let beasts = |o: &Options| -> Vec<String> {
            let cast = o.cast.as_ref().unwrap();
            cast.beasts.iter().map(|it| it.who.clone()).collect()
        };
        assert!(o.neighbours.is_empty() && beasts(&o) == ["bay", "brown"]);
        parish.travels(Road::between(Place::York, Place::Wharram).unwrap());
        o.goes_to(Place::Wharram, &parish).unwrap();
        assert!(o.path == at("village.json") && o.plantings.is_none());
        // Whoever drives the cart is known at both ends of his road.
        assert_eq!(
            o.neighbours,
            ["alan", "john-carter"].map(|who| at(&format!("{who}-man.json")))
        );
        assert_eq!(beasts(&o), ["bay", "brown"]);

        // From November to March York has another scene, if there is one.
        for end in ["json", "bin"] {
            fs::write(folder.join(format!("bare.{end}")), "").unwrap();
        }
        let bare = ["--winter".to_owned(), "york".to_owned()];
        let bare = [&bare[..], &[at("bare.json").display().to_string()]].concat();
        let mut o = parse(&[&york[..], &bare[..]].concat()).unwrap();
        let month = |month| crate::parish::Date {
            year: 1369,
            month,
            day: 1,
        };
        for (now, scene) in [(10, "york"), (11, "bare"), (3, "bare"), (4, "york")] {
            parish.now = Moment::at(month(now), 12.);
            o.goes_to(Place::York, &parish).unwrap();
            assert_eq!(o.path, at(&format!("{scene}.json")));
            o.goes_to(Place::Wharram, &parish).unwrap();
            assert_eq!(o.path, at("village.json"));
        }
        parish.now = Moment::at(month(9), 12.);
        assert!(parse(&bare).is_err());

        // A game that was saved in York goes on there.
        parish.travels(Road::between(Place::Wharram, Place::York).unwrap());
        let file = at("parish.json");
        parish.save(&file).unwrap();
        let state = ["--live-state".to_owned(), file.display().to_string()];
        let mut o = parse(&[&york[..], &state[..]].concat()).unwrap();
        o.go_on_where_saved().unwrap();
        assert!(o.here() == Place::York && beasts(&o) == ["bay", "brown"]);
        // Without that place it goes on in the village.
        let mut o = parse(&state).unwrap();
        o.go_on_where_saved().unwrap();
        assert_eq!(o.path, at("village.json"));
        // Something of it is missing.
        fs::remove_file(at("york.bin")).unwrap();
        let mut o = parse(&[&york[..], &state[..]].concat()).unwrap();
        assert!(o.opens(Place::York).is_err());
        let reason = format!("{:#}", o.go_on_where_saved().unwrap_err());
        assert!(
            reason.contains("You are in York") && reason.contains("york.bin"),
            "{reason}"
        );
        assert_eq!(o.path, at("village.json"));
        fs::remove_dir_all(&folder).unwrap();
    }
}
