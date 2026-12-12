from beds import *
from song import voice
from vocal import make,regions,beat as unit,analyze
import csv
from functools import lru_cache

glyph=dict(zip('hjmMBaxg','哈基米曼波阿西嘎'))
glyph.update(dict(zip('dutnyiDOJcef','大狗带段一叫叮咚鸡带段一')))
glyph.update(dict(zip('HLQK','火力全开')))
regions.update(huo=(88,119,208,275),li=(22,55,224,313),quan=(96,132,188,247),kai=(54,74,128,174))
roles={'cat':'哈基米','chick':'叮咚鸡','dog':'大狗','tag':'拼字'}
def name_for(w,p,d):
    if w in 'HLQK':
        return dict(H='huo',L='li',Q='quan',K='kai')[w],'tag'
    if w in 'dutnyi':
        return dict(d='ddjda',u='ddjgou',t='ddjdai',n='ddjduan',y='ddjyi',i='ddjjiao')[w],'dog'
    if w in 'DOJcef':
        return dict(D='ddjding',O='ddjdong',J='ddjji2' if d>.228 else 'ddjji',c='ddjdai',e='ddjduan',f='ddjyi')[w],'chick'
    n={'h':'ha#D4' if p<65 else 'haG4' if p<69 else 'haB4' if p<72 else 'ha#C5',
       'j':'jiD4' if p<64 and d>.217 else 'ji#G4' if p<69 else 'ji3' if p>70 else 'ji',
       'm':'miC4(2)' if p<64 and d>.273 else 'mi' if p<66 else 'mi#G4(2)' if d>.29 else 'mi#G4',
       'M':'manE4' if p<68 else 'manB4' if p>70 else 'manA4',
       'B':'bo','a':'aG4' if d<.265 or p>=67 else 'aE4',
       'x':'xi#F4','g':'ga' if d<.237 else 'gaD4(2)'}[w]
    return n,'cat'

def tt(n):return np.arange(n)/sr
def pitchshape(y,pre,d,curve):
    t=tt(len(y))
    keys,vals=zip(*curve)
    offsets=np.interp((t-pre)/d,keys,vals)
    speeds=2**(offsets/12)
    j=ix(pre)
    speeds[:j]=1.
    speeds[j:]/=np.mean(speeds[j:])
    loc=np.cumsum(speeds)-1
    return np.interp(loc,np.arange(len(y)),y)*smooth((t[-1]-t)/.018)

@lru_cache(None)
def phoneme(w,p,d,curve):
    n,role=name_for(w,p,d)
    style='s' if w in 'hjxa' or (w in 'mJiy' and d<.195) else 'w'
    if curve:
        keys,vals=zip(*curve)
        P=p+12*np.log2(np.mean(2**(np.interp(np.linspace(0,1,256),keys,vals)/12)))
    else:P=p
    if role=='tag':
        y,pre=make(n,P,d,'cat','s',skew=.02 if w=='L' else 1.55)
        if w!='L':
            x=analyze(n)[0]
            t=tt(len(y))
            wet=smooth((t-pre+.016)/.034)
            y=y*wet+.91*np.interp(t,tt(len(x)),x)*(1-wet)
        y*=.116/rms(y)
    elif n=='manE4' or w=='B':
        y,pre=make(n,P,d,role,'s')
        y*=.114/rms(y)
    else:
        y,pre=voice(n,P,d/unit,role,0,0,0,style)
    if curve:y=pitchshape(y,pre,d,curve)
    return n,role,y,pre

def space(x,seed,dly,dec):
    rng=np.random.default_rng(seed)
    t=tt(ix(dec)); out=np.zeros_like(x)
    for j in (0,1):
        ir=rng.normal(size=len(t))*np.exp(-6.3*t/dec)*smooth((t-dly)/.031)
        for k in [.017,.023,.03,.045,.065,.081,.092]:
            ir[ix(k+dly+rng.uniform(-.003,.003))]+=rng.uniform(-15,15)
        ir/=np.linalg.norm(ir)
        out[:,j]=signal.oaconvolve(x[:,j]*.66+x[:,1-j]*.34,ir)[:len(x)]
    return filt(out,(340,7000),'bandpass')
def delay(x,pairs):
    out=np.zeros_like(x);band=filt(x,[340,6100],'bandpass')
    for t,g,p in pairs:
        j=ix(t)
        out[j:]+=band[:-j,::-1]*g*np.array([1-p,1+p])
    return out
