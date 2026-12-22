"""tags.csv: what is written in each picture (exactly): words bits + hint"""
import json,csv,collections
from PIL import Image
O=json.load(open('hits3.json',encoding='utf8')); S=json.load(open('sel.json'))
R=lambda s:{int(x) for x in s.split()}
out=R('14 29 79 101 136 137 144 178 215 301 306 323 324 414 444 464 483 488 590 637 583')   # judged below by hand or false / part of an object's own paint
B={'strong':1,'slur':2,'mild':4,'sexual':8}
T={k:sum(B[x] for x in O[k]['hit']) for k in S if k not in out}
for k in R('14'): T[k]=1|8
for k in R('29 301'): T[k]=4
for k in R('306 137 323'): T[k]=8
HINT=R('''1 2 56 366 295 74 80 85 86 118 142 147 167 198 205 315 348 359 360 376 430 496 502 529 532 588 591 432 501 446 26 46 228 386 489 49 277 336 268 274 463 263 487
 87 183 511 14 18 20 44 127 163 507 126 175 207 284 473 556 563 262 595 279 309 442 462 278 393 391 420 503 564 28 47 216 246 41 176 150 164 260 255 249 250 258 217 239 241
 313 322 384 409 417 454 477 531 538 546 580 599 600 602 603 605 606 609 610 613 612 615 616 617 620 629 630 631 632 633 638 640 642 643 645 646 647 648 650 651 652 653 654 655 604 607
 62 68 221 254 448 471 513 541 398 283 199 219 33 121 21 330 404 412 523 635 210 457 39 70 169 184 303 548 562 259 447 7 278 78 291 293 71 264 482 570 589 187 217 433 543 97 194 319 320 499 500 154 579 61 104 152 318 419 480 553 586 36 11 202 77 174''')
E1={154:1|8,579:1|8,325:1,459:1,612:1,446:0,18:1}
for k,v in E1.items(): T[k]=T.get(k,0)|v
for k in HINT: T.setdefault(k,0)
for k in list(T):
    if k in HINT: T[k]|=16
    if T[k]==0: del T[k]
n=0; W=csv.writer(open('tags.csv','w',newline='',encoding='utf8')); W.writerow('pack index hash fmt words hint clear text'.split())
c=collections.Counter()
for k in sorted(T):
    o=O[k]
    if 'fmt' not in o: print('no fmt',k,o['t'][:50]); continue
    a=Image.open(o['p']); clear=0
    if a.mode=='RGBA': h=a.getchannel('A').histogram(); clear=sum(h[:16])/sum(h)
    W.writerow([o['ttpf'],o['i'],o['h'],hex(o['fmt']),T[k]&15,T[k]>>4,'%.3f'%clear,o['t'][:60]]); c[T[k]]+=1; n+=1
    o['clear']=clear
print(n,c); print('clear>=5%',[k for k in T if O[k].get('clear',0)>=.05])
