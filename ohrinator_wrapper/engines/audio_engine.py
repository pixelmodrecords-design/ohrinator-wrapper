"""Shared DRUMINATOR/OHRINATOR drum synthesis engine v1.0.
Extracted/cleaned from Ohrinator FIX9. Jazz snare uses accepted TSS-DRR revision.
"""
import numpy as np
SR=44100
STYLES=('pop','rock','jazz','bossanova','techno','ek001')

def _rr(r=None): return np.random.default_rng() if r is None else r
def _t(d,sr): n=max(1,int(d*sr)); return n,np.arange(n)/sr
def _lp(x,c,sr=SR):
    if not len(x): return x
    a=np.exp(-2*np.pi*c/sr); y=np.empty_like(x); y[0]=(1-a)*x[0]
    for i in range(1,len(x)): y[i]=(1-a)*x[i]+a*y[i-1]
    return y
def _hp(x,c,sr=SR): return x-_lp(x,c,sr)
def _bp(x,lo,hi,sr=SR): return _hp(_lp(x,hi,sr),lo,sr)
def _fade(x,d,sr=SR):
    n=min(len(x),max(1,int(d*sr))); x[-n:]*=np.linspace(1,0,n); return x
def _res(exc,f,d,sr=SR):
    r=np.exp(-1/(sr*d)); a1=2*r*np.cos(2*np.pi*f/sr); a2=-(r*r); y=np.zeros_like(exc)
    for i in range(2,len(exc)): y[i]=exc[i]+a1*y[i-1]+a2*y[i-2]
    return y/(np.max(np.abs(y))+1e-12)
def _finish(x,v=1,drive=None,cut=None,fade=.008,sr=SR):
    if cut:x=_lp(x,cut,sr)
    if drive:x=np.tanh(drive*x)
    return v*_fade(x,fade,sr)

KICK_TONAL={'jazz':(125,40,30,.16,9.5,.84,.78),'bossanova':(125,39,28,.13,9,.82,.30)}
KICK={'pop':(.34,128,48,34,10.5,.30,.14,1.05,1.18),'rock':(.32,122,47,31,11.5,.34,.24,1.16,1.18),'techno':(.38,205,45,58,13.8,.42,.25,1.30,1.00)}
def kick(style='pop',velocity=1,root_hz=None,sr=SR,rng=None):
    r=_rr(rng)
    if style in KICK_TONAL:
        fs,fe,pd,cg,td,g,ton=KICK_TONAL[style]; n,t=_t(.34,sr); f=fe+(fs-fe)*np.exp(-pd*t); ph=2*np.pi*np.cumsum(f)/sr
        root_hz=fe if root_hz is None else root_hz
        x=np.sin(ph)*np.exp(-td*t)+.18*np.sin(2*np.pi*fe*.92*t)*np.exp(-17*t)+ton*.22*np.sin(2*np.pi*root_hz*t)*np.exp(-17*t)
        x+=cg*(.65*np.sin(2*np.pi*235*t)+.35*r.standard_normal(n))*np.exp(-145*t); return g*velocity*x
    d,fs,fe,pd,dec,sub,hit,drive,g=KICK.get(style,KICK['pop']); n,t=_t(d,sr); f=fe+(fs-fe)*np.exp(-pd*t); ph=2*np.pi*np.cumsum(f)/sr
    x=np.sin(ph)*np.exp(-dec*t)+sub*np.sin(2*np.pi*fe*.92*t)*np.exp(-12.5*t)
    if style=='techno': x+=.25*np.sin(2*np.pi*np.cumsum(62+(320-62)*np.exp(-95*t))/sr)*np.exp(-42*t)+hit*np.sign(np.sin(2*np.pi*1450*t))*np.exp(-t/.0018)
    else: x+=.22*np.sin(2*np.pi*fe*1.12*t)*np.exp(-8.8*t)+hit*(.65*_lp(r.standard_normal(n),2500,sr)+.35*np.sin(2*np.pi*180*t))*np.exp(-t/.003)
    return _finish(x,velocity*g,drive,fade=.008,sr=sr)

