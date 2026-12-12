from groove import *
import csv
from vocal import regions, beat as unit

regions['boG4(2)']=(24,49,183,338)

chart={k:(dur,p) for k,dur,p in licks}
chart.update({-32:(2.86,67),-29:(4.62,69),-20:(1.52,77),-16:(2.15,72),-13:(2.21,74),-10:(1.,72),-9:(6.17,72),
        27.52:(2.55,74),28:(2,74),44:(1,67),53.5:(1.,67),82:(1.3,74),91.5:(2.32,74)})
text={'h':'哈','j':'基','m':'米','M':'曼','B':'波','a':'阿','x':'西','g':'嘎','d':'大','u':'狗','t':'带','n':'段','y':'一','D':'叮','O':'咚','J':'鸡','c':'带','e':'段','i':'一'}
def select(w,p,d):
    if w in 'dutny':return dict(d='ddjda',u='ddjgou',t='ddjdai',n='ddjduan',y='ddjyi')[w],'dog','s' if w!='y' or d<.22 else 'w'
    if w in 'DOJcei':return dict(D='ddjding',O='ddjdong',J='ddjji2',c='ddjdai',e='ddjduan',i='ddjyi')[w],'chick','s' if w in 'DOc' else 'w'
    name={'h':'ha#C5' if p>=73 else 'haC5' if p>=71 else 'haG4',
          'j':'ji3' if p>=72 else 'ji#G4',
          'm':'mi#G4(2)' if d>.345 else 'mi#G4',
          'M':'manB4' if p>70 else 'manE4',
          'B':'boG4(2)' if d>.55 else 'boG4',
          'a':'aG4','x':'xi#F4','g':'gaD4(2)'}[w]
    return name,'cat','s' if w in 'hjxa' or w=='m' and d<.24 else 'w'

def rubber(y,lead,k,d,port,trill):
    # Follow the short scoops on the plucks; come back to the same consonant time.
    z=secs(len(y))-lead
    contour=bend(k,z)+port*(smooth((z-.293)/.090)-1.)
    if trill:
        contour+=.16*np.sin(2*pi*z*5.9)*smooth((z-.23)/.25)
    contour+=.038*np.sin(2*pi*z*3.1)
    contour*=smooth((z+.023)/.026)
    ratio=2**(contour/12)
    phase=np.cumsum(ratio)
    phase-=phase[ix(lead)]-ix(lead)
    stretched=np.interp(phase,np.arange(len(y)),y)
    return stretched*smooth((z+lead)/.004)*smooth((z[-1]-z)/.026)

def space(x,seed,decay,delay):
    raw=x.copy()
    rng=np.random.default_rng(seed)
    tt=secs(ix(decay))
    for i in (0,1):
        ir=rng.normal(size=len(tt))*np.exp(-6.1*tt/decay)*smooth((tt-delay)/.038)
        for j in [.019,.025,.039,.057,.088,.119]:
            ir[ix(delay+j+rng.uniform(0,.007))]+=rng.uniform(-1,1)*19
        ir/=np.linalg.norm(ir)
        raw[:,i]=signal.oaconvolve(x[:,i]*.71+x[:,1-i]*.29,ir)[:len(x)]
    return filt(raw,(385,6600),'bandpass')
def delay(x,taps):
    y=np.zeros_like(x)
    z=filt(x,(415,5250),'bandpass')
    for d,g,p in taps:
        h=ix(d)
        y[h:]+=z[:-h,::-1]*np.array([1-p,1+p])*g
    return y
def panadd(track,t,y,g,p):
    i=ix(t)
    track[i:i+len(y)]+=y[:,None]*g*np.sqrt([1-p,1+p])
