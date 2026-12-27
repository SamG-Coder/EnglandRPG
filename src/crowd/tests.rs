use super::{pack::Writer, *};
use crate::scene::fold;

fn folder(name: &str) -> PathBuf {
    let folder = std::env::temp_dir().join(format!("englandrpg-{name}-{}", std::process::id()));
    fs::create_dir_all(&folder).unwrap();
    folder
}

/// A map as the maker of people writes it, with three planes.
fn record(side: u32) -> Vec<u32> {
    let n = side * side;
    let colour = (0..n).map(|i| 0xff00_0000 | i.wrapping_mul(0x9e37) & 0x00ff_ffff);
    let slope = (0..n).map(|i| u32::from_le_bytes([128, 127 + (i % 3) as u8, 254, 0]));
    let rough = (0..n).map(|i| 0xff00_00ff | (90 + i % 80) << 8);
    [side, side]
        .into_iter()
        .chain(colour)
        .chain(slope)
        .chain(rough)
        .collect()
}

#[test]
fn what_is_written_comes_back_the_same() {
    let folder = folder("crowd");
    let file = folder.join("place.crowd");
    let mut writer = Writer::new(&file).unwrap();
    let large = record(1024);
    let first = writer.sheet(&large, false).unwrap().unwrap();
    // The same map is kept once, unless it is to be read like cloth. A small
    // one stays where it is.
    assert_eq!(writer.sheet(&large, false).unwrap(), Some(first));
    assert_ne!(writer.sheet(&large, true).unwrap(), Some(first));
    assert_eq!(writer.sheet(&record(512), false).unwrap(), None);
    let sizes = Sizes {
        corners: 3,
        faces: 1,
        rings: 2,
        pieces: 1,
    };
    let form: Vec<u8> = (0..sizes.bytes()).map(|i| i as u8).collect();
    let maps = vec![Map::Lent {
        name: "skin.maps".into(),
        sheet: first,
    }];
    writer
        .keep("him".into(), vec![], sizes, maps, &form)
        .unwrap();
    writer.close().unwrap();

    let book = Book::open(&file).unwrap();
    let mut back = vec![];
    book.read_form(0, &mut back).unwrap();
    assert!(back == form && book.form(0).sizes == sizes);
    assert_eq!(sizes.bytes(), 3 * (24 + 20 + 16) + 12 + 2 * 40 + 4);
    let mut words = vec![];
    book.read_sheet(first, &mut words).unwrap();
    let sheet = book.sheet(first);
    assert_eq!(fold::shape(&words), (1024, 1024, 2));
    // The far form gets one of the smaller ones, behind what is there.
    let mut maps = vec![7; 48];
    book.read_small(first, &mut maps).unwrap();
    assert_eq!(maps.len(), 48 + sheet.small_words());
    assert_eq!(fold::shape(&maps[48..]), (256, 256, 2));
    let at = sheet.levels[1] as usize;
    assert_eq!(maps[50..], words[at + 2..][..2 * 256 * 256]);

    // One that has lost its end is none.
    let all = fs::read(&file).unwrap();
    fs::write(&file, &all[..all.len() - 1]).unwrap();
    assert!(Book::open(&file).is_err());
    fs::remove_dir_all(folder).unwrap();
}

#[test]
fn whoever_has_been_made_anew_is_somebody_else() {
    let folder = folder("known");
    fs::write(folder.join("body.bin"), [1; 40]).unwrap();
    let files = ["body.bin".to_owned()];
    let before = key(&folder, b"him", &files).unwrap();
    assert_eq!(key(&folder, b"him", &files).unwrap(), before);
    assert_ne!(key(&folder, b"her", &files).unwrap(), before);
    fs::write(folder.join("body.bin"), [1; 44]).unwrap();
    assert_ne!(key(&folder, b"him", &files).unwrap(), before);
    assert!(key(&folder, b"him", &["none.bin".to_owned()]).is_err());
    fs::remove_dir_all(folder).unwrap();
}
