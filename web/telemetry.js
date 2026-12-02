import {h,useState,useEffect,useRef,useMemo,useFeed,dates,day,clock,heading,tag,Driver,Source,FeedState,action,weekendLink} from './desk-kit.js';

function SpeedPlot({samples,idx}){
  const ref=useRef(null);
  const frame=useRef(null);
  useEffect(()=>{
    const c=ref.current;
    if(!c || !samples.length) return;
    const ctx=c.getContext('2d'),t0=Date.parse(samples[0].t),t1=Date.parse(samples[samples.length-1].t);
    function paint(){
      const scale=window.devicePixelRatio||1,w=Math.max(100,c.clientWidth),hh=176;
      c.width=Math.round(w*scale);c.height=Math.round(hh*scale);ctx.setTransform(scale,0,0,scale,0,0);
      const left=36,right=w-12,top=10,bottom=hh-23,peak=Math.max(50,Math.ceil(Math.max(...samples.map(s=>s.speed))/50)*50);
      const X=t=>left+(Date.parse(t)-t0)/Math.max(1,t1-t0)*(right-left);
      const Y=v=>bottom-v/peak*(bottom-top);
      ctx.fillStyle='#111318';ctx.fillRect(0,0,w,hh);ctx.font='10px monospace';
      for(let k=0;k<=4;k++){const v=peak*k/4,y=Y(v);ctx.strokeStyle='#31343b';ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(left,y);ctx.lineTo(right,y);ctx.stroke();ctx.fillStyle='#a8aab2';ctx.fillText(Math.round(v),2,y+3);}
      ctx.fillText('0 s',left,hh-3);ctx.textAlign='right';ctx.fillText(((t1-t0)/1000).toFixed(1)+' s',right,hh-3);ctx.textAlign='left';
      ctx.strokeStyle='#ff534e';ctx.lineWidth=2;ctx.beginPath();
      samples.forEach((p,i)=>{if(i)ctx.lineTo(X(p.t),Y(p.speed));else ctx.moveTo(X(p.t),Y(p.speed));});ctx.stroke();
      frame.current={ctx,left,right,top,bottom,w,hh,X,Y,scale,base:ctx.getImageData(0,0,c.width,c.height)};
      cursor(cursorRef.current);
    }
    function cursor(i){
      const f=frame.current,p=samples[i];if(!f||!p)return;
      f.ctx.putImageData(f.base,0,0);const x=f.X(p.t),y=f.Y(p.speed);
      f.ctx.strokeStyle='#c0b7ab';f.ctx.lineWidth=1;f.ctx.setLineDash([3,4]);f.ctx.beginPath();f.ctx.moveTo(x,f.top);f.ctx.lineTo(x,f.bottom);f.ctx.stroke();f.ctx.setLineDash([]);f.ctx.fillStyle='#fcf6e9';f.ctx.beginPath();f.ctx.arc(x,y,4,0,2*Math.PI);f.ctx.fill();
    }
    cursorFn.current=cursor;paint();const ro=new ResizeObserver(paint);ro.observe(c);
    return ()=>{ro.disconnect();cursorFn.current=null;frame.current=null;};
  },[samples]);
  const cursorFn=useRef(null),cursorRef=useRef(idx);
  useEffect(()=>{cursorRef.current=idx;cursorFn.current?.(idx);},[idx]);
  return h('canvas',{ref,className:'speed-plot',role:'img','aria-label':'Speed in kilometres per hour plotted against elapsed seconds. The sample values are also shown above the chart.'});
}

