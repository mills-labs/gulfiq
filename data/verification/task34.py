import csv, json, collections, duckdb
o=json.load(open('ogora_own.json'))
P='/Users/john/Documents/_oilview/data/extracted/lookup/ProductionRawData/mv_productiondata.txt'
# own pass over lease file
n=0; blank=0; bad=[]; yr=collections.defaultdict(lambda:[0,0,0,0,0]); lm={}
raw_lines=0
with open(P,'rb') as f: raw=f.read()
raw_lines=raw.count(b'\n')
print('raw newline count',raw_lines,'ends with newline',raw.endswith(b'\n'),'CR count',raw.count(b'\r'))
with open(P,newline='',encoding='latin-1') as fh:
    r=csv.reader(fh); hdr=next(r); print(hdr)
    for i,row in enumerate(r,2):
        if not row: blank+=1; continue
        if len(row)!=10: bad.append((i,len(row),row)); continue
        n+=1
        try:
            m=int(row[1]);y=int(row[2]);oil,gwg,cond,owg,wtr=[int(row[k]) for k in (3,4,5,6,7)]
        except ValueError: bad.append((i,'nonnum',row)); continue
        a=yr[y];a[0]+=oil;a[1]+=cond;a[2]+=gwg;a[3]+=owg;a[4]+=wtr
        lm[(row[0].strip(),y*100+m)]=lm.get((row[0].strip(),y*100+m),0)+oil+cond
print('data rows (csv, excluding header)',n,'blank',blank,'bad',len(bad),bad[:5])
con=duckdb.connect('/Users/john/Documents/_oilview/data/oilview.duckdb',read_only=True)
print('db lease_production',con.execute('select count(*) from lease_production').fetchone())
print('db distinct (lease,y,m)',con.execute('select count(*) from (select distinct lease_number,prod_year,prod_month from lease_production)').fetchone())
print('own distinct (lease,yyyymm)',len(lm))
dbsum=con.execute('select sum(oil_bbl),sum(condensate_bbl),sum(gas_well_gas_mcf),sum(oil_well_gas_mcf),sum(water_bbl),count(oil_bbl),count(*) from lease_production').fetchone()
own=[sum(v[i] for v in yr.values()) for i in range(5)]
print('own sums oil,cond,gwg,owg,wtr',own,'db',dbsum)
# per-year lease comparison with db
dby={r[0]:r[1:] for r in con.execute('select prod_year,sum(oil_bbl),sum(condensate_bbl),sum(gas_well_gas_mcf),sum(oil_well_gas_mcf),sum(water_bbl) from lease_production group by 1').fetchall()}
mis=[y for y in yr if [int(x) for x in dby[y]]!=yr[y]]
print('lease per-year mismatches vs db:',mis, 'years only in db', set(dby)-set(yr))
# task 3 table
oy=o['year']
print('\nyear | ogora_oil | lease_oil+cond | pct diff (ogora-lease)/lease | ogora_gas | lease_gwg+owg | pct')
rows=[]
for y in range(1996,2026):
    og=oy[str(y)]; lo=yr[y][0]+yr[y][1]; lg=yr[y][2]+yr[y][3]
    rows.append((y,og[1],lo,100*(og[1]-lo)/lo,og[2],lg,100*(og[2]-lg)/lg))
    print('| %d | %d | %d | %+.2f%% | %d | %d | %+.2f%% |'%rows[-1])
json.dump(rows,open('task3_table.json','w'))
# top 5 leases 2024
tot=collections.Counter()
for k,v in o['lm_oil'].items():
    l,pd=k.split('|')
    if pd.startswith('2024'): tot[l]+=v
top=tot.most_common(5); print('\ntop5',top)
for l,_ in top:
    print('\nlease',l)
    for m in range(1,13):
        pd=202400+m; a=o['lm_oil'].get(f'{l}|{pd}',0); b=lm.get((l,pd))
        bo=con.execute('select oil_bbl,condensate_bbl from lease_production where lease_number=? and prod_year=2024 and prod_month=?',[l,m]).fetchall()
        print(pd,'ogora_oil',a,'lease_oil+cond',b,'diff',None if b is None else a-b,'db',bo, 'gas ogora',o['lm_gas'].get(f'{l}|{pd}'))
    print('2024 total ogora',tot[l],'lease',sum(lm.get((l,202400+m),0) for m in range(1,13)))
