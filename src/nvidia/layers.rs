//! Material controls for one neural evaluation. Render layers
//! are resolved on the first ray hit, so they move with the scene.
use anyhow::{Context, Result, bail, ensure};
use serde::{Deserialize, Serialize};

const ORIGINAL: usize = 16;
const FIRST_RESIDENT: usize = 19;
const FITTED: usize = 22;
pub const COUNT: usize = 23;
pub const GROUPS: usize = COUNT.div_ceil(4);

// These indices are shared with shaders/layers.glsl.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
#[repr(u8)]
pub enum Layer {
    Other,
    Sky,
    Soil,
    Grass,
    Leaves,
    Wood,
    Straw,
    Plaster,
    Stone,
    Metal,
    Cloth,
    Ceramic,
    Glass,
    Light,
    Bark,
    Water,
    Skin,
    Hair,
    Eyes,
    Linen,
    Wool,
    Leather,
    Flesh,
}

impl Layer {
    pub const ALL: [Self; COUNT] = [
        Self::Other,
        Self::Sky,
        Self::Soil,
        Self::Grass,
        Self::Leaves,
        Self::Wood,
        Self::Straw,
        Self::Plaster,
        Self::Stone,
        Self::Metal,
        Self::Cloth,
        Self::Ceramic,
        Self::Glass,
        Self::Light,
        Self::Bark,
        Self::Water,
        Self::Skin,
        Self::Hair,
        Self::Eyes,
        Self::Linen,
        Self::Wool,
        Self::Leather,
        Self::Flesh,
    ];

    pub fn name(self) -> &'static str {
        match self {
            Self::Other => "Other surfaces",
            Self::Sky => "Sky",
            Self::Soil => "Earth & paths",
            Self::Grass => "Grass",
            Self::Leaves => "Leaves",
            Self::Wood => "Timber",
            Self::Straw => "Straw & thatch",
            Self::Plaster => "Plaster",
            Self::Stone => "Stone",
            Self::Metal => "Metal",
            Self::Cloth => "Textiles",
            Self::Ceramic => "Ceramics",
            Self::Glass => "Glass",
            Self::Light => "Light sources",
            Self::Bark => "Bark",
            Self::Water => "Water",
            Self::Skin => "Skin",
            Self::Hair => "Hair & beard",
            Self::Eyes => "Eyes",
            Self::Linen => "Linen",
            Self::Wool => "Wool",
            Self::Leather => "Leather",
            Self::Flesh => "Flesh & bone",
        }
    }
    pub fn scatters(self) -> bool {
        !matches!(self, Self::Sky | Self::Light)
    }
}

#[derive(Default, Debug, Copy, Clone, PartialEq, Eq, Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
#[repr(u8)]
pub enum View {
    #[default]
    Beauty,
    Layers,
    Samples,
    Intensity,
    Tone,
    Structure,
    Depth,
}

impl View {
    pub const ALL: [Self; 7] = [
        Self::Beauty,
        Self::Layers,
        Self::Samples,
        Self::Intensity,
        Self::Tone,
        Self::Structure,
        Self::Depth,
    ];
    pub fn label(self) -> &'static str {
        match self {
            Self::Beauty => "Final image",
            Self::Layers => "Layers",
            Self::Samples => "Path samples",
            Self::Intensity => "Intensity",
            Self::Tone => "Tone",
            Self::Structure => "Structure",
            Self::Depth => "Depth",
        }
    }
}

/// Signed colour trims in the display transform, independent of NGX.
/// Zero leaves the corresponding channel at the renderer's value.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct Colour {
    pub lightness: i8,
    pub warmth: i8,
    pub saturation: i8,
    pub contrast: i8,
}

