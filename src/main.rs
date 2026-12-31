// Nobody who opens the game wants a console beside it.
#![cfg_attr(all(windows, not(test)), windows_subsystem = "windows")]

mod accel;
mod beasts;
mod beside;
mod bread;
mod bulk;
mod clock;
mod combat;
mod combined;
mod crash;
mod crowd;
mod dlss;
#[cfg(test)]
mod fibre_test;
mod footing;
mod gate;
mod gpu;
mod heap;
mod legend;
mod menu;
mod motion;
mod nvidia;
mod pad;
// The systems of the living village take it up one after the other.
mod parish;
mod people;
mod places;
mod pond;
mod present;
mod renderer;
mod replay;
#[cfg(test)]
mod room_test;
mod scene;
mod site;
mod sound;
#[cfg(test)]
mod textile_test;
mod title;
mod tour;
mod tree;
#[cfg(test)]
mod tree_test;
mod upscaler;
mod viewer;
mod visits;
mod ways;
mod weather;
mod week;

use anyhow::{Context, Result, bail, ensure};
use gpu::Gpu;
use renderer::{Curve, Renderer, Settings};
use scene::Scene;
use serde_json::json;
use std::{
    env,
    fs::{self, File},
    io::{BufWriter, Write},
    path::{Path, PathBuf},
    time::Instant,
};

#[global_allocator]
static HEAP: heap::Heap = heap::Heap;

const HELP: &str = "EnglandRPG | Wharram Percy
englandrpg --village [viewer options]  (walk West Row)
englandrpg --york --live FILE [viewer options]  (from Monk Bar to the Thursday Market)
englandrpg --showroom --resident FILE --opponent FILE [viewer options]
englandrpg --play [viewer options]  (defaults to the prepared opening)\nenglandrpg <scene.json | V01.treegen> [--view | --output STEM | --sequence DIR]
  --camera EYE_X,Y,Z AIM_X,Y,Z HFOV [--grounded]  --elder V01.treegen --leaf-normals authored|surface
  --width 384 --height 384 --samples 64 --batch 1 --depth 12 --seed 1
  --warmup 0 --power 1 --exposure 0 --adapter NAME
  --weather fair|overcast|drizzle|rain|downpour|clearing|shower
  --mute  disable live sound     --soundtrack  mix 60 Hz Village route to WAV
  --phase 0..1 --wind SECONDS --rebuild --uniform --micromap auto|0..6
  --nee 1|2|4|8|16|32 --bounce-nee 1|2|4|8 --coverage 0|2|4|8|16
  --frames 120 --route FILE --record timing|counters|movie|layers|surfaces|analysis|reference --temporal
  --passes           also time each GPU pass and CPU section of a timing replay, --bench or list
  --mesh-merge DIR  compile the supplied scene into path-traced geometry pages and exit
  --pack-crowd      put the near forms of the people in the supplied cast into one file beside it and exit
  --mesh-stream DIR  load those pages in place of the source vertex/index file
  --mesh-cache-mib N  limit immutable shading vertices in device memory, 0 keeps all resident
  --plantings FILE   append transforms for a site's existing TreeGen species
  --resident FILE    add one fitted HumanGenProc exterior to a Village inspection
  --opponent FILE    add a second fitted resident and enable sword combat
  --neighbour FILE   add somebody who only lives there, up to two
  --work             four days of work for a sword, with the opponent as the smith
  --live FILE        the living village, with the player and all the others in a cast FILE
  --hour H           with --live, begin at this hour, such as 21.5
  --live-state FILE  with --live, go on from this file and save there
  --place NAME SCENE CAST  with --live, a place that a road leads to, such as york
  --winter NAME SCENE      the scene of one of these places from November to March
  --grip N           available grip pressure in percent (0–100, default 100)
  --thumb N          thumb opposition, same scale as --grip
  --shoulder N | --elbow N | --wrist N   joint strength in percent
  --lead-leg N | --rear-leg N | --traction N   leg support and surface grip in percent
                     Starting values for the player. Options > Fight physics changes both men
  --third-person     control the fitted resident in the live Village
                     --smoke-village DIR [--record movie] checks the player
  --sky-coverage 0|4|8  sample sky visibility at foliage edges (default 8 for display)
  --regroup auto|off  regroup paths by surface where the card can (default auto)
  --join on|off       let fixed outdoor meshes share one ray structure (default on)
  --hair threads|triangles  draw hair as round threads where the card can (default threads)
  --upscaler dlss  --dlss quality|balanced|performance|ultra-performance|dlaa
  --dlss-model auto|j|k|l|m  --ray-reconstruction off|auto|d|e|f
  --reflex off|on|boost  --frame-generation off|2x|3x|4x|5x|6x  --vsync off|on
      Live windows only. Frame Generation requires Reflex and VSync off.
  --dlss-nr off|on  --nr-stage before|after  --nr-style 0|1|2  --nr-preset auto|a..g
  --nr-intensity 0..100  --nr-tone 0..100  --nr-structure 0..100
  --nr-mask full|surfaces|opaque  --nr-auto-mask off|on  --nr-skin 0..100
  --nr-profile uniform|natural  --nr-layer NAME=INTENSITY,TONE,STRUCTURE,PATHS
                 PATHS is 0 for Auto, or 1, 2 or 4 paths at the visible hit
  --nr-colour NAME=LIGHTNESS,WARMTH,SATURATION[,CONTRAST]  (-50..50 each)
  --nr-soft-colour off|on  blend these colours over a few pixels, for thin twigs before a sky
  --nr-view beauty|layers|samples|intensity|tone|structure|depth
  --fullscreen  fit the selected output resolution to the desktop without cropping
  --keyframes 0,4,58   retain movie PNGs, display layers or analysis at zero-based indices
  --display final|raw|spatial|age|motion|direct|indirect|glossy --animate --walk --tour
  --experiment  enable independent test controls in the viewer
  --filter --linear|--reinhard|--filmic --validate --smoke-frames N
  --smoke-pause  hidden pause, takeover and power checks with --play or --tour
  --smoke-village DIR  hidden review of mode changes and handling, write new PNG files
  --smoke-menu DIR  hidden menu, resolution rollback and upscaler test
  --review-live N  hidden live pacing and control checks for 32 to 10000 frames
  --bench FILE     speed figures instead, on a scripted walk or fight (tools/bench.py)
  --pictures N     with --bench, digest every picture and save each Nth, no speed figures
  --check-generation N  visible Frame Generation check, auto-closes after 32 to 600 frames
Click to look, Tab toggles mouse look, wheel zooms. WASD walks, Shift runs.
Esc opens the menu. Options includes resolution, display mode, upscaler and mouse controls.
Use Viewpoints to visit the village and Scene controls to reset, follow a walk or change lighting.
X at the board to lift the trough or set it down at the oven. X at a gate leaf to swing or stop it.
Q/E fly down/up, arrows look. Camera input takes over the walk.
Studio shortcuts: Space clock, F6 shake, M prop, U/I panels, N fire, O power.
J/K move the panel or shutter, L/G resume motion. R resets. F11 toggles fullscreen.
F final/raw/spatial, T history age/motion, V light components, [ ] exposure.";

