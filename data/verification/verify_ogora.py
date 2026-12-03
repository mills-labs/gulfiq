import csv, glob, os, json, collections, sys
D='/Users/john/Documents/_oilview/data/extracted/ogora/'
files=sorted(glob.glob(D+'*.txt'))
yr=collections.defaultdict(lambda:[0,0,0,0])  # rows, oil, gas, water by production_date year
apis=collections.defaultdict(set)
filemonths=collections.defaultdict(lambda:collections.Counter())
filerows=collections.Counter()
malformed=[]; badnum=[]; baddate=[]
lease_month_oil=collections.defaultdict(int)  # (lease,yyyymm)
lease_month_gas=collections.defaultdict(int)
api_month=collections.defaultdict(lambda:[0,0])  # (api,yyyymm)
total=0
for f in files:
    name=os.path.basename(f)
    with open(f,newline='',encoding='latin-1') as fh:
        r=csv.reader(fh)
        for i,row in enumerate(r,1):
            total+=1; filerows[name]+=1
            if len(row)!=19:
                malformed.append((name,i,len(row),row[:3])); continue
            pd=row[2]
            try:
                oil=int(row[5]); gas=int(row[6]); wat=int(row[7])
            except ValueError:
                badnum.append((name,i,row[5:8])); continue
            if len(pd)!=6 or not pd.isdigit():
                baddate.append((name,i,pd)); continue
            y=int(pd[:4])
            a=yr[y]; a[0]+=1;a[1]+=oil;a[2]+=gas;a[3]+=wat
            apis[y].add(row[8])
            filemonths[name][pd]+=1
            k=(row[0].strip(),pd)
            lease_month_oil[k]+=oil; lease_month_gas[k]+=gas
            if y==2025:
                x=api_month[(row[8],pd)]; x[0]+=oil;x[1]+=gas
out={'total_rows':total,'filerows':filerows,'malformed':malformed[:50],'n_malformed':len(malformed),
 'badnum':badnum[:50],'n_badnum':len(badnum),'baddate':baddate[:50],'n_baddate':len(baddate),
 'year':{y:[v[0],v[1],v[2],v[3],len(apis[y])] for y,v in sorted(yr.items())},
 'filemonths':{n:dict(sorted(c.items())) for n,c in filemonths.items()},
 'lm_oil':{f'{k[0]}|{k[1]}':v for k,v in lease_month_oil.items()},
 'lm_gas':{f'{k[0]}|{k[1]}':v for k,v in lease_month_gas.items()},
 'api_month':{f'{k[0]}|{k[1]}':v for k,v in api_month.items()}}
json.dump(out,open('ogora_own.json','w'))
print(total,len(malformed),len(badnum),len(baddate))
