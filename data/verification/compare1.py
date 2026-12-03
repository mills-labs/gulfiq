import json, duckdb
o=json.load(open('ogora_own.json'))
con=duckdb.connect('/Users/john/Documents/_oilview/data/oilview.duckdb',read_only=True)
db={r[0]:r[1:] for r in con.execute("SELECT prod_year,count(*),sum(oil_bbl),sum(gas_mcf),sum(water_bbl),count(distinct api12) FROM production GROUP BY prod_year").fetchall()}
print('db total rows',con.execute("select count(*) from production").fetchone())
print('year | rows own/db | oil own/db | gas | water | api | match')
allm=True
for y,v in o['year'].items():
    d=db.get(int(y))
    m = d is not None and [int(x) for x in d]==v
    allm&=m
    print(y,v,[int(x) for x in d] if d else None,'MATCH' if m else 'DIFF')
print('years only in db:',set(db)-{int(y) for y in o['year']})
print('ALL MATCH',allm)
# task 2
print('--- task2')
for n,c in o['filemonths'].items():
    ym=sorted(c); yrs=sorted({m[:4] for m in ym})
    print(n,ym[0],ym[-1],len(ym),'months; years',yrs, 'rows',sum(c.values()))
# DB internal consistency
print(con.execute("select count(*) from production where prod_yyyymm//100<>prod_year or prod_yyyymm%100<>prod_month").fetchone())
print(con.execute("select count(*) from production where source_file not like 'ogora'||prod_year||'delimit.txt'").fetchone())
print(con.execute("select source_file,min(prod_yyyymm),max(prod_yyyymm),count(*) from production where source_file='ogoradelimit.txt' group by 1").fetchall())
print(con.execute("select prod_year,min(prod_month),max(prod_month),count(distinct prod_month) from production where prod_year>=2024 group by 1 order by 1").fetchall())
