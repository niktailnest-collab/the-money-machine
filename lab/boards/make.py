import json,os,shutil,numpy as np,soundfile as sf
R='/home/claude/the-money-machine'; os.makedirs(R+'/assets/sfx/coins',exist_ok=True); SR=48000; g=np.random.default_rng(5)
def clink(n,dur,dens):  # our own sound: small hard discs landing on each other
    a=np.zeros(int(dur*SR)); 
    for i in range(n):
        t=dens(i/n)*dur*.9; f=g.uniform(1900,4300); k=int(.16*SR); x=np.arange(k)/SR; b=sum(np.sin(2*np.pi*f*r*x)*np.exp(-x*d)*w for r,d,w in((1,45,1),(1.52,70,.6),(2.31,95,.4)))+g.normal(0,.5,k)*np.exp(-x*420); j=int(t*SR); b=b[:len(a)-j]; a[j:j+len(b)]+=b*g.uniform(.25,1)
    return a/np.abs(a).max()*.8
sf.write(R+'/assets/sfx/coins/pour.wav',clink(170,3.2,lambda u:u**.8),SR); sf.write(R+'/assets/sfx/coins/few.wav',clink(5,.9,lambda u:u),SR); sf.write(R+'/assets/sfx/coins/fill.wav',clink(260,3.0,lambda u:u),SR)
T=json.load(open(R+'/modern/boards_base44.json'))['texts']
def work(n,clips,img=()):
    w=f'/tmp/w/L/{n}'; shutil.rmtree(w,ignore_errors=True); os.makedirs(w+'/clips'); os.makedirs(w+'/img')
    for x in('voice','music'): os.symlink('/tmp/w/h/'+x,w+'/'+x)
    for c in clips: shutil.copy(c,w+'/clips/'+os.path.basename(c))
    for i in img: shutil.copy('/tmp/w/h/img/'+i+'.png',w+'/img/')
    return w
base=dict(kit='modern/kit',lead=.3,tail=.85,texts={k:T[k] for k in('M04','M05')},theme=dict(accent='#ff6a13',second='#3d56e8'),lines=[['M04',0],['M05',.35]],score=[])
S='Source: Maor Shlomo on LinkedIn, via TechCrunch'
def save(n,b): json.dump(b,open(f'/tmp/w/L/{n}.json','w'),indent=1)
P='/tmp/w/l_three/out/out/'; C='/tmp/w/c/'; E='/tmp/w/e/'
AIN='AI-generated illustration'; ST='Stock footage'
if os.path.exists(P+'left.mp4'):
    work('B',[P+'pour.mp4',P+'serve.mp4',P+'left.mp4'])
    save('B',base|dict(title='B',tail=.55,music=[dict(file='low',t0=0,t1=None,db=-20)],sfx=[dict(f='coins/pour',at=.35,db=-15,len=3.2),dict(f='coins/few',at='M04:type',db=-20),dict(f='coins/few',at='M04:work',db=-20),dict(f='boom/6f38d44c',at='M05:189',db=-11,len=1.4),dict(f='click/69f154e0',at='M05:000|189+0.98',db=-14)],
     scenes=[dict(type='film',t0=0,clips=[dict(file='pour.mp4',dur=3.5,z1=1.0)]),dict(type='film',t0='M04:every#2-0.3',clips=[dict(file='serve.mp4',dur=5,z1=1.0)]),dict(type='film',t0='M05-0.2',clips=[dict(file='left.mp4',dur=9,z1=1.0)],src=[dict(s='1 token = $1,000. There are 189.',at='M05:left+0.3',out='M05:189-0.2'),dict(s='Profit, May 2025. '+S,at='M05:one')])]))
work('C',[C+f'c{i}.mp4' for i in(1,2,3,4)])
save('C',base|dict(title='C',music=[dict(file='lift',t0=0,t1=None,db=-21)],sfx=[dict(f='boom/6f38d44c',at='M05:189',db=-12,len=1.4)],
 scenes=[dict(type='film',t0=0,clips=[dict(file='c1.mp4',dur=3.4,tag=ST,z1=1.0)]),dict(type='film',t0='M04:every#2-0.35',clips=[dict(file='c2.mp4',dur=5,tag=ST,z1=1.0)]),dict(type='film',t0='M05-0.2',clips=[dict(file='c3.mp4',dur=4.1,tag=ST,z1=1.0),dict(file='c4.mp4',dur=4,tag='Stock footage: Austin, Texas',z1=1.0)],src=[dict(s='Profit, May 2025. '+S,at='M05:one')])]))
