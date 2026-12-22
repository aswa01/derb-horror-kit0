#!/usr/bin/env python3
"""أصوات العالم ثلاثي الأبعاد، كلها مولّدة بالكود (بلا حقوق نشر).
  python3 -I studio3d/fx.py studio3d/films/intro.cues.json out/intro.wav [--voice voice.wav]
ملف cues: {"dur":ثوانٍ, "wind":[[وقت,قوة]..], "drone":[[وقت,قوة]..], "cues":[[وقت,"اسم",قوة,"dry|wet|both"]..], "cut":[بداية,نهاية]}
الأسماء: knock knock_far step run boom sting rise creak click breath heart slam bolt whisper"""
import json,sys,wave
import numpy as np
from numpy.fft import rfft,irfft
sr=48000;rng=np.random.default_rng(3)
from numpy.fft import rfft,irfft
def filt(x,lo,hi):
    X=rfft(x);f=np.fft.rfftfreq(len(x),1/sr);X*=1/(1+(f/hi)**4)*(1-1/(1+(f/max(lo,1))**4));return irfft(X,len(x))
def put(b,a,x,g):
    i=int(a*sr);n=min(len(x),len(b)-i)
    if n>0:b[i:i+n]+=g*x[:n]
def tt(d):return np.arange(int(d*sr))/sr
def nz(d,lo,hi):x=filt(rng.normal(size=int(d*sr)),lo,hi);return x/np.abs(x).max()
def knock(f=1):
    x=tt(.5);return np.exp(-x*26)*np.sin(2*np.pi*92*f*x)+.7*np.exp(-x*38)*np.sin(2*np.pi*187*f*x)+.4*np.exp(-x*60)*np.sin(2*np.pi*410*f*x)+.35*np.exp(-x*150)*nz(.5,500,5000)
def step(f=1):x=tt(.18);return np.exp(-x*45)*nz(.18,150,1800)*.8+np.exp(-x*50)*np.sin(2*np.pi*80*f*x)
def boom(d=3,f=42):x=tt(d);return np.exp(-x*1.7)*np.sin(2*np.pi*(f*x+9*(1-np.exp(-x*9))/3))+.25*np.exp(-x*8)*nz(d,60,900)
def sting(d=2.6):
    x=tt(d);o=sum(np.sin(2*np.pi*f*x*(1+.003*np.sin(2*np.pi*6*x+i))+2*np.sin(2*np.pi*f*1.01*x)*.4) for i,f in enumerate((311,330,349,466,494,932)));return o/6*np.exp(-x*1.5)*np.minimum(x*60,1)
def creak(d,f0,f1):
    x=tt(d);f=f0+(f1-f0)*x/d+18*np.sin(2*np.pi*2.3*x);p=np.cumsum(f)/sr;s=((p%1)<.12)*1.;return filt(s-s.mean(),300,3200)*np.sin(np.pi*x/d)**.5*3
def rise(d):x=tt(d);return nz(d,200,3500)*(x/d)**3

def breath(k=0):
    x=tt(.55);return nz(.55,900 if k%2==0 else 500,3200 if k%2==0 else 1900)*np.sin(np.pi*x/.55)**1.5
def heart():
    x=tt(.4);b=np.exp(-x*22)*np.sin(2*np.pi*52*x);o=b.copy();k=int(.15*sr);o[k:]+=.8*b[:-k];return o
SOUNDS=dict(knock=lambda:knock(),knock_far=lambda:filt(knock(.9),40,500),step=lambda:step(1),run=lambda:step(1.1),boom=lambda:boom(3),sting=lambda:sting(),
 rise=lambda:rise(1.0),creak=lambda:creak(1.5,55,34)*.2,click=lambda:np.exp(-tt(.4)*16)*nz(.4,1500,9000),breath=breath,heart=heart,slam=lambda:knock(.75),
 bolt=lambda:np.concatenate([nz(.3,900,5000)*.3,np.exp(-tt(.3)*30)*nz(.3,700,6000)]),whisper=lambda:nz(1.8,900,4000)*np.sin(np.pi*tt(1.8)/1.8)**2)
def mix(c,voice=None):
    N=int(sr*c['dur']);t=np.arange(N)/sr;dry=np.zeros(N);wet=np.zeros(N)
    env=lambda k:np.interp(t,*zip(*c[k])) if c.get(k) else 0
    wind=filt(rng.normal(size=N),120,620);dry+=.32*wind/np.abs(wind).max()*env('wind')*(.6+.4*np.sin(2*np.pi*.11*t+1))
    dry+=.2*sum(np.sin(2*np.pi*f*t+np.sin(2*np.pi*.07*t+i)) for i,f in enumerate((55,55.4,82.2,58.3)))/4*env('drone')
    for q in c['cues']:
        a,n,g=q[:3];w=q[3] if len(q)>3 else 'dry';s=SOUNDS[n]()
        if w!='wet':put(dry,a,s,g)
        if w!='dry':put(wet,a,s,g*(.7 if w=='both' else 1))
    ir=rng.normal(size=int(2.2*sr))*np.exp(-np.arange(int(2.2*sr))/sr*2.8);ir=filt(ir,120,3500);ir/=np.sqrt((ir**2).sum())
    M=1<<int(np.ceil(np.log2(N+len(ir))));o=dry+.9*irfft(rfft(wet,M)*rfft(ir,M),M)[:N]
    if voice is not None:   # تخفت المؤثرات تحت صوت الراوي
        v=np.zeros(N);n=min(N,len(voice));v[:n]=voice[:n];h=int(.05*sr);e=np.sqrt(np.convolve(v**2,np.ones(h)/h,'same'));d=np.clip(e/.05,0,1);k=int(.25*sr);d=np.convolve(d,np.ones(k)/k,'same')
        o=o*(1-.6*d)
    if c.get('cut'):a,b=c['cut'];o*=np.interp(t,[a-.02,a,b-.01,b],[1,0,0,1])
    o*=np.interp(t,[c['dur']-.4,c['dur']-.05],[1,0]);o=np.tanh(1.3*o/np.percentile(np.abs(o),99.95))*(.5 if voice is not None else .85)
    if voice is not None:o+=v*.9
    return o*min(1,.9/np.abs(o).max())
def load(p):
    import subprocess
    return np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',p,'-ac','1','-ar',str(sr),'-f','f32le','-'],capture_output=True,check=True).stdout,np.float32).astype(float)
if __name__=='__main__':
    c=json.load(open(sys.argv[1]));v=load(sys.argv[sys.argv.index('--voice')+1]) if '--voice' in sys.argv else None
    o=mix(c,v);h=wave.open(sys.argv[2],'wb');h.setnchannels(1);h.setsampwidth(2);h.setframerate(sr);h.writeframes((o*32767).astype('<i2').tobytes())