SN={'pop':(188,.42,.42,.62,.34,25,1.16),'rock':(195,.48,.50,.78,.46,29,1.28),'techno':(210,.38,.46,.70,.55,33,1.38)}
def snare(style='pop',velocity=1,ghost=False,sr=SR,rng=None):
    r=_rr(rng)
    if style=='jazz':
        n,t=_t(.34,sr); body=.095*(np.sin(2*np.pi*182*t)+.16*np.sin(2*np.pi*318*t+.28))*np.exp(-14.5*t); wire=.52*_bp(r.standard_normal(n),1050,5600,sr)*np.exp(-t/.125)
        attack=.035*_bp(r.standard_normal(n),900,3300,sr)*np.exp(-t/.0055)+.018*np.sin(2*np.pi*1450*t)*np.exp(-t/.0058); drr=.075*_bp(r.standard_normal(n),420,1800,sr)*np.exp(-t/.155)
        if ghost: body*=.46; wire*=.48; attack*=.34; drr*=.48
        return _finish(body+wire+attack+drr,velocity,.88,5700,.014,sr)
    if style=='bossanova':
        bf,ng,bg,sg,dec=170,.34,.16,.25,18
        if ghost: ng*=.42; bg*=.5; sg*=.3; dec*=1.35
        n,t=_t(.22,sr); return velocity*(bg*(np.sin(2*np.pi*bf*t)+.28*np.sin(2*np.pi*bf*1.72*t))*np.exp(-dec*t)+ng*r.standard_normal(n)*np.exp(-dec*1.18*t)+sg*(.65*r.standard_normal(n)+.35*np.sin(2*np.pi*2800*t))*np.exp(-180*t))
    f,bg,w,h,c,dec,drive=SN.get(style,SN['pop']); n,t=_t(.20,sr); body=bg*(np.sin(2*np.pi*f*t)+.20*np.sin(2*np.pi*f*1.63*t+.5))*np.exp(-dec*t); wire=w*_bp(r.standard_normal(n),1800,9500,sr)*np.exp(-t/.05)
    impact=_bp(r.standard_normal(n),500,4800,sr)*np.exp(-t/.0028); membrane=np.sin(2*np.pi*f*2.7*t+.8*np.sin(2*np.pi*95*t))*np.exp(-t/.005); crack=c*np.tanh(2.2*_bp(r.standard_normal(n),2500,7800,sr)*np.exp(-t/.00135)); x=np.tanh(drive*(body+wire+h*(.62*impact+.38*membrane)+crack)); x*=.42 if ghost else 1
    return _finish(x,velocity,fade=.008,sr=sr)

def rim_click(style='pop',velocity=1,sr=SR,rng=None):
    r=_rr(rng); n,t=_t(.065,sr); noise=r.standard_normal(n); contact=_bp(noise,450,4200,sr)*np.exp(-t/.0014); body=np.zeros(n)
    for f,a,d,p in zip((760,1035,1420,1915,2670),(.34,.29,.22,.14,.08),(.012,.010,.008,.006,.0045),r.uniform(0,2*np.pi,5)): body+=a*np.sin(2*np.pi*f*t+p)*np.exp(-t/d)
    body+=.10*np.sin(2*np.pi*1117*t+1.2)*np.exp(-t/.007)+.07*np.sin(2*np.pi*2243*t+.4)*np.exp(-t/.005); return _finish(.14*contact+.94*body,velocity,1.12,4800,.005,sr)
def cowbell(style='rock',velocity=1,sr=SR,rng=None):
    r=_rr(rng); n,t=_t(.34,sr); noise=r.standard_normal(n); stick=_bp(noise,350,4300,sr)*np.exp(-t/.0027)+.32*_lp(noise,1050,sr)*np.exp(-t/.0055); contact=_bp(stick,280,2600,sr)+.22*_bp(noise,700,3200,sr)*np.exp(-t/.010)
    modes=sum(w*_res(contact,f,d,sr) for w,f,d in ((.78,445,.072),(.48,685,.058),(.19,1125,.034),(.10,1730,.019))); return _finish(.34*contact*np.exp(-t/.014)+.62*modes*(1-np.exp(-t/.0012))*np.exp(-t/.083),velocity,1.22,3100,.015,sr)
def clap(style='pop',velocity=1,sr=SR,rng=None):
    r=_rr(rng); n,t=_t(.22,sr); env=np.zeros(n)
    for off,a in ((0,1),(.010,.86),(.020,.66),(.031,.45)): u=t-off; m=u>=0; env[m]+=a*(1-np.exp(-u[m]/.00035))*np.exp(-u[m]/.0065)
    burst=_bp(r.standard_normal(n),700,5200,sr)*env; tail=_bp(r.standard_normal(n),900,6500,sr); u=np.maximum(t-.024,0); tail*=(t>=.024)*(1-np.exp(-u/.003))*np.exp(-u/.05); return _finish(.82*burst+.23*tail,velocity,1.35,fade=.008,sr=sr)

