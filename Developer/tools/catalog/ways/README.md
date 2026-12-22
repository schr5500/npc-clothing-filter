# Order of the garment tables

1. `context/all.sh` : garments.bin with settings, seeds.bin
2. `sheer/build_sheer.py SRC OUT` : see-through garments and slits
3. `sheer/usage.py SRC OUT` : settings from what the game really wears a garment with
4. `ways/build_ways.py SRC OUT` : how a garment is worn (open, tied, sleeves), known corrections, ways.bin, masks/exposure/outfits.bin
   - `input/` = the tables after step 3 (2026-12-21)
   - `ways_seen.txt` = ways judged from photos, `seen_opaque.txt` = garments wrongly marked see-through
5. `ways/build_people.py OUT` : who wears what sort of clothes (people.bin, family in garments.bin); `folk.py` = who resembles whom, tested on hidden looks
6. `context` seeds (seeds3.py), then `allsets` (simulation + independent checker, looks garments up by item AND way)

Proof by photo: `atlas.py` / `statephoto.py` (Stress\WearLab, `hold 3010ea 7018e0 8fa9b0` keeps the filter loosened in memory:
the mod reads its settings file again every second), notes by a judge who does not see the table, then `blindcmp.py`.
`sure.py` : every bra, briefs and swimsuit pair must be blocked. `yoke.py` : shirts measured without a collar.

seen_holes.txt: nets, tears and gaps seen in the game that the model shape does not have (read by build_ways.py, which also sets the stomach limit).

Checks of the choice: `lev.py` (closest allowed level), `fit.py` (does it belong to the person, how varied), `mods.py` (models, not colours), `samp.py` (examples to read).