#[derive(Clone)]
struct Options {
    path: PathBuf,
    mesh_stream: Option<PathBuf>,
    plantings: Option<PathBuf>,
    resident: Option<PathBuf>,
    opponent: Option<PathBuf>,
    neighbours: Vec<PathBuf>,
    combat: combat::Settings,
    third_person: bool,
    /// The week in which he earns his sword, instead of a fight.
    work: bool,
    /// Who lives in the living village.
    cast: Option<parish::Cast>,
    cast_file: Option<PathBuf>,
    /// Where the roads lead that leave this place.
    places: Vec<places::Site>,
    /// The scenes of this place in summer and in winter, if it has two.
    seasons: Option<[PathBuf; 2]>,
    hour: Option<f64>,
    state: Option<PathBuf>,
    elder: Option<PathBuf>,
    leaf_normals: tree::LeafNormals,
    camera: Option<scene::Camera>,
    grounded: bool,
    time: motion::Time,
    weather: weather::Weather,
    mute: bool,
    soundtrack: bool,
    sequence: replay::Sequence,
    animate: bool,
    experiment: bool,
    walk: bool,
    tour: bool,
    output: Option<PathBuf>,
    width: u32,
    height: u32,
    samples: u32,
    warmup: u32,
    batch: u32,
    adapter: String,
    validate: bool,
    smoke: u32,
    smoke_pause: bool,
    smoke_village: Option<PathBuf>,
    smoke_menu: Option<PathBuf>,
    review_live: Option<u32>,
    bench: Option<PathBuf>,
    pictures: Option<u32>,
    passes: bool,
    check_generation: Option<u32>,
    settings: Settings,
    upscaler: Option<upscaler::Upscaler>,
    nvidia: nvidia::Overrides,
    restore_display: bool,
    /// What the start menu shows, for a game that begins there.
    menu: Option<viewer::preferences::Preferences>,
    fullscreen: bool,
}