function Playback({report,person,live=false}){
  const samples=report.samples||[],times=useMemo(()=>samples.map(p=>Date.parse(p.t)),[samples]);
  const [selected,S]=useState(0),[playing,P]=useState(false),[rate,R]=useState(1);
  const index=live?samples.length-1:Math.min(selected,samples.length-1),p=samples[index];
  const timeline=useRef(0);
  useEffect(()=>{
    if(!playing||live||!times.length)return;
    let handle;const start=performance.now(),base=timeline.current||times[0];
    function tick(now){
      const target=base+(now-start)*rate;
      timeline.current=Math.min(target,times[times.length-1]);
      let lo=0,hi=times.length-1;
      while(lo<hi){const mid=Math.ceil((lo+hi)/2);if(times[mid]<=target)lo=mid;else hi=mid-1;}
      S(lo);if(target<times[times.length-1])handle=requestAnimationFrame(tick);else P(false);
    }
    handle=requestAnimationFrame(tick);return ()=>cancelAnimationFrame(handle);
  },[playing,live,rate,times]);
  if(!p)return h('p',{className:'notice'},'The timing feed returned no speed samples for this interval.');
  function play(){
    if(playing){P(false);return;}
    if(index===times.length-1){S(0);timeline.current=times[0];}else timeline.current=times[index];
    P(true);
  }
  const stats=[['Gear',p.gear??'—'],['RPM',p.rpm==null?'—':Math.round(p.rpm).toLocaleString()],['Throttle',p.throttle==null?'—':Math.round(p.throttle)+'%'],['Brake',p.brake==null?'—':(p.brake>0?'On':'Off')]];
  const label=live?({live:'Live sample',delayed:'Delayed feed',awaiting_samples:'Awaiting data'}[report.state]||report.state):'Recorded lap';
  return h('section',{className:'pane console'},heading('CAR TELEMETRY','Speed monitor',tag(label,report.state==='live'?'hot':'')),
    h('div',{className:'instrument'},h('div',null,h(Driver,{person,large:true,sub:[person.team,'#'+person.number].filter(Boolean).join(' · ')}),
    h('div',{className:'speed-value'},h('b',null,Math.round(p.speed)),h('span',null,'km/h'))),h('div',{className:'sensor-grid'},...stats.map(([k,v])=>h('div',{key:k},h('small',null,k),h('strong',null,v))))),
    p.rpm!=null&&h('div',{className:'rev-lights','aria-hidden':true},...Array.from({length:14},(_,i)=>h('i',{key:i,className:p.rpm>=(i+1)*900?'lit':''}))),
    h('div',{className:'chart-head'},h('span',null,report.kind==='timing_loops'?'TIMING-LOOP SPEEDS':'SPEED TRACE'),h('span',null,samples.length.toLocaleString()+' readings')),
    h(SpeedPlot,{samples,idx:index}),
    !live&&h('div',{className:'playbar'},h('button',{className:'smallbtn red',onClick:play,disabled:samples.length<2},playing?'Ⅱ Pause':'▶ Play'),
      h('input',{type:'range',min:0,max:samples.length-1,value:index,'aria-label':'Telemetry sample',onChange:e=>{P(false);S(+e.target.value);timeline.current=times[+e.target.value];}}),
      h('span',{className:'elapsed'},((times[index]-times[0])/1000).toFixed(1)+' s'),h('select',{'aria-label':'Replay speed',value:rate,onChange:e=>R(+e.target.value)},...[1,2,4].map(r=>h('option',{key:r,value:r},r+'×')))),
    h('p',{className:'source'},'Sample '+new Date(p.t).toISOString().slice(11,23)+' UTC · '+report.feed.provider),
    report.feed.provider==='TracingInsights / FastF1'&&h('p',{className:'source'},'Channels are synchronized by the data provider. Some values between original measurements are interpolated.'),
    report.lap?.sectors?.some(x=>x!=null)&&h('div',{className:'splits'},...report.lap.sectors.map((v,i)=>h('span',{key:i},h('small',null,'S'+(i+1)+' '),v==null?'—':v.toFixed(3)+' s'))));
}
function Control({path,zone}){
  const feed=useFeed(path,45000);
  return h('section',{className:'pane'},heading('FIA MESSAGES','Race control'),h(FeedState,{feed},feed.data?.messages?.length?
    h('ol',{className:'control-log'},...feed.data.messages.slice(0,20).map((m,i)=>h('li',{key:m.time+'-'+i},h('time',null,clock(m.time,zone)),h('div',null,h('small',null,[m.flag||m.category,m.lap?'Lap '+m.lap:null].filter(Boolean).join(' · ')),h('p',null,m.message))))):
    h('p',{className:'muted'},'No messages have been published for this session.')));}
