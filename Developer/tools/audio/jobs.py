"""Write job manifests: src(A=audio.rpf,S=story000),awc_off,idx,samples."""
import csv
D = r'C:\NPC-Work\stage2\audio' + '\\'
def w(name, rows):
    rows.sort(key=lambda r: (r[0], r[1], r[2]))
    with open(D + 'asr\\jobs_%s.csv' % name, 'w', newline='') as f:
        c = csv.writer(f)
        for r in rows: c.writerow([r[0], '%x' % r[1], r[2], r[3]])
    print(name, len(rows), round(sum(r[3] for r in rows) / 48000 / 3600, 1), 'h')
amb, conv, story = [], [], []
for s in csv.DictReader(open(D + 'scan_streams.csv')):
    t = s['types'].split('|'); n = int(s['samples'])
    if n <= 0 or s['codec'] != '11' or s['chan'] != '1': continue
    r = ('A', int(s['awc_off'], 16), int(s['idx']), n)
    if '5c' in t: amb.append(r)
    elif 'b2' in t and '48' not in t: conv.append(r)
for s in csv.DictReader(open(D + 'scan_story_streams.csv')):
    t = s['types'].split('|'); n = int(s['samples'])
    if n <= 0 or s['codec'] != '11' or s['chan'] != '1' or '48' in t: continue
    if '5c' in t or s['archive'].endswith('#726'):
        story.append(('S', int(s['awc_off'], 16), int(s['idx']), n))
w('ambient', amb); w('conv', conv); w('story', story)
