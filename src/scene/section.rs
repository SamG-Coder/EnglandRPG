//! Decode section metadata before building motion, transport or streamed geometry.
use crate::{
    motion::{Kind, Motion, Part, Thermal},
    nvidia::layers::Layer,
};
use serde::{Deserialize, Deserializer, de::IntoDeserializer};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Section {
    name: String,
    pub(super) triangles: usize,
    motion: Option<Motion>,
    #[serde(default, deserialize_with = "explicit_role")]
    role: Option<Role>,
}

pub(crate) const LEVEL_DECK: &str = "Ground | level deck";

impl Section {
    pub(super) fn is_level_deck(&self) -> bool {
        self.name == LEVEL_DECK && self.triangles == 2 && self.motion.is_none()
    }
}

#[derive(Deserialize)]
#[serde(rename_all = "snake_case")]
enum Role {
    Surface,
    Emitter,
    Fill,
    EmberCore,
    HeatFissure,
    LitRoom,
    LampHorn,
    /// The leaf of a door that turns. Nobody sees it before it does.
    Leaf,
    /// A lake or river that is only seen from afar, as one ruffled sheet.
    Water,
}

// Only an omitted key selects migration. Reject null and Serde's alternate
// object syntax for unit variants so the interchange format stays unambiguous.
fn explicit_role<'de, D: Deserializer<'de>>(input: D) -> Result<Option<Role>, D::Error> {
    let name = String::deserialize(input)?;
    Role::deserialize(name.into_deserializer()).map(Some)
}

/// Early V01 packs used exact panel labels and Blender's three-digit suffix
/// for duplicate hot surfaces. New exports tag even ordinary surfaces.
fn legacy_role(name: &str, has_fill: bool) -> Role {
    match name {
        "Emitter" => return Role::Emitter,
        "Fill" if has_fill => return Role::Fill,
        _ => {}
    }
    let base = match name.split_once('.') {
        Some((base, suffix)) if suffix.len() == 3 && suffix.bytes().all(|c| c.is_ascii_digit()) => {
            base
        }
        _ => name,
    };
    match base {
        "Hearth | Exposed ember cores" => Role::EmberCore,
        "Hearth | Heat fissures" => Role::HeatFissure,
        _ => Role::Surface,
    }
}

impl Section {
    pub(super) fn into_part(self, first: usize, has_fill: bool) -> Part {
        let role = self
            .role
            .unwrap_or_else(|| legacy_role(&self.name, has_fill));
        let kind = match role {
            Role::Emitter => Kind::Emitter,
            Role::Fill => Kind::Fill,
            // As with other small things nobody sees it until it is put there.
            Role::Leaf => Kind::Object,
            _ if self.motion.is_some() => Kind::Rigid,
            _ => Kind::Static,
        };
        let mut part = Part::new(&self.name, first, self.triangles, kind);
        part.motion = self.motion;
        part.layer = matches!(role, Role::Water).then_some(Layer::Water);
        part.thermal = match role {
            Role::EmberCore => Thermal::EmberCore,
            Role::HeatFissure => Thermal::HeatFissure,
            Role::LitRoom => Thermal::Room,
            Role::LampHorn => Thermal::Horn,
            _ => Thermal::Cold,
        };
        part
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::{Value, json};

    fn read(value: Value) -> Part {
        serde_json::from_value::<Section>(value)
            .unwrap()
            .into_part(11, true)
    }

    #[test]
    fn legacy_labels_only_apply_to_untagged_sections() {
        for (name, kind, thermal) in [
            ("Emitter", Kind::Emitter, Thermal::Cold),
            ("Fill", Kind::Fill, Thermal::Cold),
            (
                "Hearth | Exposed ember cores",
                Kind::Static,
                Thermal::EmberCore,
            ),
            (
                "Hearth | Heat fissures.001",
                Kind::Static,
                Thermal::HeatFissure,
            ),
            ("Hearth | Heat fissures cold", Kind::Static, Thermal::Cold),
            ("Hearth | Heat fissures.abc", Kind::Static, Thermal::Cold),
            (
                "Hearth | Exposed ember cores.001.002",
                Kind::Static,
                Thermal::Cold,
            ),
        ] {
            let mut section = json!({"name": name, "triangles": 2});
            let old = read(section.clone());
            assert_eq!((old.kind, old.thermal), (kind, thermal));
            section["role"] = json!("surface");
            let tagged = read(section);
            assert_eq!((tagged.kind, tagged.thermal), (Kind::Static, Thermal::Cold));
        }
        let section: Section =
            serde_json::from_value(json!({"name":"Fill", "triangles":2})).unwrap();
        assert_eq!(section.into_part(0, false).kind, Kind::Static);
    }

    #[test]
    fn renamed_sections_keep_explicit_roles_and_motion() {
        for (role, kind, thermal) in [
            ("emitter", Kind::Emitter, Thermal::Cold),
            ("fill", Kind::Fill, Thermal::Cold),
            ("ember_core", Kind::Static, Thermal::EmberCore),
            ("heat_fissure", Kind::Static, Thermal::HeatFissure),
        ] {
            let part = read(json!({"name":"Alternate", "triangles":2, "role":role}));
            assert_eq!((part.first, part.count), (11, 2));
            assert_eq!((part.kind, part.thermal), (kind, thermal));
            assert!(part.layer.is_none());
        }
        let lake = read(json!({"name":"Lake", "triangles":2, "role":"water"}));
        assert_eq!((lake.kind, lake.layer), (Kind::Static, Some(Layer::Water)));
        let part = read(json!({
            "name":"Emitter", "triangles":3, "role":"ember_core",
            "motion":{"pivot":[0,0,0], "axis":[0,0,1], "degrees":90, "translation":[0,0,0]}
        }));
        assert_eq!((part.kind, part.thermal), (Kind::Rigid, Thermal::EmberCore));
        part.motion.unwrap().validate().unwrap();
    }

    #[test]
    fn unsupported_section_metadata_is_rejected() {
        for bad in [
            json!("legacy"),
            json!("flame"),
            json!(3),
            Value::Null,
            json!({"surface":null}),
        ] {
            let input = json!({"name":"Emitter", "triangles":2, "role":bad});
            assert!(serde_json::from_value::<Section>(input).is_err());
        }
        let typo = json!({"name":"Emitter", "triangles":2, "roles":"surface"});
        assert!(serde_json::from_value::<Section>(typo).is_err());
    }
}
