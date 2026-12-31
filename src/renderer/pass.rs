//! The programs of a picture by name: which of them a place needs, and how
//! each one is made.
use super::{Form, Settings};
use crate::{dlss::Mode, gpu::Gpu};

/// Their order is also that of the list in which `Programs` keeps them.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(usize)]
pub(super) enum Pass {
    /// The path tracer, unless the card can regroup rays (launch.rs).
    Trace,
    /// Shows the picture without DLSS.
    Resolve,
    /// Brings the last picture to its new place.
    Reproject,
    FilterFine,
    /// Samples between the pixels where things end.
    Edges,
    Transmission,
    EdgeSupport,
    GlassEdges,
    /// Adds up the rays of a replay.
    Counters,
    FilterMiddle,
    FilterWide,
    Burn,
    FireDistribution,
    FireSamples,
    CloudNoise,
    Air,
    Clouds,
    CloudShadow,
    Breeze,
    RainCatch,
    RainFall,
    Listen,
    FireReach,
    /// How bright the picture is (meter.rs).
    Meter,
}

macro_rules! module {
    ($name:literal) => {
        include_bytes!(concat!(env!("OUT_DIR"), "/", $name, ".spv")).as_slice()
    };
}

/// A module that has no constant 0.
const NO_PROFILE: u32 = u32::MAX;

impl Pass {
    pub const ALL: [Self; 24] = [
        Self::Trace,
        Self::Resolve,
        Self::Reproject,
        Self::FilterFine,
        Self::Edges,
        Self::Transmission,
        Self::EdgeSupport,
        Self::GlassEdges,
        Self::Counters,
        Self::FilterMiddle,
        Self::FilterWide,
        Self::Burn,
        Self::FireDistribution,
        Self::FireSamples,
        Self::CloudNoise,
        Self::Air,
        Self::Clouds,
        Self::CloudShadow,
        Self::Breeze,
        Self::RainCatch,
        Self::RainFall,
        Self::Listen,
        Self::FireReach,
        Self::Meter,
    ];

    // The reconstruction backend and the geometry class are fixed for
    // this renderer, including across resize. Do not compile a traversal
    // program whose dispatch is unreachable in this configuration.
    pub fn needed(self, mode: Mode, form: Form) -> bool {
        let reference = mode == Mode::REFERENCE;
        let Form {
            glass,
            outdoor,
            fire,
            living,
            ..
        } = form;
        match self {
            Self::Resolve | Self::Edges => reference,
            Self::Transmission => glass,
            // Only the test room asks for these.
            Self::EdgeSupport => reference && !outdoor,
            Self::GlassEdges => reference && !outdoor && glass,
            // A hearth can be lit in a studio too.
            Self::Burn | Self::FireDistribution | Self::FireSamples | Self::FireReach => fire,
            Self::CloudNoise
            | Self::Air
            | Self::Clouds
            | Self::CloudShadow
            | Self::Breeze
            | Self::RainCatch
            | Self::RainFall
            | Self::Listen => outdoor,
            Self::Meter => living,
            Self::Trace
            | Self::Reproject
            | Self::FilterFine
            | Self::FilterMiddle
            | Self::FilterWide
            | Self::Counters => true,
        }
    }

    /// Pixels in a group of a pass over the film. No pixel sees the others
    /// of its group in the passes that leave this open. The shape decides
    /// how they walk through memory and how many the card has under way.
    pub fn group(self, g: &Gpu) -> [u32; 2] {
        let shape = match self {
            Self::Reproject | Self::FilterMiddle => [16, 8],
            Self::FilterFine => [32, 4],
            Self::FilterWide => [64, 16],
            Self::Meter => [32, 18],
            _ => [8, 8],
        };
        if shape[0] * shape[1] <= g.group_threads {
            shape
        } else {
            [8, 8]
        }
    }

    pub fn module(self, form: Form) -> &'static [u8] {
        match self {
            Self::Trace => module!("trace"),
            Self::Resolve => module!("resolve"),
            Self::Reproject => module!("reproject"),
            Self::FilterFine | Self::FilterMiddle | Self::FilterWide => module!("atrous"),
            Self::Edges if form.outdoor => module!("field_edges"),
            Self::Edges => module!("coverage"),
            Self::Transmission => module!("transmission"),
            Self::EdgeSupport => module!("support"),
            Self::GlassEdges => module!("glass_aa"),
            Self::Counters => module!("counters"),
            Self::Burn => module!("burn"),
            Self::FireDistribution => module!("fire_distribution"),
            Self::FireSamples => module!("fire_samples"),
            Self::CloudNoise => module!("cloud_noise"),
            Self::Air => module!("air"),
            Self::Clouds => module!("clouds"),
            Self::CloudShadow => module!("cloud_shadow"),
            Self::Breeze => module!("breeze"),
            Self::RainCatch => module!("rain_catch"),
            Self::RainFall => module!("rain_fall"),
            Self::Listen => module!("listen"),
            Self::FireReach => module!("fire_reach"),
            Self::Meter => module!("meter"),
        }
    }

    /// Constant 0 of its module.
    pub fn profile(self, settings: &Settings, form: Form) -> u32 {
        match self {
            Self::Trace => {
                let bits = [settings.temporal, form.glass, form.fill, form.portal];
                (0..).zip(bits).map(|(i, bit)| u32::from(bit) << i).sum()
            }
            // How far apart the pixels lie that it takes together.
            Self::FilterFine => 0,
            Self::FilterMiddle => 1,
            Self::FilterWide => 2,
            Self::Edges if !form.outdoor => u32::from(form.free_canopy),
            Self::EdgeSupport => u32::from(form.free_canopy),
            _ => NO_PROFILE,
        }
    }

    /// What the speed figures call it, if it works on the film.
    pub fn name(self) -> &'static str {
        match self {
            Self::Reproject => "reproject",
            Self::FilterFine => "filter 1",
            Self::FilterMiddle => "filter 2",
            Self::FilterWide => "filter 3",
            Self::Transmission => "transmission",
            _ => "edges",
        }
    }

    /// Where a replay keeps the time of a pass that rebuilds the picture.
    pub fn slot(self) -> Option<usize> {
        const ORDER: [Pass; 8] = [
            Pass::Transmission,
            Pass::Reproject,
            Pass::FilterFine,
            Pass::FilterMiddle,
            Pass::FilterWide,
            Pass::Edges,
            Pass::EdgeSupport,
            Pass::GlassEdges,
        ];
        ORDER.iter().position(|it| *it == self)
    }
}

#[test]
fn the_list_has_every_pass_at_its_own_number() {
    for (i, pass) in Pass::ALL.into_iter().enumerate() {
        assert_eq!(pass as usize, i);
    }
}
