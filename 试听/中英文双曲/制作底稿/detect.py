from vocal import *
import sys
def y(i,part):
 return sf.read(str(i)+'-'+part+'.wav')[0].mean(axis=1)
def midi(h):return 69+12*np.log2(np.maximum(h,1.)/440)
def drum(i):
 x=y(i,'drums')
 for band in [(35,128),(1500,8900)]:
    z=filt(x,band,'bandpass')
    e=ndimage.gaussian_filter1d(np.square(z[:len(z)//44*44].reshape(-1,44)).mean(axis=1)**.5,7)
    peak=signal.find_peaks(np.diff(e),distance=123,prominence=.0006)[0]
    peak=[float(k*44/sr+44) for k in peak if e[k]>.04*np.max(e) and k>4000 and k<42000]
    print(i,band,' '.join('%.3f'%t for t in peak[:40]))
def pitch(i):
 x=y(i,'vocals')
 z=signal.resample_poly(x,1,3)
 f,t=pw.dio(z,sr//3,f0_floor=95,f0_ceil=840,channels_in_octave=4,frame_period=5,speed=1,allowed_range=.15)
 f=pw.stonemask(z,f,t,sr//3)
 np.savez(str(i)+'-est.npz',t=t+44,m=midi(f))
if __name__=='__main__':
 for i in [0,1]:drum(i);pitch(i)