impl Options {
    fn parse(mut args: impl Iterator<Item = String>) -> Result<Self> {
        let path = args.next().context(HELP)?.into();
        let mut s = Self {
            path,
            mesh_stream: None,
            plantings: None,
            resident: None,
            opponent: None,
            neighbours: vec![],
            combat: Default::default(),
            third_person: false,
            work: false,
            cast: None,
            cast_file: None,
            places: vec![],
            seasons: None,
            hour: None,
            state: None,
            elder: None,
            leaf_normals: tree::LeafNormals::Authored,
            camera: None,
            grounded: false,
            time: motion::Time::default(),
            weather: weather::Weather::default(),
            mute: false,
            soundtrack: false,
            sequence: replay::Sequence::default(),
            animate: false,
            experiment: false,
            walk: false,
            tour: false,
            output: None,
            width: 0,
            height: 0,
            samples: 64,
            warmup: 0,
            batch: 1,
            adapter: String::new(),
            validate: false,
            smoke: 0,
            smoke_pause: false,
            smoke_village: None,
            smoke_menu: None,
            review_live: None,
            bench: None,
            pictures: None,
            passes: false,
            check_generation: None,
            upscaler: None,
            nvidia: nvidia::Overrides::default(),
            restore_display: false,
            menu: None,
            fullscreen: false,
            settings: Settings {
                dlss: dlss::Mode::REFERENCE,
                depth: 12,
                seed: 1,
                filter: false,
                bgra: false,
                exposure: 0.,
                curve: Curve::Linear,
                power: 1.,
                rebuild: false,
                regroup: true,
                join: true,
                threads: true,
                micromap: Some(0),
                uniform: false,
                nee: 1,
                coverage: 4,
                sky_coverage: 0,
                mesh_cache_mib: 0,
                bounce_nee: 1,
                temporal: false,
                debug_view: 0,
            },
        };
        let mut view = false;
        let mut smoke_frames = None;
        let mut wind = None;
        let mut sky_coverage = None;
        let mut specified = false;
        let mut winters: Vec<(String, PathBuf)> = vec![];
        while let Some(name) = args.next() {
            let mut next = || {
                args.next()
                    .with_context(|| format!("missing value after {name}"))
            };
            match name.as_str() {
                "--view" => view = true,
                "--fullscreen" => s.fullscreen = true,
                "--mesh-stream" => {
                    ensure!(s.mesh_stream.is_none(), "repeated --mesh-stream");
                    s.mesh_stream = Some(next()?.into());
                }
                "--plantings" => {
                    ensure!(s.plantings.is_none(), "repeated --plantings");
                    s.plantings = Some(next()?.into());
                }
                "--grip" => s.combat.grip = next()?.parse()?,
                "--wrist" => s.combat.wrist = next()?.parse()?,
                "--shoulder" => s.combat.shoulder = next()?.parse()?,
                "--elbow" => s.combat.elbow = next()?.parse()?,
                "--traction" => s.combat.traction = next()?.parse()?,
                "--lead-leg" => s.combat.legs[0] = next()?.parse()?,
                "--rear-leg" => s.combat.legs[1] = next()?.parse()?,
                "--thumb" => s.combat.fingers[4] = next()?.parse()?,
                "--opponent" => {
                    ensure!(s.opponent.is_none(), "repeated --opponent");
                    s.opponent = Some(next()?.into());
                }
                "--neighbour" => s.neighbours.push(next()?.into()),
                "--resident" => {
                    ensure!(s.resident.is_none(), "repeated --resident");
                    s.resident = Some(next()?.into());
                }
                "--third-person" => s.third_person = true,
                "--work" => s.work = true,
                "--live" => {
                    ensure!(s.cast.is_none(), "repeated --live");
                    let file = PathBuf::from(next()?);
                    s.cast = Some(parish::Cast::read(&file)?);
                    s.cast_file = Some(file);
                }
                "--hour" => s.hour = Some(next()?.parse()?),
                "--live-state" => s.state = Some(next()?.into()),
                "--place" => {
                    let site = places::Site::new(&next()?, next()?.into(), next()?.into())?;
                    ensure!(!s.reaches().contains(&site.place), "repeated --place");
                    s.places.push(site);
                }
                "--winter" => winters.push((next()?, next()?.into())),
                "--elder" => s.elder = Some(next()?.into()),
                "--leaf-normals" => {
                    s.leaf_normals = match next()?.as_str() {
                        "authored" => tree::LeafNormals::Authored,
                        "surface" => tree::LeafNormals::Surface,
                        _ => bail!("expected --leaf-normals authored or surface"),
                    }
                }
                "--grounded" => s.grounded = true,
                "--camera" => {
                    let triple = |s: String| -> Result<glam::Vec3> {
                        let xyz = s
                            .split(',')
                            .map(str::parse::<f32>)
                            .collect::<Result<Vec<_>, _>>()?;
                        ensure!(xyz.len() == 3, "expected comma-separated coordinates");
                        Ok(glam::Vec3::from_slice(&xyz))
                    };
                    s.camera = Some(scene::Camera::new(
                        triple(next()?)?,
                        triple(next()?)?,
                        next()?.parse()?,
                    )?);
                }
                "--output" => s.output = Some(next()?.into()),
                "--width" => s.width = next()?.parse()?,
                "--height" => s.height = next()?.parse()?,
                "--samples" => {
                    s.samples = next()?.parse()?;
                    specified = true;
                }
                "--temporal" => s.settings.temporal = true,
                "--dlss"
                | "--dlss-model"
                | "--ray-reconstruction"
                | "--dlss-nr"
                | "--nr-stage"
                | "--nr-style"
                | "--nr-preset"
                | "--nr-intensity"
                | "--nr-tone"
                | "--nr-structure"
                | "--nr-skin"
                | "--nr-auto-mask"
                | "--nr-mask"
                | "--nr-profile"
                | "--nr-layer"
                | "--nr-colour"
                | "--nr-soft-colour"
                | "--nr-view"
                | "--reflex"
                | "--frame-generation"
                | "--dynamic-fps"
                | "--vsync" => s.nvidia.set(&name, &next()?)?,
                "--upscaler" => s.upscaler = Some(upscaler::Upscaler::parse(&next()?)?),
                "--animate" => s.animate = true,
                "--experiment" => s.experiment = true,
                "--walk" | "--tour" => {
                    s.tour |= name == "--tour";
                    s.animate = true;
                    s.walk = true;
                }
                "--sequence" => s.sequence.output = Some(next()?.into()),
                "--route" => s.sequence.path = Some(next()?.into()),
                "--frames" => s.sequence.count = Some(next()?.parse()?),
                "--keyframes" => {
                    ensure!(s.sequence.keyframes.is_none(), "repeated --keyframes");
                    s.sequence.keyframes = Some(replay::keyframes(&next()?)?);
                }
                "--record" => {
                    s.sequence.record = match next()?.as_str() {
                        "timing" => replay::Record::Timing,
                        "counters" => replay::Record::Counters,
                        "movie" => replay::Record::Movie,
                        "layers" => replay::Record::Layers,
                        "surfaces" => replay::Record::Surfaces,
                        "analysis" => replay::Record::Analysis,
                        "reference" => replay::Record::Reference,
                        _ => bail!("unknown sequence output"),
                    }
                }
                "--display" => {
                    s.settings.debug_view = match next()?.as_str() {
                        "final" => 0,
                        "raw" => 1,
                        "spatial" => 2,
                        "age" => 3,
                        "motion" => 4,
                        "direct" => 5,
                        "indirect" => 6,
                        "glossy" => 7,
                        _ => bail!("unknown display"),
                    }
                }
                "--batch" => s.batch = next()?.parse()?,
                "--warmup" => s.warmup = next()?.parse()?,
                "--depth" => s.settings.depth = next()?.parse()?,
                "--seed" => s.settings.seed = next()?.parse()?,
                "--power" => s.settings.power = next()?.parse()?,
                "--phase" => s.time = motion::Time::at(next()?.parse()?),
                "--weather" => s.weather = next()?.parse()?,
                "--mute" => s.mute = true,
                "--soundtrack" => s.soundtrack = true,
                "--wind" => wind = Some(next()?.parse()?),
                "--rebuild" => s.settings.rebuild = true,
                "--regroup" => {
                    s.settings.regroup = match next()?.as_str() {
                        "auto" => true,
                        "off" => false,
                        _ => bail!("expected --regroup auto or off"),
                    }
                }
                "--join" => {
                    s.settings.join = match next()?.as_str() {
                        "on" => true,
                        "off" => false,
                        _ => bail!("expected --join on or off"),
                    }
                }
                "--hair" => {
                    s.settings.threads = match next()?.as_str() {
                        "threads" => true,
                        "triangles" => false,
                        _ => bail!("expected --hair threads or triangles"),
                    }
                }
                "--micromap" => {
                    let v = next()?;
                    s.settings.micromap = if v == "auto" { None } else { Some(v.parse()?) };
                }
                "--uniform" => s.settings.uniform = true,
                "--nee" => s.settings.nee = next()?.parse()?,
                "--coverage" => s.settings.coverage = next()?.parse()?,
                "--sky-coverage" => sky_coverage = Some(next()?.parse()?),
                "--mesh-cache-mib" => {
                    s.settings.mesh_cache_mib = next()?.parse()?;
                    ensure!(
                        s.settings.mesh_cache_mib <= 2048,
                        "expected 0..2048 MiB for the vertex cache"
                    );
                }
                "--bounce-nee" => s.settings.bounce_nee = next()?.parse()?,
                "--adapter" => s.adapter = next()?,
                "--exposure" => s.settings.exposure = next()?.parse()?,
                "--filter" => s.settings.filter = true,
                "--linear" => s.settings.curve = Curve::Linear,
                "--reinhard" => s.settings.curve = Curve::Reinhard,
                "--filmic" => s.settings.curve = Curve::Filmic,
                "--validate" => s.validate = true,
                "--smoke-frames" => smoke_frames = Some(next()?.parse()?),
                "--smoke-pause" => s.smoke_pause = true,
                "--smoke-village" => s.smoke_village = Some(next()?.into()),
                "--smoke-menu" => s.smoke_menu = Some(next()?.into()),
                "--review-live" => {
                    ensure!(s.review_live.is_none(), "repeated --review-live");
                    s.review_live = Some(next()?.parse()?);
                }
                "--bench" => s.bench = Some(next()?.into()),
                "--pictures" => s.pictures = Some(next()?.parse()?),
                "--passes" => s.passes = true,
                "--check-generation" => {
                    ensure!(s.check_generation.is_none(), "repeated --check-generation");
                    s.check_generation = Some(next()?.parse()?);
                }
                _ => bail!("unknown option {name}\n{HELP}"),
            }
        }
        let sequence = s.sequence.output.is_some();
        let live = !sequence && s.output.is_none();
        ensure!(!s.mute || live, "--mute applies to a live view");
        ensure!(
            !s.soundtrack || sequence && s.sequence.path.is_some(),
            "--soundtrack needs --sequence and a 60 Hz --route"
        );
        ensure!(
            !s.experiment || (live && !s.tour),
            "--experiment needs a live view without the fixed tour"
        );
        if let Some(count) = s.review_live {
            ensure!(
                live && (32..=10000).contains(&count)
                    && smoke_frames.is_none()
                    && !s.smoke_pause
                    && s.smoke_village.is_none()
                    && s.smoke_menu.is_none()
                    && s.warmup == 0
                    && s.settings.debug_view == 0
                    && s.settings.power > 0.,
                "--review-live needs 32 to 10000 live frames, positive power and the final display, with no smoke or warmup options"
            );
        }
        s.smoke = if s.smoke_menu.is_some() {
            ensure!(
                live && s.smoke_village.is_none()
                    && !s.smoke_pause
                    && !s.tour
                    && !s.walk
                    && s.warmup == 0
                    && smoke_frames.is_none()
                    && s.settings.debug_view == 0
                    && s.upscaler.is_none(),
                "--smoke-menu requires a standard live view and has its own schedule"
            );
            1
        } else if s.smoke_village.is_some() {
            ensure!(
                live && !s.smoke_pause
                    && !s.tour
                    && smoke_frames.is_none()
                    && s.warmup == 0
                    && s.settings.debug_view == 0
                    && s.camera.is_none(),
                "--smoke-village needs the regular village view and has its own schedule"
            );
            viewer::VILLAGE_FRAMES
        } else if s.smoke_pause {
            ensure!(
                live && s.tour && s.settings.debug_view == 0 && s.settings.power > 0.,
                "--smoke-pause requires --play or --tour, positive power and the final temporal view"
            );
            ensure!(
                smoke_frames.is_none() && s.warmup == 0,
                "--smoke-pause has a fixed duration, omit --smoke-frames and --warmup"
            );
            viewer::PAUSE_FRAMES
        } else {
            smoke_frames.unwrap_or(0)
        };
        ensure!(
            !(sequence && s.output.is_some()) && (live || !(view || s.smoke > 0 || s.animate)),
            "choose viewer, capture or sequence"
        );
        ensure!(
            s.sequence.keyframes.is_none()
                || (sequence
                    && matches!(
                        s.sequence.record,
                        replay::Record::Analysis
                            | replay::Record::Movie
                            | replay::Record::Layers
                            | replay::Record::Surfaces
                    )),
            "--keyframes requires --sequence and --record analysis, movie, layers or surfaces"
        );
        ensure!(
            s.sequence.record != replay::Record::Layers
                || (s.sequence.keyframes.is_some() && s.settings.debug_view == 0),
            "use --record layers with --keyframes and the final display"
        );
        ensure!(
            sequence
                || (s.sequence.count.is_none()
                    && s.sequence.path.is_none()
                    && (s.sequence.record == replay::Record::Timing
                        || (s.smoke_village.is_some()
                            && s.third_person
                            && s.sequence.record == replay::Record::Movie))),
            "use --sequence with route settings"
        );
        ensure!(
            !s.passes
                || s.bench.is_some()
                || s.smoke_village.is_some()
                || (sequence && s.sequence.record == replay::Record::Timing),
            "--passes splits a timing replay, --bench or a played list"
        );
        ensure!(
            s.bench.is_none() || s.review_live.is_some_and(|n| n >= 120),
            "--bench needs --review-live with at least 120 frames"
        );
        ensure!(
            s.pictures.is_none() || s.bench.is_some(),
            "--pictures belongs to --bench"
        );
        ensure!(
            s.output.is_none() || !s.settings.temporal,
            "use --sequence to inspect temporal reconstruction"
        );
        // Gameplay, window diagnostics, movies and presentation timings
        // follow the same pipeline. Raw numerical files have no upscaler.
        ensure!(!s.fullscreen || live, "--fullscreen requires a live view");
        if let Some(count) = s.check_generation {
            ensure!(
                live && s.smoke == 0
                    && s.review_live.is_none()
                    && (32..=600).contains(&count)
                    && s.nvidia.permits_generation(),
                "--check-generation requires a live window, active Frame Generation and 32 to 600 frames"
            );
            s.mute = true;
        }
        let presented = live
            || (sequence
                && matches!(
                    s.sequence.record,
                    replay::Record::Movie
                        | replay::Record::Layers
                        | replay::Record::Surfaces
                        | replay::Record::Timing
                        | replay::Record::Counters
                ));
        s.settings.sky_coverage = sky_coverage.unwrap_or(if presented { 8 } else { 0 });
        if presented {
            s.settings.temporal = true;
            ensure!(
                live || !s.nvidia.for_window(),
                "frame generation, Reflex and VSync require a live window"
            );
            let graphics = s.nvidia.apply(nvidia::Nvidia::default())?;
            // Presentation capabilities belong to the live physical device.
            // Resolve them once the window and adapter have been selected.
            s.settings.dlss = s.upscaler.unwrap_or_default().mode(graphics.reconstruction);
        } else {
            ensure!(
                s.nvidia == nvidia::Overrides::default() && s.upscaler.is_none(),
                "raw film exports cannot include reconstruction, use --record movie for display frames"
            );
        }
        ensure!(
            !s.grounded || (live && s.camera.is_some()),
            "--grounded needs a live --camera start"
        );
        ensure!(
            !s.walk || s.camera.is_none(),
            "--walk uses the scene camera"
        );
        if let Some(cast) = s.cast.clone() {
            ensure!(
                s.resident.is_none()
                    && s.opponent.is_none()
                    && s.neighbours.is_empty()
                    && !s.work
                    && s.smoke_menu.is_none(),
                "--live brings its own people and has no menu review"
            );
            s.lives(cast);
            s.third_person = true;
        }
        for (place, scene) in winters {
            s.has_winter(&place, scene)?;
        }
        ensure!(
            s.places.is_empty()
                || s.cast.is_some()
                    && s.places.len() < parish::Place::ALL.len()
                    && s.mesh_stream.is_none()
                    && s.elder.is_none(),
            "--place needs --live and a scene of its own for each place"
        );
        ensure!(
            s.hour
                .is_none_or(|h| (0.0..24.).contains(&h) && s.cast.is_some()),
            "--hour needs --live and lies between 0 and 24"
        );
        ensure!(
            s.state.is_none() || s.cast.is_some(),
            "--live-state needs --live"
        );
        ensure!(
            s.opponent.is_none() || s.third_person,
            "--opponent requires --third-person"
        );
        ensure!(
            s.neighbours.is_empty() || s.third_person,
            "--neighbour requires --third-person"
        );
        ensure!(
            !s.work
                || (s.opponent.is_some()
                    && s.bench.is_none()
                    && s.review_live.is_none()
                    && s.smoke_menu.is_none()),
            "--work needs --opponent for the smith and has no timing or menu review"
        );
        s.combat.validate(s.opponent.is_some())?;
        if s.third_person {
            ensure!(
                live && s.resident.is_some()
                    && s.camera.is_none()
                    && !s.walk
                    && !s.tour
                    && !s.experiment
                    && !s.smoke_pause,
                "--third-person requires a live view and --resident with no camera route"
            );
            s.animate = true;
        }
        ensure!(
            s.settings.temporal || s.settings.debug_view == 0,
            "display modes require temporal buffers"
        );
        if sequence && !specified {
            s.samples = 1;
        }
        if s.tour {
            s.time.wind = (tour::WIND_START + tour::PERIOD * f64::from(s.time.camera)) as f32;
        }
        if let Some(w) = wind {
            s.time.wind = w;
        }
        s.time.validate()?;
        if s.width == 0 {
            s.width = if s.output.is_some() { 384 } else { 800 };
        }
        if s.height == 0 {
            s.height = s.width;
        }
        ensure!(
            (1..=8192).contains(&s.width)
                && (1..=8192).contains(&s.height)
                && (1..=32).contains(&s.settings.depth)
                && s.settings.micromap.is_none_or(|level| level <= 6)
                && matches!(s.settings.nee, 1 | 2 | 4 | 8 | 16 | 32)
                && matches!(s.settings.coverage, 0 | 2 | 4 | 8 | 16)
                && (s.settings.sky_coverage == 0
                    || (presented && matches!(s.settings.sky_coverage, 4 | 8)))
                && matches!(s.settings.bounce_nee, 1 | 2 | 4 | 8)
                && (1..=8).contains(&s.batch)
                && (1..=65536).contains(&s.samples)
                && s.warmup <= 10000
                && (s.smoke == 0 || (s.warmup < s.smoke && s.smoke <= 100000))
                && (-16.0..=16.).contains(&s.settings.exposure)
                && (0.0..=10000.).contains(&s.settings.power),
            "settings out of range"
        );
        Ok(s)
    }
}
fn stats(samples: &[f64]) -> serde_json::Value {
    let mut x = samples.to_vec();
    x.sort_by(f64::total_cmp);
    let rank = |p: usize| x[(x.len() * p).div_ceil(100) - 1];
    json!({"n":x.len(),"mean":x.iter().sum::<f64>()/x.len() as f64,
           "p50":rank(50),"p95":rank(95),"p99":rank(99),"max":rank(100)})
}
fn capture(o: &Options, scene: &Scene, stem: PathBuf) -> Result<()> {
    // The argument is a stem. Preserve decimals in phase and exposure tags.
    let output = |suffix: &str| {
        let mut path = stem.as_os_str().to_os_string();
        path.push(".");
        path.push(suffix);
        PathBuf::from(path)
    };
    if let Some(parent) = stem.parent() {
        fs::create_dir_all(parent)?;
    }
    let report_path = output("json");
    for extension in ["json", "png", "pfm"] {
        let target = output(extension);
        ensure!(!target.is_symlink(), "refusing to follow a capture symlink");
        if target.try_exists()? {
            ensure!(
                report_path.try_exists()? && target.is_file(),
                "choose a fresh stem, found an unrelated file"
            );
        }
    }
    if report_path.try_exists()? {
        ensure!(
            report_path.canonicalize()? != o.path.canonicalize()?,
            "choose an output distinct from scene"
        );
        let previous: serde_json::Value = serde_json::from_slice(&fs::read(&report_path)?)?;
        ensure!(
            previous.get("gpu_trace_ms").is_some(),
            "refusing to replace a non-render report"
        );
    }
    let g = Gpu::new(None, o.validate, &o.adapter)?;
    let init = Instant::now();
    let mut r = Renderer::new(&g, scene, o.width, o.height, o.settings)?;
    let mut pose = scene.pose(o.time)?;
    pose.weather = o.weather.sample(o.time.wind, true);
    if let Some(camera) = o.camera {
        pose.camera = camera;
    }
    let camera = pose.camera;
    r.set_pose(pose);
    let setup = init.elapsed().as_secs_f64() * 1000.;
    for _ in 0..o.warmup {
        r.samples = 0;
        r.render(o.batch, true, None)?;
    }
    r.samples = 0;
    let mut trace = Vec::new();
    let mut resolve = Vec::new();
    let mut cpu = Vec::new();
    let start = Instant::now();
    while r.samples < o.samples {
        let now = Instant::now();
        let ms = r.render(o.batch.min(o.samples - r.samples), true, None)?;
        cpu.push(now.elapsed().as_secs_f64() * 1000.);
        trace.push(ms[0]);
        resolve.push(ms[1]);
    }
    let elapsed = start.elapsed().as_secs_f64() * 1000.;
    let c = r.capture()?;
    let memory = g.memory_stats();
    let w = o.width as usize;
    ensure!(
        c.rgb.iter().flatten().all(|x| x.is_finite() && *x >= 0.),
        "negative or nonfinite output"
    );
    let mut pfm = BufWriter::new(File::create(output("pfm"))?);
    writeln!(pfm, "PF\n{} {}\n-1.0", o.width, o.height)?;
    let mut sum = [0f64; 3];
    for row in c.rgb.chunks_exact(w).rev() {
        for p in row {
            pfm.write_all(bytemuck::cast_slice(&p[..3]))?;
            for k in 0..3 {
                sum[k] += p[k] as f64;
            }
        }
    }
    pfm.flush()?;
    let mut enc = png::Encoder::new(
        BufWriter::new(File::create(output("png"))?),
        o.width,
        o.height,
    );
    enc.set_color(png::ColorType::Rgba);
    enc.set_depth(png::BitDepth::Eight);
    let mut writer = enc.write_header()?;
    writer.write_image_data(bytemuck::cast_slice(&c.pixels))?;
    writer.finish()?;
    let mut report = json!({"device":g.name,"driver_raw":g.driver,"timestamp_period_ns":g.timestamp_ns,
        "leaf_normals":o.leaf_normals,"leaf_response":tree::LEAF_RESPONSE,
        "bark_response":tree::BARK_RESPONSE,
        "opaque_response":renderer::OPAQUE_RESPONSE,
        "scene":o.path,"elder":o.elder,"width":o.width,"height":o.height,"samples":r.samples,"batch":o.batch,"seed":o.settings.seed,
        "eye":camera.eye.to_array(),"forward":camera.forward.to_array(),"fov":camera.fov,
        "motion":o.time,"weather":o.weather,"rebuild":o.settings.rebuild,
        "portal":scene.portal.is_some()&&!o.settings.uniform,"primary_nee":o.settings.nee,
        "bounce_nee":o.settings.bounce_nee,
        "exposure_ev":o.settings.exposure,"power":o.settings.power,
        "interior_ev":scene.site.iter().flat_map(|s| &s.interiors)
            .map(|zone|zone.adjustment(camera.eye)).fold(0.,f32::max),
        "max_vertices":o.settings.depth,"preview_filter":o.settings.filter,"warmup":o.warmup,
        "validation":o.validate,"as":r.place.world.report,"init_after_device_ms":setup,
        "gpu_trace_ms":stats(&trace),"gpu_resolve_ms":stats(&resolve),"cpu_submit_wait_ms":stats(&cpu),
        "capture_gpu_copy_ms":c.ms,"elapsed_ms":elapsed,"memory":memory,
        "path_rays":c.counts[0],"shadow_rays":c.counts[1],"mean_rgb":sum.map(|v|v/c.rgb.len() as f64)});
    report["curve"] = json!(o.settings.curve);
    report["reinhard"] = json!(o.settings.curve == Curve::Reinhard);
    drop(r);
    drop(g);
    ensure!(gpu::validation_errors() == 0, "validation errors recorded");
    println!("{report}");
    fs::write(report_path, serde_json::to_string_pretty(&report)? + "\n")?;
    Ok(())
}
// A prepared build can be double-clicked from any working directory.
fn village_args(dir: &std::path::Path) -> Vec<String> {
    site_args(&dir.join("holding/village.json"))
}

