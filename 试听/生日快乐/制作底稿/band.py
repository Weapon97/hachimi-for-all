from vocal import *
from functools import lru_cache

def bus(): return np.zeros((length,2))
def add(tr,y,b,vol,pan=0,offset=0):
    i=ix(beat*b+offset)
    lo=max(i,0); hi=min(i+len(y),len(tr))
    z=y[lo-i:hi-i]
    if hi<=lo:return
    if y.ndim==1:
        tr[lo:hi,0]+=z*vol*(1-pan)**.5
        tr[lo:hi,1]+=z*vol*(1+pan)**.5
    else: tr[lo:hi]+=z*vol
def time(d): return np.arange(ix(d))/sr
def sin(ph): return np.sin(2*pi*ph)
def room(x,decay,pre,lo,hi,seed):
    rng=np.random.default_rng(seed)
    t=time(decay)
    conv=bus()
    for i in range(2):
        r=rng.normal(size=len(t))*np.exp(-6.1*t/decay)*smooth((t-pre)/.02)
        for k,j in enumerate([.012,.0191,.027,.0365,.0501,.0713,.0922]):
            r[ix(pre+j+rng.uniform(0,.004))]+=rng.uniform(-1,1)*23*np.exp(-4.7*j/decay)
        r/=np.linalg.norm(r)
        conv[:,i]=signal.oaconvolve(.73*x[:,i]+.27*x[:,1-i],r)[:len(x)]
    return filt(conv,(lo,hi),'bandpass')
def echoes(x,taps,lo=280,hi=6600):
    y=bus()
    h=filt(x,(lo,hi),'bandpass')
    for d,g,pan in taps:
        shift=ix(d*beat)
        y[shift:]+=h[:-shift,::-1]*g*np.array([1-pan,1+pan])
    return y
@lru_cache(None)
def synth(inst,m,d):
    dur=d*beat; f=hz(m)
    if inst=='bell':
        t=time(dur+1.22)
        y=sin(f*t+.019*np.exp(-t*32)*sin(3*f*t))*np.exp(-4*t)
        y+=.28*sin(2.003*f*t)*np.exp(-7*t)+.21*sin(3.986*f*t)*np.exp(-10*t)
        y+=.109*sin(f*t*5.453)*np.exp(-19*t)+.046*sin(f*t*7.041)*np.exp(-31*t)
        y*=smooth(t/.003)*np.exp(-np.maximum(0,t-dur)*4)
    if inst=='mallet':
        t=time(dur+.28)
        y=(sin(f*t+.054*np.exp(-t*12)*sin(3.01*f*t))+.21*sin(f*2.003*t)*np.exp(-7*t)+.14*sin(f*3.96*t)*np.exp(-35*t))
        y*=smooth(t/.0025)*np.exp(-5.2*t-19*np.maximum(0,t-dur))
    if inst=='ep':
        t=time(dur+.31)
        y=sin(f*t+(.024+.15*np.exp(-13*t))*sin(1.0*f*t))+.12*sin(f*2.001*t+.11*sin(f*.998*t))
        y+=.15*sin(f*t*1.0036)+.085*sin(f*2.98*t)*np.exp(-6*t)+.075*sin(6.998*f*t)*np.exp(-25*t)
        y*=smooth(t/.006)*(.82*np.exp(-3.5*t)+.14*np.exp(-.7*t))*np.exp(-14*np.maximum(0,t-dur))
    if inst=='pluck':
        t=time(dur+.21)
        y=.78*sin(f*t+.026*sin(f*t*2))+.31*sin(f*t*1.004)
        for i in range(2,10):y+=(-1)**(i-1)*1.18/i*sin(f*t*i+.0006*i*i)*np.exp(-(4+1.9*i)*t)
        y*=smooth(t/.004)*np.exp(-6.7*t-24*np.maximum(0,t-dur))
    if inst=='pad':
        t=time(dur+.32)
        ph=f*t+.028*sin(3*t)
        y=np.zeros_like(t)
        for det in [-.007,0,.007]:
            for i in range(1,7):
                y+=.42*sin(ph*i*(1+det)+.24*i+.14*m)/i**1.55
        y*=smooth(t/.13)*(1-smooth((t-dur)/.32))
    if inst=='bass':
        t=time(dur+.095)
        ph=f*(t-.00075*np.exp(-37*t))
        y=sin(ph+.05*np.exp(-12*t)*sin(2*ph))+.48*sin(2*ph-.07)+.23*sin(3*ph)*np.exp(-4*t)+.16*sin(4*ph)*np.exp(-8*t)+.16*sin(6*ph)*np.exp(-23*t)
        y=np.tanh(y*1.28)*(.64+.45*np.exp(-5*t))*smooth(t/.005)*(1-smooth((t-dur)/.074))
    return y
