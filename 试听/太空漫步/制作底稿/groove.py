from pathlib import Path
from song import voice, sr, ix, hz, filt, smooth, read, rms, make
from scipy import signal,ndimage
import numpy as np, soundfile as sf
from math import pi
# First guitar entrance, in seconds on the original audio track.
anchor=39.661
dt=60/80/4
start=33.455
end=63.598
down=anchor-start
def tc(k):return down+k*dt
def secs(n):return np.arange(n)/sr
def empty():return np.zeros((ix(end)-ix(start),2))
# Sixteenth-note offsets; quick slides and sustained answers are separate.
licks=[
 (0,1.52,74),(2,1.51,74),(4,2.48,69),(7,1.72,72),(9,1.5,74),(12,1.46,74),(15,.76,74),
 (16,1.7,74),(20,2.52,69),(23,1.62,72),(25,5.3,74),
 (32,1.53,74),(34,1.49,74),(36,2.39,69),(39,1.52,72),(41,1.82,74),(43,3,67),(46,1.64,68),
 (50,1.43,74),(52,2.16,67),(55,2.65,72),(60,1.78,67),(63,.87,67),
 (64,1.52,74),(66,1.54,74),(68,2.2,69),(71,1.77,72),(75,3.5,67),
 (80,1.52,74),(84,2.23,69),(87,1.46,72),(89,4.78,74),
 (96,1.59,74),(98,1.72,74),(100,2.48,69),(103,1.79,72),(105,1.54,74),
 (107,1.52,72),(109,2.43,69),(112,7.82,67)]
slides={0,16,32,34,64,66,80,96}
blues={4,20,36,68,84,100}
def bend(k,z):
    if k in slides:return -.85+1.02*smooth((z-.042)/.054)
    if k in blues:return -.98+.95*smooth((z-.159)/.088)
    if k in (25,89):return .13+.35*smooth((z-.30)/.32)
    if k in (2,7,9,12,15,23,39,41,50,71,87,98,103,105):return .145
    return 0.
def arrange():
    raw=sf.read('raw.wav',start=ix(start),stop=ix(end))[0]
    # Stereo mask follows the guitar rather than filtering the full band.
    def forward(z):return signal.stft(z,fs=sr,nperseg=4096,noverlap=3655)
    def invert(z):return signal.istft(z,fs=sr,nperseg=4096,noverlap=3655)[1][:len(raw)]
    f,t,x0=forward(raw[:,0])
    x1=forward(raw[:,1])[2]
    m=np.zeros(x0.shape,dtype=np.float32)
    for k,d,p in licks:
        s=tc(k)
        l=np.searchsorted(t,s-.091);r=np.searchsorted(t,s+d*dt+.121)
        z=t[l:r]-s
        amp=smooth((z+.06)/.06)*smooth((d*dt+.106-z)/.146)
        mt=np.zeros((850,len(z)))
        for idx in range(2,20):
            partial=hz(p+bend(k,z))*idx*(1+.00012*idx**2)
            dev=(f[:850,None]-partial)/(18+partial*.014)
            mt+=np.exp(-.5*dev**2)
        focus=np.minimum(1,mt*1.82)*amp[None,:]
        m[:850,l:r]=np.maximum(m[:850,l:r],focus)
    m[:850]*=(.21+.79*smooth((f[:850]-680)/820))[:,None]
    m*=smooth((8600-f[:,None])/1600)
    mm=np.abs(x0)+np.abs(x1)
    tonal=ndimage.uniform_filter1d(mm,7,axis=1)
    wide=ndimage.uniform_filter1d(mm,24,axis=0)
    mask=ndimage.gaussian_filter(m*(.40+.60*np.minimum(1,tonal/(wide*1.7+.00024))),(1.04,.85))
    picked=np.column_stack([invert(c*mask) for c in [x0,x1]])
    sf.write('picked.wav',picked,sr,subtype='FLOAT')
    sf.write('under.wav',raw-.966*picked,sr,subtype='FLOAT')
    sf.write('reference.wav',raw,sr,subtype='FLOAT')
if __name__=='__main__':arrange()
