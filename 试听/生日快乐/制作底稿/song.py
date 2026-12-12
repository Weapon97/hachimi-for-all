from band import *

def bite(name,m,d,role):
    x,f,fsmooth,anchors,times,sp,ap=analyze(name)
    a,main,b,end=np.array(regions[name])*.001
    factor=1.36 if role=='dog' else 1.0
    pre=a*factor
    span=pre+d*beat
    t=time(span)
    out=np.arange(0,span+.01,.0025)
    idx=np.interp(out,[0,pre,span],[0,a,end])
    j=np.interp(idx,times,np.arange(len(times)))
    left=j.astype(int)
    fr=(j-left)[:,None]
    def warp(s,ratio):
        h=s[left]*(1-fr)+s[left+1]*fr
        bp=np.minimum(np.arange(h.shape[1])/ratio,h.shape[1]-1.01)
        k=bp.astype(int)
        return np.ascontiguousarray(h[:,k]*(1-bp+k)+h[:,k+1]*(bp-k))
    formant=(.779 if role=='dog' else .99)
    env=warp(sp,formant)
    na=warp(ap,formant)
    freq=np.interp(idx,np.arange(len(x))/sr,fsmooth)
    pitch=hz(m)*(freq/np.median(freq[len(freq)//4:len(freq)*3//4]))**.64
    pitch*=2**((-.6+.6*smooth((out-pre+.009)/.027)-.51*smooth((out-span+.056)/.052))/12)
    y=pw.synthesize(pitch,env,na,sr,frame_period=2.5)[:len(t)]
    y=y/rms(y)*.129
    head=np.interp(t/factor,np.arange(len(x))/sr,x)
    env=smooth((t-pre*.66)/.034)
    y=y*env+head*(1-env)*1.21
    y+=filt(head,3300)*1.17*(1-smooth((t-pre-.006)/.026))
    head=np.interp(t,np.arange(len(x))/sr,x)
    y+=filt(head,4950)*1.05*(1-smooth((t-.023)/.034))
    if name in ('ddjdai','ddjduan'):
        da=analyze('ddjda')[0]
        punct=np.interp((t-pre)/factor+.031,np.arange(len(da))/sr,da)
        env=smooth((t-pre-.008)/.028)
        y=env*y+punct*(1-env)*1.1
    y=filt(y,178)
    y+=.28*filt(y,(915,2210),'bandpass')
    y*=smooth(t/.0022)*smooth((t[-1]-t)/.015)
    return y,pre

# One performance, three casts. A repeated word can keep its own attack.
@lru_cache(None)
def voice(name,m,d,role,slur,flourish,skew,method):
    if name in ('ddjda','ddjgou','ddjdai','ddjduan','ddjding','ddjdong'):
        y,lead=bite(name,m,d,role)
    elif name in ('manE4','manB4','manA4','bo') or (name=='boG4' and not slur):
        y,lead=bite(name,m,d,'cat')
    else:
        y,lead=make(name,m,beat*d,role,method,slur,flourish,skew)
    if role=='dog':
        y=filt(y,187)
        y+=.36*filt(y,(815,1760),'bandpass')
        y=filt(y,6650,'lowpass')
    elif role=='chick':
        y=filt(y,240)
        y-=.20*filt(y,(2040,4700),'bandpass')
    if role=='cat':
        y-=.18*filt(y,(2260,5830),'bandpass')
    # compact notes, taper individual words into the groove
    env=smooth(np.arange(len(y))/len(y))
    y*=1-(.20 if d<.95 else .29)*env
    y=y*(.115/rms(y))
    return y,lead

def vocals(cast):
    sung=bus(); response=bus(); annotations=[]
    def say(b,name,p,d,role='cat',v=1,pan=None,mel=0,turn=0,skew=0,method='',late=0,back=False):
        if not method:
            method='s' if (role=='dog' and name!='ddjyi') or (role=='chick' and d<.6) else 'w'
        if pan==None:pan={'cat':-.065,'dog':.115,'chick':-.116,'wish':0}[role]
        y,lead=voice(name,p,d,role,mel,turn,skew,method)
        gain={'cat':1,'dog':1.04,'chick':.96,'wish':.95}[role]*v
        add(response if back else sung,y,b,gain,pan,late-lead)
        if not back:annotations.append((b,name,p,role,d,ix(b*beat+late),ix(d*beat)))
    def exclaim(b,v):
        x,fs=read('wow')
        x=x[:ix(.8)]*.115/rms(x)
        add(response,x*smooth(time(.8)/.009)*smooth((.8-time(.8))/.08),b,v,.14)
    def hm(b,rep=False):
        say(b,'ha#D4',64,.494,method='s',v=.95)
        say(b+.642,'jiD4',64,.282,method='s',late=.006,v=.9)
        say(b+1,'mi',66,.79,turn=.38)
        if rep:
            say(b+1.77,'mi',66,.19,v=.49,pan=-.46,method='s',back=True)
    def hm2(b,rep=False):
        say(b,'haG4',64,.56,method='s')
        say(b+1,'ji#G4',69,.78,method='s')
        say(b+2,'mi#G4(2)',68,1.25 if rep else 1.56,turn=1.32 if rep else 0)
        if rep:
            say(b+3.35,'mi',68,.28,v=.52,pan=.45,method='s',back=True)
    def first(b):
        hm(b)
        hm2(b+2)
    def cat2(b,rep=False):
        say(b,'aE4',64,.44,v=.93)
        say(b+.642,'xi#F4',64,.30,method='s')
        say(b+1,'gaD4(2)',66,.81,v=.94)
        say(b+2,'ha#D4',64,.66,method='s')
        say(b+3,'ji3',71,.79,method='s')
        say(b+4,'mi#G4(2)',69,1.49,turn=1.55 if rep else 0)
    def cat3(b):
        say(b,'manE4',64,.523)
        say(b+.594,'bo',64,.347,method='s')
        say(b+1,'manB4',76,.78,v=.98)
        say(b+2,'boG4',73,.68,v=1.04)
        say(b+3,'haG4',69,.65,method='s')
        say(b+4,'ji',68,.71,method='s')
        say(b+5,'mi',66,.87)
    def cat4(b,final=False):
        say(b,'ha#C5',74,.49,method='s')
        say(b+.64,'ji3',74,.274,method='s')
        say(b+1,'mi#G4(2)',73,.86,v=.9)
        if not final:
            say(b+2,'manA4',69,.87)
            say(b+3,'boG4',71,2.24,mel=-2)
        else:
            say(b+2,'haB4',69,.68,method='s')
            say(b+3,'ji3',71,.78,method='s')
            say(b+4,'mi#G4(2)',69,1.88,turn=1.7)
    def low(b,rep=False):
        say(b,'ddjda',52,.52,'dog')
        say(b+.558,'ddjgou',52,.402,'dog')
        say(b+1,'ddjdai',54,.61,'dog',method='s')
        if not rep:
            say(b+2,'ddjdai',52,.55,'dog',method='s')
            say(b+3,'ddjduan',59,.853,'dog',method='s')
            say(b+4,'ddjyi',57,1.015,'dog',method='w',turn=.6)
            say(b+5.24,'ddjyi',57,.304,'dog',v=.46,pan=-.41,back=True,method='s')
        else:
            say(b+2,'ddjda',52,.487,'dog',method='s')
            say(b+2.55,'ddjgou',52,.388,'dog')
            say(b+3,'ddjdai',59,.5,'dog')
            say(b+3.51,'ddjduan',59,.434,'dog')
            say(b+4,'ddjyi',57,.857,'dog')
    def chick(b,rep=False):
        say(b,'ddjding',64,.494,'chick',method='s')
        say(b+.569,'ddjdong',64,.37,'chick',method='s')
        say(b+1,'ddjji2',76,.81,'chick',method='w')
        say(b+2,'ddjdai',73,.59,'chick',method='s')
        say(b+3,'ddjdai',69,.585,'chick',method='s')
        say(b+4,'ddjduan',68,.85,'chick',method='w')
        say(b+5,'ddjyi',66,.835,'chick',method='w')
    def birthday(b,group=False):
        for j,(n,p,r,d) in enumerate(zip(['zhu','ni3','sheng','ri','kuai','le2'],P[3],pos,[.537,.305,.81,.64,.85,1.923 if group else 1.49])):
            say(b+r,n,p,d,'wish',turn=.98 if group and j==5 else 0,skew=.25,method='w')
            if group:
                say(b+r,n,p-12,d*.966,'dog',v=.585,pan=.12,skew=3.75,method='w',late=.018,back=True)
    if cast=='A':
        first(2); cat2(8); cat3(14); cat4(20)
        hm(26,True); hm2(28,True)
        cat2(32,True);cat3(38);cat4(44,True)
    if cast=='B':
        first(2);low(8);cat3(14);cat4(20)
        hm(26,True)
        say(28,'ddjda',52,.57,'dog')
        say(29,'ddjgou',57,.57,'dog')
        say(30,'ddjjiao',56,1.36,'dog',turn=.85)
        low(32,True)
        say(37,'ha#D4',64,.43,v=.88,pan=-.28)
        say(37.5,'ha#D4',64,.37,v=.73,pan=.26)
        cat3(38);cat4(44,True)
        say(50,'ddjda',52,.45,'dog')
        say(50.5,'ddjgou',52,.38,'dog')
        say(51,'ddjjiao',57,.94,'dog',method='s')
    if cast=='C':
        first(2);low(8);chick(14);cat4(20)
        hm(26,True)
        say(28,'ddjda',52,.56,'dog')
        say(29,'ddjgou',57,.60,'dog')
        say(30,'ddjjiao',56,.86,'dog',turn=1)
        for j in range(3):
            say(31+j/3,'ddjjiao',56+j*.45,.236,'dog',v=[.72,.56,.4][j],pan=[.39,0,-.47][j],back=True)
        low(32,True)
        say(37,'ddjding',69,.31,'chick',v=.8,pan=-.49)
        say(37.5,'ddjdong',68,.32,'chick',v=.83,pan=.4)
        chick(38,True)
        birthday(44,True)
        exclaim(50.42,.9)
    sung=sung+response
    # presence and air, then a short stereo reflection and a dotted eighth
    dry=np.tanh(sung*1.39)/1.26
    bright=filt(dry,320)
    amb=room(dry,1.08,.028,270,8100,670)
    wet=dry+amb*.16+echoes(bright,[(.039,.084,.62),(.066,.069,-.71),(.75,.13,.37),(1.5,.065,-.53)],350,6200)
    return dry,wet,annotations

def master(y):
    # light saturation and lookahead gain
    y=np.tanh(y*1.43)
    c=np.max(np.abs(y),axis=1)
    gain=np.minimum(.852/np.maximum(.01,ndimage.maximum_filter1d(c,ix(.067))),1.)
    gain=ndimage.uniform_filter1d(gain,ix(.021))
    y*=gain[:,None]
    y*=smooth((length-np.arange(length))/ix(.75))[:,None]
    return y
if __name__=='__main__':
    import sys
    import json
    instrumental=sf.read('band.wav')[0]
    for cast in (sys.argv[1:] or 'ABC'):
        dry,wet,notes=vocals(cast)
        sf.write(cast+'-dry.wav',dry,sr,'FLOAT')
        sf.write(cast+'-wet.wav',wet,sr,'FLOAT')
        Path(cast+'.json').write_text(json.dumps(notes))
        mix=master(instrumental+wet*.735)
        sf.write(cast+'.wav',mix,sr,'PCM_24')
        print(cast, 'dry', rms(dry), 'wet',rms(wet),'mix',rms(mix),'peak',np.max(np.abs(mix)))
