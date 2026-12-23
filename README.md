# Content Filter

Choose what you see and hear in the game: clothing for every character, videos and pictures,
intimate scenes, and language in speech and text. Separate settings for women and men.
One DLL, no game files changed, no internet needed.

*Formerly NPC Clothing Filter.* What changed since the first version (1.3.0): [CHANGELOG.md](https://github.com/schr5500/npc-clothing-filter/blob/main/CHANGELOG.md)

- Repository: https://github.com/schr5500/npc-clothing-filter
- Download: https://github.com/schr5500/npc-clothing-filter/releases/latest
- Also listed on Portwatch: https://portwatch-vi.xyz/mods/#npc-clothing-1-3-0

## Features

**Clothing**
- Every character is dressed to the levels you allow: people on the street, at the beach and pool,
  story characters, Lucia and Jason.
- Eight levels for women and eight for men, from short sleeves to full nudity. Block one level and
  everything more revealing is blocked too.
- A blocked piece is replaced by the closest allowed one that fits the person and the scene:
  beachwear at the beach, sportswear for a runner, a uniform for a uniform, worn clothes for a poor
  man. Substitutes were chosen in advance for each of the game's 26,900 outfits it can change.
- Variety: a replacement avoids what people close by already wear.
- Replacements follow the game's own rules for what can be worn together, so nothing given falls off.
- 98% of the game's garments were measured from their 3D models: sleeves, necklines, hems, sheer and
  mesh fabric, slits. The rest are estimated strictly, and a garment
  the mod does not know is treated as blocked.
- Changes apply at once, also to characters already on screen.

**Videos and pictures**
- TVs, posters, photos and full-screen videos are greyed out only while they show something you
  blocked. A poster is hidden on its own; the rest of the screen stays.
- Words written inside a picture count too: a curse on a poster, sticker, T-shirt or phone picture
  follows the text switches. In a video, only the word itself is covered.
- Cutscenes are covered only for the seconds that show what you blocked.
- On a loading screen, only the person you blocked is taken out of the art.
- Hugs, kisses, sexual content and sexual hints (slogans, poses, emoji, foot pictures) each have their own switch.

**Speech and text**
- Strong profanity, mild language, slurs, sexual talk and sexual sounds.
- For each one: mute it, hide it in text (`****`), or both. Text means subtitles and all other game
  text: phone messages, e-mail, web pages, signs.
- Only the word itself is muted; the rest of the line keeps playing.
- Subtitles are only censored when the game's subtitles are on.

## Install

1. Download the ZIP from [Releases](https://github.com/schr5500/npc-clothing-filter/releases/latest) and extract it.
2. Open your runner's `mods` folder (in Americas Launcher: select the runner, then **Open mods folder**).
3. Copy `content-filter.dll` into it.
4. Start the game and press **F1**.

Updating from 1.x: close the game, then delete the old file, `protagonist-swap.dll`, from every folder your
runner loads mods from (in Americas Launcher also the extra ones under **Mods → Folders**). The mod stays off
while it is running, and its menu says which folder it is in. Your settings are taken over.

To uninstall, delete `content-filter.dll`.

## Controls

| Key | Action |
|---|---|
| F1 | Open or close the menu (can be changed in the menu) |
| RB + D-pad Right | Open the menu on an Xbox pad |
| ↑ ↓ / Enter | Move / change |
| Pause or Ctrl + End | Cover the screen by hand |

## Compatibility

- Windows 64-bit, game version 1.0.2.1
- Works on all runners that load DLL mods from a `mods` folder. Tested on LARP More Better (LMB) and VODKA.

## Known limitations

- Replacement garments are loaded in the first seconds after the game starts. Until then a
  character can keep the original outfit.
- A sheet of stickers or posters that the game stores as one picture is hidden as a whole.
- A car with something blocked in its paint job turns plain grey. Curses on a few objects (a watch, for example)
  stay, because the object itself would disappear.
- Four computer pages with curses stay readable, because they hold a code the player needs.
- Filtering is based on a catalogue made in advance. If you find something that slipped through,
  please open an issue and say where it was.

## Building

See `BUILD.txt`. The full source is in `Developer/source`, and the scripts that build its tables
are in `Developer/tools`.

## Credits

Based on the Protagonist Swap mod. The hook mechanism is ported from Darner (`callhook`, by
TrustNo1 and Darner's contributors). Character names come from Menyoo DX12's `names.json`.

Released under GPL-3.0-or-later.
