use super::*;
use crate::{combat::Settings, upscaler::Upscaler};
use Action::*;
use Control::*;

mod pack;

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

#[test]
fn controller_goes_to_the_nearest_enabled_neighbour() {
    let p = panel(false, Page::Confirm);
    assert_eq!(p.neighbour(Revert, [1, 0]), Some(Keep));
    assert_eq!(p.neighbour(Keep, [-1, 0]), Some(Revert));
    let mut p = panel(false, Page::Viewpoints);
    assert_eq!(p.neighbour(Visit(0), [1, 0]), Some(Visit(1)));
    p.scene.visits &= !2;
    assert_eq!(p.neighbour(Visit(0), [1, 0]), Some(Visit(3)));
    let p = fight(true, Page::Fight(Sheet::START));
    assert!(matches!(
        p.tab(1),
        Some(Open(Page::Fight(Sheet {
            man: Man::Opponent,
            ..
        })))
    ));
}

#[test]
fn controller_uses_the_step_of_each_slider() {
    assert_eq!(Sensitivity(-5).step(1), Some(Sensitivity(5)));
    assert_eq!(Volume(Bus::Rain, 5).step(-1), Some(Volume(Bus::Rain, -5)));
    let slider = Fight(FightEdit::Set(Man::Opponent, Part::Grip, 30));
    assert_eq!(
        slider.step(-1),
        Some(Fight(FightEdit::Step(Man::Opponent, Part::Grip, -1)))
    );
    assert_eq!(Back.step(1), None);
}

#[test]
fn controller_can_reach_the_controls_on_each_page() {
    for page in [
        Page::Pause,
        Page::Options,
        Page::Audio,
        Page::Viewpoints,
        Page::Resolution,
        Page::Upscaler,
        Page::Scene,
        Page::Weather,
        Page::Fight(Sheet::START),
        Page::Neural(Editor::Main),
        Page::Neural(Editor::Advanced),
        Page::Neural(Editor::Layers),
    ] {
        let p = fight(true, page);
        let mut reached: Vec<_> = p.travel(None, [0, 1]).into_iter().collect();
        let mut next = 0;
        while let Some(&from) = reached.get(next) {
            for way in [[0, 1], [0, -1], [1, 0], [-1, 0]] {
                if let Some(to) = p.neighbour(from, way)
                    && !reached.contains(&to)
                {
                    reached.push(to);
                }
            }
            next += 1;
        }
        for b in p.buttons() {
            if b.enabled && !matches!(b.action, Fight(FightEdit::Step(..))) {
                assert!(reached.contains(&b.action), "{:?} on {page:?}", b.action);
            }
        }
    }
}