work('E',[E+f'{x}.mp4' for x in('windows','hall','bill','morning')])
save('E',base|dict(title='E',music=[dict(file='climb',t0=0,t1=None,db=-20)],sfx=[dict(f='coins/few',at='M04:pay',db=-20),dict(f='coins/few',at='M04:month',db=-20),dict(f='boom/6f38d44c',at='M05:189',db=-13,len=1.4)],
 scenes=[dict(type='film',t0=0,clips=[dict(file='windows.mp4',dur=3.4,tag=AIN,z1=1.0)]),dict(type='film',t0='M04:every#2-0.35',clips=[dict(file='hall.mp4',dur=4,tag=AIN,z1=1.0)],text=[dict(s='AI does|the work',x=700,y=70,size=120,c='#141b2d',css='width:520px;text-align:center;',at='M04:ai')]),
  dict(type='film',t0='M04:pays-0.3',clips=[dict(file='bill.mp4',dur=6,tag=AIN,z1=1.0)],text=[dict(s='He pays.',x=1010,y=90,size=150,at='M04:pays',out='M05-0.1'),dict(s='What\u2019s left|is the business.',x=1010,y=90,size=108,at='M05:whatever')]),
  dict(type='film',t0='M05:what#2-0.2',clips=[dict(file='morning.mp4',dur=5.4,tag=AIN,z1=1.0)],text=[dict(s='$189,000',x=222,y=70,size=200,c='#141b2d',at='M05:189'),dict(s='May 2025',x=232,y=268,size=88,c='#e25500',at='M05:one')],src=[dict(s=S,at='M05:one')])]))
work('D',[],['k_phone','k_coin','k_server','k_laptop','k_person','k_baker','k_mech','k_owner'])
O,N,W,K,B='#ff5a14','#141b2d','#ffffff','#f4efe4','#2b45f0'
coins=[dict(coin=c,x=x,y=y,c=W,at=f'M05:what#2+{.02+i*.07:.2f}',r=0) for i,(x,y,c) in enumerate([(90,90,150),(330,40,110),(560,120,130),(1290,60,120),(1530,110,160),(1740,40,110),(120,800,130),(860,905,130),(1370,870,150),(1640,800,140),(1010,930,110),(900,40,100)])]
save('D',base|dict(title='D',music=[dict(file='hype',t0=0,t1=None,db=-20)],sfx=[dict(f='click/69f154e0',at=x,db=-15) for x in(.1,.4,.7,'M04:type','M04:ai','M05:left')]+[dict(f='coins/few',at='M04:pay',db=-19),dict(f='coins/few',at='M04:pays',db=-17),dict(f='boom/6f38d44c',at='M05:189',db=-11,len=1.4)],
 scenes=[dict(type='collage',t0=0,bg=O,made='AI-made cut-outs',items=[dict(img='k_baker',x=960,y=130,w=345,**{'from':'up'},at=.02,r=-2),dict(img='k_person',x=1270,y=110,w=360,**{'from':'up'},at=.3,r=2),dict(img='k_mech',x=1570,y=130,w=350,**{'from':'up'},at=.6,r=-1),dict(s='Customers|pay',x=70,y=110,size=168,at='M04:customers',spin=-3),dict(s='every|month',x=70,y=560,size=168,c=W,at='M04:every',spin=3)]+[dict(coin=110,x=x,y=y,c=W,at=f'M04:pay+{a}',to=dict(x=dx,y=dy,dur=.5,at=f'M04:pay+{a+.25}'),z=20) for x,y,a,dx,dy in((1040,360,.2,-420,300),(1350,330,.35,-620,420),(1680,360,.5,-840,520))]),
  dict(type='collage',t0='M04:every#2-0.35',bg=B,made='AI-made cut-outs',items=[dict(img='k_phone',x=60,y=110,w=800,**{'from':'left'},at='M04:every#2-0.3',r=-4),dict(s='Build me a|booking page',x=372,y=400,size=50,c=W,at='M04:type',r=-4,spin=0,z=30),dict(s='Every|request',x=850,y=110,size=164,c=W,at='M04:type'),dict(img='k_server',x=1500,y=150,w=430,**{'from':'right'},at='M04:ai-0.1',r=3),dict(s='is work|for an AI',x=850,y=560,size=126,c='#ffd23c',at='M04:model')]),
  dict(type='collage',t0='M04:pays-0.3',bg=K,made='AI-made cut-outs',items=[dict(img='k_server',x=90,y=60,w=560,at='M04:pays-0.29',**{'in':.12},r=-2),dict(img='k_coin',x=760,y=60,w=1180,**{'from':'right'},at='M04:pays-0.25',r=0,to=dict(x=-230,dur=.5,at='M04:pays')),dict(s='He pays.',x=760,y=800,size=230,c=N,at='M04:pays')]),
  dict(type='collage',t0='M05-0.2',bg=N,made='AI-made cut-outs',items=[dict(img='k_laptop',x=880,y=300,w=1000,**{'from':'right'},at='M05-0.1',r=2),dict(s='What\u2019s|left over',x=70,y=150,size=210,c=W,at='M05:whatever'),dict(s='is the business',x=78,y=600,size=100,c=O,at='M05:over')]+[dict(coin=150,x=1130+i*8,y=560-i*34,c=O,at=f'M05:left+{.1*i:.1f}',**{'from':'down','in':.3},z=20+i,spin=0) for i in range(8)]),
  dict(type='collage',t0='M05:what#2-0.2',bg=O,made='AI-made cut-outs',items=coins+[dict(s='$189,000',x=95,y=325,size=400,c=N,at='M05:189',spin=-4),dict(s='May 2025. One month.',x=520,y=745,size=104,c=W,at='M05:one')],src=[dict(s=S,at='M05:one')])]))