/// How a prepared place is shown, if it is there.
fn site_args(site: &std::path::Path) -> Vec<String> {
    if !site.is_file() || !site.with_extension("bin").is_file() {
        return Vec::new();
    }
    let mut args = vec![site.to_string_lossy().into_owned()];
    let plants = site.with_extension("plants.json");
    if plants.is_file() {
        args.extend(["--plantings".into(), plants.to_string_lossy().into_owned()]);
    }
    args.extend(
        [
            "--view",
            "--animate",
            "--leaf-normals",
            "surface",
            "--micromap",
            "auto",
            "--width",
            "1600",
            "--height",
            "900",
            "--nee",
            "2",
            "--bounce-nee",
            "1",
            "--depth",
            "8",
            "--coverage",
            "4",
            "--exposure",
            "0.95",
            "--filmic",
        ]
        .into_iter()
        .map(String::from),
    );
    args
}

fn launch_args(dir: &std::path::Path) -> Vec<String> {
    // prepare.ps1 -Review adds one directory below out. Only shared
    // fixtures may use that extra level. Prepared exports stay local.
    let mut fixtures = vec![dir.join("../fixtures")];
    if dir.ends_with("out/review") {
        fixtures.push(dir.join("../../fixtures"));
    }
    let scenes = ["seated/grain.json", "grain/grain.json"]
        .into_iter()
        .map(|name| (dir.join(name), true))
        .chain(
            fixtures
                .iter()
                .map(|root| (root.join("aperture/aperture.json"), false)),
        );
    for (scene, mapped) in scenes {
        if scene.is_file()
            && scene.with_extension("bin").is_file()
            && (!mapped || scene.with_extension("maps").is_file())
        {
            let mut args = vec![scene.to_string_lossy().into_owned()];
            if let Some(tree) = fixtures
                .iter()
                .map(|root| root.join("elder/V01.treegen"))
                .find(|path| path.is_file())
            {
                args.extend([
                    "--elder".into(),
                    tree.to_string_lossy().into_owned(),
                    "--leaf-normals".into(),
                    "surface".into(),
                    "--micromap".into(),
                    "auto".into(),
                ]);
            }
            args.extend(
                [
                    "--tour",
                    "--width",
                    "1600",
                    "--height",
                    "900",
                    "--nee",
                    "16",
                    "--bounce-nee",
                    "8",
                    "--exposure",
                    "1.65",
                    "--reinhard",
                ]
                .into_iter()
                .map(String::from),
            );
            return args;
        }
    }
    let jug = dir.join("studies/J01.json");
    if jug.is_file() {
        return vec![
            jug.to_string_lossy().into_owned(),
            "--view".into(),
            "--filter".into(),
        ];
    }
    Vec::new()
}

