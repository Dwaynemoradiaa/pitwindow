import {h,useState,useEffect,useRef,useFeed,timezone,Driver} from './desk-kit.js';
import {Home,Calendar,Weekend} from './race-pages.js';
import {Telemetry,Live} from './telemetry.js';

window.PitDriver=Driver;
const sections=[['centre','Race centre'],['calendar','Calendar'],['live','Live timing'],['telemetry','Telemetry'],['strategy','Strategy lab']];
const locationParts=()=>location.hash.replace(/^#\/?/,'').split('/').filter(Boolean);
function stored(key,defaultValue){
  try{return localStorage.getItem('pitwindow-'+key)??defaultValue;}catch{return defaultValue;}
}
function persist(key,v){try{localStorage.setItem('pitwindow-'+key,v);}catch{}}
function Strategy({tab}){
  const {Board,Compare,Lab}=window.PitStrategy;
  const tabs=[['replay','Pit forecast',Board],['compare','Driver comparison',Compare],['model','Model evaluation',Lab]];
  const current=tabs.find(t=>t[0]===tab)||tabs[0];
  return h(React.Fragment,null,h('div',{className:'page-top'},h('p',{className:'kicker'},'MACHINE LEARNING  /  HISTORICAL REPLAY'),h('h1',null,'Strategy lab'),h('p',null,'A three-lap pit-stop forecast built from Bahrain and Hungary race data.')),
    h('div',{className:'segments tablinks'},...tabs.map(t=>h('a',{key:t[0],href:'#strategy/'+t[0],'aria-current':current[0]===t[0]?'page':undefined},t[1]))),h('div',{className:'legacy'},h(current[2])));
}
function App(){
  const [route,T]=useState(locationParts),[tz,Z]=useState(()=>stored('timezone','local')),[motion,M]=useState(()=>stored('motion','system'));
  const main=useRef(null);const seasons=useFeed('/seasons'),year=seasons.data?.current||new Date().getUTCFullYear();
  const view=route[0]||'centre',zone=tz==='utc'?'UTC':timezone();
  useEffect(()=>{
    function go(){T(locationParts());window.scrollTo(0,0);main.current?.focus({preventScroll:true});}
    window.addEventListener('hashchange',go);return ()=>window.removeEventListener('hashchange',go);
  },[]);
  useEffect(()=>{document.documentElement.dataset.motion=motion;persist('motion',motion);},[motion]);
  useEffect(()=>{persist('timezone',tz);},[tz]);
  const y=/^\d{4}$/.test(route[1])?Number(route[1]):year,r=/^\d{1,2}$/.test(route[2])?Number(route[2]):null;
  const active=view==='weekend'?'calendar':view;
  const label=sections.find(s=>s[0]===active)?.[1]||'Race centre';
  useEffect(()=>{document.title='PitWindow · '+label;},[label]);
  let page;
  if(view==='calendar')page=h(Calendar,{key:y,year:y,zone,seasons:seasons.data?.years||[year+1,year,year-1]});
  else if(view==='weekend'&&r)page=h(Weekend,{key:y+'-'+r,year:y,round:r,zone});
  else if(view==='telemetry')page=h(Telemetry,{key:route.join('/'),year:r?y:null,round:r,zone});
  else if(view==='live')page=h(Live,{zone});
  else if(view==='strategy')page=h(Strategy,{tab:route[1]});
  else if(view==='centre')page=h(Home,{zone,year});
  else page=h('div',{className:'notice'},h('h1',null,'Page unavailable'),h('a',{href:'#centre'},'Return to race centre'));
  return h(React.Fragment,null,h('header',{className:'mast'},h('div',{className:'mast-inner'},h('a',{href:'#centre',className:'brand','aria-label':'PitWindow race centre'},h('i',{'aria-hidden':true},h('b'),h('b'),h('b')),'PIT',h('em',null,'WINDOW')),
    h('nav',{'aria-label':'Main navigation'},...sections.map(([id,title])=>h('a',{key:id,href:'#'+id,'aria-current':active===id?'page':undefined},title))),
    h('button',{className:'zone',title:'Switch race times between local time and UTC',onClick:()=>Z(tz==='utc'?'local':'utc')},tz==='utc'?'UTC':'Local time',h('span',{'aria-hidden':true},' ⇄')))),
    h('main',{id:'content',className:'shell',ref:main,tabIndex:-1},page),
    h('footer',{className:'site-foot'},h('div',null,h('b',null,'PITWINDOW'),h('span',null,'Independent race analytics')),
      h('div',null,h('a',{href:'/photo-credits.html'},'Photo credits'),h('a',{href:'/docs'},'API'),h('button',{onClick:()=>M(motion==='off'?'system':'off'),'aria-pressed':motion==='off'},motion==='off'?'Motion off':'Reduce motion'))));
}
ReactDOM.createRoot(document.getElementById('root')).render(h(App));
