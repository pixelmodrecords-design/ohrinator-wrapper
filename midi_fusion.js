/* Ohrinator MIDI Fusion – Auswahl- und Mashup-Logik.
   Genre-Definitionen (FUSION_GENRES) teilen sich Prompt Builder und Fusion.
   Läuft im Browser (prompt_builder.html) und in Node (Tests). */
"use strict";

"use strict";
/* ===== Wrapper Turbo Fusion: Kernlogik (reine Funktionen, per Node testbar) ===== */

function mulberry32(seed){
  let a = (seed >>> 0) || 1;
  return function(){
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
const median=a=>{if(!a.length)return 0;const s=[...a].sort((x,y)=>x-y),m=Math.floor(s.length/2);
  return s.length%2?s[m]:(s[m-1]+s[m])/2;};

/* ---------- Rollen (wie im Turbo-Script) ---------- */
const NICHT_TONAL = new Set(["drums","revbecken"]);
function rolleAusProgramm(prog, med=60){
  if(prog===10)return "spieluhr"; if(prog===108)return "kalimba";
  if(prog===70)return "fagott"; if(prog===81)return "lead";
  if(prog>=16&&prog<=23)return "orgel";
  if(prog>=88&&prog<=95)return "pad";
  if([27,28,29].includes(prog))return "gitarre_od";
  if([30,31].includes(prog))return "gitarre_dist";
  if(prog>=24&&prog<=26)return "kalimba";
  if(prog>=32&&prog<=39)return med<55?"bass":"zupfsynth";
  if(prog===119)return "revbecken";
  if(prog>=8&&prog<=15)return "glocke";
  if(prog>=80&&prog<=87)return "lead";
  if(prog>=104&&prog<=111)return "kalimba";
  if(prog>=40&&prog<=43)return "cello";
  if(prog>=44&&prog<=79)return "fagott";
  return "spieluhr";
}

/* ---------- MIDI-Parser (Port aus midi_mashup_II_Turbo.py) ---------- */
function parseMidi(bytes, name){
  const d = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  const txt=(o,n)=>String.fromCharCode(...d.slice(o,o+n));
  if(txt(0,4)!=="MThd") throw new Error("keine MIDI-Datei");
  const u32=o=>((d[o]<<24)|(d[o+1]<<16)|(d[o+2]<<8)|d[o+3])>>>0;
  const u16=o=>(d[o]<<8)|d[o+1];
  const hl=u32(4), ntr=u16(10); let div=u16(12);
  if(div&0x8000||div===0) div=480;
  let pos=8+hl;
  const tempi=[], ev=[], progs={}; let taktart=null;
  const vlq=(b,p)=>{let v=0;while(true){const c=b[p++];v=(v<<7)|(c&0x7f);if(!(c&0x80))return[v,p];}};
  for(let trk=0;trk<ntr;trk++){
    if(txt(pos,4)!=="MTrk") break;
    const ln=u32(pos+4), tr=d.slice(pos+8,pos+8+ln); pos+=8+ln;
    let p=0,tick=0,rs=null;
    while(p<tr.length){
      let dt; [dt,p]=vlq(tr,p); tick+=dt;
      const s=tr[p];
      if(s===0xFF){
        const ty=tr[p+1]; let l,p2; [l,p2]=vlq(tr,p+2);
        if(ty===0x51&&l===3) tempi.push([tick,(tr[p2]<<16)|(tr[p2+1]<<8)|tr[p2+2]]);
        if(ty===0x58&&l>=2&&!taktart) taktart=[tr[p2],2**tr[p2+1]];
        p=p2+l; if(ty===0x2F) break; continue;
      }
      if(s===0xF0||s===0xF7){let l,p2;[l,p2]=vlq(tr,p+1);p=p2+l;continue;}
      if(s&0x80){rs=s;p++;}
      if(rs===null) break;
      const k=rs&0xF0, ch=rs&0x0F; let a,b;
      if(k===0xC0||k===0xD0){a=tr[p];b=0;p+=1;} else {a=tr[p];b=tr[p+1];p+=2;}
      if(k===0xC0){ if(!(ch in progs)) progs[ch]=a; }
      else if(k===0x90&&b>0) ev.push([tick,1,ch,a,b]);
      else if(k===0x80||k===0x90) ev.push([tick,0,ch,a,0]);
    }
  }
  ev.sort((x,y)=>x[0]-y[0]||x[1]-y[1]);
  const offen={}, noten=[];
  for(const [tick,kind,ch,pit,vel] of ev){
    const key=ch+":"+pit;
    if(kind===1){(offen[key]=offen[key]||[]).push([tick,vel]);}
    else if(offen[key]&&offen[key].length){
      const [st,v]=offen[key].shift();
      noten.push({t:st/div,dur:Math.max(0.05,(tick-st)/div),ch,pit,vel:v});
    }
  }
  for(const key in offen) for(const [st,v] of offen[key]){
    const [ch,pit]=key.split(":").map(Number);
    noten.push({t:st/div,dur:0.5,ch,pit,vel:v});
  }
  noten.sort((a,b)=>a.t-b.t);
  const kanaele={};
  for(const n of noten){
    if(!kanaele[n.ch]) kanaele[n.ch]={ch:n.ch,prog:progs[n.ch]??0,noten:[]};
    kanaele[n.ch].noten.push(n);
  }
  for(const ch in kanaele){
    const k=kanaele[ch];
    k.median=median(k.noten.map(n=>n.pit));
    k.rolle = k.ch===9 ? "drums" : rolleAusProgramm(k.prog,k.median);
  }
  let laenge=0; for(const n of noten) laenge=Math.max(laenge,n.t+n.dur);
  tempi.sort((a,b)=>a[0]-b[0]);
  const bpmMeta = tempi.length?60e6/tempi[0][1]:120;
  let bpm=null;
  for(const [,us] of tempi){const b=60e6/us; if(b>=50&&b<=240){bpm=b;break;}}
  if(bpm===null&&bpmMeta>0){
    let k=1;
    while(bpmMeta*k<60&&k<64)k*=2;
    while(bpmMeta*k>200&&k>1)k=Math.floor(k/2);
    if(k!==1){
      for(const n of noten){n.t*=k;n.dur*=k;}
      laenge*=k;
    }
    bpm=bpmMeta*k;
  }
  const ons=[...new Set(noten.filter(n=>n.ch!==9).map(n=>Math.round(n.t*1000)/1000))].sort((a,b)=>a-b);
  let ab=[]; for(let i=1;i<ons.length;i++)ab.push(ons[i]-ons[i-1]);
  const abLang=ab.filter(x=>x>=0.1);
  ab = abLang.length>=4?abLang:ab.filter(x=>x>0.02);
  const abstand = ab.length>=4?median(ab):0.25;
  let barB=4;
  if(taktart) barB=clamp(taktart[0]*4/taktart[1],1,8);
  const info={name:name||"unbenannt.mid",kanaele:Object.values(kanaele).sort((a,b)=>a.ch-b.ch),
    laenge,bpm,bpmMeta,abstand,barB};
  const [ton,modus]=erkenneTonart(info.kanaele.flatMap(k=>NICHT_TONAL.has(k.rolle)?[]:k.noten));
  info.tonika=ton; info.modus=modus;
  findeMelodie(info);
  return info;
}

/* ---------- Tonart (Krumhansl, wie im Turbo) ---------- */
const DUR_P=[6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88];
const MOLL_P=[6.33,2.68,3.52,5.38,2.60,3.53,2.54,4.75,3.98,2.69,3.34,3.17];
const NOTENNAMEN=["C","C#","D","Eb","E","F","F#","G","Ab","A","Bb","H"];
const tonartText=(ton,modus)=>NOTENNAMEN[((ton%12)+12)%12]+"-"+(modus==="dur"?"Dur":"Moll");
function erkenneTonart(noten){
  const pc=new Array(12).fill(0);
  for(const n of noten) pc[((n.pit%12)+12)%12]+=n.dur*n.vel;
  if(pc.reduce((a,b)=>a+b,0)===0) return [0,"dur"];
  const korr=(x,y)=>{
    const mx=x.reduce((a,b)=>a+b,0)/12, my=y.reduce((a,b)=>a+b,0)/12;
    let z=0,a=0,b=0;
    for(let i=0;i<12;i++){z+=(x[i]-mx)*(y[i]-my);a+=(x[i]-mx)**2;b+=(y[i]-my)**2;}
    return z/(Math.sqrt(a*b)||1e-9);
  };
  let beste=-9,tonika=0,modus="dur";
  for(let ton=0;ton<12;ton++) for(const [prof,m] of [[DUR_P,"dur"],[MOLL_P,"moll"]]){
    const rot=prof.map((_,i)=>prof[(i-ton+12)%12]);
    const c=korr(pc,rot);
    if(c>beste){beste=c;tonika=ton;modus=m;}
  }
  return [tonika,modus];
}
const wurzelVon=(ton,modus)=>modus==="dur"?((ton%12)+12)%12:(ton+3)%12;
function leiterMenge(ton,modus){
  const w=wurzelVon(ton,modus), s=new Set([0,2,4,5,7,9,11].map(x=>(w+x)%12));
  if(modus==="moll") s.add((ton+11)%12);
  return s;
}

/* ---------- Melodie-Erkennung (wie im Turbo) ---------- */
const MELODIE_AUSGESCHLOSSEN=new Set(["bass","pad","drums","revbecken"]);
function melodieScores(info){
  let kand=info.kanaele.filter(k=>!MELODIE_AUSGESCHLOSSEN.has(k.rolle)&&k.noten.length>=8);
  if(!kand.length) kand=info.kanaele.filter(k=>!NICHT_TONAL.has(k.rolle));
  const bar=info.barB, nbars=Math.max(1,Math.floor(info.laenge/bar)+1);
  const rang=[...kand].sort((a,b)=>a.median-b.median);
  const scores={};
  for(const k of kand){
    const noten=[...k.noten].sort((a,b)=>a.t-b.t);
    const abdeck=new Set(noten.map(n=>Math.floor(n.t/bar))).size/nbars;
    let poly=0,ende=-1;
    for(const n of noten){if(n.t<ende-0.02)poly++; ende=Math.max(ende,n.t+n.dur);}
    const mono=1-poly/Math.max(1,noten.length);
    const hoehe=rang.length>1?rang.indexOf(k)/(rang.length-1):1;
    scores[k.ch]=0.45*Math.min(1,abdeck)+0.30*mono+0.25*hoehe;
  }
  return scores;
}
function findeMelodie(info){
  const scores=melodieScores(info);
  info.melodieScores=scores;
  let beste=null,bs=-1;
  for(const ch in scores) if(scores[ch]>bs){bs=scores[ch];beste=Number(ch);}
  info.melodieKanal=beste;
  info.melodieScore=beste===null?0:bs;
  const k=info.kanaele.find(x=>x.ch===beste);
  info.melodieRolle=k?k.rolle:null;
  return info;
}


/* ---------- Instrumenten-Mapping ---------- */
const GM_NAH=[
 "piano","piano","electric_piano","casio_honky_tonk","electric_piano","rhodes","pt20_harpsichord","chip_keys",
 "ek001_music_box","glockenspiel","ek001_music_box","glockenspiel","kalimba","xylophone","church_bells","ek001_banjo",
 "organ","ek001_organ","organ","pt20_organ","mt70_jazz_organ_1","organ","ek001_organ","organ",
 "clean_guitar","ek001_guitar","bossa_guitar","rock_guitar","clean_guitar","rock_guitar","rock_guitar","rock_guitar",
 "electric_bass","electric_bass","synth_bass","synth_bass","contrabass","chip_bass","synth_bass","synth_bass",
 "strings","strings","cello","contrabass","electronic_strings","synth_pluck","kalimba","strings",
 "strings","electronic_strings","synth_chords","legacy_pad","voice_aah","mt70_chorus","voice_aah","synth_chords",
 "ek001_horn","pt20_horn","ek001_horn","pt20_horn","ek001_horn","synth_lead","synth_lead","synth_lead",
 "saxophone","saxophone","saxophone","saxophone","mt70_wood_wind","mt70_wood_wind","bassoon","mt70_wood_wind",
 "flute","ek001_flute","pt20_flute","flute","mt70_wood_wind","flute","ek001_flute","flute",
 "synth_lead","acid_synth","synth_lead","chip_synth","techno_synth","synth_lead","acid_synth","synth_lead",
 "legacy_pad","legacy_pad","electronic_strings","synth_chords","legacy_pad","electronic_strings","legacy_pad","synth_chords",
 "chip_synth","acid_synth","techno_synth","synth_pluck","chip_synth","acid_synth","techno_synth","synth_pluck",
 "ek001_banjo","ek001_banjo","kalimba","ek001_flute","kalimba","ek001_horn","violin_bowed","saxophone",
 "glockenspiel","xylophone","church_bells","synth_pluck","synth_pluck","synth_pluck","chip_bass","reverse_cymbal",
 "chip_synth","chip_synth","chip_synth","chip_synth","chip_synth","chip_synth","chip_synth","chip_synth"];
const FAMILIE={spieluhr:"ek001_music_box",kalimba:"kalimba",glocke:"glockenspiel",bass:"synth_bass",
  fagott:"bassoon",lead:"synth_lead",orgel:"organ",pad:"legacy_pad",gitarre_od:"rock_guitar",
  gitarre_dist:"rock_guitar",cello:"cello",zupfsynth:"synth_pluck",revbecken:"reverse_cymbal"};
const FREI_MELODIE=["piano","electric_piano","rhodes","organ","synth_lead","acid_synth","chip_synth",
  "ek001_music_box","kalimba","glockenspiel","xylophone","flute","saxophone","strings","violin_bowed",
  "clean_guitar","rock_guitar","ek001_banjo","synth_pluck","voice_aah","mt70_chorus","bassoon","cello"];
const FREI_BASS=["synth_bass","electric_bass","chip_bass","contrabass"];
const BASS_IDS=new Set(["synth_bass","electric_bass","chip_bass","contrabass"]);
function instrumentFuer(kanal, mapping, rng){
  if(kanal.prog===119||kanal.rolle==="revbecken") return "reverse_cymbal";
  if(mapping==="familien") return FAMILIE[kanal.rolle]||"ek001_music_box";
  if(mapping==="frei"){
    const liste=kanal.rolle==="bass"?FREI_BASS:FREI_MELODIE;
    return liste[Math.floor(rng()*liste.length)];
  }
  let id=GM_NAH[clamp(kanal.prog,0,127)]||"piano";
  if(kanal.rolle==="zupfsynth") id="synth_pluck";
  if(kanal.rolle==="bass"&&!BASS_IDS.has(id)) id="synth_bass";
  return id;
}
/* GM-Drumnoten -> Wrapper-Drums */
function drumFuer(pit){
  if([35,36].includes(pit))return{drum:"kick"};
  if([38,40].includes(pit))return{drum:"snare"};
  if(pit===37)return{drum:"rim"};
  if(pit===39)return{drum:"clap"};
  if([42,44].includes(pit))return{drum:"hat"};
  if([46,26].includes(pit))return{drum:"hat",open:true};
  if([41,43].includes(pit))return{drum:"tom",pitch:"low"};
  if([45,47].includes(pit))return{drum:"tom",pitch:"mid"};
  if([48,50].includes(pit))return{drum:"tom",pitch:"high"};
  if([49,52,55,57].includes(pit))return{drum:"crash"};
  if([51,53,59].includes(pit))return{drum:"hat",open:true};
  if(pit===54)return{drum:"hat"};
  if(pit===56)return{drum:"cowbell"};
  if(pit===75)return{drum:"rim"};
  if(pit>=60&&pit<=66)return{drum:"tom",pitch:pit<63?"high":"low"};
  if(pit>=67&&pit<=72)return{drum:"cowbell"};
  return{drum:"hat"};
}

/* ---------- Arrangement ---------- */
function waehleDehnung(info,bpm){
  let d=1;
  if(info.bpm){
    let best=1e9;
    for(const x of [0.5,1,2]){
      const s=Math.abs(Math.log(bpm/(info.bpm*x)))+(x!==1?0.15:0);
      if(s<best){best=s;d=x;}
    }
  }
  while(info.abstand*d<0.2&&d<4)d*=2;
  while(info.abstand*d>1.5&&d>0.25)d/=2;
  return d;
}
function waehlePhrase(rng,noten,bar,laenge,nTakte){
  const gesamt=Math.max(1,Math.floor(laenge/bar));
  const n=Math.min(nTakte,gesamt);
  let beste=null,bs=-1;
  for(let i=0;i<60;i++){
    const b0=rng()<0.35?0:Math.floor(rng()*Math.max(1,gesamt-n+1));
    const a=b0*bar,e=a+n*bar;
    const fen=noten.filter(x=>x.t>=a&&x.t<e);
    if(fen.length<Math.max(4,n*2))continue;
    if(!fen.some(x=>x.t<a+bar))continue;
    const ueber=fen.filter(x=>x.t+x.dur>e+0.15*bar).length;
    const belegt=new Set(fen.map(x=>Math.floor((x.t-a)/bar))).size/n;
    const score=belegt+(ueber===0?0.6:0)+(b0===0?0.2:0);
    if(score>bs){bs=score;beste={start:a,takte:n};}
  }
  if(beste)return beste;
  const erster=noten.length?noten[0].t:0;
  return{start:Math.floor(erster/bar)*bar,takte:Math.min(n,gesamt)};
}
function waehleAusschnitt(rng,noten,laengeQuelle,fenster,raster){
  const mind=noten.length>100?8:4, kandidaten=[];
  for(let i=0;i<10;i++){
    let s=rng()*Math.max(0,laengeQuelle-fenster);
    if(raster>0)s=Math.round(s/raster)*raster;
    const anz=noten.filter(n=>n.t>=s&&n.t<s+fenster).length;
    kandidaten.push({s,anz});
  }
  const gut=kandidaten.filter(c=>c.anz>=mind);
  return gut.length?gut[Math.floor(rng()*gut.length)].s
    :kandidaten.reduce((a,b)=>b.anz>a.anz?b:a).s;
}
const vel3=v=>v<45?1:(v<90?2:3);
const r3=v=>Math.round(v*1000)/1000;

function baueArrangement(dateien, opt){
  const o=Object.assign({bpmModus:"auto",bpm:112,takte:8,chaos:0.5,maxBeg:4,
    bassGarantie:true,intro:true,outro:true,mapping:"originalnah",drums:"fremd",
    reihenfolge:"seed",seed:42},opt||{});
  const rng=mulberry32(Number(o.seed)||1);
  const bpm=o.bpmModus==="fest"?clamp(Number(o.bpm)||112,40,220):88+rng()*50;
  const gewaehlt=dateien.filter(f=>f.gewaehlt!==false&&f.melodieKanal!==null&&f.melodieKanal!==undefined);
  if(!gewaehlt.length) throw new Error("Keine Datei mit erkannter Melodie gewählt.");
  for(const f of dateien) f.dehn=waehleDehnung(f,bpm);
  const reihenfolge=[...gewaehlt];
  if(o.reihenfolge==="seed")
    for(let i=reihenfolge.length-1;i>0;i--){const j=Math.floor(rng()*(i+1));[reihenfolge[i],reihenfolge[j]]=[reihenfolge[j],reihenfolge[i]];}
  const blockBeats=o.takte*4;
  const schwelle=0.98-o.chaos*0.16;           /* Chaos 0,5 -> 0,90 wie im Turbo */
  const tracks=new Map();                      /* key -> track */
  const plan=[], sections=[];
  let t=0, wurzelAlt=null, letzterTon=0, letzterModus="dur", letzteMelodieInstr="piano";
  const panFolge=[-0.35,0.35,-0.55,0.55,-0.2,0.2]; let panIdx=0;

  function track(key,name,type,instrument,gain,pan){
    if(!tracks.has(key)){
      let eindeutigerName=name, nr=2;
      const vorhandene=new Set([...tracks.values()].map(x=>x.name));
      while(vorhandene.has(eindeutigerName))eindeutigerName=name+" "+(nr++);
      const tr={name:eindeutigerName,type,gain,pan,events:[]};
      if(instrument)tr.instrument=instrument;
      if(type==="drums")tr.style=(typeof o!=="undefined"&&o.drumStil)||"rock";
      tracks.set(key,tr);
    }
    return tracks.get(key);
  }
  function notenSetzen(fenster,s0,dehn,startBeat,laengeBeats,shift,ziel,erlaubt){
    let gesetzt=0;
    for(const n of fenster){
      const tp=startBeat+(n.t-s0)*dehn;
      if(tp>=startBeat+laengeBeats)continue;
      const pit=clamp(Math.round(n.pit+shift),0,127);
      if(erlaubt&&!erlaubt.has(((pit%12)+12)%12))continue;
      ziel.events.push({beat:r3(tp),note:pit,beats:r3(Math.max(0.05,Math.min(n.dur*dehn,startBeat+laengeBeats-tp))),velocity:vel3(n.vel)});
      gesetzt++;
    }
    return gesetzt;
  }
  function drumsSetzen(fenster,s0,dehn,startBeat,laengeBeats){
    const ziel=track("drums","Drums","drums",null,0.52,0);
    let gesetzt=0;
    for(const n of fenster){
      const tp=startBeat+(n.t-s0)*dehn;
      if(tp>=startBeat+laengeBeats)continue;
      const d=drumFuer(n.pit);
      const ev={beat:r3(tp),drum:d.drum,velocity:r3(clamp(n.vel/100,0.15,1.3))};
      if(d.open)ev.open=true; if(d.pitch)ev.pitch=d.pitch;
      ziel.events.push(ev); gesetzt++;
    }
    return gesetzt;
  }
  function fremdSuche(ausser,rolleWunsch,fensterBeats,erlaubt,melPcp){
    if(o.chaos<=0.03)return null;   /* Chaos 0 = nur eigene Begleitung */
    const kand=[];
    for(const f of dateien){
      if(f===ausser)continue;
      for(const k of f.kanaele){
        if(k.noten.length<4)continue;
        if(rolleWunsch==="bass"&&k.rolle!=="bass")continue;
        if(rolleWunsch==="drums"&&k.rolle!=="drums")continue;
        if(rolleWunsch==="melodisch"&&(NICHT_TONAL.has(k.rolle)||k.rolle==="bass"))continue;
        kand.push({f,k});
      }
    }
    if(!kand.length)return null;
    if(rolleWunsch==="drums"){
      const {f,k}=kand[Math.floor(rng()*kand.length)];
      const qf=fensterBeats/f.dehn;
      return{f,k,start:waehleAusschnitt(rng,k.noten,f.laenge,qf,f.barB),qf,shift:0,passung:1};
    }
    let beste=null,bs=-1;
    for(let i=0;i<16;i++){
      const {f,k}=kand[Math.floor(rng()*kand.length)];
      const qf=fensterBeats/f.dehn;
      const st=waehleAusschnitt(rng,k.noten,f.laenge,qf,f.barB);
      const fen=k.noten.filter(n=>n.t>=st&&n.t<st+qf);
      if(fen.length<4)continue;
      const q=new Array(12).fill(0);
      for(const n of fen)q[((n.pit%12)+12)%12]+=n.dur*n.vel;
      const summe=q.reduce((a,b)=>a+b,0); if(summe<=0)continue;
      for(let s=0;s<12;s++){
        let drin=0; for(const pc of erlaubt)drin+=q[((pc-s)%12+12)%12];
        const frac=drin/summe;
        if(frac<schwelle)continue;
        let dot=0,nq=0,nm=0;
        for(let pc=0;pc<12;pc++){const qs=q[((pc-s)%12+12)%12];dot+=melPcp[pc]*qs;nq+=qs*qs;nm+=melPcp[pc]*melPcp[pc];}
        const cos=dot/(Math.sqrt(nq*nm)+1e-9);
        const ss=s>6?s-12:s;
        const sc=0.7*frac+0.3*cos-0.004*Math.abs(ss);
        if(sc>bs){bs=sc;beste={f,k,start:st,qf,shift:ss,passung:frac};}
      }
    }
    return beste;
  }

  function blockBauen(f, istIntro){
    const melKanal=f.kanaele.find(k=>k.ch===f.melodieKanal);
    const laengeBeats=istIntro?16:blockBeats;
    const nQuellTakte=Math.max(1,Math.round(laengeBeats/(f.barB*f.dehn)));
    const phrase=waehlePhrase(rng,melKanal.noten,f.barB,f.laenge,nQuellTakte);
    const qFenster=nQuellTakte*f.barB;
    const melFenster=melKanal.noten.filter(n=>n.t>=phrase.start&&n.t<phrase.start+qFenster);
    const eigenKanaele=f.kanaele.filter(k=>k.ch!==f.melodieKanal&&!NICHT_TONAL.has(k.rolle));
    const tonNoten=[...melFenster,...eigenKanaele.flatMap(k=>k.noten.filter(n=>n.t>=phrase.start&&n.t<phrase.start+qFenster))];
    let [tonW,modusW]=tonNoten.length>=6?erkenneTonart(tonNoten):[f.tonika,f.modus];
    const rW=wurzelVon(tonW,modusW);
    let shift=0;
    if(wurzelAlt!==null){
      if(rng()<o.chaos*0.45){
        const delta=Math.floor(rng()*12);
        shift=(wurzelAlt+delta-rW)%12; if(shift>6)shift-=12;
      }else{
        const opten=[0,7,5].map(delta=>{
          let s=(wurzelAlt+delta-rW)%12; if(s>6)s-=12;
          return{s,w:(delta===0?3:2)/(1+Math.abs(s)/4)};
        });
        let r=rng()*opten.reduce((a,x)=>a+x.w,0);
        for(const x of opten){r-=x.w; if(r<=0){shift=x.s;break;}}
      }
    }
    const ton=((tonW+shift)%12+12)%12, modus=modusW;
    const erlaubt=leiterMenge(ton,modus);
    const melPcp=new Array(12).fill(0);
    for(const n of melFenster)melPcp[(((n.pit+shift)%12)+12)%12]+=n.dur*n.vel;
    const begleitung=[];
    let stimmen=0;

    if(!istIntro){
      const instr=instrumentFuer(melKanal,o.mapping,rng);
      letzteMelodieInstr=instr;
      const med=median(melFenster.map(n=>n.pit+shift));
      const okt=Math.round((65-med)/12)*12;
      const ziel=track("mel:"+instr,"Melodie "+instr,"instrument",instr,0.55,0);
      notenSetzen(melFenster,phrase.start,f.dehn,t,laengeBeats,shift+okt,ziel,null);
    }
    /* Drums */
    if(o.drums!=="aus"&&stimmen<o.maxBeg){
      const eigenDrums=f.kanaele.find(k=>k.rolle==="drums");
      let gesetzt=0, quelle=null;
      if(eigenDrums&&(o.drums==="eigen"||rng()>o.chaos*0.2)){
        gesetzt=drumsSetzen(eigenDrums.noten.filter(n=>n.t>=phrase.start&&n.t<phrase.start+qFenster),
          phrase.start,f.dehn,t,laengeBeats);
        quelle=f.name+" (eigene)";
      }
      if(!gesetzt&&o.drums==="fremd"){
        const fr=fremdSuche(f,"drums",laengeBeats,erlaubt,melPcp);
        if(fr){
          gesetzt=drumsSetzen(fr.k.noten.filter(n=>n.t>=fr.start&&n.t<fr.start+fr.qf),
            fr.start,fr.f.dehn,t,laengeBeats);
          quelle=fr.f.name+" (fremd)";
        }
      }
      if(gesetzt){begleitung.push("Drums ← "+quelle);stimmen++;}
    }
    /* Bass */
    let hatBass=false;
    if(stimmen<o.maxBeg){
      const eigenBass=f.kanaele.find(k=>k.rolle==="bass"&&k.ch!==f.melodieKanal);
      const bassFenster=eigenBass?eigenBass.noten.filter(n=>n.t>=phrase.start&&n.t<phrase.start+qFenster):[];
      if(eigenBass&&bassFenster.length>=2&&rng()>o.chaos*0.15){
        const instr=instrumentFuer(eigenBass,o.mapping,rng);
        const ziel=track("bass:"+instr,"Bass "+instr,"instrument",instr,0.48,0);
        const med=median(bassFenster.map(n=>n.pit+shift));
        const okt=Math.round((41-med)/12)*12;
        hatBass=notenSetzen(bassFenster,phrase.start,f.dehn,t,laengeBeats,shift+okt,ziel,null)>0;
        if(hatBass){begleitung.push(instr+" ← "+f.name+" (eigener Bass)");stimmen++;}
      }
      if(!hatBass&&o.chaos>0.03){
        const fr=fremdSuche(f,"bass",laengeBeats,erlaubt,melPcp);
        if(fr){
          const instr=instrumentFuer(fr.k,o.mapping,rng);
          const ziel=track("bass:"+instr,"Bass "+instr,"instrument",instr,0.48,0);
          const fen=fr.k.noten.filter(n=>n.t>=fr.start&&n.t<fr.start+fr.qf);
          const med=median(fen.map(n=>n.pit+fr.shift));
          const okt=Math.round((41-med)/12)*12;
          hatBass=notenSetzen(fen,fr.start,fr.f.dehn,t,laengeBeats,fr.shift+okt,ziel,erlaubt)>0;
          if(hatBass){begleitung.push(instr+" ← "+fr.f.name+" (fremder Bass, "+Math.round(fr.passung*100)+" %)");stimmen++;}
        }
      }
      if(!hatBass&&o.bassGarantie){
        const ziel=track("bass:synth_bass","Bass synth_bass","instrument","synth_bass",0.45,0);
        const grund=36+(((ton%12)+12)%12);
        for(let b=0;b<laengeBeats;b+=4){
          ziel.events.push({beat:r3(t+b),note:grund,beats:1.9,velocity:2});
          if(b+2<laengeBeats)ziel.events.push({beat:r3(t+b+2),note:grund,beats:1.9,velocity:2});
        }
        hatBass=true; begleitung.push("synth_bass ← generierte Grundtöne (Bass-Garantie)"); stimmen++;
      }
    }
    /* Melodische Begleitung, kanalweise */
    const eigenKand=eigenKanaele
      .filter(k=>k.rolle!=="bass")
      .map(k=>({k,fen:k.noten.filter(n=>n.t>=phrase.start&&n.t<phrase.start+qFenster)}))
      .filter(x=>x.fen.length>=3)
      .sort((a,b)=>Math.abs(a.fen.length-140)-Math.abs(b.fen.length-140));
    let eigenIdx=0, versuche=0;
    while(stimmen<o.maxBeg&&versuche<12){
      versuche++;
      const fremdWunsch=rng()<o.chaos*0.45;
      if(fremdWunsch||eigenIdx>=eigenKand.length){
        if(o.chaos<=0.03&&eigenIdx<eigenKand.length){/* eigene nehmen */}
        else{
          const fr=fremdSuche(f,"melodisch",laengeBeats,erlaubt,melPcp);
          if(fr){
            const instr=instrumentFuer(fr.k,o.mapping,rng);
            const pan=panFolge[panIdx++%panFolge.length];
            const ziel=track("beg:"+instr+":"+pan,"Begleitung "+instr,"instrument",instr,0.26,pan);
            const fen=fr.k.noten.filter(n=>n.t>=fr.start&&n.t<fr.start+fr.qf);
            const med=median(fen.map(n=>n.pit+fr.shift));
            const okt=Math.round((62-med)/12)*12;
            if(notenSetzen(fen,fr.start,fr.f.dehn,t,laengeBeats,fr.shift+okt,ziel,erlaubt)>0){
              begleitung.push(instr+" ← "+fr.f.name+" (fremd, "+Math.round(fr.passung*100)+" %)");
              stimmen++; continue;
            }
          }
          if(eigenIdx>=eigenKand.length)break;
        }
      }
      if(eigenIdx<eigenKand.length){
        const {k,fen}=eigenKand[eigenIdx++];
        const instr=instrumentFuer(k,o.mapping,rng);
        const pan=panFolge[panIdx++%panFolge.length];
        const ziel=track("beg:"+instr+":"+pan,"Begleitung "+instr,"instrument",instr,0.27,pan);
        const med=median(fen.map(n=>n.pit+shift));
        const okt=Math.round((62-med)/12)*12;
        if(notenSetzen(fen,phrase.start,f.dehn,t,laengeBeats,shift+okt,ziel,null)>0){
          begleitung.push(instr+" ← "+f.name+" (Kanal "+k.ch+")");
          stimmen++;
        }
      }
    }
    /* Reverse-Becken der eigenen Datei */
    const rev=f.kanaele.find(k=>k.prog===119||k.rolle==="revbecken");
    if(rev){
      const fen=rev.noten.filter(n=>n.t>=phrase.start&&n.t<phrase.start+qFenster);
      if(fen.length){
        const ziel=track("rev","Reverse-Becken","instrument","reverse_cymbal",0.35,0);
        if(notenSetzen(fen,phrase.start,f.dehn,t,laengeBeats,0,ziel,null)>0)
          begleitung.push("reverse_cymbal ← "+f.name);
      }
    }
    const takteBlock=laengeBeats/4;
    sections.push({name:(istIntro?"Intro":f.name.replace(/\.(mid|midi)$/i,""))+" ("+tonartText(ton,modus)+")",
      start_bar:Math.floor(t/4)+1,bars:takteBlock});
    plan.push({block:plan.length+1,datei:f.name,intro:istIntro,tonart:tonartText(ton,modus),
      melodie:istIntro?"— (Intro)":(melKanal.rolle+" Kanal "+melKanal.ch),begleitung});
    wurzelAlt=wurzelVon(ton,modus); letzterTon=ton; letzterModus=modus;
    t+=laengeBeats;
  }

  if(o.intro) blockBauen(reihenfolge[0],true);
  for(const f of reihenfolge) blockBauen(f,false);
  if(o.outro){
    const iv=letzterModus==="dur"?[0,2,4,5,7,9,11]:[0,2,3,5,7,8,10];
    const grad=k=>{const okt=Math.floor(k/7),d=((k%7)+7)%7;return 60+letzterTon+iv[d]+12*okt;};
    const mel=track("mel:"+letzteMelodieInstr,"Melodie "+letzteMelodieInstr,"instrument",letzteMelodieInstr,0.55,0);
    const pad=track("beg:legacy_pad:0","Begleitung legacy_pad","instrument","legacy_pad",0.3,0);
    const bass=track("bass:synth_bass","Bass synth_bass","instrument","synth_bass",0.48,0);
    const phrasen=[[[0,1,4],[1,1,2],[2,1,4],[3,1,5]],[[0,1.5,5],[1.5,0.5,3],[2,1,5],[3,1,7]],[[0,1,6],[1,1,4],[2,1,1],[3,1,-1]]];
    const akkorde=[0,3,4,0];
    for(let i=0;i<3;i++)for(const [pos,dur,k] of phrasen[i])
      mel.events.push({beat:r3(t+i*4+pos),note:clamp(grad(k),0,127),beats:r3(dur*0.97),velocity:3});
    mel.events.push({beat:r3(t+12),note:clamp(grad(0),0,127),beats:5.5,velocity:3});
    for(let i=0;i<4;i++){
      const r=akkorde[i], dauer=i===3?5.5:3.9;
      for(const k of [r,r+2,r+4])
        pad.events.push({beat:r3(t+i*4),note:clamp(grad(k)-12,0,127),beats:dauer,velocity:2});
      const grund=36+(((letzterTon+iv[r])%12)+12)%12;
      if(i===3)bass.events.push({beat:r3(t+i*4),note:grund,beats:dauer,velocity:3});
      else for(const pos of [0,2])bass.events.push({beat:r3(t+i*4+pos),note:grund,beats:1.9,velocity:2});
    }
    const drums=tracks.get("drums");
    if(drums&&o.drums!=="aus"){
      drums.events.push({beat:r3(t+12),drum:"kick",velocity:1.1});
      drums.events.push({beat:r3(t+12),drum:"crash",velocity:0.9});
    }
    sections.push({name:"Outro ("+tonartText(letzterTon,letzterModus)+")",start_bar:Math.floor(t/4)+1,bars:4});
    plan.push({block:plan.length+1,datei:"Outro",intro:false,tonart:tonartText(letzterTon,letzterModus),
      melodie:"Schlussmelodie",begleitung:["legacy_pad + synth_bass, Schlussakkord"]});
    t+=16;
  }
  if(o.genreCore&&o.genreCore.length){
    const bassIds=["synth_bass","electric_bass","contrabass","chip_bass"];
    const padIds=["legacy_pad","electronic_strings","strings","synth_chords","mt70_chorus"];
    const waehle=(ids,fallback)=>o.genreCore.find(i=>ids.includes(i))||fallback;
    for(const tr of tracks.values()){
      if(tr.type!=="instrument")continue;
      if(tr.name.startsWith("Bass"))tr.instrument=waehle(bassIds,"synth_bass");
      else if(tr.name.startsWith("Pad"))tr.instrument=waehle(padIds,o.genreCore[o.genreCore.length-1]);
      else if(tr.name.startsWith("Lead A"))tr.instrument=o.genreCore[0];
      else if(tr.name.startsWith("Lead"))tr.instrument=o.genreCore[Math.min(2,o.genreCore.length-1)];
      else if(tr.name.startsWith("Textur"))tr.instrument=o.genreCore[Math.min(1,o.genreCore.length-1)];
      const rolle=tr.name.match(/^(Lead [ABC]|Pad \(Zusatz\)|Pad|Bass|Textur)/);
      tr.name=(rolle?rolle[1]:tr.name.split(" ")[0])+" "+tr.instrument;
    }
    const gesehen=new Set();
    for(const tr of tracks.values()){
      let name=tr.name,nr=2;
      while(gesehen.has(name))name=tr.name+" "+(nr++);
      tr.name=name; gesehen.add(name);
    }
  }
  const trackListe=[...tracks.values()].filter(tr=>tr.events.length);
  for(const tr of trackListe)tr.events.sort((a,b)=>a.beat-b.beat);
  return{bpm:Math.round(bpm*10)/10,seed:Number(o.seed)||1,plan,sections,tracks:trackListe,
    gesamtBeats:t,optionen:o};
}

/* ---------- Mashup: Casting nach Rollenstaerke statt Medley-Bloecke ----------
   Jede Datei steuert ihr staerkstes Teil bei: staerkste Melodie fuehrt,
   staerkster Bass + staerkste Drums = Rhythmsection, dichte Arpeggio-Kanaele
   werden leise Textur statt Hauptrolle (kein Psycho-/Clown-Jazz als Lead).
   Songform statt Bloecke, eine Tonart, ein Tempo. */
function kanalStatistik(info,k){
  const noten=[...k.noten].sort((a,b)=>a.t-b.t);
  const dehn=info.dehn||1;
  const zielTakte=Math.max(1,(info.laenge*dehn)/4);
  let poly=0,ende=-1;
  for(const n of noten){if(n.t<ende-0.02)poly++;ende=Math.max(ende,n.t+n.dur);}
  const aktiveTakte=new Set(noten.map(n=>Math.floor(n.t/info.barB))).size;
  const gesamtTakte=Math.max(1,Math.ceil(info.laenge/info.barB));
  const schritte=[];
  for(let i=1;i<noten.length;i++)
    if(noten[i].t-noten[i-1].t<=2)schritte.push(Math.abs(noten[i].pit-noten[i-1].pit));
  const trigramme=[];
  for(let i=2;i<noten.length;i++)
    trigramme.push((noten[i-1].pit-noten[i-2].pit)+","+(noten[i].pit-noten[i-1].pit));
  const wiederholung=trigramme.length>=4
    ?1-new Set(trigramme).size/trigramme.length:0;
  const pcDauer=new Array(12).fill(0);
  for(const n of noten)pcDauer[((n.pit%12)+12)%12]+=n.dur;
  const pcSumme=pcDauer.reduce((a,b)=>a+b,0)||1;
  const skala=leiterMenge(info.tonika,info.modus);
  let skalaDauer=0;
  for(const n of noten)if(skala.has(((n.pit%12)+12)%12))skalaDauer+=n.dur;
  const drumArten=new Set(noten.map(n=>drumFuer(n.pit).drum));
  return{
    anzahl:noten.length,
    dichte:noten.length/zielTakte,                 /* Noten pro Ziel-Takt */
    abdeckung:clamp(aktiveTakte/gesamtTakte,0,1),
    mono:1-poly/Math.max(1,noten.length),
    median:k.median,
    dauer:noten.length?noten.reduce((a,n)=>a+n.dur,0)/noten.length*dehn:0,
    schritt:schritte.length?schritte.reduce((a,b)=>a+b,0)/schritte.length:0,
    wiederholung:clamp(wiederholung,0,1),
    grundtonAnteil:Math.max(...pcDauer)/pcSumme,
    skalaFit:skalaDauer/pcSumme,
    tonvorrat:new Set(noten.map(n=>n.pit)).size,
    drumArten
  };
}
const suess=(x,peak,breite)=>Math.exp(-((Math.log((x+0.05)/(peak+0.05)))**2)/(2*breite*breite));
const registerScore=(med,peak,breite)=>Math.exp(-(((med-peak)/breite)**2)/2);

function rollenScores(dateien,bpm){
  const eintraege=[];
  for(const f of dateien){
    f.dehn=waehleDehnung(f,bpm);
    for(const k of f.kanaele){
      const s=kanalStatistik(f,k);
      const scores={melodie:-1,bass:-1,drums:-1,pad:-1,textur:-1};
      if(k.rolle==="drums"){
        if(s.anzahl>=16){
          const komplett=(s.drumArten.has("kick")?0.4:0)+(s.drumArten.has("snare")?0.35:0)
            +(s.drumArten.has("hat")?0.25:0);
          scores.drums=clamp(0.45*komplett+0.25*suess(s.dichte,12,0.8)
            +0.15*s.abdeckung+0.15*clamp(s.drumArten.size/6,0,1),0,1);
        }
      }else if(k.rolle!=="revbecken"&&s.anzahl>=8){
        if(k.rolle!=="bass"&&s.median>=52){
          scores.melodie=clamp(
            0.18*s.mono
            +0.17*suess(s.dichte,4,0.75)          /* singbar statt Arpeggio-Wand */
            +0.13*registerScore(s.median,72,11)
            +0.12*suess(s.schritt,3.2,0.8)        /* Kontur, keine Riesenspruenge */
            +0.10*Math.sqrt(s.abdeckung)
            +0.07*s.wiederholung
            +0.07*suess(s.dauer,0.8,0.9)          /* lange Liegetoene sind kein Lead */
            +0.10*s.skalaFit                      /* chromatisch = Psycho-Jazz-Gefahr */
            +0.06*suess(s.tonvorrat,9,0.7),0,1);  /* 24 Toene sind kein Motiv */
        }
        if(k.rolle==="bass"||s.median<=48){
          scores.bass=clamp(
            0.22*s.mono+0.20*suess(s.dichte,4,0.85)
            +0.18*registerScore(s.median,40,8)
            +0.12*s.abdeckung+0.10*s.grundtonAnteil
            +0.12*suess(s.schritt,2.5,0.9)+0.06*s.skalaFit,0,1);
        }
        scores.pad=clamp(
          0.30*suess(s.dauer,4,0.9)+0.22*(1-s.mono)
          +0.18*suess(s.dichte,1.2,0.9)+0.15*s.abdeckung
          +0.15*registerScore(s.median,58,14)
          +(k.rolle==="pad"?0.08:0),0,1);
        scores.textur=clamp(
          0.34*suess(s.dichte,10,0.75)+0.20*s.abdeckung
          +0.16*registerScore(s.median,66,16)
          +0.15*s.wiederholung+0.15*suess(s.schritt,6,0.9),0,1);
      }
      eintraege.push({datei:f,kanal:k,stats:s,scores});
    }
  }
  return eintraege;
}

function castingWaehlen(eintraege){
  const dateiBenutzt=new Set(), kanalBenutzt=new Set(), casting=[];
  function nimm(rolle,scoreKey){
    const kand=eintraege
      .filter(e=>e.scores[scoreKey]>0.05&&!dateiBenutzt.has(e.datei)&&!kanalBenutzt.has(e.kanal))
      .sort((a,b)=>b.scores[scoreKey]-a.scores[scoreKey]);
    if(!kand.length)return null;
    const e=kand[0];
    dateiBenutzt.add(e.datei); kanalBenutzt.add(e.kanal);
    const c={rolle,scoreKey,datei:e.datei.name,kanal:e.kanal.ch,programm:e.kanal.prog,
      kanalRolle:e.kanal.rolle,score:Math.round(e.scores[scoreKey]*100)/100,_e:e,einsaetze:[]};
    casting.push(c);
    return c;
  }
  const besetzung={
    leadA:nimm("Lead A","melodie"),
    drums:nimm("Drums","drums"),
    bass:nimm("Bass","bass"),
    leadB:nimm("Lead B","melodie"),
    pad:nimm("Pad","pad"),
    textur:nimm("Textur","textur")
  };
  /* Garantie neu: jede uebrige Datei steuert ihr staerkstes Teil bei. */
  besetzung.zusatz=[];
  const alleDateien=[...new Set(eintraege.map(e=>e.datei))];
  for(const f of alleDateien){
    if(dateiBenutzt.has(f))continue;
    let beste=null;
    for(const e of eintraege.filter(x=>x.datei===f&&!kanalBenutzt.has(x.kanal)))
      for(const key of ["melodie","textur","pad","bass","drums"])
        if(e.scores[key]>0.05&&(!beste||e.scores[key]>beste.score))
          beste={e,key,score:e.scores[key]};
    if(!beste)continue;
    dateiBenutzt.add(f); kanalBenutzt.add(beste.e.kanal);
    const namen={melodie:"Lead C (Zusatz)",textur:"Textur (Zusatz)",pad:"Pad (Zusatz)",
      bass:"Bass (Zusatz)",drums:"Drums-Fills (Zusatz)"};
    const c={rolle:namen[beste.key],scoreKey:beste.key,datei:f.name,kanal:beste.e.kanal.ch,
      programm:beste.e.kanal.prog,kanalRolle:beste.e.kanal.rolle,
      score:Math.round(beste.score*100)/100,_e:beste.e,einsaetze:[]};
    casting.push(c); besetzung.zusatz.push(c);
  }
  besetzung.nichtVerwendet=alleDateien.filter(f=>!dateiBenutzt.has(f))
    .map(f=>({datei:f.name,grund:"kein Kanal mit verwertbarer Rollenstaerke"}));
  return{besetzung,casting};
}

/* Beste Phrasen (ganze Quell-Takte) fuer eine Schicht; Ziel-Takte sind die Kappe,
   dadurch kann kein Block mehr 128 Sekunden lang werden. */
function phrasenWaehlen(cast,zielBeats,anzahl){
  const f=cast._e.datei, k=cast._e.kanal;
  const quellBeats=zielBeats/f.dehn, bar=f.barB;
  const gesamtTakte=Math.max(1,Math.floor(f.laenge/bar));
  const fensterTakte=Math.max(1,Math.round(quellBeats/bar));
  const kandidaten=[];
  for(let b0=0;b0<gesamtTakte;b0++){
    const a=b0*bar, e=a+quellBeats;
    const fen=k.noten.filter(n=>n.t>=a&&n.t<e);
    if(fen.length<2)continue;
    const belegt=new Set(fen.map(n=>Math.floor((n.t-a)/bar))).size/Math.max(1,fensterTakte);
    const ueber=fen.filter(n=>n.t+n.dur>e+0.15*bar).length;
    const score=belegt+(ueber===0?0.35:0)+(b0===0?0.12:0)
      +0.25*suess(fen.length/Math.max(1,fensterTakte),cast.scoreKey==="drums"?14:6,1.0);
    kandidaten.push({start:a,quellBeats,score});
  }
  kandidaten.sort((a,b)=>b.score-a.score);
  const gewaehlt=[];
  for(const kand of kandidaten){
    if(gewaehlt.some(g=>Math.abs(g.start-kand.start)<quellBeats*0.75))continue;
    gewaehlt.push(kand);
    if(gewaehlt.length>=anzahl)break;
  }
  if(!gewaehlt.length)gewaehlt.push({start:0,quellBeats,score:0});
  while(gewaehlt.length<anzahl)gewaehlt.push(gewaehlt[0]);
  return gewaehlt;
}

function baueMashup(dateien,opt){
  const o=Object.assign({bpmModus:"auto",bpm:112,chaos:0.5,bassGarantie:true,
    intro:true,outro:true,mapping:"originalnah",drums:"fremd",seed:42},opt||{});
  const rng=mulberry32(Number(o.seed)||1);
  const bpm=o.bpmModus==="fest"?clamp(Number(o.bpm)||112,40,220):88+rng()*50;
  const gewaehlt=dateien.filter(f=>f.gewaehlt!==false);
  if(!gewaehlt.length)throw new Error("Keine Datei gewählt.");
  const eintraege=rollenScores(gewaehlt,bpm);
  if(o.jitter){const jr=mulberry32((Number(o.seed)||1)*104729+7);
    for(const e of eintraege)for(const k in e.scores)
      if(e.scores[k]>0)e.scores[k]*=0.7+0.6*jr();}
  const {besetzung,casting}=castingWaehlen(eintraege);
  if(!besetzung.leadA)throw new Error("Keine Datei mit verwertbarer Melodie für das Casting.");
  const leadB=besetzung.leadB||besetzung.leadA;
  const songTon=besetzung.leadA._e.datei.tonika, songModus=besetzung.leadA._e.datei.modus;
  const erlaubt=leiterMenge(songTon,songModus);
  const tracks=new Map(), plan=[], sections=[];
  let t=0;
  const panFolge=[-0.35,0.35,-0.55,0.55]; let panIdx=0;

  function track(key,name,type,instrument,gain,pan){
    if(!tracks.has(key)){
      let eindeutigerName=name,nr=2;
      const vorhandene=new Set([...tracks.values()].map(x=>x.name));
      while(vorhandene.has(eindeutigerName))eindeutigerName=name+" "+(nr++);
      const tr={name:eindeutigerName,type,gain,pan,events:[]};
      if(instrument)tr.instrument=instrument;
      if(type==="drums")tr.style=o.drumStil||"rock";
      tracks.set(key,tr);
    }
    return tracks.get(key);
  }
  const shiftFuer=f=>{let d=((songTon-f.tonika)%12+12)%12;if(d>6)d-=12;return d;};
  /* Schicht aus einer Phrase setzen; laeuft die Quelle aus, wird geloopt. */
  function schicht(cast,phrase,startBeat,zielBeats,gain,pan,register,filtern,velDeckel){
    if(!cast)return 0;
    const f=cast._e.datei,k=cast._e.kanal;
    cast.einsaetze.push(startBeat);
    if(cast.scoreKey==="drums"){
      if(o.drums==="aus")return 0;
      const ziel=track("drums","Drums","drums",null,0.52,0);
      let gesetzt=0;
      for(let versatz=0;versatz<zielBeats;versatz+=phrase.quellBeats*f.dehn){
        for(const n of k.noten){
          if(n.t<phrase.start||n.t>=phrase.start+phrase.quellBeats)continue;
          const tp=startBeat+versatz+(n.t-phrase.start)*f.dehn;
          if(tp>=startBeat+zielBeats)continue;
          const d=drumFuer(n.pit);
          const ev={beat:r3(tp),drum:d.drum,
            velocity:r3(clamp(n.vel/100,0.15,1.3)*(velDeckel||1))};
          if(d.open)ev.open=true;if(d.pitch)ev.pitch=d.pitch;
          ziel.events.push(ev);gesetzt++;
        }
        if(phrase.quellBeats*f.dehn>=zielBeats)break;
      }
      return gesetzt;
    }
    if(!cast._instr)cast._instr=instrumentFuer(k,o.mapping,rng);
    const instr=cast._instr;
    const ziel=track(cast.rolle+":"+instr,cast.rolle+" "+instr,"instrument",instr,gain,pan);
    const shift=shiftFuer(f);
    let fenster=k.noten.filter(n=>n.t>=phrase.start&&n.t<phrase.start+phrase.quellBeats);
    /* Textur darf den Lead nicht zuschuetten: sehr dichte Phrasen ausduennen. */
    if(cast.scoreKey==="textur"&&fenster.length>zielBeats*2)
      fenster=fenster.filter((n,i)=>i%2===0);
    const med=fenster.length?median(fenster.map(n=>n.pit+shift)):register;
    const okt=Math.round((register-med)/12)*12;
    let gesetzt=0;
    for(let versatz=0;versatz<zielBeats;versatz+=phrase.quellBeats*f.dehn){
      for(const n of fenster){
        const tp=startBeat+versatz+(n.t-phrase.start)*f.dehn;
        if(tp>=startBeat+zielBeats)continue;
        const pit=clamp(Math.round(n.pit+shift+okt),0,127);
        if(filtern&&!erlaubt.has(((pit%12)+12)%12))continue;
        ziel.events.push({beat:r3(tp),note:pit,
          beats:r3(Math.max(0.05,Math.min(n.dur*f.dehn,startBeat+zielBeats-tp))),
          velocity:Math.min(vel3(n.vel),velDeckel||3)});
        gesetzt++;
      }
      if(phrase.quellBeats*f.dehn>=zielBeats)break;
    }
    return gesetzt;
  }
  function generierterBass(startBeat,zielBeats){
    const ziel=track("Bass:synth_bass","Bass synth_bass","instrument","synth_bass",0.45,0);
    const grund=36+(((songTon%12)+12)%12);
    for(let b=0;b<zielBeats;b+=4){
      ziel.events.push({beat:r3(startBeat+b),note:grund,beats:1.9,velocity:2});
      if(b+2<zielBeats)ziel.events.push({beat:r3(startBeat+b+2),note:grund,beats:1.9,velocity:2});
    }
  }
  /* Phrasen einmal waehlen: Rhythmsection und Leads behalten ihre Identitaet. */
  const phr={
    leadA:phrasenWaehlen(besetzung.leadA,32,2),
    leadB:phrasenWaehlen(leadB,32,2),
    drums:besetzung.drums?phrasenWaehlen(besetzung.drums,32,1):null,
    bass:besetzung.bass?phrasenWaehlen(besetzung.bass,32,1):null,
    pad:besetzung.pad?phrasenWaehlen(besetzung.pad,32,1):null,
    textur:besetzung.textur?phrasenWaehlen(besetzung.textur,32,1):null
  };
  for(const z of besetzung.zusatz)z._phrase=phrasenWaehlen(z,32,1)[0];
  const zusatzLead=besetzung.zusatz.find(z=>z.scoreKey==="melodie")||null;
  const zusatzRest=besetzung.zusatz.filter(z=>z!==zusatzLead);
  const kurz=n=>n.replace(/\.(mid|midi)$/i,"");

  const B=x=>Math.max(4,Math.round(x*(o.takteFaktor||1)));
  function abschnitt(name,takte,schichten,leadDatei){
    takte=Math.max(2,Math.round(takte*(o.takteFaktor||1)));
    const beats=takte*4, start=t;
    const beschreibung=[];
    for(const s of schichten){
      const gesetzt=s();
      if(gesetzt&&s.beschreibung)beschreibung.push(s.beschreibung);
    }
    sections.push({name:name+(leadDatei?" – "+kurz(leadDatei):"")+
      " ("+tonartText(songTon,songModus)+")",start_bar:Math.floor(start/4)+1,bars:takte});
    plan.push({block:plan.length+1,abschnitt:name,startBeat:start,takte,
      datei:leadDatei||"—",tonart:tonartText(songTon,songModus),
      begleitung:beschreibung});
    t+=beats;
  }
  const rhythm=(beats,mitPad)=>[
    Object.assign(()=>schicht(besetzung.drums,phr.drums&&phr.drums[0],t,beats,0.52,0,0,false),
      {beschreibung:besetzung.drums?"Drums ← "+besetzung.drums.datei:""}),
    Object.assign(()=>{
        if(besetzung.bass)return schicht(besetzung.bass,phr.bass[0],t,beats,0.48,0,41,true);
        if(o.bassGarantie){generierterBass(t,beats);return 1;}
        return 0;
      },{beschreibung:besetzung.bass?"Bass ← "+besetzung.bass.datei:"Bass ← generierte Grundtöne"}),
    ...(mitPad&&besetzung.pad?[Object.assign(
      ()=>schicht(besetzung.pad,phr.pad[0],t,beats,0.24,panFolge[panIdx++%panFolge.length],58,true),
      {beschreibung:"Pad ← "+besetzung.pad.datei})]:[])
  ];
  const leadSchicht=(cast,phrase,beats)=>Object.assign(
    ()=>{const dichte=cast._e.stats?cast._e.stats.dichte:8;
      const gain=((bpm<105&&dichte>12)?0.36:(dichte>18?0.44:0.55))*(o.leadFaktor||1);
      return schicht(cast,phrase,t,beats,gain,0,65,false);},
    {beschreibung:cast.rolle+" ← "+cast.datei});
  const texturSchicht=(cast,phrase,beats,gain)=>Object.assign(
    ()=>schicht(cast,phrase,t,beats,gain||0.15,panFolge[panIdx++%panFolge.length],68,true,2),
    {beschreibung:cast.rolle+" ← "+cast.datei});
  const zusatzSchicht=(cast,beats)=>Object.assign(()=>{
      if(cast.scoreKey==="drums")return schicht(cast,cast._phrase,t,beats,0.52,0,0,false,0.55);
      if(cast.scoreKey==="bass")return schicht(cast,cast._phrase,t,beats,0.34,0,41,true,2);
      if(cast.scoreKey==="pad")return schicht(cast,cast._phrase,t,beats,0.22,
        panFolge[panIdx++%panFolge.length],58,true,2);
      return schicht(cast,cast._phrase,t,beats,0.17,panFolge[panIdx++%panFolge.length],68,true,2);
    },{beschreibung:cast.rolle+" ← "+cast.datei});

  const breakdownLead0=zusatzLead||leadB;
  const breakdownSchichten=()=>[
    leadSchicht(breakdownLead0,breakdownLead0===leadB?phr.leadB[1]:breakdownLead0._phrase,B(32)),
    ...(besetzung.pad?[Object.assign(
      ()=>schicht(besetzung.pad,phr.pad[0],t,B(32),0.26,0,58,true),
      {beschreibung:"Pad ← "+besetzung.pad.datei})]:[]),
    ...(besetzung.bass?[Object.assign(
      ()=>schicht(besetzung.bass,phr.bass[0],t,B(32),0.42,0,41,true),
      {beschreibung:"Bass ← "+besetzung.bass.datei})]:[])];
  if(o.form==="build_drop"){
    if(o.intro)abschnitt("Intro",4,rhythm(B(16),true),null);
    abschnitt("Build",8,rhythm(B(32),true),null);
    abschnitt("Drop",8,[leadSchicht(besetzung.leadA,phr.leadA[0],B(32)),...rhythm(B(32),true),
      ...(besetzung.textur?[texturSchicht(besetzung.textur,phr.textur[0],B(32),0.18)]:[])],
      besetzung.leadA.datei);
    abschnitt("Breakdown",8,breakdownSchichten(),breakdownLead0.datei);
    abschnitt("Build",8,[leadSchicht(leadB,phr.leadB[0],B(32)),...rhythm(B(32),true)],leadB.datei);
    abschnitt("Drop",8,[leadSchicht(besetzung.leadA,phr.leadA[1],B(32)),...rhythm(B(32),true),
      ...zusatzRest.slice(0,2).map(z=>zusatzSchicht(z,B(32)))],besetzung.leadA.datei);
  }else if(o.form==="chiptune_loop"){
    if(o.intro)abschnitt("Intro",4,rhythm(B(16),true),null);
    abschnitt("Loop A",8,[leadSchicht(besetzung.leadA,phr.leadA[0],B(32)),...rhythm(B(32),true)],
      besetzung.leadA.datei);
    abschnitt("Loop B",8,[leadSchicht(leadB,phr.leadB[0],B(32)),...rhythm(B(32),true)],leadB.datei);
    abschnitt("Loop A",8,[leadSchicht(besetzung.leadA,phr.leadA[1],B(32)),...rhythm(B(32),true),
      ...(besetzung.textur?[texturSchicht(besetzung.textur,phr.textur[0],B(32))]:[])],
      besetzung.leadA.datei);
  }else if(o.form==="ambient_flow"){
    if(o.intro)abschnitt("Intro",8,rhythm(B(32),true),null);
    abschnitt("Theme",8,[leadSchicht(besetzung.leadA,phr.leadA[0],B(32)),...rhythm(B(32),true)],
      besetzung.leadA.datei);
    abschnitt("Variation",8,[leadSchicht(leadB,phr.leadB[0],B(32)),...rhythm(B(32),true),
      ...(besetzung.textur?[texturSchicht(besetzung.textur,phr.textur[0],B(32))]:[])],leadB.datei);
  }else if(o.form==="head_solos"||o.form==="funk_vamp"){
    if(o.intro)abschnitt("Intro",4,rhythm(B(16),true),null);
    abschnitt("Theme",8,[leadSchicht(besetzung.leadA,phr.leadA[0],B(32)),...rhythm(B(32),true)],
      besetzung.leadA.datei);
    abschnitt("Solo",8,[leadSchicht(leadB,phr.leadB[0],B(32)),...rhythm(B(32),true)],leadB.datei);
    abschnitt("Theme",8,[leadSchicht(besetzung.leadA,phr.leadA[1],B(32)),...rhythm(B(32),true)],
      besetzung.leadA.datei);
    abschnitt("Solo",8,breakdownSchichten(),breakdownLead0.datei);
    abschnitt("Theme",8,[leadSchicht(besetzung.leadA,phr.leadA[0],B(32)),...rhythm(B(32),true),
      ...zusatzRest.slice(0,2).map(z=>zusatzSchicht(z,B(32)))],besetzung.leadA.datei);
  }else if(o.form==="aaa"){
    if(o.intro)abschnitt("Intro",4,rhythm(B(16),true),null);
    abschnitt("Verse",8,[leadSchicht(besetzung.leadA,phr.leadA[0],B(32)),...rhythm(B(32),true)],
      besetzung.leadA.datei);
    abschnitt("Verse",8,[leadSchicht(leadB,phr.leadB[0],B(32)),...rhythm(B(32),true)],leadB.datei);
    abschnitt("Verse",8,[leadSchicht(besetzung.leadA,phr.leadA[1],B(32)),...rhythm(B(32),true)],
      besetzung.leadA.datei);
  }else{
  if(o.intro)abschnitt("Intro",4,rhythm(B(16),true),null);
  abschnitt("A",8,[leadSchicht(besetzung.leadA,phr.leadA[0],B(32)),...rhythm(B(32),true)],
    besetzung.leadA.datei);
  abschnitt("B",8,[leadSchicht(leadB,phr.leadB[0],B(32)),...rhythm(B(32),true)],leadB.datei);
  abschnitt("A'",8,[leadSchicht(besetzung.leadA,phr.leadA[1],B(32)),...rhythm(B(32),false),
    ...(besetzung.textur?[texturSchicht(besetzung.textur,phr.textur[0],B(32))]:[]),
    ...(zusatzRest[1]?[zusatzSchicht(zusatzRest[1],B(32))]:[])],besetzung.leadA.datei);
  const breakdownLead=zusatzLead||leadB;
  abschnitt("Breakdown",8,[
    leadSchicht(breakdownLead,breakdownLead===leadB?phr.leadB[1]:breakdownLead._phrase,B(32)),
    ...(besetzung.pad?[Object.assign(
      ()=>schicht(besetzung.pad,phr.pad[0],t,B(32),0.26,0,58,true),
      {beschreibung:"Pad ← "+besetzung.pad.datei})]:[]),
    ...(besetzung.bass?[Object.assign(
      ()=>schicht(besetzung.bass,phr.bass[0],t,B(32),0.42,0,41,true),
      {beschreibung:"Bass ← "+besetzung.bass.datei})]:[])
  ],breakdownLead.datei);
  abschnitt("Climax",8,[leadSchicht(besetzung.leadA,phr.leadA[0],B(32)),...rhythm(B(32),true),
    ...(besetzung.textur?[texturSchicht(besetzung.textur,phr.textur[0],B(32),0.18)]:[]),
    ...(zusatzRest[0]?[zusatzSchicht(zusatzRest[0],B(32))]:[])],besetzung.leadA.datei);
  abschnitt("B'",8,[...rhythm(B(32),true),
    ...(besetzung.textur?[texturSchicht(besetzung.textur,phr.textur[0],B(32),0.18)]:[]),
    ...zusatzRest.slice(2).map(z=>zusatzSchicht(z,B(32)))],null);
  }
  if(o.outro){
    abschnitt("Outro",4,[
      leadSchicht(besetzung.leadA,phr.leadA[1]||phr.leadA[0],B(16)),
      ...(besetzung.bass?[Object.assign(
        ()=>schicht(besetzung.bass,phr.bass[0],t,B(16),0.48,0,41,true),
        {beschreibung:"Bass ← "+besetzung.bass.datei})]:[]),
      ...(besetzung.pad?[Object.assign(
        ()=>schicht(besetzung.pad,phr.pad[0],t,B(16),0.24,0,58,true),
        {beschreibung:"Pad ← "+besetzung.pad.datei})]:[])
    ],besetzung.leadA.datei);
    const drums=tracks.get("drums");
    if(drums&&o.drums!=="aus"){
      drums.events.push({beat:r3(t-4),drum:"kick",velocity:1.1});
      drums.events.push({beat:r3(t-4),drum:"crash",velocity:0.9});
    }
  }
  for(const tr of tracks.values()){
    if(bpm<105&&tr.name.startsWith("Lead"))
      tr.events=tr.events.filter(e=>e.drum||
        Math.abs(e.beat-Math.round(e.beat))<0.01||(e.beats||0)>=0.5);
    if(tr.name.startsWith("Pad"))
      for(const e of tr.events)if(e.beats)e.beats=Math.min(e.beats,4);
  }
  if(o.genreCore&&o.genreCore.length){
    const bassIds=["synth_bass","electric_bass","contrabass","chip_bass"];
    const padIds=["legacy_pad","electronic_strings","strings","synth_chords","mt70_chorus"];
    const waehle=(ids,fallback)=>o.genreCore.find(i=>ids.includes(i))||fallback;
    for(const tr of tracks.values()){
      if(tr.type!=="instrument")continue;
      if(tr.name.startsWith("Bass"))tr.instrument=waehle(bassIds,"synth_bass");
      else if(tr.name.startsWith("Pad"))tr.instrument=waehle(padIds,o.genreCore[o.genreCore.length-1]);
      else if(tr.name.startsWith("Lead A"))tr.instrument=o.genreCore[0];
      else if(tr.name.startsWith("Lead"))tr.instrument=o.genreCore[Math.min(2,o.genreCore.length-1)];
      else if(tr.name.startsWith("Textur"))tr.instrument=o.genreCore[Math.min(1,o.genreCore.length-1)];
      const rolle=tr.name.match(/^(Lead [ABC]|Pad \(Zusatz\)|Pad|Bass|Textur)/);
      tr.name=(rolle?rolle[1]:tr.name.split(" ")[0])+" "+tr.instrument;
    }
    const gesehen=new Set();
    for(const tr of tracks.values()){
      let name=tr.name,nr=2;
      while(gesehen.has(name))name=tr.name+" "+(nr++);
      tr.name=name; gesehen.add(name);
    }
  }
  const trackListe=[...tracks.values()].filter(tr=>tr.events.length);
  for(const tr of trackListe)tr.events.sort((a,b)=>a.beat-b.beat);
  const castingOeffentlich=casting.map(c=>({rolle:c.rolle,datei:c.datei,kanal:c.kanal,
    programm:c.programm,kanalRolle:c.kanalRolle,score:c.score,einsaetze:c.einsaetze.length}));
  const beitraege=gewaehlt.map(f=>{
    const c=casting.find(x=>x.datei===f.name);
    return{datei:f.name,rolle:c?c.rolle:null,einsaetze:c?c.einsaetze.length:0};
  });
  return{bpm:Math.round(bpm*10)/10,seed:Number(o.seed)||1,plan,sections,tracks:trackListe,
    gesamtBeats:t,optionen:o,casting:castingOeffentlich,beitraege,
    nichtVerwendet:besetzung.nichtVerwendet,tonart:tonartText(songTon,songModus)};
}
function generiereMashup(dateien,opt,titel){
  const erg=baueMashup(dateien,opt);
  erg.yaml=baueYaml(erg,titel||"Wrapper Turbo Fusion Mashup");
  return erg;
}

/* ---------- YAML ---------- */
const yamlText=s=>'"'+String(s).replace(/\\/g,"\\\\").replace(/"/g,'\\"')+'"';
function baueYaml(erg,titel){
  const z=[];
  z.push("title: "+yamlText(titel||"Wrapper Turbo Fusion Medley"));
  z.push("bpm: "+erg.bpm);
  z.push("seed: "+erg.seed);
  z.push("sections:");
  for(const s of erg.sections)
    z.push("  - {name: "+yamlText(s.name)+", start_bar: "+s.start_bar+", bars: "+s.bars+"}");
  z.push("tracks:");
  for(const tr of erg.tracks){
    z.push("  - name: "+yamlText(tr.name));
    z.push("    type: "+tr.type);
    if(tr.instrument)z.push("    instrument: "+tr.instrument);
    if(tr.style)z.push("    style: "+tr.style);
    z.push("    gain: "+tr.gain);
    z.push("    pan: "+tr.pan);
    z.push("    events:");
    for(const e of tr.events){
      if(tr.type==="drums"){
        let s="      - {beat: "+e.beat+", drum: "+e.drum+", velocity: "+e.velocity;
        if(e.open)s+=", open: true";
        if(e.pitch)s+=", pitch: "+e.pitch;
        z.push(s+"}");
      }else{
        z.push("      - {beat: "+e.beat+", note: "+e.note+", beats: "+e.beats+", velocity: "+e.velocity+"}");
      }
    }
  }
  return z.join("\n")+"\n";
}
function generiere(dateien,opt,titel){
  const erg=baueArrangement(dateien,opt);
  erg.yaml=baueYaml(erg,titel);
  return erg;
}
if(typeof module!=="undefined"&&module.exports){
  module.exports={parseMidi,erkenneTonart,tonartText,findeMelodie,melodieScores,
    rolleAusProgramm,instrumentFuer,drumFuer,baueArrangement,baueYaml,generiere,mulberry32,GM_NAH,
    kanalStatistik,rollenScores,castingWaehlen,baueMashup,generiereMashup};
}

"use strict";
/* Archiv-Auswahl: Stimmung/Geschwindigkeit/Dichte filtern, Seed zieht
   6-8 Dateien so, dass die Rollen besetzt sind. Seed würfelt mit:
   Stärke zählt, aber der Zufall darf die Reihenfolge kippen. */

/* Genres wie im Wrapper-Prompt-Builder, plus Boom Bap.
   Genre steuert Tempo, Drum-Stil, Kernbesetzung, Form und Lead-Gewicht. */
const FUSION_GENRES = [
  {name:"Boom Bap", form:"standard", bpm:[80,95], drums:"pop", leadFaktor:0.8,
   core:["electric_piano","synth_bass","synth_pluck","legacy_pad"]},
  {name:"Pop", form:"standard", bpm:[96,112], drums:"pop", leadFaktor:1,
   core:["piano","electric_bass","clean_guitar","strings"]},
  {name:"Rock", form:"standard", bpm:[116,134], drums:"rock", leadFaktor:1.05,
   core:["rock_guitar","electric_bass","organ","clean_guitar"]},
  {name:"Funk", form:"funk_vamp", bpm:[96,114], drums:"pop", leadFaktor:0.95,
   core:["rhodes","electric_bass","clean_guitar","synth_lead","saxophone"]},
  {name:"Jazz", form:"head_solos", bpm:[88,120], drums:"jazz", leadFaktor:1,
   core:["rhodes","contrabass","piano","saxophone"]},
  {name:"Bossa Nova", form:"head_solos", bpm:[76,92], drums:"bossanova", leadFaktor:0.9,
   core:["bossa_guitar","contrabass","rhodes","flute"]},
  {name:"House", form:"build_drop", bpm:[118,128], drums:"pop", leadFaktor:0.9,
   core:["synth_chords","synth_bass","synth_pluck","electric_piano"]},
  {name:"Techno", form:"build_drop", bpm:[126,140], drums:"techno", leadFaktor:0.85,
   core:["techno_synth","acid_synth","synth_bass","legacy_pad"]},
  {name:"Chiptune", form:"chiptune_loop", bpm:[132,160], drums:"ek001", leadFaktor:1.1,
   core:["chip_synth","chip_bass","chip_keys","ek001_music_box"]},
  {name:"Ballad", form:"aaa", bpm:[64,80], drums:"pop", leadFaktor:1,
   core:["piano","strings","contrabass","violin_bowed"]},
  {name:"Ambient", form:"ambient_flow", bpm:[60,80], drums:"none", leadFaktor:0.6,
   core:["legacy_pad","electronic_strings","electric_piano","mt70_chorus"]},
];
function genreNachName(name){return FUSION_GENRES.find(g=>g.name===name)||null;}
function genreBpm(genre,seed){
  if(!genre)return null;
  const rng=mulberry32((Number(seed)||1)*31+17);
  return Math.round((genre.bpm[0]+rng()*(genre.bpm[1]-genre.bpm[0]))*10)/10;
}

const STIMMUNGEN = ["fröhlich", "melancholisch", "düster", "verspielt",
  "episch", "schräg", "verträumt", "aggressiv"];

function tempoPasst(bpm, wahl) {
  if (!wahl || wahl === "egal" || !bpm) return true;
  if (wahl === "langsam") return bpm < 100;
  if (wahl === "mittel") return bpm >= 90 && bpm <= 140;
  if (wahl === "schnell") return bpm > 130;
  return true;
}
function dichtePasst(npt, wahl) {
  if (!wahl || wahl === "egal") return true;
  if (wahl === "dünn") return npt < 7;
  if (wahl === "mittel") return npt >= 5 && npt <= 16;
  if (wahl === "dicht") return npt > 13;
  return true;
}
function stimmungPasst(eintrag, wahl) {
  if (!wahl || wahl === "egal") return true;
  const korr = (eintrag.stimmung_korrektur || "").trim();
  if (korr) return korr === wahl;
  return (eintrag.stimmung || []).includes(wahl);
}

function poolFiltern(katalog, wahl) {
  /* Stufenweise lockern, bis genug Material da ist. */
  const stufen = [
    e => stimmungPasst(e, wahl.stimmung) && tempoPasst(e.tempo_bpm, wahl.tempo)
      && dichtePasst(e.noten_pro_takt, wahl.dichte),
    e => stimmungPasst(e, wahl.stimmung) && tempoPasst(e.tempo_bpm, wahl.tempo),
    e => stimmungPasst(e, wahl.stimmung),
    () => true,
  ];
  for (let i = 0; i < stufen.length; i++) {
    const pool = katalog.filter(stufen[i]);
    const rollenOk = ["melodie", "bass", "drums"].every(r =>
      pool.filter(e => (e.rollen[r] || 0) > 0.5).length >= 2);
    if (pool.length >= 24 && rollenOk) return { pool, stufe: i };
  }
  return { pool: katalog.slice(), stufe: 3 };
}

const TON_WERT = { C:0,"C#":1,Db:1,D:2,"D#":3,Eb:3,E:4,F:5,"F#":6,Gb:6,
  G:7,"G#":8,Ab:8,A:9,"A#":10,Bb:10,B:11 };
function tonartParse(text) {
  const m = /^([A-G][#b]?)\s+(major|minor)$/.exec(text || "");
  if (!m) return null;
  return { ton: TON_WERT[m[1]], modus: m[2] === "major" ? "dur" : "moll" };
}
/* Wie gut passt ein Eintrag zu Anker-Tonart und Anker-Tempo?
   1 = gleiche Tonart/Tempo, kleine Werte = schräg. Transponieren kann
   das Script zwar, aber Tonart-Charakter und Tempo-Gefühl bleiben. */
function kompatibilitaet(eintrag, anker) {
  let faktor = 1;
  const t = tonartParse(eintrag.tonart);
  if (t && anker.tonart) {
    const a = anker.tonart;
    const relDur = a.modus === "moll" ? (a.ton + 3) % 12 : a.ton;
    const tRelDur = t.modus === "moll" ? (t.ton + 3) % 12 : t.ton;
    let d = Math.abs(relDur - tRelDur); d = Math.min(d, 12 - d);
    const quinten = [0,7,2,9,4,11,6,1,8,3,10,5]; /* Abstand im Quintenzirkel */
    const abstand = quinten[d];
    faktor *= [1, 0.85, 0.6, 0.4, 0.28, 0.2, 0.15][Math.min(abstand, 6)];
    if (t.modus !== a.modus && d !== 0) faktor *= 0.8;
  }
  if (eintrag.tempo_bpm && anker.tempo) {
    const r = eintrag.tempo_bpm / anker.tempo;
    const nah = Math.min(...[0.5, 1, 2].map(z => Math.abs(Math.log2(r / z))));
    faktor *= Math.exp(-2.2 * nah * nah);
  }
  return faktor;
}
function zielTempo(bpm) {
  let t = bpm || 112;
  while (t > 150) t /= 2;
  while (t < 75) t *= 2;
  return Math.round(t * 10) / 10;
}

function archivAuswahl(katalog, wahl, seed, anzahl) {
  const rng = mulberry32((Number(seed) || 1) * 7919 + 13);
  const { pool, stufe } = poolFiltern(katalog, wahl);
  /* Anker: eine starke Melodie-Datei gibt Tonart und Tempo vor. */
  const ankerKand = pool.filter(e => (e.rollen.melodie || 0) > 0.5);
  let anker = null, bestWert = -1;
  for (const e of ankerKand.length ? ankerKand : pool) {
    const wert = Math.pow(e.rollen.melodie || 0.3, 2) * (0.25 + rng());
    if (wert > bestWert) { bestWert = wert; anker = e; }
  }
  const genre = genreNachName(wahl.genre);
  const ankerInfo = { tonart: tonartParse(anker && anker.tonart),
    tempo: genre ? (genre.bpm[0]+genre.bpm[1])/2 : (anker && anker.tempo_bpm) };
  const ziel = Math.max(6, Math.min(8, anzahl || 7));
  const gewaehlt = [], benutzt = new Set();
  /* Rollen in Besetzungsreihenfolge ziehen. */
  const rollenPlan = ["drums", "bass", "melodie", "melodie", "pad", "textur"];
  function ziehe(rolle) {
    const kand = pool.filter(e => !benutzt.has(e) && (e.rollen[rolle] || 0) > 0.35);
    if (!kand.length) return null;
    /* Gewicht: Rollenstärke hoch 2 mal Zufall — stark, aber nicht sicher. */
    let beste = null, bestWert = -1;
    for (const e of kand) {
      const wert = Math.pow(e.rollen[rolle], 2) * (0.25 + rng())
        * (0.15 + 0.85 * kompatibilitaet(e, ankerInfo));
      if (wert > bestWert) { bestWert = wert; beste = e; }
    }
    benutzt.add(beste);
    gewaehlt.push({ eintrag: beste, wunschRolle: rolle });
    return beste;
  }
  for (const rolle of rollenPlan) ziehe(rolle);
  /* Restplätze: stärkstes Teil egal welcher Rolle. */
  while (gewaehlt.length < ziel) {
    const kand = pool.filter(e => !benutzt.has(e));
    if (!kand.length) break;
    let beste = null, bestWert = -1, bestRolle = null;
    for (const e of kand) {
      for (const r of ["melodie", "bass", "drums", "pad", "textur"]) {
        const wert = Math.pow(e.rollen[r] || 0, 2) * (0.25 + rng())
          * (0.15 + 0.85 * kompatibilitaet(e, ankerInfo));
        if (wert > bestWert) { bestWert = wert; beste = e; bestRolle = r; }
      }
    }
    if (!beste || bestWert <= 0) break;
    benutzt.add(beste);
    gewaehlt.push({ eintrag: beste, wunschRolle: bestRolle });
  }
  return { auswahl: gewaehlt, poolGroesse: pool.length, stufe,
    anker, zielBpm: genre ? genreBpm(genre, seed) : zielTempo(ankerInfo.tempo), genre };
}

function creditsKopf(auswahl, casting, wahl, seed) {
  const z = [];
  z.push("# Generiert mit Wrapper Turbo Fusion (Archiv-Mashup), Seed " + seed);
  z.push("# Stimmung: " + (wahl.stimmung || "egal") +
    ", Geschwindigkeit: " + (wahl.tempo || "egal") +
    ", Dichte: " + (wahl.dichte || "egal"));
  z.push("# Quellen (alle CC0):");
  for (const a of auswahl) {
    const e = a.eintrag;
    const cast = (casting || []).find(c => c.datei === e.dateiname);
    const rolle = cast ? cast.rolle : a.wunschRolle;
    const autor = e.autor ? e.autor + " — " : "";
    z.push("#   " + rolle + ": " + autor + "„" + (e.titel || e.dateiname) +
      "“ (" + e.lizenz + ") " + (e.quell_url || ""));
  }
  return z.join("\n") + "\n";
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = { FUSION_GENRES, genreNachName, genreBpm, STIMMUNGEN, poolFiltern, archivAuswahl, creditsKopf, kompatibilitaet, tonartParse, zielTempo };
}

