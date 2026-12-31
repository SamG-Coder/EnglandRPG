//! Per-user video, camera and audio choices. Only an explicit save may create or replace a file.
use crate::upscaler::Upscaler;
use anyhow::{Context, Result, bail, ensure};
use serde::{Deserialize, Serialize};
use std::{
    env,
    fs::{self, File},
    io::{ErrorKind, Read, Write},
    path::{Path, PathBuf},
    process,
};

const VERSION: u32 = 1;
const MAX_BYTES: u64 = 16 * 1024;

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Settings {
    version: u32,
    // Earlier builds serialized a disabled placeholder on every save. That
    // was not a user's choice. Honor all explicit saves from this build.
    #[serde(default)]
    presentation_selected: bool,
    // Neural Rendering runs wherever its library is there. Earlier builds do
    // not know this line, so it only stands where it says something.
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    neural_automatic: bool,
    video: Preferences,
}

/// What the computer decides for him, because he has not chosen it himself.
/// It stays so until he changes that very thing.
#[derive(Copy, Clone, Debug, Default, Eq, PartialEq)]
pub(crate) struct Automatic {
    /// The most Frame Generation that the card can do, and Reflex.
    pub presentation: bool,
    /// Neural Rendering, wherever its library is there.
    pub neural: bool,
}

#[derive(Copy, Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Preferences {
    pub width: u32,
    pub height: u32,
    pub fullscreen: bool,
    #[serde(
        rename = "reconstruction",
        default,
        deserialize_with = "saved_upscaler"
    )]
    pub upscaler: Upscaler,
    #[serde(default)]
    pub nvidia: crate::nvidia::Nvidia,
    #[serde(default = "default_sensitivity")]
    pub sensitivity: u16,
    #[serde(default)]
    pub invert_y: bool,
    #[serde(default)]
    pub audio: crate::sound::Levels,
    #[serde(skip)]
    pub automatic: Automatic,
}

// A settings file may come from a build with different upscaler support.
// Recover the rest of a valid profile without rewriting it during startup.
fn saved_upscaler<'de, D: serde::Deserializer<'de>>(de: D) -> Result<Upscaler, D::Error> {
    let name = String::deserialize(de)?;
    Ok(Upscaler::parse(&name).unwrap_or_default())
}

const fn default_sensitivity() -> u16 {
    100
}

/// The folder of this user's files.
pub(crate) fn folder() -> Result<PathBuf> {
    Ok(if let Some(dir) = env::var_os("ENGLANDRPG_SETTINGS_DIR") {
        ensure!(!dir.is_empty(), "empty ENGLANDRPG_SETTINGS_DIR");
        PathBuf::from(dir)
    } else {
        let local = env::var_os("LOCALAPPDATA")
            .filter(|dir| !dir.is_empty())
            .context("LOCALAPPDATA is unavailable")?;
        PathBuf::from(local).join("EnglandRPG")
    })
}

fn settings_path() -> Result<PathBuf> {
    Ok(folder()?.join("settings.json"))
}

impl Preferences {
    /// For somebody who has not chosen anything yet.
    pub(crate) const fn new(width: u32, height: u32, fullscreen: bool, upscaler: Upscaler) -> Self {
        Self {
            width,
            height,
            fullscreen,
            upscaler,
            nvidia: crate::nvidia::Nvidia::DEFAULT,
            sensitivity: default_sensitivity(),
            invert_y: false,
            audio: crate::sound::Levels::FULL,
            automatic: Automatic {
                presentation: true,
                neural: true,
            },
        }
    }

    pub(crate) fn load() -> Result<Option<Self>> {
        let path = settings_path()?;
        Self::read(&path).with_context(|| format!("load {}", path.display()))
    }

    pub(crate) fn save(self) -> Result<()> {
        let path = settings_path()?;
        self.write(&path)
            .with_context(|| format!("save {}", path.display()))
    }

    pub(crate) fn supports_size(width: u32, height: u32) -> bool {
        // Menu minimum, command-line axis bounds and Film's display-pixel limit.
        (640..=8192).contains(&width)
            && (360..=8192).contains(&height)
            && u64::from(width) * u64::from(height) <= 16_777_216
    }