impl Colour {
    const fn new(lightness: i8, warmth: i8, saturation: i8, contrast: i8) -> Self {
        Self {
            lightness,
            warmth,
            saturation,
            contrast,
        }
    }
    fn validate(self) -> Result<()> {
        ensure!(
            [self.lightness, self.warmth, self.saturation, self.contrast]
                .into_iter()
                .all(|v| v.unsigned_abs() <= 50),
            "layer lightness, warmth, saturation and contrast must each be -50 to +50"
        );
        Ok(())
    }
    pub fn word(self, master: u8) -> u32 {
        let scale = |v: i8| ((f32::from(v) * f32::from(master) * 0.01).round() as i8) as u8;
        u32::from_le_bytes([
            scale(self.lightness),
            scale(self.warmth),
            scale(self.saturation),
            scale(self.contrast),
        ])
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Mix {
    pub intensity: u8,
    pub tone: u8,
    pub structure: u8,
    /// Independent light paths sharing one camera hit. Zero keeps the
    /// renderer's usual adaptive budget, including the water split.
    pub paths: u8,
    #[serde(default)]
    pub colour: Colour,
}

impl Mix {
    const fn new(intensity: u8, tone: u8, structure: u8, paths: u8) -> Self {
        Self {
            intensity,
            tone,
            structure,
            paths,
            colour: Colour::new(0, 0, 0, 0),
        }
    }

    const fn balance(mut self, l: i8, w: i8, s: i8, c: i8) -> Self {
        self.colour = Colour::new(l, w, s, c);
        self
    }
    pub const FULL: Self = Self::new(100, 100, 100, 0);

    fn validate(self, layer: Layer) -> Result<()> {
        ensure!(
            self.intensity <= 100 && self.tone <= 100 && self.structure <= 100,
            "{} layer strengths must be between 0 and 100",
            layer.name()
        );
        ensure!(
            matches!(self.paths, 0 | 1 | 2 | 4)
                && (layer.scatters() || self.paths == 0)
                && (layer != Layer::Water || self.paths != 1),
            "{} cannot use {} path samples",
            layer.name(),
            self.paths
        );
        self.colour.validate()
    }

    pub fn word(self) -> u32 {
        let byte = |p: u8| ((u16::from(p) * 255 + 50) / 100) as u8;
        u32::from_le_bytes([
            byte(self.intensity),
            byte(self.tone),
            byte(self.structure),
            self.paths,
        ])
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize, Serialize)]
#[serde(default, deny_unknown_fields)]
pub struct Layers {
    pub enabled: bool,
    pub view: View,
    /// Blend the colour trims over a few pixels. Earlier builds do not know
    /// this line, so it only stands where it says something.
    #[serde(skip_serializing_if = "std::ops::Not::not")]
    pub soft_colour: bool,
    #[serde(deserialize_with = "read_mix")]
    pub mix: [Mix; COUNT],
}

// Preserve every saved pre-resident mix. New surfaces inherit the
// current Natural profile, just like newly introduced graphics fields.
fn read_mix<'de, D: serde::Deserializer<'de>>(input: D) -> Result<[Mix; COUNT], D::Error> {
    let saved = Vec::<Mix>::deserialize(input)?;
    if !matches!(saved.len(), ORIGINAL | FIRST_RESIDENT | FITTED | COUNT) {
        return Err(serde::de::Error::custom("incomplete surface layer list"));
    }
    let mut mix = Layers::NATURAL.mix;
    // Preserve the player's existing textile adjustments on the pieces
    // that previously shared a layer. New profiles can tune each material.
    if saved.len() <= FIRST_RESIDENT && saved[Layer::Cloth as usize] != mix[Layer::Cloth as usize] {
        mix[Layer::Linen as usize] = saved[Layer::Cloth as usize];
        mix[Layer::Wool as usize] = saved[Layer::Cloth as usize];
    }
    mix[..saved.len()].copy_from_slice(&saved);
    Ok(mix)
}

impl Layers {
    pub const FLAT: Self = Self {
        enabled: false,
        view: View::Beauty,
        soft_colour: false,
        mix: [Mix::FULL; COUNT],
    };

    // Sky and direct light keep their measured exposure. Give woven surfaces
    // more definition without letting the model relight deep shadows.
    pub const NATURAL: Self = {
        use Layer::*;
        let mut mix = [Mix::FULL; COUNT];
        mix[Other as usize] = Mix::new(90, 40, 90, 0);
        mix[Sky as usize] = Mix::new(0, 0, 0, 0);
        mix[Soil as usize] = Mix::new(95, 35, 100, 0).balance(-15, 10, 10, 15);
        mix[Grass as usize] = Mix::new(95, 15, 100, 0).balance(0, 10, 20, 15);
        mix[Leaves as usize] = Mix::new(70, 28, 75, 0).balance(5, 25, 10, 5);
        mix[Wood as usize] = Mix::new(100, 52, 100, 0).balance(6, 5, 5, 0);
        mix[Straw as usize] = Mix::new(100, 40, 100, 0);
        mix[Plaster as usize] = Mix::new(86, 24, 91, 0).balance(10, 10, 0, -5);
        mix[Stone as usize] = Mix::new(96, 30, 99, 0).balance(14, 10, 10, -5);
        mix[Metal as usize] = Mix::new(90, 35, 90, 0);
        mix[Cloth as usize] = Mix::new(100, 28, 100, 0);
        mix[Ceramic as usize] = Mix::new(82, 25, 82, 0);
        mix[Glass as usize] = Mix::new(25, 10, 35, 0);
        mix[Skin as usize] = Mix::new(91, 46, 84, 0);
        mix[Hair as usize] = Mix::new(94, 53, 92, 0);
        mix[Eyes as usize] = Mix::new(67, 31, 84, 2);
        mix[Linen as usize] = Mix::new(100, 28, 100, 0);
        mix[Wool as usize] = Mix::new(97, 33, 94, 0);
        mix[Leather as usize] = Mix::new(93, 42, 91, 0);
        mix[Flesh as usize] = Mix::new(86, 34, 84, 0);
        mix[Light as usize] = Mix::new(0, 0, 0, 0);
        mix[Bark as usize] = Mix::new(85, 35, 90, 0).balance(2, 6, 0, 0);
        mix[Water as usize] = Mix::new(40, 8, 65, 0).balance(5, 10, -5, 5);
        Self {
            enabled: true,
            view: View::Beauty,
            soft_colour: false,
            mix,
        }
    };

    pub fn validate(self) -> Result<()> {
        for layer in Layer::ALL {
            self.mix[layer as usize].validate(layer)?;
        }
        Ok(())
    }
}

impl Default for Layers {
    fn default() -> Self {
        Self::NATURAL
    }
}

#[derive(Debug, Default, Copy, Clone, PartialEq, Eq)]
pub(super) struct Adjust {
    profile: Option<Profile>,
    view: Option<View>,
    soft_colour: Option<bool>,
    mix: [Option<Mix>; COUNT],
    colour: [Option<Colour>; COUNT],
}

#[derive(Debug, Copy, Clone, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "lowercase")]
enum Profile {
    Uniform,
    Natural,
}

impl Adjust {
    pub fn set(&mut self, flag: &str, s: &str) -> Result<()> {
        match flag {
            "--nr-profile" => self.profile = Some(super::choice(flag, s)?),
            "--nr-view" => self.view = Some(super::choice(flag, s)?),
            "--nr-soft-colour" => {
                self.soft_colour = Some(match s {
                    "on" => true,
                    "off" => false,
                    _ => bail!("{flag} is on or off"),
                });
            }
            "--nr-layer" | "--nr-colour" => {
                let (key, values) = s
                    .split_once('=')
                    .context("expected a layer name followed by = and comma-separated values")?;
                let layer: Layer = super::choice(flag, key)?;
                let mut values = values.split(',');
                let mut next = || values.next().context("missing layer value");
                if flag == "--nr-colour" {
                    let value = Colour::new(
                        next()?.parse()?,
                        next()?.parse()?,
                        next()?.parse()?,
                        values.next().unwrap_or("0").parse()?,
                    );
                    value.validate()?;
                    self.colour[layer as usize] = Some(value);
                } else {
                    let mix = Mix::new(
                        next()?.parse()?,
                        next()?.parse()?,
                        next()?.parse()?,
                        next()?.parse()?,
                    );
                    mix.validate(layer)?;
                    self.mix[layer as usize] = Some(mix);
                }

                ensure!(values.next().is_none(), "too many layer values");
            }
            _ => bail!("unknown Neural Rendering option {flag}"),
        }
        Ok(())
    }

    pub fn apply(self, set: &mut Layers) {
        if let Some(profile) = self.profile {
            *set = match profile {
                Profile::Natural => Layers::NATURAL,
                Profile::Uniform => Layers::FLAT,
            };
        }
        if let Some(view) = self.view {
            set.view = view;
            set.enabled |= view != View::Beauty;
        }
        if let Some(soft) = self.soft_colour {
            set.soft_colour = soft;
        }
        for (i, dst) in set.mix.iter_mut().enumerate() {
            if let Some(v) = self.mix[i] {
                *dst = Mix {
                    colour: dst.colour,
                    ..v
                };
                set.enabled = true;
            }
            if let Some(v) = self.colour[i] {
                dst.colour = v;
                set.enabled = true;
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn old_surface_preferences_keep_their_edits() {
        let mut saved = Layers::NATURAL;
        saved.mix[Layer::Wood as usize].paths = 4;
        let mut data = serde_json::to_value(saved).unwrap();
        data["mix"].as_array_mut().unwrap().truncate(ORIGINAL);
        assert_eq!(
            serde_json::from_value::<Layers>(data.clone()).unwrap(),
            saved
        );
        data["mix"].as_array_mut().unwrap().pop();
        assert!(serde_json::from_value::<Layers>(data).is_err());
    }

    #[test]
    fn separate_fabrics_keep_their_edits_when_flesh_arrives() {
        let mut saved = Layers::NATURAL;
        saved.mix[Layer::Cloth as usize].paths = 1;
        saved.mix[Layer::Wool as usize].paths = 3;
        let mut data = serde_json::to_value(saved).unwrap();
        data["mix"].as_array_mut().unwrap().truncate(FITTED);
        assert_eq!(serde_json::from_value::<Layers>(data).unwrap(), saved);
    }

    #[test]
    fn legacy_cloth_controls_carry_into_both_separate_fabrics() {
        let mut previous = Layers::NATURAL;
        let cloth = Mix::new(52, 46, 30, 2);
        previous.mix[Layer::Cloth as usize] = cloth;
        let mut data = serde_json::to_value(previous).unwrap();
        data["mix"].as_array_mut().unwrap().truncate(FIRST_RESIDENT);
        let current: Layers = serde_json::from_value(data).unwrap();
        for layer in [Layer::Linen, Layer::Wool] {
            assert_eq!(current.mix[layer as usize], cloth);
        }
        assert_eq!(
            current.mix[Layer::Leather as usize],
            previous.mix[Layer::Leather as usize]
        );
    }

    #[test]
    fn soft_colours_are_off_and_unwritten_until_someone_asks() {
        let mut layers = Layers::NATURAL;
        assert!(!serde_json::to_string(&layers).unwrap().contains("soft"));
        let mut cli = Adjust::default();
        cli.set("--nr-soft-colour", "on").unwrap();
        assert!(cli.set("--nr-soft-colour", "wide").is_err());
        cli.apply(&mut layers);
        assert!(layers.soft_colour);
        let data = serde_json::to_value(layers).unwrap();
        assert_eq!(serde_json::from_value::<Layers>(data).unwrap(), layers);
    }

    #[test]
    fn layer_names_and_shader_words_are_stable() {
        for (i, l) in Layer::ALL.into_iter().enumerate() {
            assert_eq!(l as usize, i);
            let key = serde_json::to_string(&l).unwrap();
            assert_eq!(serde_json::from_str::<Layer>(&key).unwrap(), l);
        }
        assert_eq!(Mix::new(0, 50, 100, 4).word(), 0x04ff8000);
        Layers::NATURAL.validate().unwrap();
    }

    #[test]
    fn layers_override_only_the_named_surfaces() {
        let mut cli = Adjust::default();
        cli.set("--nr-layer", "wood=90,25,70,2").unwrap();
        cli.set("--nr-profile", "uniform").unwrap();
        cli.set("--nr-layer", "grass=50,0,100,4").unwrap();
        cli.set("--nr-view", "samples").unwrap();
        let mut layers = Layers::default();
        cli.apply(&mut layers);
        assert!(layers.enabled);
        assert_eq!(layers.view, View::Samples);
        for layer in Layer::ALL {
            assert_eq!(
                layers.mix[layer as usize],
                match layer {
                    Layer::Wood => Mix::new(90, 25, 70, 2),
                    Layer::Grass => Mix::new(50, 0, 100, 4),
                    _ => Mix::FULL,
                }
            );
        }
    }

    #[test]
    fn colour_is_signed_scaled_and_defaults_to_neutral_contrast() {
        let mut cli = Adjust::default();
        cli.set("--nr-colour", "grass=-10,8,14,30").unwrap();
        cli.set("--nr-colour", "leaves=-10,8,14").unwrap();
        let mut set = Layers::FLAT;
        cli.apply(&mut set);
        let grass = set.mix[Layer::Grass as usize].colour;
        assert_eq!(grass.word(50).to_le_bytes(), [251, 4, 7, 15]);
        assert_eq!(grass.word(0), 0);
        assert_eq!(set.mix[Layer::Leaves as usize].colour.contrast, 0);
        assert_eq!(set.mix[Layer::Wood as usize].colour, Colour::default());
        for bad in ["grass=-51,0,0", "soil=3,0,0,51", "grass=0,0,0,0,0"] {
            assert!(cli.set("--nr-colour", bad).is_err(), "{bad}");
        }
    }

    #[test]
    fn reject_invalid_layers_before_upload() {
        for key in [
            "leafy=1,2,3,0",
            "soil=0,101,0,1",
            "metal=2,3,4,3",
            "wood=2,3",
            "water=1,2,3,4,5",
            "sky=1,1,1,4",
            "light=99,0,90,2",
        ] {
            assert!(Adjust::default().set("--nr-layer", key).is_err(), "{key}");
        }
    }
}
