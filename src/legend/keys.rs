//! The key and its words share a baseline. Measure the signs before fitting
//! the line, so a second key cannot push the last word off the strip.
use super::{Font, Strip, Vec2, length};

#[derive(Clone, Copy)]
pub(super) enum Part<'a> {
    Words(&'a str),
    Cap(&'a str),
    Arrow(Vec2),
    Mouse(i8),
}
use Part::*;

fn key<'a>(name: &'a str, out: &mut Vec<Part<'a>>) -> bool {
    match name {
        "WASD" | "W  A  S  D" => {
            out.extend([
                Cap("W"),
                Words(" "),
                Cap("A"),
                Words(" "),
                Cap("S"),
                Words(" "),
                Cap("D"),
            ]);
        }
        "Hold Z" => out.extend([Words("Hold "), Cap("Z")]),
        "Q or right click" => out.extend([Cap("Q"), Words(" or "), Mouse(1)]),
        "Click" | "Left click" | "Left mouse" | "Left button" => out.push(Mouse(-1)),
        "Right mouse" | "Right button" => out.push(Mouse(1)),
        "Wheel" => out.push(Mouse(0)),
        "↑" => out.push(Arrow(Vec2::NEG_Y)),
        "↓" => out.push(Arrow(Vec2::Y)),
        "←" => out.push(Arrow(Vec2::NEG_X)),
        "→" => out.push(Arrow(Vec2::X)),
        "Esc" | "Tab" | "Shift" => out.push(Cap(name)),
        _ if matches!(name.as_bytes(), [b'A'..=b'Z']) => out.push(Cap(name)),
        _ => return false,
    }
    true
}

/// A prompt starts the line or follows a wide space. Ordinary speech can
/// name a key without asking him to press it.
pub(super) fn parts(row: &str) -> Vec<Part<'_>> {
    let mut out = vec![];
    let mut rest = row;
    while !rest.is_empty() {
        let (word, tail) = rest.split_once("   ").unwrap_or((rest, ""));
        let next = tail.trim_start_matches(' ');
        let end = rest.len() - next.len();
        if !next.is_empty() && tail == next && key(word, &mut out) {
            out.push(Words("  "));
        } else if let Some((name @ ("Click" | "Left click" | "Left mouse" | "Right mouse"), _)) =
            word.split_once(" to ")
        {
            key(name, &mut out);
            out.push(Words(&rest[name.len()..end]));
        } else {
            out.push(Words(&rest[..end]));
        }
        rest = next;
    }
    if out.iter().all(|p| matches!(p, Words(_))) {
        return vec![Words(row)];
    }
    out
}

const LETTER: f32 = 0.78;

impl Part<'_> {
    fn width(self, font: &Font, size: f32) -> f32 {
        match self {
            Words(s) => length(font, s, size),
            Cap(s) => (length(font, s, LETTER * size) + 0.46 * size).max(1.14 * size),
            Arrow(_) => 1.14 * size,
            Mouse(_) => 0.78 * size,
        }
    }
}

pub(super) fn width(font: &Font, line: &[Part], size: f32) -> f32 {
    line.iter().map(|p| p.width(font, size)).sum()
}

impl Strip {
    pub(super) fn line(&mut self, font: &Font, line: &[Part], size: f32, y: f32, gold: bool) {
        let mut x = (self.w as f32 - width(font, line, size)) * 0.5;
        for &part in line {
            let w = part.width(font, size);
            let centre = Vec2::new(x + 0.5 * w, y - 0.34 * size);
            match part {
                Words(s) => self.letters(font, s, size, Vec2::new(x, y), gold),
                Cap(s) => {
                    self.cap(centre, w, size, part);
                    let small = LETTER * size;
                    let (mut low, mut high) = (0, 0);
                    for c in s.chars() {
                        let m = font.metrics(c, small);
                        low = low.min(m.ymin);
                        high = high.max(m.ymin + m.height as i32);
                    }
                    let at = centre
                        + Vec2::new(-0.5 * length(font, s, small), 0.5 * (low + high) as f32);
                    self.letters(font, s, small, at, false);
                }
                Mouse(_) | Arrow(_) => self.cap(centre, w, size, part),
            }
            x += w;
        }
    }

    fn cap(&mut self, centre: Vec2, w: f32, size: f32, part: Part) {
        let half = Vec2::new(0.5 * w, 0.56 * size);
        let radius = if matches!(part, Mouse(_)) {
            half.x
        } else {
            0.19 * size
        };
        let stroke = (0.042 * size).max(1.);
        let [left, top] = (centre - half).floor().as_ivec2().to_array();
        let [right, bottom] = (centre + half).ceil().as_ivec2().to_array();
        for y in top..bottom {
            for x in left..right {
                let p = Vec2::new(x as f32 + 0.5, y as f32 + 0.5) - centre;
                // Distance inside the rounded edge, in display pixels.
                let q = p.abs() - half + radius;
                let d = radius - q.max(Vec2::ZERO).length() - q.max_element().min(0.);
                let inside = (d + 0.5).clamp(0., 1.);
                let mut ink = (inside - (d - stroke + 0.5).clamp(0., 1.)) * 0.82;
                if let Mouse(side) = part {
                    let split = p.y + 0.09 * size;
                    let seam = split.abs().min(p.x.abs().max(split));
                    let button = if side == 0 {
                        Vec2::new(p.x, p.y + 0.29 * size).length() - 0.09 * size
                    } else {
                        split.max(-p.x * side as f32)
                    };
                    let fill = (0.5 - button.min(seam - 0.5 * stroke)).clamp(0., 1.);
                    ink = ink.max(fill * inside);
                } else if let Arrow(way) = part {
                    // Some of the faces have no arrows.
                    let along = p.dot(way);
                    let across = p.perp_dot(way).abs();
                    let stem = across.max(along.abs() - 0.27 * size);
                    let head = ((along + across - 0.27 * size).abs()
                        * std::f32::consts::FRAC_1_SQRT_2)
                        .max(0.07 * size - along);
                    ink = ink.max((0.5 + 0.72 * stroke - stem.min(head)).clamp(0., 1.));
                }
                self.add(x, y, 2, 0.84 * inside);
                self.add(x, y, 0, ink);
            }
        }
    }
}

/// The page has its own ground and colours.
pub(crate) fn prompt(
    font: &Font,
    text: &str,
    size: f32,
    mut paint: impl FnMut(i32, i32, f32, f32),
) -> bool {
    let mut line = vec![];
    let (name, words) = text.split_once("   ").unwrap_or((text, ""));
    if !key(name, &mut line) {
        return false;
    }
    if !words.is_empty() {
        line.extend([Words("  "), Words(words)]);
    }
    let w = width(font, &line, size).ceil() as usize + 2;
    let h = (size * 0.7).ceil() as usize * 2;
    let mut strip = Strip {
        pixels: vec![[0; 4]; w * h],
        w,
        h,
    };
    strip.line(font, &line, size, h as f32 * 0.5 + 0.34 * size, false);
    for (i, [ink, _, shade, _]) in strip.pixels.into_iter().enumerate() {
        paint(
            (i % w) as i32,
            (i / w) as i32 - (h / 2) as i32,
            ink as f32 / 255.,
            shade as f32 / 255.,
        );
    }
    true
}
