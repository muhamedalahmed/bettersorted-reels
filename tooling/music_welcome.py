"""Warm, upbeat welcome track, self-made and royalty-free: felt piano, plucks, soft claps, 104 BPM, D major."""
import numpy as np
from scipy.signal import butter,sosfilt,fftconvolve
from scipy.io import wavfile
SR=48000;DUR=20.;N=int(SR*DUR);B=60/104;BAR=4*B;rng=np.random.default_rng(4)
L=np.zeros(N+SR*3);R=L.copy();WL=L.copy();WR=L.copy()
hz=lambda m:440*2**((m-69)/12)
flt=lambda x,f,k,o=2:sosfilt(butter(o,f,k,fs=SR,output="sos"),x)
def add(s,t,g,p=0,w=.25):
    i=int(max(t,0)*SR)
    if i>=N:return
    s=s[:len(L)-i];a,b=np.cos((p+1)*np.pi/4)*g,np.sin((p+1)*np.pi/4)*g
    L[i:i+len(s)]+=s*a;R[i:i+len(s)]+=s*b;WL[i:i+len(s)]+=s*a*w;WR[i:i+len(s)]+=s*b*w
def piano(m,d=2.2,v=1.):
    t=np.arange(int(d*SR))/SR;f=hz(m);s=0
    for h,a in enumerate((1,.42,.2,.1,.05,.025),1):
        fh=f*h*np.sqrt(1+.0004*h*h)
        for c in(-.6,.6): s=s+.5*a*np.sin(2*np.pi*fh*2**(c/1200)*t)*np.exp(-t*(1.3+.75*h)*(f/260)**.35)
    hit=flt(rng.normal(size=len(t)),900,"low")*np.exp(-t*90)*.12
    s=(s+hit)*np.minimum(t/.005,1)*np.minimum((d-t)/.15,1)
    return flt(s,1600+1800*v,"low")*v
def pluck(m):
    t=np.arange(int(.9*SR))/SR;f=hz(m)
    return (np.sin(2*np.pi*f*t)+.35*np.sin(2*np.pi*3*f*t)*np.exp(-t*18))*np.exp(-t*6.5)*np.minimum(t/.003,1)
def bass(m,d):
    t=np.arange(int(d*SR))/SR;f=hz(m);s=np.sin(2*np.pi*f*t)+.3*np.sin(4*np.pi*f*t)+.1*np.sin(6*np.pi*f*t)
    return s*np.exp(-t*1.2)*np.minimum(t/.012,1)*np.minimum((d-t)/.05,1)
def kick():
    t=np.arange(int(.3*SR))/SR;return np.sin(2*np.pi*(48*t+6*(1-np.exp(-t*32))))*np.exp(-t*13)
def clap():
    t=np.arange(int(.22*SR))/SR;e=sum(np.where(t>=o,np.exp(-(t-o)*c),0) for o,c in((0,220),(.011,220),(.021,26)))
    return flt(rng.normal(size=len(t)),[900,5200],"band")*e*.5
def shk():
    t=np.arange(int(.07*SR))/SR;return flt(rng.normal(size=len(t)),6500,"high")*np.sin(np.pi*t/.07)**2
def pad(ns,d):
    t=np.arange(int(d*SR))/SR;s=sum(np.sin(2*np.pi*hz(n)*2**(c/1200)*t)+.2*np.sin(4*np.pi*hz(n)*t) for n in ns for c in(-5,5))
    return flt(s,1300,"low")*np.minimum(t/.7,1)*np.minimum((d-t)/.9,1)
# D | A/C# | Bm7 | G(add9)
CH=[(38,[62,66,69,74]),(37,[61,64,69,73]),(35,[59,62,66,69]),(31,[59,62,67,69])]
mel=[(0,78),(1.5,76),(2.5,74),(4,73),(5.5,74),(6.5,76),(8,78),(9.5,81),(10.5,78),(12,76),(13.5,74),(14.5,76)]
for b in range(8):
    bs,ns=CH[b%4] if b<7 else CH[0];T=b*BAR
    add(pad([n-12 for n in ns],BAR+.9),T,.022,0,.6)
    if b==7:
        for k,n in enumerate([50]+ns+[78]):add(piano(n,3.5,.8),T+k*.035,.17,(k-2)/5,.5)
        add(bass(bs,2.5),T,.3);continue
    for q,v in((0,.8),(1.5,.6),(2.5,.68),(3.5,.45)):
        for k,n in enumerate(ns):add(piano(n,1.9,v),T+q*B+k*.009+rng.uniform(0,.006),.105,(k-1.5)/4,.3)
    for q,d in((0,1.4),(1.5,.9),(2.5,1.3)):add(bass(bs if q!=2.5 else bs+(12 if b%2 else 0),d*B),T+q*B,.25,0,0)
    for e in range(8):
        add(pluck([ns[0],ns[2],ns[1],ns[3]][e%4]+12),T+e*B/2,.038 if b<2 else .052,.55*(-1)**e,.5)
    if b>=1:
        for q in range(4):add(kick(),T+q*B,.34 if q%2==0 else .22,0,0)
        for q in(1,3):add(clap(),T+q*B+.004,.17,.05,.35)
    if b>=2:
        for e in range(8):add(shk(),T+e*B/2+(.018 if e%2 else 0),.05 if e%2 else .026,-.3,.1)
for rep in(0,1):
    for q,n in mel:
        if rep*16*B+q*B<7*BAR-.1:add(piano(n,2.,.85),rep*16*B+q*B,.13,.12,.55)
ir=rng.normal(size=(2,int(1.7*SR)))*np.exp(-np.arange(int(1.7*SR))/SR*3.6)
ir=np.array([flt(flt(x,4200,"low"),250,"high") for x in ir]);ir/=np.sqrt((ir**2).sum(1,keepdims=True))
L+=fftconvolve(WL,ir[0])[:len(L)]*.55;R+=fftconvolve(WR,ir[1])[:len(R)]*.55
x=np.stack([L,R],1)[:N];x=np.stack([flt(c,32,"high") for c in x.T],1)
x=np.tanh(x/np.abs(x).max()*1.5)/np.tanh(1.5)*.85
wavfile.write("welcome.wav",SR,(x*32767).astype(np.int16))
