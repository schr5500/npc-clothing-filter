cd C:/NPC-Work/work/tags/fix
go(){ mkdir -p $1; rm -f $1/ready_*.pkl; export SUB=$1/ LAMB=$2 WZ=$3 MCP=$4 EVERY=16; for p in 0 1 2; do nice -n 15 python -I comp.py $p 3 90 > $1/log$p.txt 2>&1 & done; }
nice -n 15 python -I jud.py > jud.log 2>&1 &
go v1 .5 1 .35; go v2 1 .6 .7; go v3 1.5 .5 .7; go v4 1 1 .7; wait
tail -qn1 v?/log?.txt; head -2 jud.log
for v in v1 v2 v3 v4; do nice -n 15 python -I ev.py $v > $v/ev.txt 2>&1 & done; wait; cat v?/ev.txt
