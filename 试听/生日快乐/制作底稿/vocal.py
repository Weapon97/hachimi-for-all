import os

import numpy as np
from scipy import signal, ndimage
from pathlib import Path
import soundfile as sf
import pyworld as pw
from functools import lru_cache
from math import pi
from struct import unpack_from

# 独立试唱默认沿用原目录；工作台从共享数据目录读取。
data_root = Path(os.environ['HACHIMI_DATA_DIR']) if 'HACHIMI_DATA_DIR' in os.environ else Path(__file__).resolve().parents[3]
bank = data_root / '音源库' / '原始音源' / 'ha ji mi'
sr=44100
bpm=114
beat=60/bpm
length=round(sr*(beat*53+1.25))
def ix(t): return round(t*sr)
def hz(m): return 440*2**((m-69)/12)
def smooth(z): return (1-np.cos(np.pi*np.clip(z,0,1)))/2
def filt(y,cut,kind='highpass',order=2):
    return signal.sosfilt(signal.butter(order,cut,fs=sr,btype=kind,output='sos'), y,axis=0)
def rms(x):
    return np.sqrt(np.mean(x*x)+1e-13)
def read(name):
    x,fs=sf.read(bank/(name+'.wav'),always_2d=True)
    x=x.mean(axis=1)
    if fs!=sr: x=signal.resample_poly(x,sr,fs)
    return filt(x,92),fs

# timings: consonant lead, stretchable nucleus, release
regions={
 'ha#D4':(46,66,120,157),'haG4':(60,92,119,153),
 'haB4':(45,68,167,210), 'haC5':(32,45,85,122),'ha#C5':(40,59,99,132),
 'jiD4':(100,123,193,235),'ji':(56,70,127,163),'ji#G4':(53,69,125,157),
 'jiA4':(77,95,165,206),'ji#A4':(48,61,110,144),'ji3':(50,76,126,161),
 'mi':(35,60,106,144),'mi#G4':(34,56,137,173),'mi#G4(2)':(37,75,347,394),
 'miC4(2)':(31,65,333,409),'man':(35,62,131,231),'manE4':(44,90,208,346),
 'manA4':(47,90,156,250),'manB4':(44,76,170,254),'bo':(13,33,149,255),
 'boG4':(27,44,176,316),'bo#F4':(27,55,183,300),'aE4':(15,50,350,433),
 'aG4':(7,19,87,137),'xi#F4':(58,68,108,151),'ga':(12,29,102,169),
 'gaD4(2)':(34,103,365,433),'ddjda':(24,44,148,199),'ddjgou':(18,48,84,150),
 'ddjdai':(25,47,84,154),'ddjduan':(19,73,185,273),'ddjyi':(9,40,110,155),
 'ddjding':(8,25,74,121),'ddjdong':(14,34,77,121),'ddjji':(18,48,264,337),
 'ddjji2':(62,97,270,354),'ddjjiao':(35,65,213,384),
 'zhu':(16,41,117,163),'ni3':(15,23,73,121),'niE4':(19,33,67,91),
 'sheng':(82,99,137,179),'ri':(15,30,93,143),'kuai':(63,95,179,275),'le2':(20,53,186,278),
}
@lru_cache(None)
def analyze(name):
    x,fs=read(name)
    x=x/(rms(x)*7)
    raw=(bank/(name+'_wav.frq')).read_bytes()
    f=unpack_from('<d',raw,12)[0]
    tr=np.frombuffer(raw[40:],dtype='<f8').reshape(-1,2)[:,0]
    vt=np.arange(len(tr))*256/fs
    good=(tr>f*.76)&(tr<f*1.29)
    ti=np.arange(len(x))/sr
    fsmooth=np.interp(ti,vt[good],tr[good])
    phase=np.cumsum(fsmooth)/sr
    mid=np.argmax(abs(x))
    anchors=np.interp(np.arange(-1,int(phase[-1])+2)+phase[mid]%1,phase,np.arange(len(x)))
    pad=ix(.03)
    xx=np.pad(x,(pad,pad))
    times=np.arange(0,(len(xx)-1)/sr,.0025)
    est=np.interp(times-.03,ti,fsmooth)
    sp=pw.cheaptrick(xx,est,times,sr)
    ap=pw.d4c(xx,est,times,sr,threshold=0)
    return x,f,fsmooth,anchors,times-.03,sp,ap