    fn validate(self) -> Result<()> {
        ensure!(
            Self::supports_size(self.width, self.height),
            "unsupported display size {}x{}",
            self.width,
            self.height
        );
        ensure!(
            (25..=200).contains(&self.sensitivity),
            "mouse sensitivity must be between 25% and 200%"
        );
        ensure!(
            [
                self.audio.master,
                self.audio.rain,
                self.audio.steps,
                self.audio.music
            ]
            .iter()
            .all(|it| *it <= 100),
            "audio levels must be between 0% and 100%"
        );
        self.nvidia.reconstruction.neural.validate()?;
        self.nvidia.presentation.validate()
    }

    fn read(path: &Path) -> Result<Option<Self>> {
        let file = match File::open(path) {
            Ok(file) => file,
            Err(e) if e.kind() == ErrorKind::NotFound => return Ok(None),
            Err(e) => return Err(e.into()),
        };
        let mut data = Vec::new();
        file.take(MAX_BYTES + 1).read_to_end(&mut data)?;
        ensure!(data.len() as u64 <= MAX_BYTES, "settings file too large");
        let Settings {
            version,
            mut video,
            presentation_selected,
            neural_automatic,
        } = serde_json::from_slice(&data)?;
        ensure!(version == VERSION, "unsupported settings version {version}");
        video.validate()?;
        let selected = presentation_selected || video.nvidia.presentation != Default::default();
        video.automatic = Automatic {
            presentation: !selected,
            neural: neural_automatic,
        };
        Ok(Some(video))
    }

