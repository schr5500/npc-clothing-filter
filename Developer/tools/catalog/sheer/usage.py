"""usage.py SRC OUT : settings of garments from what the game really wears them with, by family (all its colours).
A setting is added when enough of the family'SH outfits say so; work trousers that civilians wear become street clothes."""
import sys; sys.path.insert(0,"."); A_=sys.argv[1:]; SRCG=A_[0]+'/garments.bin'
exec(open('inv.py').read().split("print('garments'")[0])
g0=bytearray(open(SRCG,'rb').read()); row={struct.unpack_from('<I',g0,o)[0]:bytes(g0[o:o+32]) for o in range(0,len(g0),32)}
BE,ST,PA,FO,WO,SP,SL,UN,COS=range(1,10); CN=['-','beach','street','party','formal','work','sport','sleep','underwear','costume']
cx={i:row[i][28]|row[i][29]<<8 for i in row}; mn={i:row[i][7] for i in row}; FKEY=lambda i:(row[i][4],fam(i))
NAME=lambda MM:'/'.join(CN[c] for c in range(1,10) if MM>>c&1)
OUTS=[]
for k,v in mem.items():
    its=[x[0] for x in v if x[0] in row and row[x[0]][5] not in(0,18) and cx[x[0]] and not(row[x[0]][6]&8 and not row[x[0]][5]==0 and row[x[0]][5] in(8,9) )]
    # beneath an overall or a boilersuit anything is worn: it says nothing about a setting
    FULL=[i for i in its if row[i][5] in(7,12,13,17)]
    if len(its)>1 and not any(row[i][5]==13 for i in its): OUTS.append(its)
def shares():
    NN=collections.Counter(); SH=collections.defaultdict(collections.Counter)
    for its in OUTS:
        for i in its:
            ff=FKEY(i); NN[ff]+=1; o=[j for j in its if j!=i]
            for c in range(1,10):
                if any(mn[j]==c for j in o): SH[ff][c]+=1
            # what nobody would call work clothes
            if any(not cx[j]>>WO&1 for j in o) : SH[ff]['civil']+=1
            if any(mn[j]==WO for j in o): SH[ff]['duty']+=1
    return NN,SH
FI=collections.defaultdict(list)
for i in row:
    if row[i][4] in(1,2) and cx[i]: FI[FKEY(i)].append(i)
LOGS=[]
def ADD(ff,c,why,main=False):
    CHG=[i for i in FI[ff] if not cx[i]>>c&1 or (main and mn[i]!=c)]
    for i in CHG:
        cx[i]|=1<<c
        if main: mn[i]=c
    if CHG: LOGS.append((ff,CN[c]+(' MAIN' if main else ''),why,len(CHG)))
NN,SH=shares()
for ff in list(FI):
    if '?' in ff[1] or NN[ff]<5: continue
    MM=collections.Counter(mn[i] for i in FI[ff]).most_common(1)[0][0]; RR=lambda c:SH[ff][c]/NN[ff]
    if MM in(ST,SP,FO,PA) and RR(WO)>=.5: ADD(ff,WO,'%d%% of %d with work clothes'%(100*RR(WO),NN[ff]))
    if MM in(ST,SP) and RR(SL)>=.3: ADD(ff,SL,'%d%% of %d with nightwear'%(100*RR(SL),NN[ff]))
    if MM==SP and RR(ST)+RR(PA)>=.5: ADD(ff,ST,'%d%% of %d with street clothes'%(100*(RR(ST)+RR(PA)),NN[ff]))
    if MM==SL and RR(BE)>=.3: ADD(ff,BE,'%d%% of %d with swimwear'%(100*RR(BE),NN[ff]))
NN,SH=shares()
for ff in list(FI):
    if '?' in ff[1] or NN[ff]<5: continue
    MM=collections.Counter(mn[i] for i in FI[ff]).most_common(1)[0][0]
    if MM==WO and SH[ff]['civil']/NN[ff]>=.5 and not re.search('scrubs|turnout|duty|uniform|hivis|lifevest|armor|apron',ff[1]): ADD(ff,ST,'%d%% of %d with civilian clothes'%(100*SH[ff]['civil']/NN[ff],NN[ff]),True)
for LL in LOGS: print(LL)
bad=0
for its in OUTS:
    c=1023
    for i in its:c&=cx[i]
    bad+=c==0
print('outfits',len(OUTS),'no common setting',bad)
for o in range(0,len(g0),32):
    i=struct.unpack_from('<I',g0,o)[0]
    if cx[i]: g0[o+7]=mn[i]; struct.pack_into('<H',g0,o+28,cx[i])
open(A_[1]+'/garments.bin','wb').write(g0)
if len(A_)>2:
    cc=collections.Counter()
    for its in OUTS:
        c=1023
        for i in its:c&=cx[i]
        if c==0:
            for a in its:
                for b in its:
                    if a<b and not cx[a]&cx[b]: cc[fam(a)+' ['+NAME(cx[a])+']',fam(b)+' ['+NAME(cx[b])+']',row[a][4]]+=1
    for k,v in cc.most_common(28): print(v,*k)
