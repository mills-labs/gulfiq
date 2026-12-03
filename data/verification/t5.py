import json,collections
o=json.load(open('ogora_own.json'))
t=collections.Counter()
for k,v in o['api_month'].items():
    a,pd=k.split('|'); t[a]+=v[0]
top=t.most_common(3); print(top)
for a,_ in top:
    for m in range(1,13):
        print(a,202500+m,o['api_month'].get(f'{a}|{202500+m}'))
# 2010 gap
g=collections.Counter()
for k,v in o['lm_oil'].items():
    l,pd=k.split('|')
    if pd.startswith('2010'): g[l]+=v
json.dump(g,open('lease2010_ogora.json','w'))