/// Optional cumulative startup timings include the scene read and the
/// first presented frame. Replay setup_ms covers only renderer creation.
fn load_mark(stage: impl std::fmt::Display) {
    title::mark(&stage);
    static START: std::sync::OnceLock<Option<Instant>> = std::sync::OnceLock::new();
    if let Some(t) =
        START.get_or_init(|| env::var_os("ENGLANDRPG_LOAD_TIMINGS").map(|_| Instant::now()))
    {
        // How much Windows can still promise shows what each step takes.
        eprintln!(
            "load {:10.3} ms {:6} MiB left  {stage}",
            t.elapsed().as_secs_f64() * 1000.,
            heap::left().unwrap_or(0) >> 20
        );
    }
}

fn main() {
    #[cfg(windows)]
    title::screen::join_console();
    crash::listen();
    let args: Vec<_> = env::args().skip(1).collect();
    let alone = args.is_empty();
    match crash::watch(|| play(args)) {
        Ok(()) => {}
        Err(reason) => {
            eprintln!("Error: {reason:?}");
            #[cfg(windows)]
            if alone || !title::screen::is_heard() {
                title::screen::tell(&format!("{reason:#}"));
            }
            std::process::exit(1);
        }
    }
}

/// The room with the physics of the fight.
fn showroom(args: Vec<String>) -> Vec<String> {
    let mut room = [
        "fixtures/arms/showroom.json",
        "--view",
        "--third-person",
        "--width",
        "1600",
        "--height",
        "900",
        "--depth",
        "8",
        "--nee",
        "2",
        "--bounce-nee",
        "1",
        "--exposure",
        "0.64",
        "--filmic",
    ]
    .map(str::to_owned)
    .to_vec();
    room.extend(args.into_iter().skip(1));
    room
}

