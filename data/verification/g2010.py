import csv,json,duckdb
g=json.load(open('lease2010_ogora.json'))
con=duckdb.connect('/Users/john/Documents/_oilview/data/oilview.duckdb',read_only=True)
d={r[0]:r[1] for r in con.execute("select lease_number,sum(oil_bbl+condensate_bbl) from lease_production where prod_year=2010 group by 1").fetchall()}
diffs=sorted(((g.get(l,0)-d.get(l,0),l,g.get(l,0),d.get(l)) for l in set(g)|set(d)),key=lambda x:-abs(x[0]))[:6]
print(diffs)
print('total pos diff',sum(x for x,*_ in ((g.get(l,0)-d.get(l,0),) for l in set(g)|set(d)) if x>0))
print(con.execute("select prod_year,count(*) filter (prod_interval_code='X01'),sum(oil_bbl) filter (prod_interval_code='X01') from production where prod_year in (1996,2005,2010,2015,2020,2024,2025,2026) group by 1 order by 1").fetchall())
