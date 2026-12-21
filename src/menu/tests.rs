use super::*;
use crate::upscaler::Upscaler;
use Action::*;
use Control::*;

const OUTPUTS: [[u32; 2]; 6] = [
    [640, 360],
    [1365, 767],
    [1600, 900],
    [2560, 1600],
    [3440, 1440],
    [3840, 2160],
];

fn panel(studio: bool, page: Page) -> Panel {
    Panel {
        page,
        current: Preferences::new(1366, 768, false, Upscaler::Dlss),
        proposed: Preferences::new(1536, 864, true, Upscaler::Dlss),
        desktop: [5120, 1440],
        scene: SceneState {
            village: !studio,
            studio,
            visits: if studio { 0 } else { (1 << PLACES.len()) - 1 },
            free: true,
            has_floor: !studio,
            ..SceneState::default()
        },
        seconds: TRIAL_SECS,
        hover: None,
        pressed: None,
        feedback: Feedback::None,
    }
}

fn check_hits(p: Panel) {
    let buttons = p.buttons();
    assert!(!buttons.is_empty());
    for (i, b) in buttons.iter().enumerate() {
        let Rect(x, y, w, h) = b.bounds;
        assert!(w > 0 && h > 0 && x >= 0 && y >= 0 && x + w <= WIDTH && y + h <= HEIGHT);
        for other in &buttons[..i] {
            let Rect(a, c, u, v) = other.bounds;
            assert_ne!(b.action, other.action);
            assert!(
                x + w <= a || a + u <= x || y + h <= c || c + v <= y,
                "overlapping {:?} and {:?} on {:?}",
                b.action,
                other.action,
                p.page
            );
        }
        for size in OUTPUTS {
            let point = p.center(size, b.action);
            assert!(point[0] < size[0] && point[1] < size[1]);
            assert_eq!(
                p.target(size, point),
                b.enabled.then_some(b.action),
                "{:?} on {:?} at {size:?}",
                b.action,
                p.page
            );
        }
    }
}

fn reachable(p: Panel, actions: &[Action]) {
    check_hits(p);
    let enabled: Vec<_> = p
        .buttons()
        .into_iter()
        .filter(|b| b.enabled)
        .map(|b| b.action)
        .collect();
    assert_eq!(enabled.len(), actions.len(), "{:?}: {enabled:?}", p.page);
    for a in actions {
        assert!(enabled.contains(a), "{a:?} missing from {:?}", p.page);
    }
}

#[test]
fn village_camera_experiment_keeps_site_controls_without_studio_props() {
    let mut p = panel(false, Page::Scene);
    p.scene.studio = true;
    reachable(
        p,
        &[
            Open(Page::Weather),
            Scene(Motion),
            Scene(Wind),
            Scene(Power),
            Scene(Camera),
            Scene(Follow),
            Scene(Shake),
            Scene(Home),
            Back,
        ],
    );
}

#[test]
fn village_and_studio_expose_their_own_controls() {
    for studio in [false, true] {
        let mut links = vec![
            Resume,
            Open(Page::Options),
            Open(Page::Scene),
            Open(Page::Quit),
        ];
        if !studio {
            links.push(Open(Page::Viewpoints));
        }
        reachable(panel(studio, Page::Pause), &links);
        reachable(panel(studio, Page::Quit), &[Back, Quit]);
        reachable(panel(studio, Page::Confirm), &[Revert, Keep]);
        let controls: &[Control] = if studio {
            &[KeyLight, FillLight, Fire, Prop, Shake, Shutter, Home]
        } else {
            &[Motion, Wind, Power, Camera, Follow, Home]
        };
        let mut expected: Vec<_> = controls.iter().copied().map(Scene).collect();
        if !studio {
            expected.push(Open(Page::Weather));
            let mut choices: Vec<_> = crate::weather::Weather::CHOICES
                .into_iter()
                .map(|(w, _, _)| SetWeather(w))
                .collect();
            choices.push(Back);
            reachable(panel(false, Page::Weather), &choices);
        }
        expected.push(Back);
        reachable(panel(studio, Page::Scene), &expected);
    }
}

#[test]
fn sparse_visits_keep_their_ids_and_busy_players_cannot_teleport() {
    let mut p = panel(false, Page::Viewpoints);
    let mut all: Vec<_> = (0..PLACES.len() as u8).map(Visit).collect();
    all.push(Back);
    reachable(p, &all);
    p.scene.visits = (1 << 1) | (1 << 7) | (1 << 11);
    reachable(p, &[Visit(1), Visit(7), Visit(11), Back]);
    let previous = p.center(OUTPUTS[0], Visit(7));
    p.scene.free = false;
    reachable(p, &[Back]);
    assert_eq!(p.target(OUTPUTS[0], previous), None);
    p.page = Page::Scene;
    reachable(
        p,
        &[
            Open(Page::Weather),
            Scene(Motion),
            Scene(Wind),
            Scene(Power),
            Scene(Home),
            Back,
        ],
    );
}

