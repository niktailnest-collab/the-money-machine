"""Every picture in every mode, wide and tall, drawn from the vocabulary's own examples and looked over (needs Chrome).
python reel/try_all.py [#colour ground texture motif]   ->  ends with an error if anything is cut off, overlaps, is too small or can't be read. Run it after changing a scene."""
import asyncio, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from reel import direct as X, render as Rr
P=dict(world=X.world(*((sys.argv[1:] + ['#ff5b1f', 'warm', 'dots', 'handles'])[:4]))); al=0
for tall in (0,1):
    S=[];t=0
    for k,v in X.VOC.items():
        if k in('page','clip'): continue
        for m in X.MODES:
            a=json.loads(json.dumps(v['ex']))
            def cl(o):
                for q in list(o):
                    if q in X.CUES: o.pop(q)
            cl(a); [cl(x) for x in a.get('items',[]) if isinstance(x,dict)]
            S.append(dict(line=f'{k}-{m}',do=k,a=a,mode=m,enter='cut',t0=t,t1=t+5.,words=[])); t+=5
    F=dict(size=[1080,1920] if tall else [1920,1080],fps=30,total=t,world=P['world'],shots=S,notes=[],captions=[])
    async def go():
        from playwright.async_api import async_playwright
        async with async_playwright() as pw:
            b,pg=await Rr.stage(pw,F); r=[await pg.evaluate('i=>R.inspect(i)',i) for i in range(len(S))]; e=await pg.evaluate('R.errors'); await b.close(); return r,e
    r,e=asyncio.run(go()); print('tall' if tall else 'wide',len(S),'errors',e)
    for x in r:
        if x['bad']: al+=1; print('  ',x['line'],x['bad'][:4])
    al+=len(e)
sys.exit(1 if al else 0)
