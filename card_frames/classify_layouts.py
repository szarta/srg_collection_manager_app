import yaml,os,json
import numpy as np
from PIL import Image
from multiprocessing import Pool
R=os.path.expanduser(os.environ.get('GET_DICED_DIR','~/data/srg_card_search_website'))+'/cards/'; F=os.path.dirname(os.path.abspath(__file__))+'/'
S=(190,278) # printed area 761x1111 /4
WIN={'A':(38,198,715,603),'B':(19,154,734,632),'C':(19,143,738,682)}  # in printed-area px
FRS={};MS={}
_b=Image.open(F+'art_border.webp').convert('RGBA').crop((73,237,750,642))
for k in ('Strike','Grapple','Submission'):
    base=Image.open(F+f'frame_{k.lower()}.webp').convert('RGBA').crop((35,39,796,1150))
    for w,(x0,y0,x1,y1) in WIN.items():
        c=Image.new('RGBA',(761,1111),(90,90,90,255)); c.alpha_composite(base); c.paste((90,90,90,255),(x0,y0,x1,y1)); c.alpha_composite(_b.resize((x1-x0,y1-y0)),(x0,y0))
        FRS[k,w]=np.array(c.convert('L').resize(S,Image.BOX)).astype(float)
for w,(x0,y0,x1,y1) in WIN.items():
    m=np.ones((S[1],S[0]),bool)
    for a,b,c,d in ((x0+28,y0+28,x1-28,y1-28),(5,51,761,131),(85,716,680,961),(625,651,755,761),(0,1001,761,1111)): m[b//4:d//4,a//4:c//4]=False
    MS[w]=m
def cc(a,b,M):
    a=a[M];b=b[M];a=a-a.mean();b=b-b.mean(); return float((a*b).sum()/np.sqrt((a*a).sum()*(b*b).sum()+1e-9))
def one(c):
    u=c['db_uuid']; p=f'{R}images/fullsize/{u[:2]}/{u}.webp'
    if not os.path.exists(p): return (u,None)
    im=Image.open(p).convert('RGB'); W,H=im.size; g=np.array(im).astype(int).max(2); L=im.convert('L'); k=c['atk_type']
    if (k,'A') not in FRS: return (u,None)
    boxes=[(0,0,W,H),(W*35/828,H*39/1185,W*796/828,H*1150/1185)]
    for t in (40,60):
        cs=np.where(g[int(H*.62):int(H*.95)].mean(0)>t)[0]; rs=np.where(g[:,int(W*.25):int(W*.7)].mean(1)>t)[0]
        if len(cs)>W*.5 and len(rs)>H*.5: boxes.append((cs.min(),rs.min(),cs.max()+1,rs.max()+1))
    res={}
    for w in WIN:
        f=FRS[k,w]; m=MS[w]
        def sc(b): return cc(np.array(L.resize(S,Image.BILINEAR,box=tuple(float(v) for v in (max(0,b[0]),max(0,b[1]),min(W,b[2]),min(H,b[3]))))).astype(float),f,m)
        best=max((sc(b),b) for b in boxes)
        for step in (.02,.01,.005):
            for _ in range(4):
                s0=best[0]
                for i in range(4):
                    for sg in (-1,1):
                        b=list(best[1]); b[i]+=sg*step*(W if i%2==0 else H)
                        if b[2]-b[0]>W*.5 and b[3]-b[1]>H*.5: best=max(best,(sc(b),tuple(b)))
                if best[0]==s0: break
        res[w]=best
    w=max(res,key=lambda q:res[q][0]); return (u,[w,res[w][0],[float(v) for v in res[w][1]],{q:round(res[q][0],3) for q in res}])
if __name__=='__main__':
    import collections
    d=[c for c in yaml.safe_load(open(R+'cards.yaml')) if c['card_type']=='MainDeckCard']
    with Pool() as p: r=dict(p.imap_unordered(one,d,20))
    json.dump(r,open('scores3.json','w'))
    for po in ('Lead','Followup','Finish'):
        for w in 'ABC':
            n=[r[c['db_uuid']][1] for c in d if c['play_order']==po and r[c['db_uuid']] and r[c['db_uuid']][0]==w]
            print(po,w,len(n),np.histogram(n,np.arange(-.3,1.01,.1).round(1))[0])
        print(po,'no image',sum(1 for c in d if c['play_order']==po and not r[c['db_uuid']]))