/// Everything that a picture of this place needs from the disk.
fn read_scene(o: &Options) -> Result<Scene> {
    let shown = o.sequence.output.is_none() && o.output.is_none();
    if shown {
        // Before anybody waits for the village.
        gpu::check(&o.adapter)?;
        load_mark("card");
    }
    read(o, shown)
}

/// The same while another place is shown. The card is known by then.
fn read_beside_a_game(o: &Options) -> Result<Scene> {
    read(o, true)
}

fn read(o: &Options, shown: bool) -> Result<Scene> {
    let beasts = o.cast.iter().flat_map(|cast| &cast.beasts);
    let beasts: Vec<_> = beasts.map(|it| it.body.as_path()).collect();
    let added =
        (o.cast.iter()).flat_map(|cast| (cast.yard.iter().chain(&cast.rooms)).chain(&cast.land));
    let added: Vec<_> = added.map(PathBuf::as_path).collect();
    // Pictures of the studio show everybody in the form that he is made for.
    let crowd = (o.cast_file.as_ref()).map(|cast| cast.with_extension(crowd::EXTENSION));
    let crowd = crowd.filter(|file| {
        shown && o.settings.threads && file.is_file() && gpu::brings_crowds(&o.adapter)
    });
    let residents: Vec<_> = (o.resident.iter().chain(&o.opponent))
        .map(PathBuf::as_path)
        .collect();
    let neighbours: Vec<_> = o.neighbours.iter().map(PathBuf::as_path).collect();
    let objects = (o.cast.as_ref()).map_or(Ok(vec![]), |_| scene::objects::list())?;
    let pages = o.mesh_stream.as_deref();
    let wanted = scene::Wanted {
        pages: pages.map_or_else(Default::default, scene::mesh_merge::Input::Stream),
        plants: o.plantings.as_deref(),
        residents: &residents,
        neighbours: &neighbours,
        objects: &objects,
        added: &added,
        beasts: &beasts,
        crowd: crowd.as_deref(),
    };
    let mut scene = Scene::load_with(&o.path, wanted)?;
    if let Some(path) = &o.elder {
        scene = combined::with_elder(scene, path)?;
    }
    ensure!(
        scene.site.is_some() || o.weather == weather::Weather::Fair,
        "weather requires an outdoor site"
    );
    load_mark("scene");
    o.leaf_normals.apply(&mut scene)?;
    load_mark("leaf normals");
    if shown {
        // Reports of the studio name maps by their old addresses.
        let saved = scene.fold_maps()?;
        load_mark(format_args!("maps folded, {} MiB less", saved >> 18));
    }
    Ok(scene)
}

fn play(mut args: Vec<String>) -> Result<()> {
    load_mark("entry");
    if args.is_empty()
        && let Some(play) = title::Play::read()?
    {
        title::run(play)?;
        ensure!(gpu::validation_errors() == 0, "Vulkan reported errors");
        return Ok(());
    }
    // Without a size on the line the display is as he saved it.
    let restore_display = !(args.iter()).any(|arg| matches!(arg.as_str(), "--width" | "--height"));
    if args.first().is_some_and(|arg| arg == "--showroom") {
        args = showroom(args);
    } else if args.is_empty()
        || args
            .first()
            .is_some_and(|a| a == "--play" || a == "--village" || a == "--york")
    {
        let exe = env::current_exe()?;
        let dir = exe.parent().context("missing executable folder")?;
        let mut play = village_args(dir);
        if args.first().is_some_and(|a| a == "--york") {
            play = site_args(&dir.join("york/york.json"));
        }
        if args.first().is_some_and(|a| a == "--play") || (args.is_empty() && play.is_empty()) {
            play = launch_args(dir);
        }
        ensure!(
            !play.is_empty(),
            "No prepared scenes beside the executable. Run tools/prepare.ps1 in the project folder."
        );
        play.extend(args.into_iter().skip(1));
        args = play;
    }
    if args.is_empty() || args.iter().any(|a| a == "--help") {
        println!("{HELP}");
        return Ok(());
    }
    if let [scene, action, directory] = args.as_slice()
        && action == "--mesh-merge"
    {
        Scene::pack_mesh(scene.as_ref(), directory.as_ref())?;
        return Ok(());
    }
    if let [cast, action] = args.as_slice()
        && action == "--pack-crowd"
    {
        let cast = Path::new(cast);
        let men = parish::Cast::read(cast)?.men;
        let bodies: Vec<_> = men.into_iter().map(|man| man.body).collect();
        return crowd::pack::pack(&bodies, &cast.with_extension(crowd::EXTENSION));
    }
    let mut o = Options::parse(args.into_iter())?;
    o.go_on_where_saved()?;
    o.restore_display = restore_display && o.smoke == 0 && o.review_live.is_none();
    load_mark("options");
    let scene = read_scene(&o)?;
    if let Some(dir) = &o.sequence.output {
        replay::run(&o, scene, dir)?;
    } else if let Some(stem) = o.output.clone() {
        capture(&o, &scene, stem)?;
    } else {
        viewer::run(o, scene)?;
    }
    ensure!(gpu::validation_errors() == 0, "Vulkan reported errors");
    Ok(())
}

