export const h = React.createElement;
export const {useState,useEffect,useRef,useMemo} = React;
export const api = '/api/v2';
export const pad = n => String(n).padStart(2,'0');
export const weekendLink = (y,r) => '#weekend/'+y+'/'+r;
export const routeTo = hash => { location.hash=hash; };
export const timezone = () => Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';

export function useFeed(path, interval=0){
  const [entry,setEntry]=useState(null), [iteration,update]=useState(0);
  useEffect(()=>{
    if(!path) return;
    let current=true, running=false;
    const ctrl=new AbortController();
    async function read(){
      if(running || !current) return;
      running=true;
      try{
        const response=await fetch(api+path,{signal:ctrl.signal});
        const payload=await response.json();
        if(!response.ok) throw new Error(typeof payload.detail==='string'?payload.detail:'This feed is temporarily unavailable.');
        if(current) setEntry({path,data:payload,error:''});
      }catch(error){
        if(current && !ctrl.signal.aborted) setEntry(last=>({path,data:last?.path===path?last.data:null,error:error.message}));
      }finally{running=false;}
    }
    read();
    const tick=()=>{if(!document.hidden) read();};
    const timer=interval && setInterval(tick,interval);
    if(interval) document.addEventListener('visibilitychange',tick);
    return ()=>{current=false;ctrl.abort();if(timer) clearInterval(timer);document.removeEventListener('visibilitychange',tick);};
  },[path,interval,iteration]);
  const result=entry?.path===path?entry:{data:null,error:''};
  return {...result,refresh:()=>update(i=>i+1)};
}
export function dates(value,zone='UTC',options={}){
  if(!value) return 'Time TBC';
  const dayOnly=value.length===10;
  const date=new Date(dayOnly?value+'T12:00:00Z':value);
  if(Number.isNaN(+date)) return 'Time TBC';
  return new Intl.DateTimeFormat('en-GB',{timeZone:dayOnly?'UTC':zone,...options}).format(date);
}
export function day(value,zone){return dates(value,zone,{day:'numeric',month:'short',year:'numeric'});}
export function clock(value,zone){return value?dates(value,zone,{hour:'2-digit',minute:'2-digit',hourCycle:'h23'}):'Time TBC';}
export function upcoming(r){
  return r.start ? Date.parse(r.start)>Date.now() : r.date>=new Date().toISOString().slice(0,10);
}
export function raceWindow(r){
  if(!r?.start)return false;
  const elapsed=Date.now()-Date.parse(r.start);
  return elapsed>=0 && elapsed<=4*3600*1000;
}
export const action = (label,href,soft=false) => h('a',{href,className:'act'+(soft?' soft':'')},label,h('span',{'aria-hidden':true},'›'));
export const heading = (k,title,accessory) => h('div',{className:'section-head'},h('div',null,k&&h('p',{className:'kicker'},k),h('h2',null,title)),accessory);
export const tag = (label, tone='')=>h('span',{className:'tag '+tone},label);
export function FeedState({feed,loading='Loading timing feed…',children}){
  if(feed.error&&!feed.data) return h('div',{className:'notice',role:'status'},h('p',null,feed.error),h('button',{className:'smallbtn',onClick:feed.refresh},'Try again'));
  if(!feed.data) return h('p',{className:'notice',role:'status'},loading);
  return h(React.Fragment,null,feed.error&&h('p',{className:'notice'},'Last available reading · '+feed.error),children);
}
export function Photo({person,large=false}){
  const candidates=[...new Set([person?.photo,person?.alternate_photo,person?.fallback_photo].filter(Boolean))];
  const token=candidates.join('|'),[failed,setFailed]=useState({token,index:0});
  const index=failed.token===token?failed.index:0;
  const initials=(person?.name||'Driver').split(' ').filter(Boolean).map(w=>w[0]).filter((_,i,a)=>i===0||i===a.length-1).join('').toUpperCase();
  return h('span',{className:'portrait'+(large?' large':'')},
    h('span',{'aria-hidden':true},initials),
    candidates[index]&&h('img',{key:candidates[index],src:candidates[index],alt:'',loading:large?'eager':'lazy',referrerPolicy:'no-referrer',onError:()=>setFailed({token,index:index+1})}));
}
export function Driver({person,sub,large=false}){
  if(!person) return null;
  return h('span',{className:'driver'},h(Photo,{person,large}),h('span',{className:'driver-text'},h('strong',null,person.name),sub&&h('small',null,sub)));
}
export function Source({feed}){
  if(!feed) return null;
  const source={snapshot:'saved coverage',network:'provider feed',stale:'last available',cached:'cached feed'}[feed.origin]||feed.origin;
  return h('p',{className:'source'},[feed.provider,source].filter(Boolean).join(' · '));
}
export function Countdown({start}){
  const [now,N]=useState(Date.now);
  useEffect(()=>{if(!start)return;const id=setInterval(()=>N(Date.now()),1000);return ()=>clearInterval(id);},[start]);
  if(!start) return null;
  const s=Math.max(0,Math.floor((Date.parse(start)-now)/1000));
  if(!s)return null;
  return h('div',{className:'countdown','aria-label':'Time until race start'},...[[Math.floor(s/86400),'DAYS'],[Math.floor(s/3600)%24,'HRS'],[Math.floor(s/60)%60,'MIN'],[s%60,'SEC']].map(([n,k])=>h('div',{key:k},h('b',null,pad(n)),h('small',null,k))));
}
export function SessionList({race,zone}){
  return h('div',{className:'sessions'},...race.sessions.map(s=>h('div',{key:s.name,className:s.name==='Race'?'final-session':''},h('b',null,s.name),h('span',null,dates(s.start||s.date,zone,{weekday:'short',day:'numeric',month:'short'})),h('strong',null,clock(s.start,zone)))));
}
