//! Where people sit and lie. assets/life/seats.json holds the places,
//! measured on the furniture of the prepared village.
use anyhow::{Context, Result, ensure};
use glam::{Vec2, Vec3};
use serde::Deserialize;
use std::{collections::BTreeSet, sync::LazyLock};

const LIST: &str = include_str!("../../../assets/life/seats.json");

#[derive(Clone, Copy, Debug, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "kebab-case")]
pub(crate) enum Sort {
    Stool,
    Bed,
}

/// One place for one person, in metres of the scene.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Seat {
    pub id: String,
    /// The household it belongs to, as in assets/story/residents.json.
    pub house: String,
    /// The part of the scene it was measured on.
    pub part: String,
    pub sort: Sort,
    /// On the surface, below the middle between his hip joints.
    pub at: [f32; 3],
    /// Which way he looks, and how far from there the seat ends that way.
    pub front: [f32; 2],
    pub edge: f32,
    /// Where he stands before he sits down and after he has got up.
    pub feet: [f32; 2],
    /// Where the hilt and the point of his sword lie on the floor meanwhile.
    pub sword: [[f32; 2]; 2],
    #[serde(default)]
    pub bed: Option<Bed>,
}

/// How somebody lies on it, on his back.
#[derive(Clone, Copy, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Bed {
    /// On the surface, below the middle between his hip joints.
    pub hips: [f32; 3],
    /// From there to his head.
    pub head: [f32; 2],
    /// Top of the pillow, and of the cover below his right and his left heel.
    pub pillow: f32,
    pub heels: [f32; 2],
}

impl Seat {
    fn check(&self) -> Result<()> {
        let level = |v: [f32; 2]| (Vec2::from(v).length() - 1.).abs() < 1e-3;
        let at = Vec3::from(self.at);
        let feet = Vec2::from(self.feet) - at.truncate();
        let front = Vec2::from(self.front);
        ensure!(
            !self.house.is_empty() && !self.part.is_empty(),
            "nobody knows where {} stands",
            self.id
        );
        ensure!(
            at.is_finite()
                && level(self.front)
                && (0.25..0.45).contains(&feet.dot(front))
                && feet.perp_dot(front).abs() < 0.05
                && (0.05..0.3).contains(&self.edge),
            "nobody can sit down on {}",
            self.id
        );
        ensure!(
            (self.sort == Sort::Bed) == self.bed.is_some(),
            "{} is no bed, or nobody knows how to lie on it",
            self.id
        );
        // Not under his feet, and not out of his reach.
        let lies = self.sword.map(|p| Vec2::from(p).distance(self.feet.into()));
        ensure!(
            lies.iter().all(|far| (0.25..1.6).contains(far)),
            "nobody can lay a sword down at {}",
            self.id
        );
        if let Some(bed) = &self.bed {
            let way = Vec3::from(bed.hips) - at;
            ensure!(
                level(bed.head)
                    && Vec2::from(bed.head).dot(front).abs() < 0.05
                    && way.length() < 0.6
                    && (0. ..0.25).contains(&(bed.pillow - bed.hips[2]))
                    && bed.heels.iter().all(|z| (z - bed.hips[2]).abs() < 0.12),
                "nobody can lie down on {}",
                self.id
            );
        }
        Ok(())
    }
}

/// Whether people can use all seats of a list.
pub(crate) fn check_seats(all: &[Seat]) -> Result<()> {
    let ids: BTreeSet<_> = all.iter().map(|s| &s.id).collect();
    ensure!(ids.len() == all.len(), "two seats of one name");
    all.iter().try_for_each(Seat::check)
}

fn read(text: &str) -> Result<Vec<Seat>> {
    let all: Vec<Seat> = serde_json::from_str(text)?;
    check_seats(&all)?;
    Ok(all)
}

/// Every seat and every bed of the village.
pub(crate) fn seats() -> &'static [Seat] {
    static ALL: LazyLock<Vec<Seat>> = LazyLock::new(|| {
        read(LIST)
            .context("assets/life/seats.json")
            .expect("a test reads the same file")
    });
    &ALL
}