#[test]
fn settings_enforce_limits_and_allow_save_retry() {
    let mut p = panel(false, Page::Options);
    reachable(
        p,
        &[
            WindowMode,
            Open(Page::Resolution),
            Open(Page::Upscaler),
            Open(Page::Audio),
            Invert,
            Sensitivity(-5),
            Sensitivity(5),
            Back,
            Apply,
        ],
    );
    let size = OUTPUTS[0];
    let hit = |p: Panel, a| p.target(size, p.center(size, a));
    p.proposed = p.current;
    assert_eq!(hit(p, Apply), None);
    p.feedback = Feedback::SaveFailed;
    assert_eq!(hit(p, Apply), Some(Apply));
    for (limit, blocked) in [(25, -5), (200, 5)] {
        p.proposed.sensitivity = limit;
        assert_eq!(hit(p, Sensitivity(blocked)), None);
        assert_eq!(hit(p, Sensitivity(-blocked)), Some(Sensitivity(-blocked)));
    }
}

#[test]
fn audio_controls_follow_active_mix_and_restore_across_resolutions() {
    let mut p = panel(false, Page::Audio);
    p.scene.audio = true;
    p.scene.walking = true;
    p.proposed = p.current;
    let mut expected = vec![
        Back,
        PreviewStep,
        Volume(Bus::Master, -5),
        Volume(Bus::Rain, -5),
        Volume(Bus::Steps, -5),
    ];
    reachable(p, &expected);
    Bus::Rain.change(&mut p.proposed.audio, -5);
    assert_eq!(p.proposed.audio.rain, 95);
    expected.extend([Volume(Bus::Rain, 5), Apply, RestoreAudio]);
    reachable(p, &expected);
    Bus::Master.change(&mut p.proposed.audio, -115);
    assert_eq!(p.proposed.audio.master, 0);
    assert!(
        p.buttons()
            .iter()
            .any(|b| b.action == PreviewStep && !b.enabled)
    );
    Bus::Master.change(&mut p.proposed.audio, 105);
    assert_eq!(p.proposed.audio.master, 100);
    p.scene.audio = false;
    assert!(
        p.buttons()
            .iter()
            .any(|b| b.action == PreviewStep && !b.enabled)
    );
}

#[test]
fn resolutions_include_distinct_desktop_current_and_pending_sizes() {
    let mut p = panel(false, Page::Resolution);
    check_hits(p);
    assert!(p.buttons().iter().all(|b| b.enabled));
    assert!(p.buttons().iter().any(|b| b.action == Back));
    let sizes: Vec<_> = p
        .buttons()
        .into_iter()
        .filter_map(|b| match b.action {
            Resolution(size) => Some(size),
            _ => None,
        })
        .collect();
    assert!(sizes.windows(2).all(|w| w[0] < w[1]));
    for size in [
        p.desktop,
        [1366, 768],
        [1536, 864],
        [1600, 900],
        [2560, 1600],
        [3440, 1440],
        [3840, 2160],
    ] {
        assert!(sizes.contains(&size));
    }
    assert_eq!(checked(p), [Resolution([1536, 864])]);
    p.desktop = [7680, 4320];
    assert!(
        p.buttons()
            .iter()
            .all(|b| b.action != Resolution(p.desktop))
    );
    p.desktop = [1920, 1080];
    p.current = Preferences::new(1920, 1080, false, Upscaler::Dlss);
    p.proposed = p.current;
    check_hits(p);
    assert_eq!(checked(p), [Resolution(p.desktop)]);
}

fn checked(p: Panel) -> Vec<Action> {
    p.buttons()
        .into_iter()
        .filter(|b| b.checked)
        .map(|b| b.action)
        .collect()
}

#[test]
fn nvidia_choices_are_reachable_and_capability_gated() {
    let mut p = panel(false, Page::Upscaler);
    check_hits(p);
    let action = Open(Page::Graphics(Graphics::Generation));
    assert!(!p.buttons().iter().any(|b| b.enabled && b.action == action));
    let sync = Open(Page::Graphics(Graphics::Vsync));
    assert!(!p.buttons().iter().any(|b| b.enabled && b.action == sync));
    p.scene.capabilities = Capabilities {
        ray: true,
        max_multiplier: 6,
        dynamic: true,
        sync_generation: true,
        vsync: true,
        reflex: true,
        ..Default::default()
    };
    p.proposed.nvidia.presentation.generation = crate::nvidia::Generation::Dynamic;
    p.proposed.nvidia.presentation.reflex = crate::nvidia::Reflex::On;
    for key in Graphics::ALL {
        p.page = Page::Upscaler;
        assert!(
            p.buttons()
                .iter()
                .any(|b| b.enabled && b.action == Open(Page::Graphics(key)))
        );
        p.page = Page::Graphics(key);
        check_hits(p);
        assert_eq!(checked(p), [Configure(p.proposed.nvidia.into())]);
        for b in p.buttons() {
            if let Configure(n) = b.action {
                n.presentation.validate().unwrap();
                let mut settings = p.proposed.nvidia;
                let neural = &mut settings.reconstruction.neural;
                neural.layers.enabled = true;
                let before = *neural;
                n.apply(&mut settings);
                assert_eq!(settings.reconstruction.neural, before);
            }
        }
    }
}

