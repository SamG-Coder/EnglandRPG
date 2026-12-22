//! Neural controls share the display settings transaction. The draft contains
//! both the global model configuration and the individual layer mixes.
use super::{Action, Button, Kind, Page, Rect, on};
use crate::nvidia::{
    Mask, Neural,
    layers::{Layer, Layers, View},
};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Editor {
    Main,
    Advanced,
    Layers,
    Layer(Layer),
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Field {
    Style,
    Intensity,
    Tone,
    Structure,
    Paths,
    Lightness,
    Warmth,
    Saturation,
    Contrast,
    Mask,
    Skin,
    Preset,
    View,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Edit {
    Enable,
    Automatic,
    Order,
    UseLayers,
    Natural,
    Reset,
    Step(Field, i8),
}

impl Editor {
    pub fn parent(self) -> Page {
        match self {
            Self::Main => Page::Upscaler,
            Self::Advanced | Self::Layers => Page::Neural(Self::Main),
            Self::Layer(_) => Page::Neural(Self::Layers),
        }
    }
    pub fn title(self) -> (&'static str, &'static str) {
        match self {
            Self::Main => ("NVIDIA DLSS", "Neural Rendering"),
            Self::Advanced => ("NEURAL RENDERING", "Advanced"),
            Self::Layers => ("NEURAL RENDERING", "Surface layers"),
            Self::Layer(l) => ("SURFACE LAYERS", l.name()),
        }
    }
    pub fn edit(self, n: &mut Neural, edit: Edit) {
        use Edit::*;
        use Field::*;
        match edit {
            Enable => n.enabled = !n.enabled,
            Automatic => n.auto_mask = !n.auto_mask,
            Order => {
                use crate::nvidia::NeuralStage::{After, Before};
                n.stage = match n.stage {
                    Before => After,
                    After => Before,
                };
            }
            UseLayers => n.layers.enabled = !n.layers.enabled,
            Natural => n.layers = Layers::NATURAL,
            Reset => {
                if let Self::Layer(layer) = self {
                    n.layers.mix[layer as usize] = Layers::NATURAL.mix[layer as usize]
                }
            }
            Step(field, delta) => {
                let percent = |v: u8| v.saturating_add_signed(delta * 5).min(100);
                let cycle = |i: u8, count: i8| (i as i8 + delta).rem_euclid(count) as u8;
                let mut mix = match self {
                    Self::Layer(l) => Some(&mut n.layers.mix[l as usize]),
                    _ => None,
                };
                match field {
                    Intensity | Tone | Structure => {
                        let v = match (field, mix) {
                            (Intensity, Some(m)) => &mut m.intensity,
                            (Tone, Some(m)) => &mut m.tone,
                            (Structure, Some(m)) => &mut m.structure,
                            (Intensity, None) => &mut n.intensity,
                            (Tone, None) => &mut n.tone,
                            _ => &mut n.structure,
                        };
                        *v = percent(*v)
                    }
                    Lightness | Warmth | Saturation | Contrast => {
                        if let Some(m) = mix {
                            let v = match field {
                                Lightness => &mut m.colour.lightness,
                                Warmth => &mut m.colour.warmth,
                                Saturation => &mut m.colour.saturation,
                                _ => &mut m.colour.contrast,
                            };
                            *v = (*v + delta * 5).clamp(-50, 50);
                        }
                    }
                    Style => n.style = cycle(n.style, 3),
                    Skin => n.skin = percent(n.skin),
                    Preset => n.preset = cycle(n.preset, 8),
                    Mask => {
                        n.mask = [
                            crate::nvidia::Mask::Full,
                            crate::nvidia::Mask::Surfaces,
                            crate::nvidia::Mask::Opaque,
                        ][cycle(n.mask as u8, 3) as usize]
                    }
                    View => {
                        use crate::nvidia::layers::View;
                        n.layers.view =
                            View::ALL[cycle(n.layers.view as u8, View::ALL.len() as i8) as usize];
                        n.layers.enabled |= n.layers.view != View::Beauty;
                    }
                    Paths => {
                        if let Some(m) = mix.take() {
                            let options: &[u8] = if self == Self::Layer(Layer::Water) {
                                &[0, 2, 4]
                            } else {
                                &[0, 1, 2, 4]
                            };
                            let i = options
                                .iter()
                                .position(|v| *v == m.paths)
                                .unwrap_or_default();
                            m.paths = options[cycle(i as u8, options.len() as i8) as usize];
                        }
                    }
                }
                if matches!(self, Self::Layer(_)) {
                    n.layers.enabled = true;
                }
            }
        }
    }
}

impl Field {
    pub fn label(self) -> &'static str {
        match self {
            Self::Style => "Style",
            Self::Intensity => "Intensity",
            Self::Tone => "Tone",
            Self::Structure => "Structure",
            Self::Paths => "Paths per hit",
            Self::Lightness => "Lightness",
            Self::Warmth => "Warmth",
            Self::Saturation => "Saturation",
            Self::Contrast => "Contrast",
            Self::Mask => "Affect",
            Self::Skin => "Skin structure",
            Self::Preset => "Preset hint",
            Self::View => "Diagnostic view",
        }
    }
}

fn row(buttons: &mut Vec<Button>, idx: i32, action: Action, title: &'static str, detail: &str) {
    buttons.push(
        Button::new(
            action,
            Rect(10, 134 + idx * 51, 500, 50),
            title,
            Kind::Setting,
        )
        .detail(detail),
    );
}

fn step(buttons: &mut Vec<Button>, idx: i32, field: Field, text: String, enabled: [bool; 2]) {
    let (y, h) = match field {
        Field::Paths | Field::Lightness | Field::Warmth | Field::Saturation | Field::Contrast => {
            (288 + (idx - 3) * 43, 40)
        }
        _ => (135 + idx * 51, 46),
    };
    for (i, (delta, x, label)) in [(-1, 238, "−"), (1, 462, "+")].into_iter().enumerate() {
        buttons.push(
            Button::new(
                Action::Neural(Edit::Step(field, delta)),
                Rect(x, y, 48, h),
                label,
                Kind::Step,
            )
            .enabled(enabled[i]),
        );
    }
    buttons.push(
        Button::new(
            Action::Readout(field),
            Rect(10, y, 224, h),
            field.label(),
            Kind::Readout,
        )
        .detail(text)
        .enabled(false),
    );
}

fn strengths(buttons: &mut Vec<Button>, start: i32, values: [u8; 3]) {
    for (i, (key, v)) in [Field::Intensity, Field::Tone, Field::Structure]
        .into_iter()
        .zip(values)
        .enumerate()
    {
        step(
            buttons,
            start + i as i32,
            key,
            format!("{v}%"),
            [v > 0, v < 100],
        );
    }
}

impl Editor {
    pub(super) fn controls(self, n: Neural, buttons: &mut Vec<Button>) {
        let toggle = |v| Action::Neural(v);
        let open = |p| Action::Open(Page::Neural(p));
        let both = [true; 2];
        match self {
            Self::Main => {
                row(
                    buttons,
                    0,
                    toggle(Edit::Enable),
                    "Neural Rendering",
                    on(n.enabled),
                );
                step(buttons, 1, Field::Style, format!("Style {}", n.style), both);
                strengths(buttons, 2, [n.intensity, n.tone, n.structure]);
                let label = if !n.layers.enabled {
                    "Off"
                } else if n.layers.mix == Layers::NATURAL.mix {
                    "Natural"
                } else {
                    "Custom"
                };
                row(buttons, 5, open(Self::Layers), "Surface layers", label);
                row(buttons, 6, open(Self::Advanced), "Advanced", "Mask & model");
            }
            Self::Advanced => {
                let m = match n.mask {
                    Mask::Full => "Whole image",
                    Mask::Surfaces => "Surfaces",
                    Mask::Opaque => "Opaque",
                };
                step(buttons, 0, Field::Mask, m.into(), both);
                row(
                    buttons,
                    1,
                    toggle(Edit::Automatic),
                    "Automatic mask",
                    on(n.auto_mask),
                );
                step(
                    buttons,
                    2,
                    Field::Skin,
                    format!("{}%", n.skin),
                    [n.skin > 0, n.skin < 100],
                );
                let label = if n.preset == 0 {
                    "Automatic".into()
                } else {
                    format!("Hint {}", char::from(b'A' + n.preset - 1))
                };
                step(buttons, 3, Field::Preset, label, both);
                let v = if n.layers.enabled {
                    n.layers.view
                } else {
                    View::Beauty
                };
                step(buttons, 4, Field::View, v.label().into(), both);
                use crate::nvidia::NeuralStage::{After, Before};
                let stage = match n.stage {
                    Before => "Before upscale",
                    After => "After upscale",
                };
                row(buttons, 5, toggle(Edit::Order), "Processing order", stage);
            }
            Self::Layers => {
                buttons.push(
                    Button::new(
                        toggle(Edit::UseLayers),
                        Rect(10, 134, 245, 42),
                        "Use layers",
                        Kind::Setting,
                    )
                    .detail(on(n.layers.enabled)),
                );
                buttons.push(Button::new(
                    toggle(Edit::Natural),
                    Rect(265, 134, 245, 42),
                    "Restore defaults",
                    Kind::Secondary,
                ));
                for layer in Layer::ALL {
                    let i = layer as i32;
                    let mix = n.layers.mix[i as usize];
                    let info = if mix.paths > 0 {
                        format!("{}×", mix.paths)
                    } else {
                        format!("{}%", mix.intensity)
                    };
                    let r = Rect(10 + 255 * (i % 2), 184 + 30 * (i / 2), 245, 29);
                    buttons.push(
                        Button::new(
                            open(Self::Layer(layer)),
                            r,
                            layer.name(),
                            Kind::Swatch(layer),
                        )
                        .detail(info),
                    );
                }
            }
            Self::Layer(layer) => {
                let m = n.layers.mix[layer as usize];
                strengths(buttons, 0, [m.intensity, m.tone, m.structure]);
                for (i, (key, v)) in [
                    (Field::Lightness, m.colour.lightness),
                    (Field::Warmth, m.colour.warmth),
                    (Field::Saturation, m.colour.saturation),
                    (Field::Contrast, m.colour.contrast),
                ]
                .into_iter()
                .enumerate()
                {
                    let value = if v == 0 {
                        "Neutral".into()
                    } else {
                        format!("{v:+}")
                    };
                    step(buttons, 3 + i as i32, key, value, [v > -50, v < 50]);
                }
                if layer.scatters() {
                    let t = if m.paths == 0 {
                        if layer == Layer::Water {
                            "Auto (2×)".into()
                        } else {
                            "Auto".into()
                        }
                    } else {
                        format!("{}×", m.paths)
                    };
                    step(buttons, 7, Field::Paths, t, both);
                }
                buttons.push(
                    Button::new(
                        toggle(Edit::Reset),
                        Rect(10, 505, 214, 42),
                        "Reset layer",
                        Kind::Secondary,
                    )
                    .enabled(m != Layers::NATURAL.mix[layer as usize]),
                );
            }
        }
    }
}
