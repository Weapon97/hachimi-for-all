import numpy as np, soundfile as sf
from scipy import signal,ndimage
from vocal import ix,sr,smooth,filt,rms,hz

origins=(50.58,49.252)
bpms=(94.5,119)
frames=(52,64)
pickup=(.041,.32)
def base(i):
    dt=60/bpms[i]
    start=origins[i]-pickup[i]
    stop=origins[i]+dt*frames[i]-.008
    return dt,start,stop

def stem(i,part):
    dt,start,stop=base(i)
    return sf.read(str(i)+'-'+part+'.wav',start=ix(start-44),stop=ix(stop-44))[0]

def prep(i):
    dt,start,stop=base(i)
    drums,bass,other=[stem(i,p) for p in ['drums','bass','other']]
    k=(np.arange(len(drums))/sr-pickup[i])/dt
    def gate(a,b,r=.1):
        return (smooth((k-a+r)/r)*smooth((b+r-k)/r))[:,None]
    if i==0:
        # Keep the distorted bass stabs and drums under the pitched vocal chops.
        mask=gate(35.7,52.1)
        other-=mask*.45*filt(other,(440,5600),'bandpass')
        hit=gate(36.7,37.45)+gate(40.81,42.65)+gate(44.68,45.5)+gate(48.72,50.69)
        other-=hit*.71*filt(other,(730,7000),'bandpass')
        bed=drums*.93+bass*.88+other
    else:
        mask=gate(54.18,55.92)+gate(62.16,64)
        other-=.85*other*mask
        bed=drums+bass+other
    bed=filt(bed,27)
    sf.write(str(i)+'-instrument.wav',bed,sr,'FLOAT')
    print('bed',i,len(bed)/sr,round(rms(bed),3))
if __name__=='__main__':
    for i in range(2):prep(i)