def busadd(x,t,y,vol,pan,*,offset=0):
    # 先在全曲时间轴上取整，再减去窗口的采样偏移，避免字头错开一帧。
    i=ix(t)-offset;l=max(0,-i);r=min(len(x)-i,len(y))
    x[i+l:i+r]+=y[l:r,None]*vol*np.sqrt([1-pan,1+pan])
def rmsenv(x):
    env=np.mean(x*x,axis=1)
    return np.sqrt(np.maximum(.0000001,ndimage.uniform_filter1d(env,ix(.075))))
class Track:
    def __init__(self,i):
        self.i=i
        self.dt,self.start,self.stop=base(i)
        self.bed=sf.read(str(i)+'-instrument.wav')[0]
        self.front=np.zeros_like(self.bed)
        self.reply=np.zeros_like(self.bed)
        self.doubles=np.zeros_like(self.bed)
        self.rows=[]
    def put(self,b,w,p,lenb,vol=1,pan=None,curve=(),dbl=0.,back=False,ms=0):
        if not curve:curve=()
        d=round(lenb*self.dt,5)
        n,role,y,pre=phoneme(w,p,d,tuple(curve))
        if pan==None:pan={'cat':-.028,'dog':.09,'chick':-.079,'tag':0}[role]
        gain=vol*{'cat':1.,'dog':1.075,'chick':.924,'tag':1.}[role]
        gain*=dict(h=.95,j=.954,m=.99,B=1.045,x=.949,a=.945,g=.96,y=.96).get(w,1)
        if p>71:gain*=.935
        if d<.175:gain*=.975
        t=pickup[self.i]+b*self.dt+ms/1000
        a=tt(len(y))-pre
        y=y*(1-.16*smooth((a-.035)/max(.09,d-.035)))
        busadd(self.reply if back else self.front,t-pre,y,gain,pan)
        if dbl:
            for side in [-1,1]:
                delta=1+side*.0053
                z=np.interp(np.arange(len(y))*delta,np.arange(len(y)),y)
                busadd(self.doubles,t-pre+.023+side*.005,z,gain*dbl,side*.77)
        self.rows.append([round(t,4),round(self.start+t,4),b,glyph[w],roles[role],n+'.wav',p,round(d,4),round(pre,4),round(gain,3),pan,'和声' if back else '主唱',str(curve) if curve else '',dbl])
    def line(self,b,words,events,**kw):
        assert len(words)==len(events),(words,events)
        for w,(pos,p,l,*rest) in zip(words,events):
            self.put(b+pos,w,p,l,**(kw|(rest[0] if rest else {})))
    def finish(self):
        i=self.i; x=self.front; y=self.reply
        dry=x+y
        body=np.tanh((dry+self.doubles)*1.46)*.785
        body-=.134*filt(body,(2320,5580),'bandpass')
        direct=body+delay(body,[(.021,.057,.65),(.035,.061,-.75)])
        wet=direct+space(body,146,.025,1.24 if i==0 else .97)*(.207 if i==0 else .165)
        wet+=delay(body,[(.75*self.dt,.141 if i==0 else .094,-.48),(1.5*self.dt,.075,.48)])
        v=1.065 if i==0 else .77
        b=self.bed.copy()
        env=ndimage.uniform_filter1d(np.minimum(1,rmsenv(dry)/.096),ix(.086))[:,None]
        b-=env*.147*filt(b,[450,3350],'bandpass')
        t=tt(len(b))
        shape=smooth(t/(.02 if i==0 else .27))*smooth((t[-1]-t)/(.243 if i==0 else .146))
        z=b+wet*v
        z=z*(.72 if i==0 else 1.075)
        g=np.minimum(1,.806/np.maximum(.1,ndimage.maximum_filter1d(abs(z).max(axis=1),ix(.04))))
        z*=ndimage.uniform_filter1d(g,ix(.017))[:,None]
        for name,s in [('dry',dry),('wet',wet*v),('mix',z),('inst',b)]:
            sf.write(str(i)+'-'+name+'.wav',s*shape[:,None],sr,'FLOAT')
        with open(str(i)+'-score.csv','w',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f)
            writer.writerow(['试听秒数','原视频秒数','拍点','字','声线','样本','MIDI音高','时值秒','字头秒','相对增益','声像','声部','滑音曲线(时长占比,相对半音)','双轨增益'])
            writer.writerows(sorted(self.rows))
        print(i,'voc',round(rms(wet*v),3),'band',round(rms(b),3),'mix',round(rms(z),3),'peak',round(abs(z).max(),3))
