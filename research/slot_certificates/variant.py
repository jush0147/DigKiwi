import json,sys
def root(code,h):
    i=int(code[0])
    v=8|((3+3072)<<(i+10*int(i in (2,3))))
    return dict(id=h+code,holes=h,pile=[8,0,0,0,0],tape=code[1]+'O'+code[2:],q='IJLOSTZ',
                remaining=49,actual=[(v>>(10*j))&1023 for j in range(9)],carry=code[1])
if __name__=='__main__':
    for line in sys.stdin:
        code,h,*rest=line.split()
        print(json.dumps(root(code,h),separators=(',',':')))