def hat(open=False,style='pop',velocity=1,sr=SR,rng=None):
    r=_rr(rng)
    if style in ('jazz','bossanova'):
        ol,cl={'jazz':(.23,.095),'bossanova':(.18,.070)}[style]; n,t=_t(ol if open else cl,sr); x=np.zeros(n)
        for f,a in ((3100,.34),(3650,.28),(4300,.24),(5150,.20),(6200,.16),(7300,.12)): x+=a*np.sin(2*np.pi*f*t+r.random()*2*np.pi)
        x+=.72*r.standard_normal(n); x=x-.72*np.concatenate(([0.],x[:-1])); x*=.94+.06*np.exp(-5*t) if style=='jazz' else 1; dec=({'jazz':14,'bossanova':19} if open else {'jazz':31,'bossanova':48})[style]; return velocity*(.14 if open else .105)*x*np.exp(-dec*t)
    if style=='rock':
        d=.125 if open else .040; dec=.046 if open else .0105; n,t=_t(d,sr); base=.42*_hp(r.standard_normal(n),5000,sr)+.25*_bp(r.standard_normal(n),3300,11000,sr)+.18*_hp(r.choice([-1.,1.],n),5600,sr); metal=(.45*_bp(r.standard_normal(n),5600,12000,sr)+.35*_bp(r.standard_normal(n),7600,14500,sr)+.20*_bp(r.standard_normal(n),4200,9000,sr))*np.exp(-t/(.027 if open else .006)); stick=_bp(r.standard_normal(n),1800,7600,sr)*np.exp(-t/.0012); return _finish(((.60*base+.40*metal) if open else (.68*base+.32*metal))*np.exp(-t/dec)+(.07 if open else .09)*stick,velocity,.96,fade=.0025,sr=sr)
    source='Techno' if style=='pop' else 'Pop'; dc,do,hp,ec,eo={'Pop':(.060,.175,4100,.020,.075),'Techno':(.048,.170,4700,.013,.060)}[source]; n,t=_t(do if open else dc,sr); dec=eo if open else ec; wash=.58*_hp(r.standard_normal(n),hp,sr)+.30*_bp(r.standard_normal(n),2500,8500,sr)+.18*_bp(r.standard_normal(n),6000,12000,sr); mn=r.standard_normal(n); metal=_bp(mn-np.concatenate(([0.],mn[:-1])),3000,12500,sr)*np.exp(-t/.003)
    x=_lp((.82*wash+.18*metal)*np.exp(-t/dec),10500,sr) if source=='Pop' else (.55*wash+.45*_hp(r.choice([-1.,1.],n),5200,sr))*np.exp(-t/dec)+.10*metal; return _finish(x,velocity,.95,fade=.003,sr=sr)

TOMS={'high':(180,132,.140,420,.72,.18,3800),'mid':(132,94,.165,315,.78,.17,3200),'low':(92,66,.200,225,.88,.14,3200)}
def tom(pitch='mid',style='pop',velocity=1,sr=SR,rng=None):
    f0,fe,dec,shell,bg,cg,cut=TOMS.get(pitch,TOMS['mid']); r=_rr(rng); n,t=_t(.38,sr); noise=r.standard_normal(n); stick=_bp(noise,220,3000,sr)*np.exp(-t/.0024)+.22*_lp(noise,850,sr)*np.exp(-t/.005); f=fe+(f0-fe)*np.exp(-15*t); ph=2*np.pi*np.cumsum(f)/sr; membrane=(np.sin(ph)+.18*np.sin(2*ph+.3))*np.exp(-t/dec)*(1-np.exp(-t/.0009)); x=bg*membrane+.18*_res(stick,shell,dec*.52,sr)*np.exp(-t/(dec*.72))+cg*stick; x+=.18*np.sin(ph)*np.exp(-t/.23) if pitch=='low' else 0; return _finish(x,velocity,1.08,cut,.012,sr)
def crash(style='pop',velocity=1,sr=SR,rng=None):
    kind='Rock' if style=='rock' else 'Electronic' if style=='techno' else 'Studio'; d,dec,attack,ma={'Studio':(.72,.24,.18,.72),'Rock':(.88,.31,.25,.82),'Electronic':(.62,.19,.22,.90)}[kind]; r=_rr(rng); n,t=_t(d,sr); wash=sum(w*_bp(r.standard_normal(n),lo,hi,sr) for lo,hi,w in ((1800,5200,.18),(3200,7800,.22),(5200,11000,.20),(7600,15500,.15))); metal=np.zeros(n)
    for lo,hi,w in ((2500,7000,.22),(3800,9200,.25),(5200,12000,.27),(6800,14500,.24),(8500,17000,.18)): a=r.standard_normal(n); metal+=w*_bp(a-np.concatenate(([0.],a[:-1])),lo,hi,sr)
    metal+=.28*_bp(r.standard_normal(n)*r.standard_normal(n),4000,15000,sr); x=(.48*wash+ma*metal)*np.exp(-t/dec)*(.72+.28*np.exp(-t/.060))*(1-np.exp(-t/.0025))+attack*_bp(r.standard_normal(n),900,11000,sr)*np.exp(-t/.0018); drive={'Rock':1.18,'Electronic':1.12,'Studio':1.04}[kind]; return _finish(x,velocity,drive,fade=.015,sr=sr)


