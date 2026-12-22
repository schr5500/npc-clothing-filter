//! Whether a video is playing: the game's video frame reader says so. The game's choice of outfits
//! is never touched: a blocked garment is replaced inside the outfit the game chose.
use super::{mem, Regs};
use crate::hook::{self, Patch};
use std::{
    sync::{atomic::Ordering::Relaxed, LazyLock},
    time::Instant,
};
static START: LazyLock<Instant> = LazyLock::new(Instant::now);
const FRAME_DONE: usize = 0x2ef362;
const FRAME_CODE: &[u8] = &[0x31, 0xc0, 0x86, 0x86, 0xb6, 1, 0, 0];
pub(crate) fn install(base: usize) -> Option<Patch> {
    LazyLock::force(&START);
    let mut b = [0; 5];
    if !mem::bytes(base + FRAME_DONE - 5, &mut b) || !hook::is_call_to(&b, base + FRAME_DONE - 5, base + 0x532f140) {
        return None;
    }
    hook::hook_mid(base + FRAME_DONE, FRAME_CODE, frame_done, "video activity")
        .map_err(|e| crate::log(&format!("the video blur mode (Ctrl+Insert) is left out: {e}")))
        .ok()
}
unsafe extern "C" fn frame_done(_: *mut Regs, _: usize, _: usize) {
    crate::ui::VIDEO_TIME.store(START.elapsed().as_millis() as usize + 1, Relaxed);
}
pub(crate) fn playing() -> bool {
    let ms = crate::ui::VIDEO_TIME.load(Relaxed);
    ms != 0 && (START.elapsed().as_millis() as usize + 1).saturating_sub(ms) < 350
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    #[ignore = "local game"]
    fn hook_sites() {
        let b = std::fs::read("../../../../game/game_scarlett_master.exe").unwrap();
        assert_eq!(&b[FRAME_DONE - 0xc00..][..FRAME_CODE.len()], FRAME_CODE);
    }
}
