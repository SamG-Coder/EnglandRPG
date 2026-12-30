//! What is said, at the foot of the picture: the name in gold, the line below
//! it in at most two rows, or the answers from which he chooses. The chosen one
//! has its key before it.
use super::{HEIGHT, Strip, WIDTH, keys, length};
use fontdue::Font;
use glam::Vec2;

/// So many letters fit on a row, as people read them best.
const ROW: usize = 46;
/// The height of a letter against that of the picture, its name and the space
/// between two rows against the letter.
const SIZE: f32 = 1. / 33.;
const NAME: f32 = 0.80;
const LEADS: f32 = 1.36;

/// Broken where both rows are about as long, if one is not enough.
pub(super) fn rows(line: &str) -> Vec<&str> {
    if line.chars().count() <= ROW {
        return vec![line];
    }
    let count = line.len().div_ceil(ROW + ROW / 3).max(2);
    let mut left = line;
    let mut all = vec![];
    for k in (2..=count).rev() {
        let goal = left.len() / k;
        let gap = (left.match_indices(' ').map(|(at, _)| at))
            // After a stop or a comma it reads better.
            .min_by_key(|at| {
                let stops = left[..*at].ends_with(['.', ',', '?']);
                at.abs_diff(goal) + if stops { 0 } else { 13 }
            });
        let Some(gap) = gap else {
            break;
        };
        all.push(&left[..gap]);
        left = &left[gap + 1..];
    }
    all.push(left);
    all
}

pub(super) fn compose(
    font: &Font,
    page: &str,
    chosen: u8,
    [width, height]: [u32; 2],
) -> Option<Strip> {
    let mut parts = page.split('\n');
    let (name, line) = (parts.next()?, parts.next()?);
    let answers: Vec<_> = parts.collect();
    let said = if line.is_empty() { vec![] } else { rows(line) };
    let count = said.len() + answers.len();
    if count == 0 {
        return None;
    }
    let key = keys::cap("X");
    let mark = keys::width(font, &key, 1.) + 0.5;
    let title = f32::from(u8::from(!name.is_empty())) * NAME * 1.25;
    let widest =
        |rows: &[&str]| (rows.iter().map(|row| length(font, row, 1.))).fold(0f32, f32::max);
    let aside = if answers.is_empty() { 0. } else { mark };
    let wide = widest(&said).max(widest(&answers) + aside);
    let high = title + LEADS * count as f32;
    let size = (height as f32 * SIZE).clamp(15., 42.);
    let size = size
        .min((width as usize).min(WIDTH) as f32 / (wide + 7.))
        .min((height as usize).min(HEIGHT) as f32 / (high + 1.7));
    let w = ((wide + 6.8) * size).ceil() as usize;
    let h = ((high + 1.6) * size).ceil() as usize;
    let mut strip = Strip {
        pixels: vec![[0; 4]; WIDTH * HEIGHT],
        w: w.min(WIDTH).min(width as usize),
        h: h.min(HEIGHT).min(height as usize),
    };
    strip.shade(size, 168.);
    let middle = 0.5 * strip.w as f32;
    let mut y = 0.8 * size;
    if !name.is_empty() {
        y += NAME * size;
        let at = middle - 0.5 * length(font, name, NAME * size);
        strip.letters(font, name, NAME * size, Vec2::new(at, y), true);
        y += 0.25 * NAME * size;
    }
    for row in &said {
        y += LEADS * size;
        let at = middle - 0.5 * length(font, row, size);
        strip.letters(font, row, size, Vec2::new(at, y - 0.2 * size), false);
    }
    // All answers begin below each other, so that the eye finds them.
    let left = middle - 0.5 * (widest(&answers) - mark) * size;
    for (k, row) in answers.iter().enumerate() {
        y += LEADS * size;
        let mine = k == usize::from(chosen);
        let line = y - 0.2 * size;
        if mine {
            strip.parts(font, &key, size, Vec2::new(left - mark * size, line));
        }
        strip.letters(font, row, size, Vec2::new(left, line), mine);
    }
    Some(strip)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_long_line_breaks_where_one_would_take_a_breath() {
        assert_eq!(rows("Is Adam seeing to the horse?").len(), 1);
        let line = "Walter has our strips. He ploughed and he sowed, and we get the half of it.";
        let two = rows(line);
        assert_eq!(
            two,
            [
                "Walter has our strips. He ploughed and he sowed,",
                "and we get the half of it."
            ]
        );
        let long = "They paid us ten shillings each, the night before. In the morning he could \
                    not get up, and nobody had a cart for him or for anybody else.";
        let all = rows(long);
        assert_eq!(all.join(" "), long);
        assert!(
            all.len() == 3 && all.iter().all(|row| row.len() < 62),
            "{all:?}"
        );
    }

    #[test]
    fn names_lines_and_answers_fit_every_picture() {
        let Some(font) = crate::legend::face() else {
            return;
        };
        let pages = [
            "Margaret\nIs Adam seeing to the horse?",
            "\n\nHe died in a bed. There was a priest.\nHe was sick when we marched.\nI do not \
             know where he is.\n(Say nothing.)",
        ];
        for page in pages {
            for size in [[800, 600], [1920, 1080], [2560, 1440], [3840, 2160]] {
                let strip = compose(font, page, 1, size).unwrap();
                assert!(strip.w <= size[0] as usize && strip.h <= size[1] as usize);
                let cells = &strip.pixels[..strip.w * strip.h];
                assert!(cells.iter().any(|it| it[0] > 200) && cells.iter().any(|it| it[1] > 200));
                // Nothing is cut off at its edges.
                let edge = |k: usize| {
                    let (x, y) = (k % strip.w, k / strip.w);
                    x == 0 || y == 0 || x + 1 == strip.w || y + 1 == strip.h
                };
                let cut = (cells.iter().enumerate()).any(|(k, it)| edge(k) && it[0].max(it[1]) > 0);
                assert!(!cut, "{size:?}");
            }
        }
        assert!(compose(font, "\n", 0, [1920, 1080]).is_none());
    }
}