# EK-001 percussion model
# Parameters copied from the accepted standalone EK001 Drum Lab PoC v1.
# Four active voices only: kick, snare, closed hi-hat, cowbell.
def _ek001_quantized_decay(n, curve=3.2, levels=16):
    if n <= 0:
        return np.zeros(0, dtype=float)
    t=np.linspace(0.0,1.0,n)
    env=np.exp(-curve*t)
    return np.round(env*(levels-1))/(levels-1)

def _ek001_lfsr(n, seed=0xACE1):
    reg=int(seed)&0xFFFF
    out=np.empty(n,dtype=float)
    for i in range(n):
        bit=((reg>>0)^(reg>>2)^(reg>>3)^(reg>>5))&1
        reg=(reg>>1)|(bit<<15)
        out[i]=1.0 if (reg&1) else -1.0
    return out

def _ek001_square_from_freq(freq, n, sr=SR):
    freq_arr=np.asarray(freq,dtype=float)
    if freq_arr.ndim == 0:
        freq_arr=np.full(n,float(freq_arr))
    phase=2*np.pi*np.cumsum(freq_arr)/sr
    return np.where(np.sin(phase)>=0.0,1.0,-1.0)

def _ek001_normalize(x, peak=.92):
    x=np.asarray(x,dtype=float)
    m=float(np.max(np.abs(x))) if len(x) else 0.0
    if m>peak and m>1e-12:
        x=x*(peak/m)
    return x

def ek001_kick(velocity=1.0,sr=SR):
    dur=.165; n=max(1,int(sr*dur))
    env=_ek001_quantized_decay(n,curve=5.2,levels=16)
    f=np.linspace(43.0,31.0,n)
    sq=_ek001_square_from_freq(f,n,sr)
    click=.18*(1.0-np.minimum(1.0,np.arange(n)/(.004*sr)))
    x=(.96*sq+click)*env
    x=_hp(x,45.0,sr)
    x=np.tanh(1.25*x)/np.tanh(1.25)
    return _ek001_normalize(x,.88)*velocity

def ek001_cowbell(velocity=1.0,sr=SR):
    dur=.115; n=max(1,int(sr*dur))
    env=_ek001_quantized_decay(n,curve=4.2,levels=16)
    sq=_ek001_square_from_freq(1015.0,n,sr)
    zipper=np.empty(n,dtype=float); zipper[0]=env[0]; zipper[1:]=env[1:]-env[:-1]
    x=(.92*sq+.28*zipper)*env
    x=np.tanh(1.45*x)/np.tanh(1.45)
    return _ek001_normalize(x,.90)*velocity

def ek001_snare(velocity=1.0,sr=SR):
    dur=.105; n=max(1,int(sr*dur))
    env=_ek001_quantized_decay(n,curve=5.0,levels=16)
    noise=_ek001_lfsr(n,seed=0xBEEF)
    sq=_ek001_square_from_freq(165.0,n,sr)
    x=(.88*noise+.12*sq)*env
    x=_hp(x,750.0,sr)
    x=_lp(x,14500.0,sr)
    x=np.tanh(1.65*x)/np.tanh(1.65)
    return _ek001_normalize(x,.90)*velocity

def ek001_hihat(velocity=1.0,sr=SR):
    dur=.055; n=max(1,int(sr*dur))
    env=_ek001_quantized_decay(n,curve=6.0,levels=16)
    x=_ek001_lfsr(n,seed=0xCAFE)*env
    x=_hp(x,4200.0,sr)
    x=_lp(x,16500.0,sr)
    x=np.tanh(1.35*x)/np.tanh(1.35)
    return _ek001_normalize(x,.72)*velocity

def ek001_sound(instrument,velocity=1.0,open=False,sr=SR,**kw):
    if instrument=='kick':
        return ek001_kick(velocity,sr)
    if instrument=='snare':
        return ek001_snare(velocity,sr)
    if instrument=='hat' and not open:
        return ek001_hihat(velocity,sr)
    if instrument=='cowbell':
        return ek001_cowbell(velocity,sr)
    # EK-001 has only four reconstructed percussion voices.
    # All other DRUMINATOR rows are deliberately silent in this soundset.
    return np.zeros(1,dtype=float)


def sound(instrument,style='pop',velocity=1,**kw):
    if style=='ek001':
        return ek001_sound(instrument,velocity=velocity,**kw)
    funcs={'kick':kick,'snare':snare,'rim':rim_click,'cowbell':cowbell,'clap':clap,'hat':hat,'tom':tom,'crash':crash}
    if instrument not in funcs: raise ValueError(instrument)
    return funcs[instrument](style=style,velocity=velocity,**kw)