def play(tr,ins,m,b,d,level,pan=0,rush=0):
    add(tr,synth(ins,m,d),b,level,pan,rush)

def percussions():
    rng=np.random.default_rng(3423)
    def noise(t,a,b):
        z=filt(rng.standard_normal(len(t)),[a,b],'bandpass')
        return z/rms(z)
    t=time(.498)
    ph=52*t-1.80*np.exp(-55*t)-.19*np.exp(-400*t)
    kick=(np.tanh(1.8*(sin(ph)+.245*sin(ph*2)*np.exp(-23*t)))+.18*noise(t,1700,9000)*np.exp(-440*t))
    kick*=smooth(t/.0013)*np.exp(-9.2*t)*(1-smooth((t-.38)/.115))
    t=time(.388)
    sn=.40*sin(193*t-.95*np.exp(-65*t))*np.exp(-23*t)+.22*sin(334*t)*np.exp(-26*t)
    sn+=.42*noise(t,990,9900)*np.exp(-21*t)
    for p in [0,.011,.0228]:
        sn+=.36*noise(t,1150,6500)*smooth((t-p)/.002)*np.exp(-62*np.maximum(0,t-p))
    sn*=smooth(t/.002)
    t=time(.29)
    click=.52*sin(622*t-.1*np.exp(-110*t))*np.exp(-55*t)+.71*noise(t,1240,9300)*np.exp(-47*t)
    click+=(.32*noise(t,2450,8250)+.35*sin(770*t))*np.exp(-45*np.maximum(t-.012,0))*smooth((t-.012)/.0009)
    t=time(.45)
    hat=noise(t,6900,15000)
    for f in [3221,4786,5293,6801,7687]:hat+=.14*sin(f*t)
    hat*=smooth(t/.002)
    hato=hat*np.exp(-13*t)
    hat=hat*np.exp(-49*t)
    sh=noise(t,5700,12200)*np.exp(-36*t)*smooth(t/.022)
    t=time(1.56)
    cym=noise(t,6100,14900)*smooth(t/.003)*np.exp(-3.5*t)
    up=noise(t,1250,9500)*smooth(t/1.52)**4*(1-smooth((t-1.39)/.16))
    return dict(k=kick,s=sn,c=click,h=hat,o=hato,r=sh,cy=cym,up=up)
