import torch,torchaudio,numpy as np,soundfile as sf
torch.set_num_threads(6)
bundle=torchaudio.pipelines.HDEMUCS_HIGH_MUSDB_PLUS
model=bundle.get_model().eval()
print(model.sources,flush=True)
with torch.inference_mode():
 for track in ('0','1'):
    x,sr=sf.read(track+'.wav',start=44*44100,stop=91*44100,always_2d=True,dtype='float32')
    assert sr==bundle.sample_rate
    ref=x.mean(axis=1)
    bias=ref.mean();gain=ref.std()
    xx=torch.from_numpy((x.T-bias)/gain)
    y=np.zeros((4,2,len(x)),'f4');weight=np.zeros(len(x),'f4')
    win=10*sr
    for left in list(range(0,len(x)-win,5*sr))+[len(x)-win]:
        right=left+win
        block=model(xx[None,:,left:right])[0].numpy()*gain+bias/4
        w=np.sin(np.linspace(0,np.pi,win))**2+.00001
        weight[left:right]+=w
        y[:,:,left:right]+=w*block
        print(track,left/sr,flush=True)
    y/=weight
    for i,name in enumerate(model.sources):sf.write(track+'-'+name+'.wav',y[i].T,sr,'FLOAT')
    bed=sum(y[i] for i,key in enumerate(model.sources) if key!='vocals').T
    sf.write(track+'-bed.wav',bed,sr,'FLOAT')