#[cfg(test)]
mod tests {
    #[test]
    fn third_person_owns_the_live_camera_and_can_record_its_review() {
        let parse = |s: &str| super::Options::parse(s.split_whitespace().map(str::to_owned));
        let live = "v --view --resident man.json --third-person";
        let o = parse(live).unwrap();
        assert!(o.third_person && o.animate && !o.walk);
        let o = parse(&format!("{live} --neighbour alan --neighbour richard")).unwrap();
        assert_eq!(o.neighbours, ["alan", "richard"].map(super::PathBuf::from));
        assert!(parse("v --view --neighbour alan.json").is_err());
        assert!(parse(&format!("{live} --hour 21")).is_err());
        assert!(parse(&format!("{live} --smoke-village review --record movie")).is_ok());
        assert!(parse(&format!("{live} --record movie")).is_err());
        assert!(parse("v --view --third-person").is_err());
        assert!(parse("v --sequence film --resident man.json --third-person").is_err());
        assert!(parse(&format!("{live} --camera 0,0,1 0,1,1 60")).is_err());
        assert!(parse(&format!("{live} --walk")).is_err());
    }

    #[test]
    fn upscalers_only_affect_displayed_frames() {
        use super::upscaler::Upscaler;
        let parse = |s: &str| super::Options::parse(s.split_whitespace().map(str::to_owned));
        for method in Upscaler::AVAILABLE {
            let name = serde_json::to_value(method).unwrap();
            let arg = format!("v --upscaler {}", name.as_str().unwrap());
            for tail in ["", " --sequence d --record movie"] {
                let o = parse(&format!("{arg}{tail}")).unwrap();
                assert_eq!(o.upscaler, Some(method));
                assert_eq!(o.settings.dlss, method.mode(Default::default()));
            }
            assert!(parse(&format!("{arg} --output file")).is_err());
            assert!(parse(&format!("{arg} --sequence d --record reference")).is_err());
        }
        assert!(parse("v --upscaler unknown").is_err());
    }

    #[test]
    fn every_display_defaults_to_dlss_quality() {
        use super::dlss::Mode;
        let parse = |s: &str| super::Options::parse(s.split_whitespace().map(str::to_owned));
        for arg in [
            "v",
            "v --dlss quality",
            "v --walk",
            "v --animate",
            "v --view --experiment --animate",
            "v --plantings vegetation.json --mesh-stream pages",
            "v --tour",
            "v --smoke-village d",
            "v --tour --smoke-pause",
            "v --display motion",
            "v --sequence d --record movie",
            "v --sequence d --record layers --keyframes 0,2",
            "v --sequence d --record timing",
            "v --sequence d --record counters",
        ] {
            let o = parse(arg).unwrap();
            assert_eq!(o.settings.dlss, Mode::QUALITY, "{arg}");
            assert_eq!(o.settings.sky_coverage, 8);
            assert!(o.settings.temporal);
        }
        assert_eq!(
            parse("v --sky-coverage 0").unwrap().settings.sky_coverage,
            0
        );
        assert_eq!(
            parse("v --sky-coverage 4").unwrap().settings.sky_coverage,
            4
        );
        assert!(parse("v --sky-coverage 7").is_err());
        assert!(parse("v --sky-coverage 4 --sequence d --record reference").is_err());
        assert!(parse("v --mesh-cache-mib 2049").is_err());
        assert_eq!(
            parse("v --mesh-cache-mib 512")
                .unwrap()
                .settings
                .mesh_cache_mib,
            512
        );
        for mode in ["off", "auto", "5", "bogus"] {
            assert!(parse(&format!("v --dlss quality --dlss {mode}")).is_err());
        }
        assert!(parse("v --dlss quality --legacy").is_err());
        assert!(parse("v --dlss quality --output test").is_err());
        assert!(parse("v --temporal --dlss quality --sequence d --record analysis").is_err());
        for arg in [
            "v --output test",
            "v --temporal --sequence d --record analysis",
            "v --sequence d --record reference",
        ] {
            assert_eq!(parse(arg).unwrap().settings.dlss, Mode::REFERENCE);
            assert_eq!(parse(arg).unwrap().settings.sky_coverage, 0);
        }
        assert!(parse("v --smoke-village d --smoke-frames 60").is_err());
    }

    #[test]
    fn generation_check_is_visible_bounded_and_accepts_automatic_or_fixed_modes() {
        let parse = |s: &str| super::Options::parse(s.split_whitespace().map(str::to_owned));
        let check = parse("v --frame-generation 6x --check-generation 144").unwrap();
        assert_eq!(check.check_generation, Some(144));
        assert!(check.mute);
        assert_eq!(
            parse("v --check-generation 100").unwrap().check_generation,
            Some(100)
        );
        for invalid in [
            "v --check-generation 100 --frame-generation off",
            "v --check-generation 100 --reflex off",
            "v --check-generation 100 --vsync on",
            "v --frame-generation 2x --check-generation 601",
            "v --frame-generation 6x --reflex off",
            "v --frame-generation 6x --check-generation 100 --smoke-frames 12",
            "v --frame-generation 6x --check-generation 100 --review-live 100",
            "v --sequence films --record movie --reflex on",
        ] {
            assert!(parse(invalid).is_err(), "{invalid}");
        }
    }

    #[test]
    fn live_review_is_explicit_and_separate_from_fixed_steps() {
        let parse = |s: &str| super::Options::parse(s.split_whitespace().map(str::to_owned));
        assert!(parse("v --view --validate").unwrap().review_live.is_none());
        for extra in ["", "--validate"] {
            let o = parse(&format!("v --review-live 120 {extra}")).unwrap();
            assert_eq!(o.review_live, Some(120));
            assert_eq!(o.smoke, 0);
            assert_eq!(o.validate, !extra.is_empty());
            assert_eq!(o.settings.dlss, super::dlss::Mode::QUALITY);
        }
        for bad in [
            "31",
            "10001",
            "120 --review-live 32",
            "120 --smoke-frames 0",
            "120 --smoke-village d",
            "120 --tour --smoke-pause",
            "120 --warmup 12",
            "120 --output d",
            "120 --sequence d",
            "120 --display motion",
            "120 --power 0",
        ] {
            assert!(parse(&format!("v --review-live {bad}")).is_err(), "{bad}");
        }
    }

    #[test]
    fn keyframes_retain_analysis_layers_or_displayed_movie_frames() {
        let parse = |s: &str| super::Options::parse(s.split_whitespace().map(str::to_owned));
        assert!(parse("v --sequence d --record layers").is_err());
        assert!(parse("v --sequence d --record layers --keyframes 0 --display raw").is_err());
        let o =
            parse("room --keyframes 0,4 --sequence tests --record analysis --temporal").unwrap();
        assert_eq!(o.sequence.keyframes, Some(vec![0, 4]));
        assert!(parse("room --keyframes 0,4 --tour").is_err());
        assert!(parse("room --sequence tests --record movie --keyframes 0").is_ok());
        assert!(parse("room --sequence tests --record timing --keyframes 0").is_err());
        assert!(
            parse("room --sequence tests --keyframes 1 --keyframes 2 --record analysis").is_err()
        );
    }

    #[test]
    fn pause_smoke_uses_a_hidden_tour_and_a_fixed_schedule() {
        let parse = |s: &str| super::Options::parse(s.split_whitespace().map(str::to_owned));
        let o = parse("room --smoke-pause --tour").unwrap();
        assert!(o.smoke_pause && o.settings.temporal);
        assert_eq!(o.smoke, super::viewer::PAUSE_FRAMES);
        let normal = parse("room --tour --smoke-frames 800").unwrap();
        assert!(!normal.smoke_pause && normal.smoke == 800);
        assert!(parse("room --walk --smoke-pause").is_err());
        for extra in [
            "--legacy",
            "--display raw",
            "--power 0",
            "--output capture",
            "--sequence frames",
            "--smoke-frames 0",
            "--warmup 12",
        ] {
            assert!(parse(&format!("room --tour {extra} --smoke-pause")).is_err());
        }
    }

