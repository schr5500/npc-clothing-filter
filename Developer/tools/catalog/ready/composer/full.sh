cd C:/NPC-Work/work/tags/fix; mkdir -p full; rm -f full/*.pkl
export SUB=full/ LAMB=1.5 WZ=.5 MCP=.7 EVERY=1; for p in $(seq 0 9); do nice -n 15 python -I comp.py $p 10 900 > full/log$p.txt 2>&1 & done; wait; tail -qn1 full/log?.txt
