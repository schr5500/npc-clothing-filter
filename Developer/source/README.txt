Content Filter 2.0.0 (formerly NPC Clothing Filter)
Based on Protagonist Swap Mod alpha 2.2. GPL-3.0-or-later.

Build (Rust, 64-bit Windows):
  cargo build --release --locked                     public build: one small log
  cargo build --release --locked --features full-log testing build: also writes
                                                     clothing-events.log and
                                                     media-events.log
  cargo test --release
Copy target\release\content_filter.dll as content-filter.dll into the
runner's mods folder.

What is where (src\):
  lib.rs, hook.rs, iat.rs, mem.rs               loading, hooks, memory access
  settings.rs, ui.rs                            content-filter.ini and the menu
  wears.rs, npc.rs and the files it includes    clothing: checks every outfit the
                                                game builds, replaces a blocked
                                                piece with an allowed one
  catalog.rs, ladder.rs, style.rs               what each garment covers, what it is
                                                and where it is worn; the choice:
                                                closest exposure, then the same
                                                setting and sort, then variety
  stock.rs                                      the whole wardrobe to choose from: has the
                                                game load a chosen garment, holds the
                                                outfit's build for it (1.2 s at most), and
                                                gives the garment back when nobody wears it
  media.rs, video.rs, pictures.rs, loading.rs   videos, posters/TVs, loading screens
  speech.rs, words.rs                           speech mute, subtitle censoring,
                                                cutscene scene cover
  *.bin                                         tables built offline by the tools
                                                in ..\tools (see BUILD.txt)
  ..\fixtures\                                  test data

The game's files are never changed: remove the DLL and the game is as before.
