import re,json,collections,duckdb
o=json.load(open('ogora_own.json'))
rows=[];unparsed=[]
pat=re.compile(r'^(2025\d\d)\s+(\S+)\s+(\S+)\s+(\S+)\s+(.*)$')
for ln in open('pdf/out.txt',encoding='utf-8',errors='replace'):
    if not re.match(r'^2025(0[1-9]|1[0-2])\s',ln): continue
    t=ln.split()
    if len(t)<14: unparsed.append(ln.rstrip()); continue
    try:
        status=t[-1]; inj=int(t[-2]); wat=int(t[-3]); gas=int(t[-4]); oil=int(t[-5]); days=int(t[-6])
    except ValueError: unparsed.append(ln.rstrip()); continue
    api=t[-9]
    if not re.fullmatch(r'\d{12}',api): unparsed.append(ln.rstrip()); continue
    rows.append((t[0],api,oil,gas,wat,inj,days,status))
print('pdf data rows',len(rows),'unparsed',len(unparsed),unparsed[:5])
print('pdf sums oil,gas,water',sum(r[2] for r in rows),sum(r[3] for r in rows),sum(r[4] for r in rows))
print('own 2025 csv',o['year']['2025'])
am=collections.defaultdict(lambda:[0,0])
for r in rows: am[f'{r[1]}|{r[0]}'][0]+=r[2]; am[f'{r[1]}|{r[0]}'][1]+=r[3]
diff=[(k,am.get(k),o['api_month'].get(k)) for k in set(am)|set(o['api_month']) if am.get(k)!=o['api_month'].get(k)]
print('api-month keys pdf/csv',len(am),len(o['api_month']),'differences',len(diff),diff[:10])
con=duckdb.connect('/Users/john/Documents/_oilview/data/oilview.duckdb',read_only=True)
top=['608174144500','608114075100','608174104600']
for a in top:
    for m in (1,6,12):
        pd=202500+m
        db=con.execute('select sum(oil_bbl),sum(gas_mcf) from production where api12=? and prod_yyyymm=?',[a,pd]).fetchone()
        print(a,pd,'pdf',am.get(f'{a}|{pd}'),'db',db)
print('--- diff characterization')
both=[d for d in diff if d[1] is not None and d[2] is not None]
onlycsv=[d for d in diff if d[1] is None]; onlypdf=[d for d in diff if d[2] is None]
print('both present but differ',len(both),both[:5])
print('csv only',len(onlycsv),'of which nonzero oil/gas',sum(1 for d in onlycsv if d[2]!=[0,0]),[d for d in onlycsv if d[2]!=[0,0]][:5])
print('pdf only',len(onlypdf),onlypdf[:5])
