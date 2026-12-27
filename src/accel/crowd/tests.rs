use super::*;
use crate::crowd::GRAIN;

#[test]
fn whatever_comes_and_goes_begins_on_a_page() {
    // Nobody comes here, and nothing changes.
    let (first, end) = rings(None, 17).unwrap();
    assert!(first.is_empty() && end == 17);
    let sheets = Sheets::plan(None, 1234, 16, None).unwrap();
    assert!(sheets.first.is_empty() && sheets.end == 1234);
    // Four bytes each are the smallest that any of the buffers holds.
    assert_eq!(4 * u64::from(GRAIN), crate::gpu::pages::PAGE);
}

#[test]
fn far_enough_away_nobody_flickers_between_two_forms() {
    // They are there before they show, and go only when they no longer do.
    const { assert!(COMES > 8. && GOES > COMES + 1.) };
}