    fn write(mut self, path: &Path) -> Result<()> {
        self.validate()?;
        // Debug views are for this session only. Always reopen on the scene.
        self.nvidia.reconstruction.neural.layers.view = crate::nvidia::layers::View::Beauty;
        if self.automatic.presentation {
            // Anything else in its place would be a choice.
            self.nvidia.presentation = Default::default();
        }
        let mut data = serde_json::to_vec_pretty(&Settings {
            version: VERSION,
            presentation_selected: !self.automatic.presentation,
            neural_automatic: self.automatic.neural,
            video: self,
        })?;
        data.push(b'\n');
        fs::create_dir_all(path.parent().context("missing settings directory")?)?;
        // What a newer build has written, or what is damaged, can be of use to
        // him yet.
        if Self::read(path).is_err() {
            fs::rename(path, path.with_extension("unread"))
                .context("setting aside old settings")?;
        }

        // An exclusive sibling file keeps simultaneous instances separate.
        // Flush and close before the single same-volume Windows replacement.
        for id in 0..32 {
            let stage = path.with_file_name(format!(".settings-{}-{id}.tmp", process::id()));
            let mut file = match File::create_new(&stage) {
                Ok(file) => file,
                Err(e) if e.kind() == ErrorKind::AlreadyExists => continue,
                Err(e) => return Err(e.into()),
            };
            let result = file.write_all(&data).and_then(|_| file.sync_all());
            drop(file);
            let result = result.and_then(|_| fs::rename(&stage, path));
            if result.is_err() {
                let _ = fs::remove_file(stage);
            }
            return result.map_err(Into::into);
        }
        bail!("cannot reserve a temporary settings file")
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use Upscaler::Dlss;

    /// He has chosen everything himself.
    const WINDOW: Preferences = Preferences {
        automatic: Automatic {
            presentation: false,
            neural: false,
        },
        ..Preferences::new(1920, 1080, false, Dlss)
    };

    fn with_settings(test: impl FnOnce(&Path) -> Result<()>) -> Result<()> {
        let dir = env::temp_dir().join(format!(
            "england-video-{}-{:?}",
            process::id(),
            std::thread::current().id()
        ));
        fs::create_dir(&dir)?;
        let path = dir.join("settings.json");
        let result = test(&path);
        // What could not be read is set aside, as it should be.
        for own in [path.with_extension("unread"), path] {
            let _ = fs::remove_file(own);
        }
        fs::remove_dir(dir)?; // Also verifies that no staging file was left behind.
        result
    }

    #[test]
    fn presets_ultrawides_and_film_limits() {
        for (w, h) in [
            (640, 360),
            (1600, 900),
            (3840, 2160),
            (5120, 1440),
            (8192, 2048),
        ] {
            assert!(Preferences::supports_size(w, h));
        }
        for (w, h) in [
            (639, 360),
            (640, 359),
            (8193, 1024),
            (7680, 4320),
            (u32::MAX, u32::MAX),
        ] {
            assert!(!Preferences::supports_size(w, h));
        }
    }

    #[test]
    fn save_materials_but_reopen_on_the_finished_picture() -> Result<()> {
        use crate::nvidia::layers::{Layer, View};
        with_settings(|path| {
            let mut p = WINDOW;
            let n = &mut p.nvidia.reconstruction.neural;
            n.enabled = true;
            n.layers.mix[Layer::Wood as usize].paths = 4;
            n.layers.view = View::Tone;
            p.write(path)?;
            p.nvidia.reconstruction.neural.layers.view = View::Beauty;
            assert_eq!(Preferences::read(path)?, Some(p));
            Ok(())
        })
    }

    #[test]
    fn round_trips_stable_names_and_preserves_the_last_valid_save() -> Result<()> {
        with_settings(|path| {
            assert_eq!(Preferences::read(path)?, None);
            assert!(!path.exists());
            for upscaler in Upscaler::AVAILABLE {
                let video = Preferences {
                    upscaler,
                    fullscreen: true,
                    ..WINDOW
                };
                video.write(path)?;
                let saved: serde_json::Value = serde_json::from_slice(&fs::read(path)?)?;
                assert_eq!(saved["version"], 1);
                assert_eq!(
                    saved["video"]["reconstruction"],
                    serde_json::to_value(upscaler)?
                );
                assert_eq!(Preferences::read(path)?, Some(video));
                let invalid = Preferences { width: 0, ..video };
                assert!(invalid.write(path).is_err());
                assert_eq!(Preferences::read(path)?, Some(video));
            }
            Ok(())
        })
    }

    #[test]
    fn what_cannot_be_read_is_set_aside_and_not_written_over() -> Result<()> {
        with_settings(|path| {
            let newer = br#"{ "version": 1, "video": { "width": 1920, "later": 1 } }"#;
            fs::write(path, newer)?;
            assert!(Preferences::read(path).is_err());
            WINDOW.write(path)?;
            assert_eq!(Preferences::read(path)?, Some(WINDOW));
            let aside = path.with_extension("unread");
            assert_eq!(fs::read(&aside)?, newer);
            fs::remove_file(aside)?;
            Ok(())
        })
    }

    /// A profile from before there was Frame Generation.
    const OLD: Preferences = Preferences {
        automatic: Automatic {
            presentation: true,
            neural: false,
        },
        ..WINDOW
    };

    #[test]
    fn old_placeholder_and_saved_off_have_distinct_meanings() -> Result<()> {
        with_settings(|path| {
            let mut profile = serde_json::json!({ "version": VERSION, "video": WINDOW });
            fs::write(path, serde_json::to_vec(&profile)?)?;
            assert_eq!(Preferences::read(path)?, Some(OLD));
            let mut manual = WINDOW;
            manual.nvidia.presentation.reflex = crate::nvidia::Reflex::On;
            profile["video"] = serde_json::to_value(manual)?;
            fs::write(path, serde_json::to_vec(&profile)?)?;
            assert_eq!(Preferences::read(path)?, Some(manual));
            WINDOW.write(path)?;
            assert_eq!(Preferences::read(path)?, Some(WINDOW));
            Ok(())
        })
    }

    #[test]
    fn what_he_has_not_chosen_stays_open_when_something_else_is_saved() -> Result<()> {
        with_settings(|path| {
            let mut fresh = Preferences::new(2560, 1440, true, Dlss);
            fresh.audio.master = 35;
            fresh.write(path)?;
            assert_eq!(Preferences::read(path)?, Some(fresh));
            // Earlier builds read a profile in which he has chosen as before.
            WINDOW.write(path)?;
            assert!(!fs::read_to_string(path)?.contains("automatic"));
            Ok(())
        })
    }

    #[test]
    fn old_profiles_keep_the_original_camera_until_an_explicit_save() -> Result<()> {
        with_settings(|path| {
            let old = br#"{"version":1,"video":{"width":1920,"height":1080,"fullscreen":false,"reconstruction":"dlss"}}"#;
            fs::write(path, old)?;
            let loaded = Preferences::read(path)?.unwrap();
            assert_eq!(loaded, OLD);
            assert_eq!(loaded.sensitivity, 100);
            assert!(!loaded.invert_y);
            assert_eq!(fs::read(path)?, old);
            for sensitivity in [25, 137, 200] {
                let next = Preferences {
                    sensitivity,
                    invert_y: true,
                    ..loaded
                };
                next.write(path)?;
                assert_eq!(Preferences::read(path)?, Some(next));
            }
            Ok(())
        })
    }

    #[test]
    fn unavailable_upscaler_preserves_the_rest_of_the_profile() -> Result<()> {
        with_settings(|path| {
            let original = br#"{"version":1,"video":{"width":2560,"height":1600,"fullscreen":true,"reconstruction":"unavailable","sensitivity":145,"invert_y":true}}"#;
            fs::write(path, original)?;
            let actual = Preferences::read(path)?.unwrap();
            assert_eq!(
                actual,
                Preferences {
                    width: 2560,
                    height: 1600,
                    fullscreen: true,
                    upscaler: Dlss,
                    nvidia: Default::default(),
                    sensitivity: 145,
                    invert_y: true,
                    audio: Default::default(),
                    automatic: OLD.automatic,
                }
            );
            assert_eq!(fs::read(path)?, original);
            Ok(())
        })
    }

    #[test]
    fn audio_controls_round_trip_and_reject_out_of_range_values() -> Result<()> {
        with_settings(|path| {
            let mut v = WINDOW;
            v.audio.master = 75;
            v.audio.rain = 0;
            v.audio.steps = 50;
            v.write(path)?;
            assert_eq!(Preferences::read(path)?, Some(v));
            let mut invalid = v;
            invalid.audio.steps = 101;
            assert!(invalid.write(path).is_err());
            assert_eq!(Preferences::read(path)?, Some(v));
            Ok(())
        })
    }

    #[test]
    fn sensitivity_limits_apply_to_both_read_and_write() -> Result<()> {
        with_settings(|path| {
            WINDOW.write(path)?;
            for sensitivity in [0, 24, 201, u16::MAX] {
                let video = Preferences {
                    sensitivity,
                    ..WINDOW
                };
                assert!(video.write(path).is_err());
                assert_eq!(Preferences::read(path)?, Some(WINDOW));
                fs::write(
                    path,
                    serde_json::to_vec(&Settings {
                        version: VERSION,
                        presentation_selected: true,
                        neural_automatic: false,
                        video,
                    })?,
                )?;
                assert!(Preferences::read(path).is_err());
                WINDOW.write(path)?;
            }
            Ok(())
        })
    }

    #[test]
    fn malformed_or_future_settings_are_left_untouched() -> Result<()> {
        with_settings(|path| {
            let valid = serde_json::to_string(&Settings {
                version: 1,
                presentation_selected: true,
                neural_automatic: false,
                video: WINDOW,
            })?;
            for bad in [
                "{".to_owned(),
                valid.replace("1920", "0"),
                valid.replace("\"dlss\"", "42"),
                valid.replace("false", "1"),
                valid.replace("\"version\":1", "\"version\":2"),
                valid + &" ".repeat(MAX_BYTES as usize),
            ] {
                fs::write(path, &bad)?;
                assert!(Preferences::read(path).is_err());
                assert_eq!(fs::read_to_string(path)?, bad);
            }
            Ok(())
        })
    }

    #[cfg(windows)]
    #[test]
    fn locked_destination_survives_failed_replacement() -> Result<()> {
        use std::os::windows::fs::OpenOptionsExt;
        with_settings(|path| {
            WINDOW.write(path)?;
            let lock = File::options().read(true).share_mode(0).open(path)?;
            let next = Preferences {
                fullscreen: true,
                ..WINDOW
            };
            assert!(next.write(path).is_err());
            drop(lock);
            assert_eq!(Preferences::read(path)?, Some(WINDOW));
            Ok(())
        })
    }
}
