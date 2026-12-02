import {h,useState,useEffect,useFeed,api,pad,weekendLink,upcoming,raceWindow,dates,day,clock,action,heading,tag,Driver,Source,FeedState,Countdown,SessionList} from './desk-kit.js';

function RaceLine({race,year,zone,showYear=false}){
  return h('a',{className:'race-line',href:weekendLink(year,race.round)},h('span',{className:'round'},'R'+pad(race.round)),h('span',{className:'race-name'},h('strong',null,race.name),h('small',null,race.circuit)),h('span',{className:'race-date'},dates(race.start||race.date,zone,showYear?{day:'2-digit',month:'short',year:'numeric'}:{day:'2-digit',month:'short'})),h('span',{className:'arrow','aria-hidden':true},'›'));
}
function Hero({race,year,zone}){
  const name=race?.name||'Race centre', title=name.replace(/\s*Grand Prix$/i,'');
  return h('section',{className:'hero-card'},h('div',{className:'hero-copy'},
    h('p',{className:'hero-kicker'},h('i'),race?(raceWindow(race)?'SCHEDULED RACE WINDOW':upcoming(race)?'NEXT GRAND PRIX':'LATEST GRAND PRIX'):'PITWINDOW RACE CENTRE',race&&'   /   '+year+' SEASON'),
    h('h1',null,title,name!==title&&h('em',null,'Grand Prix')),
    race&&h('p',{className:'venue'},race.circuit+'  ·  '+race.country),
    h('div',{className:'actions'},race&&action('Race weekend',weekendLink(year,race.round)),raceWindow(race)?action('Live timing','#live',true):action('Speed monitor','#telemetry',true))),
    race?.start&&upcoming(race)&&h('div',{className:'hero-clock'},h('span',{className:'micro'},'LIGHTS OUT IN'),h(Countdown,{start:race.start})));
}
export function Home({zone,year}){
  const season=useFeed('/calendar/'+year,60000);
  const races=season.data?.races||[];
  const active=races.find(raceWindow),next=races.filter(upcoming),past=races.filter(r=>!upcoming(r)&&!raceWindow(r)).reverse();
  const needNext=!!season.data&&next.length<3;
  const following=useFeed(needNext?'/calendar/'+(year+1):null,900000);
  const schedule=[...next.map(r=>[year,r]),...(following.data?.races||[]).map(r=>[year+1,r])].slice(0,3);
  const previous=useFeed(season.data&&!past.length?'/calendar/'+(year-1):null);
  const oldFinish=(previous.data?.races||[]).filter(r=>!upcoming(r)&&!raceWindow(r)).at(-1);
  const recent=past[0]||oldFinish,recentYear=past[0]?year:year-1;
  const featured=active?[year,active]:(schedule[0]||[recentYear,recent]);
  const classification=useFeed(recent?'/weekends/'+recentYear+'/'+recent.round+'/results':null);
  return h(React.Fragment,null,h(Hero,{race:featured[1],year:featured[0],zone}),
    season.error&&h(FeedState,{feed:season}),
    h('div',{className:'home-grid'},h('section',{className:'pane'},heading('SEASON CALENDAR','Coming up',h('a',{className:'textlink',href:'#calendar/'+year},'Full calendar ›')),
      schedule.length?schedule.map(([y,r])=>h(RaceLine,{key:y+'-'+r.round,race:r,year:y,zone,showYear:true})):h('p',{className:'muted'},season.data?'Awaiting the next published weekend.':'Loading calendar…')),
    h('section',{className:'pane signal-panel'},heading('TIMING FEED','Latest finish',recent&&h('a',{className:'textlink',href:weekendLink(recentYear,recent.round)},'Results ›')),
      recent?h('p',{className:'event-caption'},recent.name+' · '+day(recent.date,zone)):h('p',{className:'muted'},'Pending results'),
      classification.data?.rows?.length?h('div',{className:'podium'},...classification.data.rows.slice(0,3).map((r,i)=>h('div',{key:r.driver.id},h('b',{className:'pos'},'P'+(i+1)),h(Driver,{person:r.driver,sub:r.driver.team})))):recent&&h(FeedState,{feed:classification,loading:'Loading classification…'},h('p',null,'Classification pending.')))),
    h('div',{className:'workshop'},h('div',null,h('p',{className:'kicker'},'STRATEGY DESK'),h('h2',null,'When should they box?'),h('p',null,'Replay a race lap by lap and inspect the model’s next-three-lap pit forecast.')),action('Open strategy lab','#strategy/replay',true)));
}
export function Calendar({year,zone,seasons}){
  const [filter,F]=useState('All');
  const cal=useFeed('/calendar/'+year,60000);
  const all=cal.data?.races||[],rows=all.filter(r=>filter==='All'||(filter==='Upcoming'?upcoming(r):!upcoming(r)));
  return h(React.Fragment,null,h('div',{className:'page-top'},h('p',{className:'kicker'},'RACE WEEKENDS'),h('h1',null,'Season calendar'),h('p',null,'Practice, qualifying, sprints and race starts in '+zone+'.')),
    h('div',{className:'toolbar'},h('label',null,'Season ',h('select',{value:year,onChange:e=>location.hash='calendar/'+e.target.value},...(seasons.includes(year)?seasons:[year,...seasons]).map(y=>h('option',{key:y},y)))),
      h('div',{className:'segments','aria-label':'Filter races'},...['All','Upcoming','Past'].map(t=>h('button',{key:t,'aria-pressed':t===filter,onClick:()=>F(t)},t)))),
    h(FeedState,{feed:cal,loading:'Loading season calendar…'},h('section',{className:'pane'},heading(year+' SEASON',rows.length+' race weekend'+(rows.length===1?'':'s')),rows.length?rows.map(r=>h(RaceLine,{key:r.round,race:r,year,zone})):h('p',{className:'notice'},'No weekends match this filter.'),h(Source,{feed:cal.data?.feed}))));
}
function TimingTable({rows,lap=false}){
  return h('div',{className:'scroll-table'},h('table',{className:'timing-table'},h('thead',null,h('tr',null,...(lap?['Pos','Driver','Lap time']:['Pos','Driver','Laps','Time / status']).map(v=>h('th',{key:v,scope:'col'},v)))),
    h('tbody',null,...rows.map(r=>h('tr',{key:r.driver.id},h('td',{className:'rank'},pad(r.position||0)),h('td',null,h(Driver,{person:r.driver,sub:r.driver.team||r.driver.code})),!lap&&h('td',null,r.laps??'—'),h('td',{className:'mono'},r.time||r.status||'—'))))));
}
function LapTower({base,race,distance}){
  const [lap,L]=useState(1),[play,P]=useState(false);
  const field=useFeed(base+'/laps/'+lap);
  const max=distance||Math.max(1,...race.bundled_laps,lap);
  useEffect(()=>{
    if(!play||!field.data||field.error) return;
    if(lap>=max){P(false);return;}
    const id=setTimeout(()=>L(n=>n+1),1800);
    return ()=>clearTimeout(id);
  },[play,field.data,field.error,lap,max]);
  useEffect(()=>{if(field.error)P(false);},[field.error]);
  return h(React.Fragment,null,h('div',{className:'toolbar lap-toolbar'},
    h('button',{className:'smallbtn',onClick:()=>{if(lap>=max)L(1);P(!play);},disabled:max<2},play?'Pause':'▶ Play laps'),
    h('button',{'aria-label':'Previous lap',disabled:lap<=1,onClick:()=>{P(false);L(lap-1);}},'−'),h('b',null,'Lap '+lap),
    h('button',{'aria-label':'Next lap',disabled:distance?lap>=max:lap>=250,onClick:()=>{P(false);L(lap+1);}},'+'),
    distance&&h('input',{type:'range',min:1,max,value:lap,'aria-label':'Displayed lap',onChange:e=>{P(false);L(+e.target.value);}})),
    h(FeedState,{feed:field,loading:'Loading lap '+lap+'…'},field.data?.rows?.length?h(React.Fragment,null,
      h('div',{className:'lap-leader',key:lap},h('div',null,h('p',{className:'kicker'},'FIRST ACROSS THE LINE · LAP '+lap),h(Driver,{person:field.data.rows[0].driver,large:true})),
        h('strong',{className:'leader-time'},field.data.rows[0].time||'—')),
      h(TimingTable,{key:lap,rows:field.data.rows,lap:true})):h('p',{className:'notice'},'No driver crossed the timing line in this feed.'),h(Source,{feed:field.data?.feed})));
}
export function Weekend({year,round,zone}){
  const base='/weekends/'+year+'/'+round;
  const weekend=useFeed(base,60000),race=weekend.data;
  const [tab,T]=useState('Results');
  const past=race&&race.phase!=='scheduled',results=useFeed(past?base+'/results':null);
  return h(FeedState,{feed:weekend,loading:'Opening race weekend…'},race&&h(React.Fragment,null,
    h('div',{className:'page-top weekend-title'},h('a',{className:'textlink',href:'#calendar/'+year},'← '+year+' calendar'),h('p',{className:'kicker'},'ROUND '+pad(round)+'   /   '+race.country),h('h1',null,race.name),h('p',null,race.circuit+'  ·  '+day(race.start||race.date,zone))),
    h('div',{className:'week-grid'},h('section',{className:'pane'},heading('RACE WEEKEND','Session times',h('a',{className:'textlink',href:api+base+'/calendar.ics',download:true},'Add to calendar ↓')),h(SessionList,{race,zone}),h('p',{className:'source'},'Times shown in '+zone)),
      h('section',{className:'pane go-panel'},heading('PIT WALL',past?'Race coverage':'Race start'),!past&&race.start?h(Countdown,{start:race.start}):h('p',null,past?'Explore driver order, lap times and available speed traces.':'The exact start time is awaiting publication.'),action(past?'Weekend telemetry':'Open live timing',past?'#telemetry/'+year+'/'+round:'#live',true))),
    past&&h('section',{className:'pane'},heading('TIMING TOWER','Driver order',h('div',{className:'segments'},...['Results','Lap by lap'].map(t=>h('button',{key:t,'aria-pressed':tab===t,onClick:()=>T(t)},t)))),
      tab==='Results'?h(FeedState,{feed:results},results.data?.rows?.length?h(TimingTable,{rows:results.data.rows}):h('p',{className:'notice'},'Waiting for the classification.'),h(Source,{feed:results.data?.feed})):h(LapTower,{base,race,distance:results.data?.distance}))));
}