# ---- the film: same script, each moment told by whatever tells it best
if os.path.exists(P+'count.mp4'):
    B0=json.load(open(R+'/modern/boards_base44.json')); w=work('M',[P+f'{x}.mp4' for x in('pour','serve','left','count','launch')]+['/tmp/w/h/clips/owner.mp4','/tmp/w/h/clips/desk.mp4','/tmp/w/h/clips/balcony.mp4',E+'bill.mp4',E+'windows.mp4',C+'c2.mp4'],['k_owner','k_phone','k_laptop','k_mega','k_desk','k_mech','k_coin','base44_typed','ct','tc'])
    press=[d for d in B0['scenes'] if d['type']=='press']; prompt=[d for d in B0['scenes'] if d['type']=='prompt'][0]; quote=[d for d in B0['scenes'] if d['type']=='quote'][0]; title=[d for d in B0['scenes'] if d['type']=='title'][0]
    AI='AI-generated scene'; card=lambda s,x,y,at,c=W,t=N: dict(s=s,x=x,y=y,size=62,c=t,at=at,spin=5,z=30,css=f'background:{c};padding:26px 34px 30px;border-radius:18px;box-shadow:9px 11px 0 rgba(10,12,20,.25);line-height:1.02;')
    sc=[prompt,
     dict(type='film',t0='M02-0.25',clips=[dict(file='owner.mp4',dur=2.6,ai=1,z0=1.0,z1=1.03)]),
     dict(type='collage',t0='M02:booking-0.1',bg='#1f8f6d',made='AI-made cut-out',items=[dict(img='k_owner',x=90,y=90,w=690,at='M02:booking-0.09',**{'in':.12},r=-1),card('Mon 7:00|Sunrise flow',900,110,'M02:booking'),card('Wed 18:30|Beginners',1360,300,'M02:system'),card('Booked',960,480,'M02:just',O,W),dict(s='Got one.',x=880,y=730,size=230,c=W,at='M02:get',spin=-3)]),
     dict(type='film',t0='M03-0.2',clips=[dict(file='desk.mp4',dur=5,ai=1,z1=1.0)]),
     press[0],
     dict(type='collage',t0='M03:ai-0.2',bg=B,made='AI-made cut-outs',items=[dict(img='k_desk',x=60,y=170,w=880,at='M03:ai-0.19',**{'in':.12},r=-1),dict(s='+ AI',x=690,y=60,size=150,c='#ffd23c',at='M03:helped'),dict(s='Code',x=1080,y=120,size=200,c=W,at='M03:code'),dict(img='k_laptop',x=1560,y=110,w=310,at='M03:code+0.1',r=6),dict(s='Marketing',x=1080,y=445,size=150,c=W,at='M03:marketing',spin=-5),dict(img='k_mega',x=1500,y=570,w=300,at='M03:marketing+0.15',r=-10),dict(s='Support',x=1080,y=790,size=190,c=W,at='M03:support',spin=4)]),
     dict(type='film',t0='M04-0.25',clips=[dict(file='windows.mp4',dur=2.05,from_=0.45,tag=AIN,z1=1.0),dict(file='pour.mp4',dur=3.5,z1=1.0)]),
     dict(type='film',t0='M04:every#2-0.2',clips=[dict(file='c2.mp4',dur=1.75,tag='Stock footage',z1=1.0),dict(file='serve.mp4',dur=5,from_=1.6,z1=1.0)]),
     dict(type='film',t0='M05-0.2',clips=[dict(file='left.mp4',dur=9,z1=1.0)],src=[dict(s='1 token = $1,000. There are 189.',at='M05:left+0.3',out='M05:189-0.2'),dict(s='Profit, May 2025. '+S,at='M05:one')]),
     press[1],
     dict(type='film',t0='M07-0.15',clips=[dict(file='count.mp4',dur=5,z1=1.0)],src=[dict(s='1 token = $1 million. Yearly recurring revenue, Wix filings (November: about $250M). First column: price paid.',at='M07:wix')]),
     dict(type='film',t0='M08-0.2',clips=[dict(file='bill.mp4',dur=3,tag=AIN,z1=1.0)]),
     dict(type='film',t0='M08:one-0.1',clips=[dict(file='launch.mp4',dur=3,z1=1.0)],src=[dict(s='First launch: about 15 users. Source: his interview with CEO Insider',at='M08:15|fifteen')]),
     dict(type='collage',t0='M08:money-0.12',bg=O,made='AI-made cut-outs',items=[dict(img='k_mega',x=120,y=190,w=800,at='M08:money-0.11',**{'in':.12},r=-6),dict(s='Ads',x=1060,y=170,size=300,c=N,at='M08:burned'),dict(s='No return',x=1010,y=580,size=170,c=W,at='M08:ads',spin=-6)]),
     dict(type='film',t0='M08:mornings-0.15',clips=[dict(file='balcony.mp4',dur=3,ai=1,z1=1.0)]),
     quote|dict(t0='M08:sure-0.1',at='M08:sure'),title]
    for d in sc:
        for c in d.get('clips',[]):
            if 'from_' in c: c['from']=c.pop('from_')
    save('M',B0|dict(score=[],title='M',tail=4.4,scenes=sc,music=[dict(file='lift',t0=0,t1='M04-0.2',db=-22),dict(file='low',t0='M04-0.5',t1='M06-0.2',db=-19),dict(file='hype',t0='M06-0.4',t1='M08-0.1',db=-22),dict(file='climb',t0='M08-0.5',t1=None,db=-21,fade=1.4)],
     sfx=[dict(f='keyboard/911f6234',at='M01:type-0.2',db=-20,len=1.9),dict(f='whoosh/bf5f3ccf',at='M01:builds|build-0.1',db=-17)]+[dict(f='click/69f154e0',at=x,db=-15) for x in('M02:booking','M02:system','M02:just','M03:code','M03:marketing','M03:support','M06:80|eighty','M08:burned','M08:ads')]+[dict(f='whoosh/26ab3948',at='M03:mar-0.25',db=-19),dict(f='coins/few',at='M04-0.1',db=-21),dict(f='coins/pour',at='M04:pay-0.3',db=-16,len=2.6),dict(f='coins/few',at='M04:type',db=-20),dict(f='boom/6f38d44c',at='M05:189',db=-11,len=1.4),dict(f='whoosh/cb134a30',at='M06-0.3',db=-17),dict(f='coins/fill',at='M07+0.1',db=-17,len=3),dict(f='boom/6f38d44c',at='M07:250',db=-12,len=1.2),dict(f='whoosh/bf5f3ccf',at='M08$+1.5',db=-17)]))
