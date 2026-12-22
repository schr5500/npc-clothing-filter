src=open('modway.py',encoding='utf-8').read().replace("c['pairs']+=1;","c['pairs']+=1; (a&m) and (ex.append((s,m,a&m,new,al,[(hex(i),GT.get(i,{}).get('role')) for i in new])),c.update([('fell' if not al else 'stayed',OT[s]['world'],len(gone))]));")
exec(compile(src,'modway','exec'))
print(c.most_common(12)); 
for e in ex[::max(1,len(ex)//8)]: print('%08x'%e[0],hex(e[2]),e[4],e[5],OT[e[0]]['wearer'],OT[e[0]]['structure'])