def make(name,pitch,dur,role,style='w',slur=0,flourish=0,skew=0):
    x,f,fsmooth,anchors,times,sp,ap=analyze(name)
    lead,a,b,end=np.array(regions[name])*.001
    low=(role=='dog')
    factor=1.27 if low else 1
    pre=lead*factor
    span=pre+dur
    onset=min(a*factor,pre+dur*.20)
    release=min((end-b)*factor,dur*.35)
    def timing(t):
        return np.interp(t,[0,onset, span-release,span],[0,a,b,end])
    def tune(t):
        z=t-pre
        p=pitch-.65*(1-smooth(z/.052+.25))+.09*np.sin(2*pi*5.4*z)*smooth((z-.085)/.2)
        p=p+slur*smooth((z-beat+.052)/.110)
        p=p-(.64 if not low else .46)*smooth((z-dur+.072)/.085)
        if flourish: p+=flourish*smooth((z-dur*.6)/.074)*(1-smooth((z-dur*.8)/.09))
        return hz(p)
    tt=np.arange(ix(span))/sr
    if low: ratio=.742
    elif role=='chick': ratio=1.094
    elif role=='wish': ratio=1.19
    else: ratio=1.015
    ratio*=2**(skew/12)
    if style=='w':
        to=np.arange(0,span+.01,.0025)
        idx=np.interp(timing(to),times,np.arange(len(times)))
        n=np.minimum(np.floor(idx).astype(int),len(times)-2)
        w=(idx-n)[:,None]
        def warp(a):
            s=a[n]*(1-w)+a[n+1]*w
            bins=np.arange(s.shape[1])/ratio
            j=np.minimum(np.floor(bins).astype(int),s.shape[1]-2)
            k=np.clip((bins-j),0,1)
            return np.ascontiguousarray(s[:,j]*(1-k)+s[:,j+1]*k)
        noisy=warp(ap)
        freq=tune(to)
        # natural breath / attack before voiced nucleus
        if name.startswith(('ji','ha','xi','sheng','kuai')):
            freq[to<pre*.84]=0
        voiced=to>=onset
        noisy[voiced,:13]=np.minimum(noisy[voiced,:13],.095)
        y=pw.synthesize(freq,warp(sp),noisy,sr,frame_period=2.5)[:len(tt)]
    else:
        y=np.zeros(len(tt)); weight=np.zeros_like(y)
        start=0
        nout=np.arange(len(tt))
        ft=tune(tt)
        ids=np.interp(timing(tt)*sr,anchors,np.arange(len(anchors))).round().astype(int)
        while start<len(tt):
            mid=round(start)
            if mid>=len(tt): break
            center=anchors[ids[mid]]
            step=sr/ft[mid]
            speed=ratio**.55*(ft[mid]/fsmooth[int(center)])**.45
            win=round(1.24*step)
            k=np.arange(max(-mid,-win), min(win,len(tt)-mid))
            part=.5+.5*np.cos(pi*k/win)
            loc=np.clip(center+k*speed,0,len(x)-2)
            j=loc.astype(int)
            y[mid+k]+=part*(x[j]+(x[j+1]-x[j])*(loc-j))
            weight[mid+k]+=part
            start+=step
        y/=np.maximum(weight,.1)
    refamp=rms(y[int(len(y)*.28):int(len(y)*.82)])
    y=y*.14/refamp
    if name.startswith(('ji','ha','xi','sheng','kuai')) or name in ('ddjda','ddjdai','ddjgou','ddjding','ddjdong','ddjji2','ddjjiao','gaD4(2)'):
        orig=np.interp(tt/factor,np.arange(len(x))/sr,x)
        wet=smooth((tt-pre*.68)/.022)
        y=(1-wet)*orig*.74+y*wet
    y=filt(y,112 if low else 176)
    if low: y=filt(y,5800,'lowpass')
    if name.startswith(('ji','xi','sheng')): y=y-.39*filt(y,5500)
    env=np.sqrt(np.maximum(0,ndimage.uniform_filter1d(y**2,ix(.038))))
    y*=np.minimum(1,(.173/np.maximum(env,1e-6))**.8)
    y=np.tanh(y*1.55)*.75
    z=tt-pre
    y*=smooth(tt/.006)*smooth((span-tt)/min(.048,dur*.22))*(1-.20*smooth((z-.09)/max(.1,dur-.105)))
    return y,pre

if __name__=='__main__':
    for style in ['w','s']:
        seq=[]
        for ns,role in [('ha#D4 jiD4 mi haG4 ji#G4 mi#G4(2)','cat'),('ddjda ddjgou ddjdai ddjdai ddjduan ddjyi','dog'),('ddjding ddjdong ddjji ddjdai ddjdai ddjduan ddjyi','chick'),('zhu ni3 sheng ri kuai le2','wish')]:
            line=np.zeros(ix(6*beat+.18))
            notes={'cat':[64,64,66,64,69,68],'dog':[52,52,54,52,59,57],'chick':[64,64,76,73,69,68,66],'wish':[74,74,73,69,71,69]}[role]
            for i,(n,p,b,d) in enumerate(zip(ns.split(), notes,[0,.667,1,2,3,4,5],[.46,.27,.77,.75,.84,1.48 if role!='chick' else .75,.825])):
                y,pre=make(n,p,d*beat,role,style)
                start=ix(b*beat+.12-pre)
                line[start:start+len(y)]+=y
            seq.append(line)
        sf.write(style+'.wav', np.concatenate(seq),sr)