P=[[64,64,66,64,69,68],[64,64,66,64,71,69],[64,64,76,73,69,68,66],[74,74,73,69,71,69]]
pos=[0,2/3,1,2,3,4,5]
def band():
    drums=bus();keys=bus();lo=bus();high=bus();air=bus()
    samples=percussions()
    def hit(s,b,v,pan=0,off=0):add(drums,samples[s],b,v,pan,off)
    def chord(ins,ns,b,d,v,side=0,strum=.010,tr=keys):
        for j,n in enumerate(ns):
            play(tr,ins,n,b,d,v,side+(j-(len(ns)-1)/2)*.12,strum*j)
    A=[57,61,64,71]; E7=[56,62,64,71]; D=[57,62,66,73]; A7=[55,61,64,69]
    # clockwork spring / pickup
    chord('ep',[52,59,62,69],0,1.78,.059,-.10,.018)
    for j,m in enumerate([76,81,85,88,95,93]):
        play(high,'bell',m,.02+j*.213,.38,.066-.003*j,-.45+j*.165)
    for j,m in enumerate([64,68,71]):play(keys,'mallet',m,1.24+.248*j,.35,.067,.24)
    hit('c',1.5,.049,-.35)
    hit('r',1.7,.036,.28)
    # each entry is one bar or part of a bar: downbeat, bass, chord, beats
    bars=[(3,33,A,3),(6,40,E7,3),(9,35,E7,3),(12,33,A,3),
          (15,33,A7,3),(18,32,E7,1),(19,30,D,2),(21,40,A,2),(23,35,E7,1),(24,33,A,3)]
    for rep in [0,1]:
        base=24*rep
        for b,root,ns,d in bars:
            beatno=b+base
            if beatno==43:continue
            chord('ep',ns,beatno, min(.96,d-.1),.039 if rep==0 else .043,-.18)
            if b in [9,15,19,21] or rep==1:
                chord('pad',[ns[1],ns[2],ns[3]],beatno,d-.15,.016 if rep==0 else .033,.04,.0,air)
            play(lo,'bass',root,beatno,d-.20 if beatno==48 else .72,.151 if rep else .124)
            if beatno!=48:
                for j in range(1,d):
                    if beatno+j>=43 and beatno+j<45:continue
                    chord('ep',ns[1:],beatno+j,.29,.045 if j==1 else .034,.22,.009)
                    if rep or b in [9,12,15,21]:
                        chord('pluck',[ns[0]+12,ns[2]+12,ns[3]],beatno+j+.48,.25,.025 if rep else .017,-.34,.004)
                    if rep or j==2:
                        play(lo,'bass',root+([0,12,7][j] if root in [33,40] else [0,12,0][j]),beatno+j+.49,.31,.108 if rep else .092)
                if rep and d==3:play(lo,'bass',root+7,beatno+1,.31,.12)
            for j in range(d):
                bp=beatno+j
                if bp>=48:continue
                if bp in [43,44]:continue
                if j==0 or rep:
                    hit('k',bp,.325 if rep else .257)
                elif b in [9,12,15,18,19,21,24] and j==2:
                    hit('k',bp,.143)
                if b in [3,6] and j==1 and not rep: hit('c',bp,.095,-.15,.012)
                if (j==1 or (j==2 and rep)) and (b not in [3,6] or rep):
                    hit('s',bp,.128 if j==1 else .079,.08,.009)
                    hit('c',bp,.096,-.26,.018)
                hit('h',bp,.018 if rep else .013,.16)
                hit('o' if j==2 or rep else 'h',bp+.5,.029 if rep else .023,.35,.002)
                if rep or b>=9:hit('r',bp+.246,.023,-.42)
                if rep:hit('h',bp+.765,.013,-.18)
                if b in [3,6,9,12,15,21] and (rep or b>=9):
                    m=ns[(j+1)%4]+12
                    play(keys,'mallet',m,bp+.5,.28,.034 if rep else .025,.48)
        for j,notes in enumerate(P):
            for k,(p,rel) in enumerate(zip(notes,pos)):
                b=base+2+j*6+rel
                if b in (43,44,44+2/3):continue
                play(keys,'mallet',p,b,.57,.033 if k<=1 else .039,.13,.002)
                if k in [2,4,5] or (k==0 and not rep):
                    play(high,'bell',p+12,b,.42,.018 if k!=5 else .026,-.32,.01)
        for b,line in [(6,[71,76,80]),(12,[81,76,73]),(18,[76,73,69]),(24,[76,81,85])]:
            if rep and b>=18:continue
            for j,m in enumerate(line):
                play(high,'bell',m+12,base+b+.8+j*.247,.25,.021+j*.006,.48-j*.42)
        hit('cy',base+3,.028 if rep==0 else .042,-.16)
    for b in [8.5,14.5,20.5,26.5,32.5,38.5,47.5]:hit('k',b,.114)
    for b in [2.50,8.5,14.5,20.5,26.5,32.5,38.5,47.5]:
        hit('c',b,.048,-.24)
        hit('c',b+.25,.063,.25)
    for j in range(6):hit('s',25.5+j*.25,.038+j*.022,.32-j*.1)
    hit('up',27-1.44/beat,.044,.2)
    hit('cy',39,.038,-.15)
    hit('c',43,.085,-.1)
    hit('c',43.5,.092,.13)
    # cadence
    hit('cy',48,.042,.11);hit('k',48,.295)
    chord('pad',[57,61,64,71],48,2.68,.038,.05,.015,air)
    for j,m in enumerate([64,69,73,76,81,85,88,93]):
        play(high,'bell',m,48.65+j*.179,.6,.030+(j%3)*.009,-.57+j*.154)
    for b,root,ns in [(50,40,E7),(51,33,A)]:
        play(lo,'bass',root,b,.35 if b==50 else .91,.132)
        chord('ep',ns,b,.4 if b==50 else 1.35,.046,.14,.012)
        hit('k',b,.19)
        hit('c',b,.09)
    chord('mallet',[69,76,81],51,.65,.053,-.15,.021)
    play(high,'bell',93,51,.95,.045,.12)
    # ambience and dynamics
    mask=np.ones(length)
    for b in list(range(27,43))+[45,46,47,48]:
        j=ix(beat*b)
        mask[j:j+ix(.37)]-=.43*np.exp(-time(.37)*11)
    keys+=.16*room(keys,1.32,.023,210,8200,832)
    high+=.27*room(high,1.65,.031,460,9700,232)+echoes(high,[(.75,.17,-.52),(1.5,.089,.44)])
    drums+=.115*room(filt(drums,380),.7,.018,415,10700,2501)
    return (air+keys+high)*mask[:,None]+drums+lo*(.46+mask[:,None]*.54)
if __name__=='__main__':
    x=band()
    sf.write('band.wav',x,sr,subtype='FLOAT')
    print(rms(x),np.max(np.abs(x)))
