use super::*;

// The old single line at these two sizes, before looking for any keys.
fn plain(font: &Font, row: &str, size: f32) -> Strip {
    let w = ((length(font, row, 1.) + 6.8) * size).ceil() as usize;
    let h = ((1.36 + 1.56) * size).ceil() as usize;
    let mut strip = Strip {
        pixels: vec![[0; 4]; WIDTH * HEIGHT],
        w,
        h,
    };
    let fade = |n: usize, scale: f32| {
        let t = (n as f32 / (size * scale)).min(1.);
        t * t * (3. - 2. * t)
    };
    for y in 0..h {
        for x in 0..w {
            let v = fade(y.min(h - 1 - y), 1.12) * fade(x.min(w - 1 - x), 3.32);
            strip.pixels[y * w + x][2] = (v * 190.) as u8;
        }
    }
    let body = font.horizontal_line_metrics(size).unwrap();
    let x = (w as f32 - length(font, row, size)) * 0.5;
    let y = (h as f32 + body.ascent + body.descent) * 0.5;
    strip.letters(font, row, size, Vec2::new(x, y), false);
    strip
}

// Find each sign by its ink, independently of how the line was laid out.
fn caps(s: &Strip, size: f32) -> usize {
    let ink = |x: usize, y: usize| s.pixels[y * s.w + x][0] > 70;
    let mut start = None;
    let mut count = 0;
    for x in 0..s.w {
        if (0..s.h).any(|y| ink(x, y)) {
            start.get_or_insert(x);
            continue;
        }
        let Some(l) = start.take() else { continue };
        let r = x - 1;
        let mut rows = (0..s.h).filter(|&y| (l..=r).any(|i| ink(i, y)));
        let top = rows.next().unwrap();
        let bottom = rows.next_back().unwrap_or(top);
        if bottom - top < size as usize {
            continue;
        }
        let (cx, cy) = ((l + r) / 2, (top + bottom) / 2);
        assert!(ink(cx, top) && ink(cx, bottom) && ink(l, cy) && ink(r, cy));
        assert!((top + 5..bottom - 4).any(|y| (l + 5..r - 4).any(|i| ink(i, y))));
        assert!((l + 4..r - 3).all(|i| !ink(i, top + 3) && !ink(i, bottom - 3)));
        count += 1;
    }
    count
}

fn picture(dir: &std::path::Path, [w, h]: [u32; 2], ground: u8, lines: &[Strip]) -> Result<()> {
    let mut pixels = vec![[ground; 3]; (w * h) as usize];
    let mut top = (h as usize - lines.iter().map(|s| s.h).sum::<usize>()) / 2;
    for s in lines {
        let left = (w as usize - s.w) / 2;
        for (i, mask) in s.pixels[..s.w * s.h].iter().enumerate() {
            let at = (top + i / s.w) * w as usize + left + i % s.w;
            let mut rgb = glam::Vec3::splat(ground as f32);
            for (a, colour) in [
                (mask[2], [0.057, 0.045, 0.031]),
                (mask[1], [0.895, 0.745, 0.464]),
                (mask[0], [1., 0.957, 0.864]),
            ] {
                rgb = rgb.lerp(glam::Vec3::from(colour) * 255., a as f32 / 255.);
            }
            pixels[at] = rgb.round().to_array().map(|v| v as u8);
        }
        top += s.h;
    }
    fs::create_dir_all(dir)?;
    let file = fs::File::create(dir.join(format!("legend-{h}-{ground}.png")))?;
    let mut png = png::Encoder::new(file, w, h);
    png.set_color(png::ColorType::Rgb);
    png.write_header()?
        .write_image_data(bytemuck::cast_slice(&pixels))?;
    Ok(())
}

#[test]
fn the_mouse_shows_which_button_to_press() {
    let Some(font) = face() else { return };
    for (name, right) in [("Right button", true), ("Left button", false)] {
        let mut buttons = [0.; 2];
        assert!(prompt(font, name, 38., |x, y, ink, _| {
            if y == -10 && (x == 9 || x == 22) {
                buttons[usize::from(x == 22)] = ink;
            }
        }));
        assert_eq!(buttons, if right { [0., 1.] } else { [1., 0.] });
    }
    use keys::Part::*;
    assert!(matches!(
        keys::parts("Left click to strike     /     Right mouse to guard").as_slice(),
        [Mouse(-1), Words(_), Words(_), Mouse(1), Words(_)]
    ));
}

#[test]
fn each_arrow_has_a_head_at_the_right_end() {
    let Some(font) = face() else { return };
    for (name, way) in [
        ("←", Vec2::NEG_X),
        ("→", Vec2::X),
        ("↑", Vec2::NEG_Y),
        ("↓", Vec2::Y),
    ] {
        let mut weight = Vec2::ZERO;
        assert!(prompt(font, name, 40., |x, y, ink, _| {
            let p = Vec2::new(x as f32 - 23.5, y as f32 + 0.5);
            if p.length() < 14. {
                weight += p * ink;
            }
        }));
        assert!(weight.dot(way) > 100., "{name} {weight}");
    }
}

#[test]
fn the_caps_enclose_their_letters_and_plain_words_stay_the_same() -> Result<()> {
    let Some(font) = face() else { return Ok(()) };
    for output in [[2560, 1440], [3840, 2160]] {
        let size = (output[1] as f32 / 38.).min(38.);
        let mut lines = vec![];
        for (row, count) in [
            ("X   Take the bread", 1),
            ("X   Sleep until morning       W   Get up", 2),
            ("X   Hold to cut       W   Let go", 2),
            ("X   Wait until sunset       T   Longer", 2),
            ("X   Send him home       N   Let him pass", 2),
            ("Bleeding     /     Hold Z   Give up", 1),
            ("You fell     /     R   Wake up at home", 1),
        ] {
            let s = compose(font, Text::Message(row), output).unwrap();
            assert_eq!(caps(&s, size), count, "{row}");
            lines.push(s);
        }
        let row = "Your mother asks what it cost.";
        let old = plain(font, row, size);
        let s = compose(font, Text::Message(row), output).unwrap();
        assert_eq!((s.w, s.h), (old.w, old.h));
        assert!(s.pixels == old.pixels);
        lines.push(s);
        lines.push(
            compose(
                font,
                Text::Message("Q or right click   Put it on the ground"),
                output,
            )
            .unwrap(),
        );
        lines.push(compose(font, Text::Help, output).unwrap());
        if let Some(dir) = env::var_os("LEGEND_PICTURES") {
            for ground in [128, 24] {
                picture(&PathBuf::from(&dir), output, ground, &lines)?;
            }
        }
    }
    Ok(())
}