def section(trio=False):
    lead,second,air=empty(),empty(),empty()
    rows=[]
    def line(ks,words,**kw):
        assert len(ks)==len(words)
        for k,w in zip(ks,words):sing(k,w,**kw)
    def sing(k,w,d=None,v=1.,pan=None,late=0,p=None,port=0.,back=False,breath=False):
        dl,nt=chart[k]
        if p is None:p=nt
        if d is None:d=dl
        if w in 'dutny':p-=12
        dur=d*dt
        name,role,method=select(w,p,dur)
        if pan is None:pan={'dog':.135,'chick':-.145,'cat':-.023}[role]
        vol=v*{'dog':1.08,'chick':.92,'cat':1}[role]
        if w=='B':vol*=1.05
        if w in 'hD':vol*=.942
        if w in 'xyi':vol*=.941
        if p>=72:vol*=.95
        if k==112:vol*=.77 if trio else .94
        if name in ('manE4','boG4(2)'):
            y,pre=make(name,p,dur,role,'s')
            y*=.11/rms(y)
        else:
            y,pre=voice(name,p,dur/unit,role,0,0,0,method)
        y=rubber(y,pre,k,dur,port,dur>.49 and k!=-32)
        t=tc(k)+late
        # The tail drops into the pocket, leaving the backbeat audible.
        age=secs(len(y))-pre
        y*=1-.16*smooth((age-.065)/max(.05,dur-.065))
        if breath:
            y=.86*y+.14*filt(y,2300,'lowpass')
        panadd(second if back else lead,t-pre,y,vol,pan)
        if (k in [-29,-9,25,75,89,112] and not back) or (trio and k in [7,43,103]):
            for side in [-1,1]:
                yr=np.interp(np.arange(len(y))*(1+side*.0048),np.arange(len(y)),y)
                panadd(air,t-pre+.024+side*.006,yr,vol*.197,side*.79)
        rows.append([round(t,3),round(t+start,3),k,text[w],name+'.wav',{'cat':'哈基米','dog':'大狗','chick':'叮咚鸡'}[role],p,round(dur,3),round(pre,3),round(vol,3),pan,'叠声' if back else '主声',port])
    # Chords and piano answer in the opening two bars.
    sing(-32,'M',v=.84,breath=True)
    sing(-29,'B',v=.78,breath=True)
    sing(-16,'h',v=.87);sing(-13,'j',v=.86);sing(-9,'m',v=.92)
    line([0,2,4,7,9],'hjmMB')
    sing(12,'B',v=.51,pan=.51,back=True)
    sing(15,'B',v=.43,pan=-.48,back=True)
    if trio:
        line([16,20,23],'dut')
        sing(25,'n',d=2.14)
        sing(27.52,'y')
        line([32,34,36,39,41,43,46],'DOJccei')
        line([50,52,55],'hjm')
        line([60,63],'du',v=.84)
    else:
        line([16,20,23,25],'MBMB')
        line([32,34,36,39,41,43,46],'hjmMBMB')
        line([50,52,55],'axg')
        sing(60,'M',v=.78);sing(63,'B',v=.75)
    line([64,66,68],'hjm')
    if trio:
        line([71,75],'du')
        line([80,84],'DO')
        sing(89,'J',d=6.4,late=-dt*2,port=2.0)
        line([96,98,100],'hjm')
        line([103,105],'du')
        line([107,109,112],'DOJ')
    else:
        line([71,75],'MB')
        line([80,84],'hj')
        sing(89,'m',d=6.4,late=-dt*2,port=2.0)
        line([96,98,100,103,105,107,109,112],'axgMBhjm')
    if trio:
        sing(112,'m',d=7.8,pan=.33,v=.47,late=.017,back=True)
        sing(112,'y',d=7.66,pan=-.28,v=.49,late=.02,back=True)
    dry=lead+second
    body=dry+air
    body=np.tanh(body*1.41)*.77
    body-=.115*filt(body,(2500,4800),'bandpass')
    direct=body+delay(body,[(.021,.069,.56),(.037,.066,-.61)])
    wet=direct+space(body,23,1.57,.036)*.225+delay(body,[(dt*3,.165,-.58),(dt*6,.082,.44),(dt*9,.046,-.36)])
    return dry,wet,rows

def envelope(x):
    v=np.mean(x**2,axis=1)
    p=ndimage.uniform_filter1d(v,ix(.142))
    return ndimage.uniform_filter1d(np.minimum(1,np.maximum(0,p)**.5/.094),ix(.072))[:,None]
def focus(band,voice):
    # A shallow moving cut, leaving the warmth of the bass intact.
    env=envelope(voice)
    return band-.175*env*filt(band,[375,3200],'bandpass')
def endshape(x):
    t=secs(len(x))
    return x*(smooth(t/.147)*smooth((t[-1]-t)/.475))[:,None]
def master(x):
    x=x*.92
    pk=np.max(abs(x),axis=1)
    gain=np.minimum(1,.817/np.maximum(.1,ndimage.maximum_filter1d(pk,ix(.041))))
    x*=ndimage.uniform_filter1d(gain,ix(.016))[:,None]
    return x
def process():
    raw=sf.read('reference.wav')[0]
    bed=sf.read('under.wav')[0]
    solo,soloFx,notes=section()
    trio,trioFx,parts=section(True)
    for n,x in [('solo',solo),('trio',trio),('soloFx',soloFx),('trioFx',trioFx)]:
        sf.write(n+'.wav',endshape(x),sr,subtype='FLOAT')
    for n,b,v,y in [('A',raw,soloFx,solo),('B',bed,soloFx,solo),('C',bed,trioFx,trio)]:
        if n=='A':
            level=.83-.225*smooth((secs(len(v))-tc(-3))/.54)
            mix=b+v*level[:,None]
        else:
            mix=focus(b,y)+v*.897
        full=master(endshape(mix))
        sf.write(n+'.wav',full,sr,subtype='FLOAT')
        print(n,round(rms(full),4),round(rms(v),4),np.max(abs(full)))
    with open('cues.csv','w',encoding='utf-8-sig',newline='') as out:
        writer=csv.writer(out)
        writer.writerow(['版本','试听秒数','原视频秒数','相对十六分音符位置','字','采样','声线','目标音高MIDI','时值秒','字头秒','相对增益','声像','声部','连滑半音'])
        for tag,score in [('A/B',notes),('C',parts)]:
            for row in sorted(score):writer.writerow([tag]+row)
if __name__=='__main__':process()
