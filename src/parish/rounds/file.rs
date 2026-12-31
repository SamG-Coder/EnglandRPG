use super::*;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Map {
    #[serde(rename = "about")]
    _about: String,
    lanes: Vec<Lane>,
    #[serde(default)]
    houses: Vec<House>,
    places: Vec<Spot>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Lane {
    name: String,
    points: Vec<[f32; 2]>,
}

/// One that stands has spots of its own at the beds, at the table and in
/// the yard, each with the side that one has before him there. Of the
/// others there is only the plot.
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct House {
    id: String,
    at: Option<[f32; 2]>,
    #[serde(default)]
    bed: Vec<[[f32; 2]; 2]>,
    #[serde(default)]
    table: Vec<[[f32; 2]; 2]>,
    #[serde(default)]
    yard: Vec<[[f32; 2]; 2]>,
    /// What a day calls "water" or "corner" is another place for each
    /// house: the one that is nearest to it.
    #[serde(default)]
    near: BTreeMap<String, String>,
    basis: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Spot {
    id: String,
    at: [f32; 2],
    faces: [f32; 2],
    does: Act,
    /// Where the others stand, each with his side.
    #[serde(default)]
    others: Vec<[[f32; 2]; 2]>,
    /// He goes on to these, one after the other, and is at each of them for
    /// so many minutes.
    #[serde(default)]
    then: Vec<[[f32; 2]; 2]>,
    every: Option<f64>,
    /// In a row, so many of them, and the next row. A pier or a wall stands
    /// where these numbers would be.
    next: Option<[f32; 2]>,
    row: Option<usize>,
    back: Option<[f32; 2]>,
    #[serde(default)]
    gaps: Vec<usize>,
    /// Or round a circle.
    ring: Option<f32>,
    /// The house that it belongs to.
    house: Option<String>,
    /// The trade of the shop behind whose board it lies.
    sells: Option<String>,
    /// Where it comes from.
    basis: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Year {
    #[serde(rename = "about")]
    _about: String,
    harvest: Option<[String; 2]>,
    days: Vec<Day>,
    rounds: Vec<Whose>,
    watch: Option<Nights>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Day {
    id: String,
    basis: String,
    /// Outside the harvest he lives this other day of the list.
    after: Option<String>,
    legs: Vec<Way>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Way {
    from: Option<f64>,
    by: Option<f64>,
    to: Where,
    wet: Option<Where>,
}

#[derive(Deserialize)]
#[serde(untagged)]
enum Where {
    One(String),
    Any(Vec<String>),
}

#[derive(Clone, Deserialize)]
#[serde(untagged)]
enum Spans {
    Once([String; 2]),
    Often(Vec<[String; 2]>),
}

impl From<Spans> for Vec<[String; 2]> {
    fn from(days: Spans) -> Self {
        match days {
            Spans::Once(days) => vec![days],
            Spans::Often(all) => all,
        }
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Whose {
    who: String,
    work: Option<String>,
    rest: Option<String>,
    /// He goes wherever this one goes.
    with: Option<String>,
    /// He sleeps in this house and not in his own.
    lodges: Option<String>,
    pace: Option<f32>,
    /// He is only here between these days of the year, once or several times,
    /// and in this place on all others.
    days: Option<Spans>,
    away: Option<String>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Nights {
    #[serde(rename = "basis")]
    _basis: String,
    days: [String; 2],
    places: Vec<String>,
    nights: Vec<Vec<String>>,
}

fn side([at, faces]: [[f32; 2]; 2]) -> [Vec2; 2] {
    [at.into(), Vec2::from(faces).normalize_or(Vec2::NEG_Y)]
}

fn somebody(who: &str) -> Result<&'static Somebody> {
    PEOPLE.get(who).context("nobody has that name")
}

/// Somebody stays where he is.
const STAY: &str = "stay";
/// The day of rest of those who have no other.
const HOLY: &str = "holy";

/// What the people of the journey need in a place, beside its own.
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Road {
    #[serde(rename = "about")]
    _about: String,
    at: HashMap<String, Halt>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Halt {
    /// Those beside the road where people live.
    #[serde(default)]
    houses: Vec<House>,
    places: Vec<Spot>,
    days: Vec<Day>,
    rounds: Vec<Whose>,
}

/// Where a carrier is out of the way as long as he is in none of its
/// streets. If he does not live there he is nowhere else.
fn on_the_road(place: place::Place, route: &Route, map: &mut Map, year: &mut Year) {
    let Some([at, faces]) = route.edge(place) else {
        return;
    };
    let id = away(&route.id);
    map.places.push(Spot {
        id: id.clone(),
        at: at.into(),
        faces: faces.into(),
        does: Act::Away,
        others: vec![],
        then: vec![],
        every: None,
        next: None,
        row: None,
        back: None,
        gaps: vec![],
        ring: None,
        house: None,
        sells: None,
        basis: "C, on the road".into(),
    });
    if year.rounds.iter().any(|it| it.who == route.driver) {
        return;
    }
    let leg = |hour| Way {
        from: Some(hour),
        by: None,
        to: Where::One(id.clone()),
        wet: None,
    };
    year.days.push(Day {
        id: id.clone(),
        basis: "C, on the road".into(),
        after: None,
        legs: vec![leg(0.), leg(12.)],
    });
    year.rounds.push(Whose {
        who: route.driver.clone(),
        work: Some(id.clone()),
        rest: Some(id),
        with: None,
        lodges: Some(ON_THE_ROAD.into()),
        pace: None,
        days: None,
        away: None,
    });
}

/// From the two files of a place, and what the journey adds to it.
pub(super) fn read(own: Option<[&str; 2]>, road: Option<place::Place>) -> Result<Rounds> {
    let nothing = [
        r#"{"about":"","lanes":[],"places":[]}"#,
        r#"{"about":"","days":[],"rounds":[]}"#,
    ];
    let [places, rounds] = own.unwrap_or(nothing);
    let mut map: Map = serde_json::from_str(places).context("reading the places")?;
    let mut year: Year = serde_json::from_str(rounds).context("reading the daily rounds")?;
    if let Some(road) = road {
        let text = include_str!("../../../assets/life/road-places.json");
        let mut all: Road = serde_json::from_str(text).context("reading the road")?;
        if let Some(halt) = all.at.remove(road.name()) {
            map.houses.extend(halt.houses);
            map.places.extend(halt.places);
            year.days.extend(halt.days);
            year.rounds.extend(halt.rounds);
        }
        for route in ROUTES.iter() {
            on_the_road(road, route, &mut map, &mut year);
        }
    }
    let mut it = Rounds {
        places: vec![],
        lanes: vec![],
        rounds: vec![],
        harvest: year.harvest,
        watch: None,
        numbers: HashMap::new(),
        people: HashMap::new(),
        home: road.unwrap_or_default(),
    };
    for Lane { name, points } in map.lanes {
        ensure!(points.len() > 1, "a lane needs two ends: {name}");
        it.lanes.push(points.into_iter().map(Vec2::from).collect());
    }
    let mut near = HashMap::new();
    for house in map.houses {
        near.insert(house.id.clone(), house.near.clone());
        it.house(house)?;
    }
    for spot in map.places {
        it.outside(spot)?;
    }
    let days: BTreeMap<&str, &Day> = year.days.iter().map(|d| (d.id.as_str(), d)).collect();
    ensure!(
        days.values().all(|day| !day.basis.is_empty()),
        "a day has no basis"
    );
    ensure!(
        it.harvest.is_some() || days.values().all(|day| day.after.is_none()),
        "after which harvest?"
    );
    for whose in &year.rounds {
        it.round(whose, &year.rounds, &days, &near)
            .with_context(|| format!("the round of {}", whose.who))?;
    }
    if let Some(nights) = year.watch {
        let who = |name: &String| it.number(name).with_context(|| format!("who is {name}?"));
        let his = |name: &&String| *name == HIM;
        let night = |names: &Vec<String>| {
            let others = names.iter().filter(|name| !his(name));
            others.map(who).collect::<Result<Vec<_>>>()
        };
        let place = |id: &String| it.place(id).with_context(|| format!("where is {id}?"));
        it.watch = Some(Watch {
            days: nights.days,
            nights: nights.nights.iter().map(night).collect::<Result<_>>()?,
            places: nights.places.iter().map(place).collect::<Result<_>>()?,
            own: (nights.nights.iter()).position(|names| names.iter().any(|it| his(&it))),
        });
    }
    it.share_out();
    Ok(it)
}

impl Rounds {
    fn add(&mut self, place: Place) -> Result<()> {
        let number = self.places.len();
        let before = self.numbers.insert(place.id.clone(), number);
        ensure!(before.is_none(), "{} is in the list twice", place.id);
        self.places.push(place);
        Ok(())
    }

    fn house(&mut self, house: House) -> Result<()> {
        ensure!(!house.basis.is_empty(), "{} has no basis", house.id);
        let House {
            bed, table, yard, ..
        } = &house;
        let own = [bed, table, table, table, yard];
        for (i, (role, does)) in ROLES.into_iter().enumerate() {
            let (at, faces, crowd) = match (own[i].first(), house.at) {
                (Some(first), _) => {
                    let [at, faces] = side(*first);
                    let all = own[i].iter().copied().map(side);
                    (at, faces, Crowd::Spots(all.collect()))
                }
                (None, Some(at)) => {
                    let next = [Vec2::new(0.7, 0.), Vec2::new(0., -0.7)];
                    let at = Vec2::from(at) + Vec2::from(ROOMS[i]);
                    (at, Vec2::NEG_Y, Crowd::Rows(4, next, vec![]))
                }
                _ => anyhow::bail!("{} has no {role}", house.id),
            };
            self.add(Place {
                id: format!("{}-{role}", house.id),
                does,
                house: Some(house.id.clone()),
                sells: None,
                at,
                faces,
                crowd,
                stops: None,
            })?;
        }
        Ok(())
    }

    /// A place outside, or in somebody's yard. The stops of a round are
    /// places of their own, with a number behind the name.
    fn outside(&mut self, spot: Spot) -> Result<()> {
        let id = &spot.id;
        ensure!(!spot.basis.is_empty(), "{id} has no basis");
        ensure!(
            spot.every.is_some() != spot.then.is_empty() && spot.every.is_none_or(|t| t > 0.),
            "a round has stops and a time for each: {id}"
        );
        ensure!(spot.gaps.is_sorted(), "the gaps of {id} are not in order");
        let first = [spot.at, spot.faces];
        let [next, back] = [spot.next, spot.back].map(|by| by.unwrap_or_default().into());
        let stops = 1 + spot.then.len();
        for (i, stop) in iter::once(first).chain(spot.then).enumerate() {
            let [at, faces] = side(stop);
            let crowd = match spot.ring {
                Some(wide) => Crowd::Ring(wide),
                None if spot.others.is_empty() => {
                    let row = spot.row.unwrap_or(usize::MAX);
                    Crowd::Rows(row, [next, back], spot.gaps.clone())
                }
                None => {
                    let all = iter::once(&first).chain(&spot.others);
                    Crowd::Spots(all.copied().map(side).collect())
                }
            };
            self.add(Place {
                id: match i {
                    0 => id.clone(),
                    _ => format!("{id}-{}", i + 1),
                },
                does: spot.does,
                house: spot.house.clone(),
                sells: spot.sells.clone(),
                at,
                faces,
                crowd,
                stops: (spot.every).filter(|_| i == 0).map(|t| (stops, 60. * t)),
            })?;
        }
        Ok(())
    }

    /// Everybody gets a spot in every place where he can ever be. Whoever
    /// comes first in the list has the first one. Those who are only there
    /// outside the harvest come last.
    fn share_out(&mut self) {
        let mut taken = vec![0; self.places.len()];
        let mut lives = HashMap::new();
        for (who, round) in self.rounds.iter_mut().enumerate() {
            let own = lives.entry(round.home.clone()).or_insert(0);
            let legs = round.work.iter().chain(&round.rest);
            let goes = legs.flat_map(|leg| leg.to.iter().chain(&leg.wet).flatten());
            let away = round.stays.iter().map(|(_, away)| away);
            let stops = |place: &usize| {
                let n = self.places[*place].stops.map_or(1, |(n, _)| n);
                *place..*place + n
            };
            let mut places: Vec<usize> = goes.chain(away).flat_map(stops).collect();
            places.sort_unstable();
            places.dedup();
            for place in places {
                // At home he has the same one at the table and at the
                // hearth.
                let home = self.places[place].house.as_ref() == Some(&round.home);
                let n = if home { &mut *own } else { &mut taken[place] };
                round.spots.insert(place, *n);
                *n += usize::from(!home);
            }
            // On watch he stands beside those of the same night.
            for (watch, night) in (self.watch.iter())
                .flat_map(|watch| watch.nights.iter().map(move |night| (watch, night)))
            {
                if let Some(i) = night.iter().position(|n| *n == who) {
                    let place = watch.place(i);
                    let n = (0..i).filter(|k| watch.place(*k) == place).count();
                    round.spots.extend(stops(&place).map(|stop| (stop, n)));
                }
            }
            *own += 1;
        }
        for round in &mut self.rounds {
            let bed = round.work.last().and_then(|leg| leg.to[0]);
            let own = bed.map_or(0, |bed| round.spots[&bed]);
            let goes = (round.later.iter()).flat_map(|leg| leg.to.iter().chain(&leg.wet));
            for place in goes.flatten() {
                let home = self.places[*place].house.as_ref() == Some(&round.home);
                round.spots.entry(*place).or_insert_with(|| {
                    taken[*place] += usize::from(!home);
                    if home { own } else { taken[*place] - 1 }
                });
            }
        }
    }

    fn round(
        &mut self,
        whose: &Whose,
        all: &[Whose],
        days: &BTreeMap<&str, &Day>,
        near: &HashMap<String, BTreeMap<String, String>>,
    ) -> Result<()> {
        let who = somebody(&whose.who)?;
        ensure!(self.number(&who.id).is_none(), "it is in the list twice");
        let own = |whose: &Whose| -> Result<String> {
            let own = whose
                .lodges
                .as_ref()
                .or(somebody(&whose.who)?.house.as_ref());
            own.cloned().context("he has no house here")
        };
        let leads = match &whose.with {
            Some(name) => (all.iter().find(|it| it.who == *name)).context("with whom?")?,
            None => whose,
        };
        let home = own(leads)?;
        let legs = |id: &str| -> Result<Vec<Leg>> {
            let day = days.get(id).with_context(|| format!("what is {id}?"))?;
            let place = |name: &String| {
                let own = near.get(&home).and_then(|it| it.get(name));
                let name = own.unwrap_or(name);
                let role = format!("{home}-{name}");
                (self.place(name).or_else(|| self.place(&role)))
                    .with_context(|| format!("where is {name}?"))
            };
            let some = |names: &Where| -> Result<Vec<Option<usize>>> {
                let names = match names {
                    Where::One(name) => std::slice::from_ref(name),
                    Where::Any(names) => names,
                };
                let goes = |name: &String| (name != STAY).then(|| place(name)).transpose();
                names.iter().map(goes).collect()
            };
            let leg = |way: &Way| -> Result<Leg> {
                let (hour, there) = match (way.from, way.by) {
                    (Some(hour), None) => (hour, false),
                    (None, Some(hour)) => (hour, true),
                    _ => anyhow::bail!("either from or by, on the day {id}"),
                };
                Ok(Leg {
                    hour,
                    there,
                    to: some(&way.to)?,
                    wet: way.wet.as_ref().map_or(Ok(vec![]), some)?,
                })
            };
            let legs = day.legs.iter().map(leg).collect::<Result<Vec<_>>>()?;
            ensure!(
                legs.len() > 1
                    && legs.is_sorted_by(|a, b| a.hour < b.hour)
                    && legs.iter().all(|leg| (-4.0..17.).contains(&leg.hour))
                    && legs[legs.len() - 1].to[0].is_some(),
                "the day {id} does not add up"
            );
            Ok(legs)
        };
        let work = leads.work.as_deref().context("he has no work")?;
        let later = days.get(work).and_then(|day| day.after.as_deref());
        let holy = days.get(HOLY).map_or(work, |_| HOLY);
        // Whoever goes with somebody else keeps step with him.
        let usual = match somebody(&leads.who)?.age {
            0..=13 => CHILD,
            14..=59 => PACE,
            _ => OLD,
        };
        let differs = PACES * (2. * chance(seed(&leads.who), 1, 1) as f32 - 1.);
        let stays = match (&whose.days, &whose.away) {
            (Some(days), Some(away)) => {
                let away = self.place(away).context("where is he then?")?;
                Some((days.clone().into(), away))
            }
            (None, None) => None,
            _ => anyhow::bail!("either is he here for some days only, or he is not"),
        };
        let round = Round {
            who: who.id.clone(),
            pace: leads.pace.unwrap_or(usual + differs),
            work: legs(work)?,
            later: later.map_or(Ok(vec![]), &legs)?,
            rest: legs(leads.rest.as_deref().unwrap_or(holy))?,
            seed: seed(&leads.who),
            stays,
            home,
            spots: HashMap::new(),
        };
        ensure!((0.5..2.).contains(&round.pace), "nobody walks like that");
        let number = self.rounds.len();
        self.people.entry(round.who.clone()).or_insert(number);
        self.rounds.push(round);
        Ok(())
    }
}