    #[test]
    fn leaf_normal_profiles() {
        use crate::tree::LeafNormals::{Authored, Surface};
        let parse = |s: &str| super::Options::parse(s.split_whitespace().map(str::to_owned));
        assert_eq!(parse("a.treegen").unwrap().leaf_normals, Authored);
        let a = parse("a.treegen --leaf-normals authored").unwrap();
        let b = parse("room.json --leaf-normals surface --elder a.treegen").unwrap();
        assert_eq!(a.leaf_normals, Authored);
        assert_eq!(b.leaf_normals, Surface);
        assert_eq!(serde_json::json!(b.leaf_normals), "surface");
        assert!(parse("a.treegen --leaf-normals").is_err());
        assert!(parse("a.treegen --leaf-normals other").is_err());
    }

    #[test]
    fn camera_args() {
        let parse = |s: &str| super::Options::parse(s.split_whitespace().map(str::to_owned));
        let o = parse("j.json --camera 0,-2,1 0,0,1 25").unwrap();
        assert_eq!(o.camera.unwrap().forward, glam::Vec3::Y);
        assert!(
            parse("j.json --view --camera 0,-2,1 0,0,1 25 --grounded")
                .unwrap()
                .grounded
        );
        assert!(parse("j.json --view --grounded").is_err());
        // With no output target the live view is implicit.
        assert!(parse("j.json --camera 0,-2,1 0,0,1 25 --grounded").is_ok());
        assert!(parse("j.json --camera 0,-2,1 0,0,1 25 --grounded --output capture").is_err());
        assert!(parse("j.json --camera 0,-2,1 0,0,1 0").is_err());
        assert!(parse("j.json --camera 0,-2 0,0,1 25").is_err());
        assert!(parse("j.json --view --output capture").is_err());
    }

    #[test]
    fn launch_from_prepared_folder() {
        let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR"));
        let args = super::launch_args(&root.join("fixtures"));
        let o = super::Options::parse(args.into_iter()).unwrap();
        assert!(o.path.ends_with("aperture/aperture.json"));
        assert!(o.walk && o.settings.temporal && o.settings.curve == super::Curve::Reinhard);
        assert_eq!((o.width, o.height), (1600, 900));
        assert!(o.tour && o.animate);
        assert!(o.elder.unwrap().ends_with("elder/V01.treegen"));
        assert_eq!(o.settings.micromap, None);
        assert_eq!(o.time.wind, crate::tour::WIND_START as f32);
        assert!(super::launch_args(&root.join("fixtures/room")).is_empty());
    }

    #[test]
    fn prefer_complete_seated_export_and_keep_viewer_overrides() -> std::io::Result<()> {
        use std::fs;
        use std::time::{SystemTime, UNIX_EPOCH};

        let stamp = SystemTime::now().duration_since(UNIX_EPOCH).unwrap();
        let root = std::env::temp_dir().join(format!(
            "EnglandRPG launch {}-{}",
            std::process::id(),
            stamp.as_nanos()
        ));
        fs::create_dir(&root)?;
        let out = root.join("out");
        let aperture = root.join("fixtures/aperture/aperture.json");
        let grain = out.join("grain/grain.json");
        let seated = out.join("seated/grain.json");
        for scene in [&aperture, &grain, &seated] {
            fs::create_dir_all(scene.parent().unwrap())?;
            fs::write(scene, "{}")?;
            fs::write(scene.with_extension("bin"), [1])?;
        }
        let launch = || super::Options::parse(super::launch_args(&out).into_iter()).unwrap();
        assert!(launch().path.ends_with("aperture/aperture.json"));
        fs::write(grain.with_extension("maps"), [1])?;
        assert_eq!(launch().path, grain);
        fs::write(seated.with_extension("maps"), [1])?;
        assert_eq!(launch().path, seated);
        assert!(launch().elder.is_none());
        let tree = root.join("fixtures/elder/V01.treegen");
        fs::create_dir(tree.parent().unwrap())?;
        fs::write(&tree, [1])?;
        let check_play = |dir: &std::path::Path, scene: &std::path::Path| -> std::io::Result<()> {
            let args = super::launch_args(dir);
            let o = super::Options::parse(args.into_iter()).unwrap();
            assert_eq!(o.path.canonicalize()?, scene.canonicalize()?);
            assert_eq!(o.elder.unwrap().canonicalize()?, tree.canonicalize()?);
            assert_eq!(o.leaf_normals, crate::tree::LeafNormals::Surface);
            assert_eq!(o.settings.micromap, None);
            assert!(o.walk && o.tour && o.animate && o.settings.temporal);
            assert_eq!((o.width, o.height), (1600, 900));
            assert_eq!((o.settings.nee, o.settings.bounce_nee), (16, 8));
            assert_eq!(o.settings.exposure, 1.65);
            assert_eq!(o.settings.curve, super::Curve::Reinhard);
            Ok(())
        };
        check_play(&out, &seated)?;
        let review = out.join("review");
        let unrelated = root.join("other/review");
        fs::create_dir(&review)?;
        fs::create_dir_all(&unrelated)?;
        assert!(super::launch_args(&unrelated).is_empty());
        // Complete out/seated and out/grain must not shadow a review
        // fallback, even when a review export is partially installed.
        check_play(&review, &aperture)?;
        let reviewed = review.join("grain/grain.json");
        fs::create_dir(reviewed.parent().unwrap())?;
        fs::write(&reviewed, "{}")?;
        fs::write(reviewed.with_extension("bin"), [1])?;
        check_play(&review, &aperture)?;
        fs::write(reviewed.with_extension("maps"), [1])?;
        check_play(&review, &reviewed)?;
        let mut args = super::launch_args(&out);
        args.extend(["--width", "1025", "--nee", "4", "--micromap", "0"].map(String::from));
        let o = super::Options::parse(args.into_iter()).unwrap();
        assert_eq!(o.path, seated);
        assert!(o.elder.unwrap().ends_with("elder/V01.treegen"));
        assert_eq!((o.width, o.height, o.settings.nee), (1025, 900, 4));
        assert_eq!(o.settings.micromap, Some(0));
        fs::remove_file(seated.with_extension("bin"))?;
        assert_eq!(launch().path, grain);
        fs::remove_file(grain)?;
        assert!(launch().path.ends_with("aperture/aperture.json"));
        fs::remove_dir_all(root)
    }

    #[test]
    fn percentiles() {
        let s = super::stats(&[3., 0., 1.]);
        assert_eq!(s["p50"], 1.);
        assert_eq!(s["p95"], 3.);
    }
    #[test]
    fn motion_modes() {
        let parse = |s: &str| super::Options::parse(s.split_whitespace().map(str::to_owned));
        let walk = parse("a --walk").unwrap();
        assert_eq!(parse("a --tour --phase 0.5").unwrap().time.wind, 11.69);
        assert_eq!(
            parse("a --tour --phase 0.5 --wind 2").unwrap().time.wind,
            2.
        );
        assert!(walk.settings.temporal && walk.animate && walk.walk);
        assert!(parse("a --view --legacy").is_err());
        assert_eq!(parse("a --sequence b --temporal").unwrap().samples, 1);
        for s in [
            "a --output b --temporal",
            "a --view --sequence b",
            "a --phase -0.2",
            "a --legacy --display age",
            "a --route b",
            "a --walk --camera 0,0,0 0,1,0 45",
        ] {
            assert!(parse(s).is_err(), "{s}");
        }
    }
}
