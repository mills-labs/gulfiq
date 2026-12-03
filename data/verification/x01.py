import csv,collections
n=0;c=collections.Counter();s=[0,0,0,0]
tot_oil=0
for row in csv.reader(open('../extracted/ogora/ogora2025delimit.txt',newline='',encoding='latin-1')):
    k=row[15]
    c[k=='X01']+=1
    if k=='X01':
        s[0]+=int(row[5]);s[1]+=int(row[6]);s[2]+=int(row[7]);s[3]+=int(row[14])
print(c,'X01 sums oil,gas,water,inj',s)