function CarDesk({session,feature,live=false,zone}){
  const base='/sessions/'+session.key,exact=feature?'?exact=true':'',active=live?15000:0;
  const drivers=useFeed(base+'/drivers'+exact,live?45000:0),[selected,D]=useState(null),[picked,L]=useState(null);
  const roster=(drivers.data?.drivers||[]).filter(p=>!feature||feature.recorded_laps[p.number]?.length);
  const person=roster.find(p=>p.number===selected)||roster[0],num=person?.number;
  const lapFeed=useFeed(num&&!live?base+'/drivers/'+num+'/laps'+exact:null);
  const available=(lapFeed.data?.laps||[]).filter(l=>l.start&&(l.duration||feature?.recorded_laps[num]?.includes(l.lap))&&(!feature||feature.recorded_laps[num]?.includes(l.lap)));
  const lap=available.some(r=>r.lap===picked)?picked:available[0]?.lap;
  const speed=useFeed(num&&(live||lap)?base+'/drivers/'+num+'/speed?'+(live?'live=true':'lap='+lap+(feature?'&exact=true':'')):null,active);
  useEffect(()=>{D(null);L(null);},[session.key]);
  return h(React.Fragment,null,h('div',{className:'toolbar'},h('label',null,'Driver ',h('select',{value:num||'',disabled:!roster.length,onChange:e=>{D(+e.target.value);L(null);}},!roster.length&&h('option',null,'Awaiting roster'),...roster.map(p=>h('option',{key:p.number,value:p.number},'#'+p.number+'  '+p.name)))),
    !live&&h('label',null,'Lap ',h('select',{value:lap||'',disabled:!available.length,onChange:e=>L(+e.target.value)},!available.length&&h('option',null,'—'),...available.map(l=>h('option',{key:l.lap,value:l.lap},l.lap)))),
    h('span',{className:'toolbar-note'},[session.circuit,day(session.start,zone)].filter(Boolean).join('  /  '))),
    h(FeedState,{feed:drivers,loading:'Loading the session roster…'},!roster.length&&h('p',{className:'notice'},'No driver roster is available for this session.')),
    num&&!live&&h(FeedState,{feed:lapFeed,loading:'Loading completed laps…'},!available.length&&h('p',{className:'notice'},'No complete laps are available for this driver.')),
    !!num&&(live||!!lap)&&h(FeedState,{feed:speed,loading:'Loading measured car speeds…'},speed.data&&h(Playback,{key:session.key+'-'+num+'-'+(lap||'live'),report:speed.data,person,live})),
    h(Control,{path:base+'/control'+exact,zone}));
}
export function Telemetry({year,round,zone}){
  const feature=useFeed('/feature'),isFeatured=!year||(feature.data?.year===year&&feature.data?.round===round);
  const [mode,M]=useState('featured');
  const exact=isFeatured&&mode==='featured';
  const fullPath=year?'/weekends/'+year+'/'+round+'/session':(feature.data?'/weekends/'+feature.data.year+'/'+feature.data.round+'/session':null);
  const session=useFeed(!exact&&fullPath?fullPath:null);
  const s=exact?feature.data?.session:session.data;
  const source=exact?feature:session;
  return h(React.Fragment,null,h('div',{className:'page-top'},h('p',{className:'kicker'},'ONBOARD  /  RECORDED'),h('h1',null,'Telemetry room'),h('p',null,'Read speed, braking, throttle and gear from a selected driver’s lap.')),
    h('div',{className:'telemetry-nav'},isFeatured&&h('div',{className:'segments'},...['featured','full'].map(m=>h('button',{key:m,'aria-pressed':mode===m,onClick:()=>M(m)},m==='featured'?'Featured laps':'Full session'))),
      h('a',{className:'textlink',href:'#calendar'},'Choose another weekend ›'),!isFeatured&&h('a',{className:'textlink',href:'#telemetry'},'Play featured laps ›')),
    h(FeedState,{feed:source,loading:'Opening recorded session…'},s&&h(CarDesk,{key:s.key+'-'+exact,session:s,feature:exact?feature.data:null,zone})));
}
export function Live({zone}){
  const board=useFeed('/track',30000),session=useFeed('/live',45000);
  const data=board.data,active=session.data?.state==='session_window',s=session.data?.session;
  const names={live:'Live timing',delayed:'Delayed timing',scheduled:'Scheduled',final:'Final classification',off_track:'Off track',timing_unavailable:'Timing unavailable'};
  return h(React.Fragment,null,h('div',{className:'page-top'},h('p',{className:'kicker'},'TRACK FEED'),h('h1',null,'Live timing'),h('p',null,'Public session order refreshes every 30 seconds while this page is open.')),
    h('div',{className:'week-grid'},h('section',{className:'pane'},heading('PUBLIC TIMING',data?.event||'Session order',data&&tag(names[data.state]||data.state,data.state==='live'?'hot':'')),
      h(FeedState,{feed:board,loading:'Checking the public timing board…'},data&&h(React.Fragment,null,h('p',{className:'event-caption'},[data.session,data.start&&day(data.start,zone),data.start&&clock(data.start,zone),data.lap?'Lap '+data.lap:null].filter(Boolean).join(' · ')),
      data.rows.length?h('div',{className:'live-field'},...data.rows.map(r=>h('div',{key:r.position},h('b',{className:'pos'},'P'+r.position),h(Driver,{person:r.driver})))):h('p',{className:'muted'},'Driver order appears when the provider publishes timing.'),
      h('p',{className:'source'},data.feed.provider+' · Last checked '+clock(data.checked_at,zone)+' '+zone),data.feed.issue&&h('p',{className:'source'},'The public timing feed is unavailable. Showing the published schedule.')))),
    h('section',{className:'pane go-panel'},heading('ONBOARD','Car speed'),h(FeedState,{feed:session,loading:'Checking session availability…'},session.data&&h('p',null,
      active?(session.data.configured?'The session is active. Timestamped car readings appear below.':'This session is active. Live car speed requires an OpenF1 subscription configured on the server.'):
      session.data.state==='unavailable'?'Session status is temporarily unavailable. The recorded laps are ready to play.':'No active telemetry session. You can use the speed monitor with a recorded lap.')),action('Play a recorded lap','#telemetry',true))),
    active&&s&&session.data.configured&&h(CarDesk,{key:s.key,session:s,live:true,zone}));
}