fn check_hits(p: Panel) {
    let buttons = p.buttons();
    let [wide, high] = match p.page {
        Page::Pack(_) => book::PLAN.size.map(|v| v as i32),
        _ => [WIDTH, HEIGHT],
    };
    assert!(!buttons.is_empty());
    for (i, b) in buttons.iter().enumerate() {
        let Rect(x, y, w, h) = b.bounds;
        assert!(w > 0 && h > 0 && x >= 0 && y >= 0 && x + w <= wide && y + h <= high);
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
fn the_keys_are_listed_where_he_lives_and_nowhere_else() {
    let mut p = panel(false, Page::Pause);
    p.scene.visits = 0;
    let usual = [
        Resume,
        Open(Page::Options),
        Open(Page::Scene),
        Open(Page::Quit),
    ];
    reachable(p, &usual);
    p.scene.living = true;
    let mut all = usual.to_vec();
    all.push(Open(Page::Keys));
    reachable(p, &all);
    p.page = Page::Keys;
    reachable(p, &[Back]);
    for [key, does] in keys::GROUPS.iter().flat_map(|group| group.keys) {
        let room = |text, most| art::width(text, keys::SIZE) < most;
        assert!(room(key, 120.), "{key} runs into its line");
        assert!(room(does, 355.), "{does} leaves the panel");
    }
    let lines: usize = keys::GROUPS.iter().map(|group| group.keys.len()).sum();
    let gaps = keys::GROUPS.len() as i32 - 1;
    let last = keys::TOP + keys::LINE * lines as i32 + keys::NEXT * gaps;
    assert!(last + keys::LINE / 2 < keys::END, "{last} is on the button");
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
        Volume(Bus::Music, -5),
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
        let ([left, top], [wide, high]) = g.leaf();
        assert!(left <= x && top <= y && left + wide <= size[0] && top + high <= size[1]);
        assert!(4 * u64::from(wide) * u64::from(high) <= crate::legend::bytes(size));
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
        let (pixels, rect) = raster(p, size)?;
        let ([x, y], [w, h]) = Geometry::new(size).leaf();
        let what = crate::legend::PAGE | crate::legend::BOOK;
        assert_eq!(rect.to_array(), [w, h, x | (y << 16), what]);
        assert_eq!(pixels.len(), (w * h) as usize);
        assert!(pixels.iter().all(|&[r, g, b, a]| r.max(g).max(b) <= a));
        let [cx, cy] = p.center(size, Scene(Home));
        let index = ((cy - y) * w + cx - x) as usize;
        assert!(
            pixels[index][3] == 255 && pixels[index][2] < 200,
            "pressed button has no wash at {size:?}"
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

fn fight(village: bool, page: Page) -> Panel {
    let mut p = panel(!village, page);
    p.scene.studio = false;
    p.scene.has_floor = true;
    p.scene.walking = true;
    p.scene.audio = village;
    p.scene.fight = Some(Pair::default());
    p
}

const WINDOWS: [[u32; 2]; 5] = [
    [640, 360],
    [1280, 720],
    [2560, 1440],
    [1080, 1920],
    [3840, 1080],
];

fn sheets() -> impl Iterator<Item = Sheet> {
    Man::ALL
        .into_iter()
        .flat_map(|man| [false, true].map(|fingers| Sheet { man, fingers }))
}

fn parts() -> impl Iterator<Item = Part> {
    Part::BODY.into_iter().chain(Part::HAND)
}

#[test]
fn ordinary_menu_never_offers_or_makes_room_for_a_fight() {
    for studio in [false, true] {
        for page in [
            Page::Pause,
            Page::Options,
            Page::Audio,
            Page::Scene,
            Page::Quit,
        ] {
            for b in panel(studio, page).buttons() {
                assert!(
                    !matches!(b.action, Fight(_) | RestartFight | Open(Page::Fight(_)))
                        && !b.marked,
                    "{:?} on {page:?}",
                    b.action
                );
            }
        }
        let mut tops: Vec<_> = panel(studio, Page::Options)
            .buttons()
            .into_iter()
            .map(|b| (b.bounds.1, b.bounds.3))
            .collect();
        tops.sort_unstable();
        let mut usual = vec![
            (161, 57),
            (220, 57),
            (279, 57),
            (400, 49),
            (400, 49),
            (456, 57),
        ];
        if !studio {
            usual.insert(3, (338, 57));
        }
        usual.extend([(559, 58); 2]);
        assert_eq!(tops, usual);
        // A stale page without its encounter offers only the way out.
        reachable(panel(studio, Page::Fight(Sheet::START)), &[Back]);
    }
}

#[test]
fn a_loaded_fight_adds_one_entry_to_options() {
    for village in [false, true] {
        let p = fight(village, Page::Options);
        check_hits(p);
        let mut ordinary = p;
        ordinary.scene.fight = None;
        let added: Vec<_> = p
            .buttons()
            .into_iter()
            .map(|b| b.action)
            .filter(|a| ordinary.buttons().iter().all(|b| b.action != *a))
            .collect();
        assert_eq!(added, [Open(Page::Fight(Sheet::START))]);
        assert_eq!(p.buttons().len(), ordinary.buttons().len() + 1);
        assert_eq!(Sheet::START.parent(), Page::Options);
    }
}

#[test]
fn every_strength_is_reachable_on_its_own_man_at_every_size() {
    for sheet in sheets() {
        for percent in [0, 45, 100] {
            let mut p = fight(true, Page::Fight(sheet));
            let bout = p.scene.fight.as_mut().unwrap();
            for part in parts() {
                FightEdit::Set(sheet.man, part, percent).apply(&mut bout.settings);
            }
            check_hits(p);
        }
        let p = fight(true, Page::Fight(sheet));
        let shown: &[Part] = if sheet.fingers {
            &Part::HAND
        } else {
            &Part::BODY
        };
        for &part in shown {
            for size in WINDOWS {
                for value in (0..=100).step_by(5) {
                    let action = Fight(FightEdit::Set(sheet.man, part, value));
                    assert_eq!(p.target(size, p.center(size, action)), Some(action));
                }
                let held = Fight(FightEdit::Set(sheet.man, part, 50));
                for (x, end) in [(0, 0), (size[0] - 1, 100)] {
                    assert_eq!(
                        p.drag(size, [x, 0], held),
                        Some(FightEdit::Set(sheet.man, part, end))
                    );
                }
                assert_eq!(p.drag(size, [0, 0], Resume), None);
            }
        }
    }
}

#[test]
fn strengths_stay_in_range_and_never_cross_to_the_other_man() {
    let full = <[Settings; 2]>::default();
    for man in Man::ALL {
        let other = 1 - man as usize;
        let mut all = full;
        for part in parts() {
            let mut pair = full;
            let mut down = Vec::new();
            for _ in 0..25 {
                FightEdit::Step(man, part, -1).apply(&mut pair);
                down.push(part.value(pair[man as usize]));
            }
            assert_eq!(down[..3], [95, 90, 85]);
            assert_eq!(down[19..], [0; 6]);
            assert_eq!(pair[other], Settings::default());
            // Exactly this one value moved.
            assert_eq!(
                parts()
                    .filter(|p| p.value(pair[man as usize]) != 100)
                    .count(),
                1
            );
            for (start, step, next) in [(37, 1, 40), (37, -1, 35), (98, 1, 100), (3, -1, 0)] {
                FightEdit::Set(man, part, start).apply(&mut pair);
                assert_eq!(part.value(pair[man as usize]), start);
                FightEdit::Step(man, part, step).apply(&mut pair);
                assert_eq!(part.value(pair[man as usize]), next);
            }
            FightEdit::Set(man, part, 255).apply(&mut pair);
            assert_eq!(pair, full);
            FightEdit::Set(man, part, 10).apply(&mut all);
        }
        assert!(pair_is_valid(all));
        assert_eq!(all[other], Settings::default());
        let mut hand = all;
        FightEdit::RestoreFingers(man).apply(&mut hand);
        assert_eq!(hand[man as usize].fingers, [100; 5]);
        assert_eq!(
            (hand[man as usize].grip, hand[man as usize].wrist),
            (10, 10)
        );
        let mut both = [all[man as usize]; 2];
        FightEdit::RestoreMan(man).apply(&mut both);
        assert_eq!(both[man as usize], Settings::default());
        assert_eq!(both[other], all[man as usize]);
        FightEdit::RestoreBoth.apply(&mut both);
        assert_eq!(both, full);
    }
}

fn pair_is_valid(pair: [Settings; 2]) -> bool {
    pair.iter().all(|s| s.validate(true).is_ok())
}

#[test]
fn changed_values_are_marked_and_defaults_are_not() {
    let marked = |p: Panel| p.buttons().iter().filter(|b| b.marked).count();
    let mut p = fight(true, Page::Fight(Sheet::START));
    assert_eq!(marked(p), 0);
    assert!(
        !p.buttons()
            .iter()
            .any(|b| b.enabled && b.action == Fight(FightEdit::RestoreBoth))
    );
    let settings = &mut p.scene.fight.as_mut().unwrap().settings;
    FightEdit::Set(Man::Player, Part::Digit(4), 0).apply(settings);
    // The hand row and the man's own tab, then the thumb itself.
    assert_eq!(marked(p), 2);
    p.page = Page::Fight(Sheet {
        fingers: true,
        ..Sheet::START
    });
    assert_eq!(marked(p), 2);
    p.page = Page::Fight(Sheet {
        man: Man::Opponent,
        fingers: false,
    });
    assert_eq!(marked(p), 1);
    assert!(
        !p.buttons()
            .iter()
            .any(|b| { b.enabled && b.action == Fight(FightEdit::RestoreMan(Man::Opponent)) })
    );
    p.page = Page::Options;
    assert_eq!(marked(p), 1);
}

#[test]
fn arrows_reach_every_control_while_a_fight_is_loaded() {
    let mut pages = vec![
        Page::Pause,
        Page::Options,
        Page::Keys,
        Page::Audio,
        Page::Resolution,
        Page::Upscaler,
        Page::Viewpoints,
        Page::Weather,
        Page::Scene,
        Page::Confirm,
        Page::Quit,
        Page::Neural(Editor::Main),
        Page::Neural(Editor::Layers),
        Page::Neural(Editor::Layer(crate::nvidia::layers::Layer::Wood)),
    ];
    pages.extend(sheets().map(Page::Fight));
    for page in pages {
        for village in [true, false] {
            let mut p = fight(village, page);
            if let Some(bout) = &mut p.scene.fight {
                FightEdit::Set(Man::Opponent, Part::Digit(1), 35).apply(&mut bout.settings);
                FightEdit::Set(Man::Player, Part::Elbow, 5).apply(&mut bout.settings);
            }
            let mut seen: Vec<_> = p.travel(None, [0, 1]).into_iter().collect();
            let mut next = 0;
            while let Some(&from) = seen.get(next) {
                assert_eq!(p.focus(from), Some(from));
                for way in [[0, 1], [0, -1], [1, 0], [-1, 0]] {
                    let to = p.travel(Some(from), way).unwrap();
                    if !seen.contains(&to) {
                        seen.push(to);
                    }
                }
                next += 1;
            }
            for b in p.buttons() {
                let stepped = matches!(b.action, Fight(FightEdit::Step(..)) | Scroll(_));
                assert_eq!(
                    seen.contains(&b.action),
                    b.enabled && !stepped,
                    "{:?} on {page:?}",
                    b.action
                );
            }
        }
    }
}

/// Every letter of the menus is drawn. MENU_PICTURES names a folder for pictures
/// of all pages.
#[test]
fn the_menus_are_written_by_hand() -> anyhow::Result<()> {
    let all = [
        (Page::Pause, Some(Open(Page::Options))),
        (Page::Options, Some(Open(Page::Audio))),
        (Page::Keys, None),
        (Page::Audio, None),
        (Page::Resolution, None),
        (Page::Upscaler, None),
        (Page::Graphics(Graphics::Generation), None),
        (Page::Neural(Editor::Main), None),
        (Page::Neural(Editor::Layers), None),
        (Page::Viewpoints, None),
        (Page::Weather, None),
        (Page::Scene, None),
        (Page::Confirm, None),
        (Page::Quit, None),
        (Page::Fight(Sheet::START), None),
    ];
    for (i, (page, hover)) in all.into_iter().enumerate() {
        let mut p = match page {
            Page::Fight(_) => fight(true, page),
            _ => panel(false, page),
        };
        (p.scene.titled, p.scene.living, p.scene.audio) = (true, true, true);
        if page == Page::Pause {
            p.scene.visits = 0;
        }
        p.scene.capabilities.neural = crate::nvidia::runtime::Runtime::Signed([310, 8, 0, 0]);
        p.hover = hover;
        for b in p.buttons() {
            let text = format!("{}{}", b.label, b.detail);
            let strange: String = text.chars().filter(|it| !book::is_known(*it)).collect();
            assert!(
                strange.is_empty(),
                "nobody has drawn {strange:?} of {text:?}"
            );
        }
        let Some(folder) = std::env::var_os("MENU_PICTURES") else {
            continue;
        };
        let (pixels, rect) = raster(p, [1600, 900])?;
        let file = std::path::PathBuf::from(folder).join(format!("menu-{i:02}.png"));
        let mut png = png::Encoder::new(std::fs::File::create(file)?, rect.x, rect.y);
        png.set_color(png::ColorType::Rgb);
        let over = |p: &[u8; 4]| [0, 1, 2].map(|k| p[k] + ((255 - p[3]) / 4));
        let rgb: Vec<u8> = pixels.iter().flat_map(over).collect();
        png.write_header()?.write_image_data(&rgb)?;
    }
    Ok(())
}

/// The least share of a button that looks different while he points at it, and
/// which button that is.
fn answers(mut p: Panel) -> anyhow::Result<(f32, Option<Action>)> {
    let size = [1600, 900];
    let g = Geometry::of(p.page, size);
    let (plain, rect) = raster(p, size)?;
    // The leaf of a menu reaches beyond its layout.
    let corner = [rect.z & 0xffff, rect.z >> 16];
    let aside = [0, 1].map(|i| (g.origin[i] - corner[i]) as usize);
    let mut least = (1., None);
    for b in p.buttons().into_iter().filter(|b| b.enabled) {
        p.hover = Some(b.action);
        let lit = raster(p, size)?.0;
        let Rect(x, y, w, h) = b.bounds;
        let [x0, x1] = [x, x + w].map(|v| (v as f32 * g.scale) as usize + aside[0]);
        let [y0, y1] = [y, y + h].map(|v| (v as f32 * g.scale) as usize + aside[1]);
        let cells = (y0..y1).flat_map(|y| (x0..x1).map(move |x| y * rect.x as usize + x));
        let (all, other) = cells.fold((0, 0), |(all, other), i| {
            let far = (0..4).any(|k| plain[i][k].abs_diff(lit[i][k]) > 14);
            (all + 1, other + usize::from(far))
        });
        let share = other as f32 / all as f32;
        if share < least.0 {
            least = (share, Some(b.action));
        }
    }
    Ok(least)
}

/// Wherever he can click, the picture changes as soon as he points at it.
#[test]
fn every_button_answers_the_pointer() -> anyhow::Result<()> {
    let all = [
        Page::Pause,
        Page::Options,
        Page::Audio,
        Page::Resolution,
        Page::Upscaler,
        Page::Viewpoints,
        Page::Weather,
        Page::Scene,
        Page::Confirm,
        Page::Quit,
        Page::Fight(Sheet::START),
    ];
    for page in all {
        for studio in [false, true] {
            let mut p = match page {
                Page::Fight(_) => fight(true, page),
                _ => panel(studio, page),
            };
            p.scene.titled = true;
            p.scene.living = true;
            let least = answers(p)?;
            assert!(least.0 > 0.5, "{page:?}: {least:?}");
        }
    }
    Ok(())
}

#[test]
fn fight_text_stays_inside_the_panel() -> anyhow::Result<()> {
    let mut pages = vec![Page::Options];
    pages.extend(sheets().map(Page::Fight));
    for page in pages {
        for size in [[1280, 720], [1080, 1920]] {
            for state in 0..4 {
                let mut p = fight(true, page);
                let bout = p.scene.fight.as_mut().unwrap();
                for (man, part) in Man::ALL
                    .into_iter()
                    .flat_map(|m| parts().map(move |p| (m, p)))
                {
                    if state & 1 != 0 || part == Part::Digit(1) {
                        FightEdit::Set(man, part, 5).apply(&mut bout.settings);
                    }
                }
                bout.dropped = [state == 2; 2];
                bout.fallen = [state == 3; 2];
                p.feedback = [Feedback::None, Feedback::CouldNotRestart][usize::from(state == 1)];
                let mut hovers: Vec<_> = p.buttons().into_iter().map(|b| Some(b.action)).collect();
                hovers.push(None);
                for hover in hovers {
                    p.hover = hover;
                    let (pixels, rect) = raster(p, size)?;
                    let g = Geometry::new(size);
                    let bare = art::bare([rect.x, rect.y], g.scale);
                    let edge = ((515. + MARGIN[0]) * g.scale).ceil() as usize;
                    let wide = rect.x as usize;
                    for (row, own) in pixels.chunks(wide).zip(bare.chunks(wide)) {
                        assert!(
                            row[edge..] == own[edge..],
                            "ink past the right edge on {page:?} with {hover:?}"
                        );
                    }
                }
            }
        }
    }
    Ok(())
}
