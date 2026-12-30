//! Outdoor weather shared by the live viewer, reference captures and replay.
//! The presets give repeatable instants. A passing shower also exercises
//! the interval between the last falling drop and the ground drying out.
use anyhow::{Result, bail};
use serde::{Deserialize, Serialize};
use std::str::FromStr;

#[derive(Clone, Copy, Debug, Default, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum Weather {
    #[default]
    Fair,
    Overcast,
    Drizzle,
    Rain,
    Downpour,
    Clearing,
    Shower,
}

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Sample {
    pub deck: f32,
    pub rate: f32,
    pub wetness: f32,
    pub time: f32,
    pub drift: f32,
}

impl Sample {
    pub fn discontinuity(self, old: Self) -> bool {
        (self.deck - old.deck).abs() > 0.025
            || (self.wetness - old.wetness).abs() > 0.04
            || (self.drift - old.drift).abs() > 0.05
    }
}

impl FromStr for Weather {
    type Err = anyhow::Error;

    fn from_str(s: &str) -> Result<Self> {
        for (kind, name, _) in Self::CHOICES {
            if name == s {
                return Ok(kind);
            }
        }
        bail!(
            "unknown weather {s:?}, choose fair, overcast, drizzle, rain, downpour, clearing or shower"
        )
    }
}

impl Weather {
    pub const CHOICES: [(Self, &'static str, &'static str); 7] = [
        (Self::Fair, "fair", "Fair"),
        (Self::Overcast, "overcast", "Overcast"),
        (Self::Drizzle, "drizzle", "Fine drizzle"),
        (Self::Rain, "rain", "Steady rain"),
        (Self::Downpour, "downpour", "Downpour"),
        (Self::Clearing, "clearing", "After rain"),
        (Self::Shower, "shower", "Passing shower"),
    ];

    pub fn label(self) -> &'static str {
        Self::CHOICES.iter().find(|c| c.0 == self).unwrap().2
    }

    pub fn sample(self, seconds: f32, wind: bool) -> Sample {
        let (deck, rate, wetness) = match self {
            Self::Fair => return Sample::default(),
            Self::Overcast => (0.78, 0., 0.),
            Self::Drizzle => (0.82, 0.13, 0.46),
            Self::Rain => (0.91, 0.52, 0.82),
            Self::Downpour => (1., 1., 1.),
            Self::Clearing => (0.22, 0., 0.92),
            Self::Shower => {
                // One three-minute inspection cycle. Express each front
                // analytically so a seek and a continuous walk agree.
                let t = seconds.rem_euclid(180.);
                let fade = |start: f32, end: f32| {
                    let f = ((t - start) / (end - start)).clamp(0., 1.);
                    f * f * (3. - 2. * f)
                };
                let deck = fade(0., 28.) - fade(80., 126.);
                let rate = (fade(16., 34.) - fade(57., 93.))
                    * (0.6 + 0.4 * (fade(35., 49.) - fade(51., 71.)));
                let water = fade(18., 47.) - fade(84., 178.);
                (deck, rate, water)
            }
        };
        Sample {
            deck,
            rate,
            wetness,
            // The eaves go on dripping after the rain.
            time: if rate > 0. || wetness > 0. {
                seconds.rem_euclid(64.)
            } else {
                0.
            },
            // Horizontal metres travelled per metre of fall. Keep the
            // wet footprint in the same coordinates after a shower.
            drift: if wind && (wetness > 0. || rate > 0.) {
                0.28
            } else {
                0.
            },
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_menu_choice_round_trips_through_the_cli_and_route() {
        for (kind, name, label) in Weather::CHOICES {
            assert_eq!(name.parse::<Weather>().unwrap(), kind);
            assert_eq!(serde_json::to_value(kind).unwrap(), name);
            assert_eq!(kind.label(), label);
        }
        assert!("drizle".parse::<Weather>().is_err());
        assert_eq!(Weather::Fair.sample(17., true), Sample::default());
        assert_eq!(Weather::Rain.sample(20., false).drift, 0.);
        assert_eq!(
            Weather::Rain.sample(20., true),
            Weather::Rain.sample(84., true)
        );
    }

    #[test]
    fn front_precedes_rain_and_wetness_outlasts_it() {
        let at = |s| Weather::Shower.sample(s, true);
        assert_eq!(at(0.), at(180.));
        assert!(at(15.).deck > 0.5 && at(15.).rate == 0.);
        assert!(at(50.).rate > 0.95 && at(50.).wetness == 1.);
        assert!(at(105.).rate == 0. && at(105.).wetness > 0.8);
        for i in 0..=1800 {
            let p = at(i as f32 / 10.);
            for x in [p.rate, p.deck, p.wetness] {
                assert!((0.0..=1.0).contains(&x));
            }
        }
    }
}