#[test]
fn overlay_and_hit_region_fit_the_display_and_upload_buffer() {
    for size in OUTPUTS {
        let g = Geometry::new(size);
        let [w, h] = g.size;
        let [x, y] = g.origin;
        assert!(w > 0 && h > 0 && x + w <= size[0] && y + h <= size[1]);
        assert!(4 * u64::from(w) * u64::from(h) <= BYTES);
        let p = panel(false, Page::Pause);
        for point in [[0, 0], [x + w, y], [x, y + h], [size[0] - 1, size[1] - 1]] {
            assert_eq!(p.target(size, point), None);
        }
    }
}

#[test]
fn raster_matches_physical_overlay_and_premultiplies_ink() -> anyhow::Result<()> {
    for (i, size) in OUTPUTS.into_iter().enumerate() {
        let mut p = panel(i % 2 == 0, Page::Scene);
        p.hover = Some(Scene(Home));
        p.pressed = p.hover;
        let (pixels, rect) = match raster(p, size) {
            Ok(data) => data,
            Err(e) if e.to_string() == "menu requires a system typeface" => return Ok(()),
            Err(e) => return Err(e),
        };
        let g = Geometry::new(size);
        let [w, h] = g.size;
        let [x, y] = g.origin;
        assert_eq!(rect.to_array(), [w, h, x | (y << 16), 1 << 31]);
        assert_eq!(pixels.len(), (w * h) as usize);
        assert!(std::mem::size_of_val(pixels.as_slice()) as u64 <= BYTES);
        assert!(pixels.iter().all(|&[r, g, b, a]| r.max(g).max(b) <= a));
        let [cx, cy] = p.center(size, Scene(Home));
        let index = ((cy - y) * w + cx - x) as usize;
        assert!(
            pixels[index][3] > 0,
            "pressed button has no fill at {size:?}"
        );
    }
    Ok(())
}

#[test]
fn material_controls_require_a_runtime_and_are_reachable_by_mouse() {
    use crate::nvidia::{layers::Layer, runtime::Runtime};
    let mut p = panel(false, Page::Upscaler);
    let entry = Open(Page::Neural(Editor::Main));
    for runtime in [
        Runtime::Missing,
        Runtime::Unverified,
        Runtime::Signed([310, 8, 0, 0]),
    ] {
        p.scene.capabilities.neural = runtime;
        assert_eq!(
            p.buttons().iter().any(|b| b.enabled && b.action == entry),
            matches!(runtime, Runtime::Signed(_))
        );
    }
    for editor in [Editor::Main, Editor::Advanced, Editor::Layers]
        .into_iter()
        .chain(Layer::ALL.map(Editor::Layer))
    {
        p.page = Page::Neural(editor);
        check_hits(p);
        for size in OUTPUTS {
            assert_eq!(p.target(size, [size[0] - 1, size[1] - 1]), None);
        }
    }
}

#[test]
fn processing_order_can_be_switched_without_resetting_the_material_profile() {
    use crate::nvidia::{Neural as Model, NeuralStage};
    let mut settings = Model::DEFAULT;
    Editor::Advanced.edit(&mut settings, NeuralEdit::Order);
    assert_eq!(settings.stage, NeuralStage::Before);
    assert_eq!(settings.layers, Model::DEFAULT.layers);
    Editor::Advanced.edit(&mut settings, NeuralEdit::Order);
    assert_eq!(settings, Model::DEFAULT);
}

#[test]
fn changing_and_resetting_a_material_preserves_other_layers() {
    use crate::nvidia::{Neural as Model, layers::Layer};
    let mut n = Model::DEFAULT;
    let wood = Editor::Layer(Layer::Wood);
    let bark = Editor::Layer(Layer::Bark);
    bark.edit(&mut n, NeuralEdit::Step(Field::Tone, 1));
    let before = n;
    for paths in [1, 2, 4, 0] {
        wood.edit(&mut n, NeuralEdit::Step(Field::Paths, 1));
        assert_eq!(n.layers.mix[Layer::Wood as usize].paths, paths);
    }
    wood.edit(&mut n, NeuralEdit::Step(Field::Contrast, 1));
    assert_eq!(n.layers.mix[Layer::Wood as usize].colour.contrast, 5);
    wood.edit(&mut n, NeuralEdit::Step(Field::Intensity, -1));
    assert_ne!(n, before);
    wood.edit(&mut n, NeuralEdit::Reset);
    assert_eq!(n, before);
    Editor::Layers.edit(&mut n, NeuralEdit::Natural);
    assert_eq!(n, Model::DEFAULT);
}
