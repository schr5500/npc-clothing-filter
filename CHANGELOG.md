# Changelog

## 2.0.1

**Pictures**
- The same picture now has the same tags everywhere. The game keeps many posters and ads in several files:
  a large one, small ones for far away, sheets with other posters. They were tagged file by file, so a poster
  could be hidden from close up and show from far away, or be hidden by one switch here and another there.
  Every tagged picture was looked at again by one written rule, and the copies are compared by the build's tests.
- About 900 more pictures are covered (about 6,290 now).
- Pictures that were hidden for nothing show again (football cards whose "SHT" was read as a swear word, for
  example), and swear words that were missed in posters are found.
- Ads for strip clubs, suggestive slogans and poses are under Sexual hints everywhere. Sexual content is
  only for pictures that show an act.

**Videos**
- Sexual hints now works in videos and on TVs too, not only in pictures.
- Video shots nobody had looked at yet were checked, and the seconds that are covered are more exact.

**Updating**
- "An older version is in the mods folder" although you deleted it? The menu now names the exact file to delete
  and its folder. Runners can load mods from more than one folder, and a second download has another name
  (`protagonist-swap (1).dll`), which is now recognised too.

## 2.0.0

NPC Clothing Filter is renamed Content Filter. A rebuild of the clothing filter, plus filters for
videos, pictures, speech and subtitles. The DLL is now `content-filter.dll`;
delete the old `protagonist-swap.dll`. Its settings are taken over.

**Clothing**
- New filters: eight levels each for women and men (short sleeves, sleeveless, crop tops,
  bra / shirtless, knee length, above the knee, underwear, nudity) instead of the 1.x categories.
- A new garment catalogue measured from the garments' 3D models (98% of them), including sheer and mesh fabric,
  slits and open backs. Every garment in the game is classified; anything unclassified is blocked and listed in
  `unknown-garments.csv`.
- A blocked piece is replaced by an allowed one: first the closest exposure level, then the same
  setting (beach, street, party, evening, work, sport, sleep) and sort of garment, then what that
  kind of person wears in the game (a retiree, a raver, a tourist), and variety, so a crowd does not end up in
  the same clothes. Variety counts models, not colours: where the game has only a few models of the closest
  level (women's knee-length shorts and skirts), skirts and longer clothes of the same setting join them.
  The choice is from the game's whole wardrobe: the
  garments are loaded through the game's own loading when the session starts and kept ready. Lucia and Jason use their own wardrobe first.
- Ready-made substitutes: every outfit was tagged by what it stands for (place, occasion, job, means,
  condition, fashion), and up to 24 substitutes were made in advance for each setting of the levels.
  Poor people keep poor clothes and uniforms stay uniforms. A replacement avoids what people
  within 15 meters already wear.
- Story characters, Lucia and Jason are covered too. A naked character goes one step
  back, each half by its own levels: underwear when allowed, else the shortest clothes that are.
- How a garment is worn counts: an open shirt, a jacket over a bra, a top pushed off the shoulders,
  a boilersuit tied at the waist, torn jeans, net tops and dresses.
- A crop top counts as a bare stomach once a strip of skin shows, measured from the hem of the top to
  the waistband below it, with a cut-out at the side counted too.
- Boilersuits, overalls, diving suits, one-piece swimsuits, towels, vests and body armour count as
  the clothes they are. Children are never changed.
- The game takes a piece off when a later one does not go with it (a bra under a new top). The mod
  asks the game's own rules before it hands an outfit over: nothing given comes off, and what is
  left on shows nothing blocked. An allowed garment is only taken off when nothing fits with it.
- Only blocked garments are the mod's business: which outfit a character wears stays the game's choice,
  nobody is dressed again unless you change a filter, and switching the filter off gives back
  everything the mod had loaded.
- Nightwear and costumes are only given to people who wear such clothes themselves.
- An outfit is judged by all its layers together: when what shows is allowed, nothing is touched.
  When changing one layer is enough, only that layer changes (a long shirt for a short one, the tank
  top under it stays).
- Changing a filter re-dresses the characters already on screen it matters for.
- The mod finds the game's running code even when the runtime first unpacks a copy of it elsewhere
  (the mod used to stay off then), and asks for several garments at once when a crowd comes in.

**New: videos and pictures**
- TVs, posters, photos and full-screen videos are greyed out frame by frame while they show what
  your clothing levels block.
- About 5,300 pictures in the world, on clothes and tattoos, on phones, computers and cards are
  catalogued; only the picture itself is hidden.
- Words written inside pictures follow the text switches: all 95,700 pictures of the game were read
  for them, and the ones that look like posters or signs were also looked at by eye.
- Words written in videos follow the text switches too: only the word is covered, frame by frame.
- Cutscenes are covered only for the exact seconds that show what you blocked.
- Loading screens: only the blocked person is taken out of the art.
- Separate switches for hugs, kisses, sexual content and sexual hints (slogans, poses, captions,
  strip-club ads, emoji, foot pictures).

**New: speech and text**
- Five categories: strong profanity, mild language (including put-downs), slurs, sexual talk and
  sexual sounds. For each: off, mute, text, or both.
- Word-exact muting from the game's own speech, so the rest of the sentence stays clear. Speech that
  the game stores on more than one channel is muted on all of them.
- Curses in Spanish are covered. Innocent uses stay ("cigarette butt", "cock its leg").
- Text is censored with `****`: subtitles (when the game's subtitles are on), phone messages, e-mail,
  web pages and signs.

**Other**
- The menu opens with F1 (changeable in the menu; RB + D-pad Right on an Xbox pad).
- Pause or Ctrl + End covers the screen by hand.
- "Report a miss" in the menu notes the outfits checked in the last 90 seconds.
- One small log next to the DLL, `content-filter.log`, which never grows past about 1 MB.

## 1.3.0

First public testing release.
