# regen.sh : everything that follows from a change of garments/ways/worn/masks/regions.bin
SM=C:/NPC-Work/work/allsets; N="C:/NPC-Work/source/src"; CT="C:/NPC-Work/Mods/NPC-Audit/Catalog/tools"; F=C:/NPC-Work/tags/fix; . $SM/../ctx/env.sh
export WAYPASS_BIN="C:/NPC-Work/dress/waypass.bin"
exe() { ls -t $SM/src/target/release/build/content-filter/*/out/content_filter-*.exe | head -1; }
sim() { ( cd $SM; python prep.py; cd src; cargo test --release --offline -j8 --no-run 2>&1 | grep -E "^error" -A7 ); }
( cd $F; python -I v1.py | sed -n 2,3p | cut -c1-420 ) & sim
TREES="$(cygpath -m $SM/R2/trees.bin)" SHOWN="$N/shown.bin" "$(exe)" --ignored --nocapture --exact wears::npc::tailor::commit_tests::shown_table 2>&1 | grep "test result"
python -I "$CT/ready/occasion.py" "$N" $F | cut -c1-60; python -I "$CT/ways/expose.py" "$N" | tail -1; wait
bash $F/full.sh | awk '{n+=$3}END{print n,"outfits made"}'; ( cd $F; python -I ev.py full > full/ev.txt 2>&1 ) &
python -I "$CT/ready/mk_ready.py" "$N" $F | tail -1
cd "$N/.."; cargo test --release --offline -j8 2>&1 | grep -E "^error|^warning|test result|panicked" -A5 | head -20
sim; cd $SM; bash run_masks.sh R7 "$(tr -d ' \r\n' < ../ctx/masks.txt)"; python endstat.py R7 | grep -v "bad C" | cut -c1-170; wait
for i in 1 2; do SIM_DIR="$(cygpath -m "$PWD/R1")" "$(exe)" --ignored --nocapture decision_time 2>&1 | grep "mask"; done
grep judge $F/full/ev.txt | cut -c1-120
