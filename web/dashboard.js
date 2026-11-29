const h = React.createElement;
const {useState,useEffect} = React;
async function get(url, signal) {
  const r = await fetch(url,{signal});
  if (!r.ok) throw Error("Could not load this observation.");
  return r.json();
}
const pct = x => x == null ? "—" : (100*x).toFixed(1)+"%";
const pretty = name => name.replaceAll("_"," ");
function Board(){
  const [races,setRaces]=useState([]),[date,setDate]=useState(""),[lap,setLap]=useState(12);
  const [frame,setFrame]=useState(null),[model,setModel]=useState(null),[play,setPlay]=useState(false);
  const [driver,setDriver]=useState(""),[question,setQuestion]=useState("Why did this driver get this score?");
  const [answer,setAnswer]=useState(null),[error,setError]=useState("");
  useEffect(()=>{Promise.all([get("/api/races"),get("/api/metrics")]).then(([r,m])=>{
    setRaces(r);setModel(m);setDate(r[0].date);
  }).catch(e=>setError(e.message));},[]);
  const race=races.find(r=>r.date===date);
  useEffect(()=>{
    if (!date) return;
    const controller=new AbortController();
    setAnswer(null);
    get("/api/replay/"+date+"/"+lap,controller.signal).then(setFrame).catch(e=>{
      if(e.name!=="AbortError")setError(e.message);
    });
    return ()=>controller.abort();
  },[date,lap]);
  useEffect(()=>{
    if(!play || !race)return;
    if(lap>=race.distance){setPlay(false);return;}
    const timer=setTimeout(()=>setLap(lap+1),1200);
    return ()=>clearTimeout(timer);
  },[play,lap,race]);
  const rows=frame?.rows || [],selected=rows.find(r=>r.driver===driver)||rows[0];
  const key=date+"/"+lap+"/"+selected?.driver;
  async function ask(){
    setPlay(false);setAnswer({key,text:"Reading lap evidence…"});
    try{
      const a=await get("/api/engineer/"+key+"?question="+encodeURIComponent(question));
      setAnswer({key,text:a.mode+" · "+a.answer});
    }catch(e){setAnswer({key,text:e.message});}
  }
  if(error)return h("p",{role:"alert"},error);
  if(!race)return h("p",null,"Loading race data…");
  return h(React.Fragment,null,
    
    h("section",{className:"hero"},h("div",{className:"eyebrow"},date.slice(0,4)+" SEASON   /   RACE REPLAY"),h("h1",null,race.track,h("br"),"Grand Prix"),h(Car)),
    h("div",{className:"controls"},h("select",{"aria-label":"Select race",value:date,onChange:e=>{
      setPlay(false);setDate(e.target.value);setLap(1);
    }},races.map(r=>h("option",{key:r.date,value:r.date},r.date.slice(0,4)+" · "+r.track))),
    h("small",null,"Forecast horizon · next 3 laps")),
    h("div",{className:"controls strip"},h("button",{className:"primary",onClick:()=>{if(lap>=race.distance)setLap(1);setPlay(!play);}},play?"Pause":"▶ Replay"),
    h("b",null,"Lap "+lap+" / "+race.distance),h("input",{type:"range",min:1,max:race.distance,value:lap,"aria-label":"Replay lap",onChange:e=>{setPlay(false);setLap(Number(e.target.value));}})),
    h("div",{className:"grid"},h("article",null,h("h2",null,"Driver forecasts"),h("table",null,
      h("thead",null,h("tr",null,["Driver","Stint age","Pit chance","Prior alert¹"].map(v=>h("th",{key:v},v)))),
      h("tbody",null,rows.map(r=>h("tr",{key:r.driver,className:selected?.driver===r.driver?"on":""},
        h("td",null,h("button",{onClick:()=>{setDriver(r.driver);setPlay(false);}},pretty(r.driver))),
        h("td",null,r.age),h("td",{className:r.alert?"risk":""},h("span",null,pct(r.probability)),h("div",{className:"meter"},h("i",{style:{width:pct(r.probability||0)}}))),h("td",null,r.verdict||"—")))))),
      h("aside",null,selected && h("section",{className:"panel"},h("div",{className:"label"},"Forecast detail"),h("h2",null,pretty(selected.driver)),
        h("p",null,selected.explanation),h("small",null,"Alert threshold · "+pct(model.threshold)),
        h("input",{type:"text","aria-label":"Question for race analyst",maxLength:400,value:question,onChange:e=>setQuestion(e.target.value)}),
        h("button",{disabled:!question.trim(),onClick:ask},"Ask race analyst"),answer?.key===key&&h("p",{role:"status"},answer.text)),
        h("section",{className:"panel"},h("div",{className:"label"},"Held-out evaluation"),h("h2",null,"2024 · two races"),
        h("div",{className:"metrics"},...["precision","recall"].map(k=>h("div",{key:k},h("strong",null,pct(model.model[k])),h("small",null,k)))),
        h("p",null,"Average precision ",model.model.average_precision," · age baseline ",model.baseline.average_precision),
        h("small",null,model.test_rows.toLocaleString()+" complete driver-lap windows")))),
    h("footer",null,"¹ Result of an alert raised three laps earlier. Green probabilities cross the model threshold. Source: Jolpica F1."));
}
// Original overhead car illustration. All geometry scales with the canvas.
function Car(){
 const ref=React.useRef(null);
 useEffect(()=>{
  const c=ref.current,ctx=c.getContext("2d");
  ctx.scale(2,2);ctx.translate(190,104);ctx.rotate(-.16);
  function shape(points,color){
   ctx.fillStyle=color;ctx.beginPath();
   points.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();ctx.fill();
  }
  for(const side of [-1,1]){
   ctx.save();ctx.scale(1,side);
   for(const x of [-100,93]){
    ctx.fillStyle="#101419";ctx.fillRect(x-18,30,38,24);
    ctx.fillStyle="#52565a";ctx.fillRect(x-16,33,34,3);
    shape([[x-14,37],[x+12,10],[x+18,10],[x+2,37]],"#394149");
   }
   shape([[-138,6],[-120,8],[-91,15],[-61,18],[-45,32],[11,30],[40,20],[74,12],[116,10],[123,0],[-138,0]],"#ff522c");
   shape([[-65,17],[-43,27],[6,25],[38,15],[0,19]],"#ffad72");
   shape([[-145,0],[-142,48],[-124,47],[-118,0]],"#e5e7db");
   shape([[110,0],[109,44],[132,46],[133,0]],"#192127");
   ctx.restore();
  }
  ctx.fillStyle="#192126";ctx.beginPath();ctx.ellipse(-26,0,23,12,0,0,Math.PI*2);ctx.fill();
  ctx.fillStyle="#d6f858";ctx.beginPath();ctx.arc(-17,0,7,0,Math.PI*2);ctx.fill();
  ctx.fillStyle="#fff";ctx.font="italic bold 20px sans-serif";ctx.fillText("PW",20,7);
 },[]);
 return h("canvas",{ref,width:760,height:416,className:"car","aria-hidden":true});
}

function Lab(){
 const [m,set]=useState(null),[err,fail]=useState("");
 useEffect(()=>{get("/api/metrics").then(set).catch(e=>fail(e.message));},[]);
 if(!m)return h("p",null,err||"Loading evaluation…");
 return h("section",{className:"page"},h("div",{className:"eyebrow"},"HELD-OUT TEST  /  2024"),h("h1",null,"Model lab"),h("p",null,"How well did the model anticipate stops in Bahrain and Hungary?"),
 h("div",{className:"cards"},...[["Training windows",m.train_rows],["Validation windows",m.validation_rows],["Test windows",m.test_rows]].map(([k,v])=>h("section",{key:k,className:"panel"},h("small",null,k),h("strong",null,v.toLocaleString())))),
 h("section",{className:"panel"},h("h2",null,"Forecast performance"),h("table",null,h("thead",null,h("tr",null,...["Measure","PitWindow","Stint-age rule"].map(t=>h("th",{key:t},t)))),h("tbody",null,...[["Precision","precision"],["Recall","recall"],["False alerts","false_alerts"],["Missed windows","missed_windows"]].map(([label,k],i)=>h("tr",{key:k},h("td",null,label),h("td",{className:"risk"},i<2?pct(m.model[k]):m.model[k]),h("td",null,i<2?pct(m.baseline[k]):m.baseline[k])))))),
 h("p",null,"Each observation covers one driver and the following three laps. Overlapping windows can refer to the same stop."));
}

function Compare(){
 const [races,R]=useState([]),[date,D]=useState(""),[rows,S]=useState([]),[lap,L]=useState(15),[a,A]=useState(""),[b,B]=useState(""),[err,E]=useState("");
 useEffect(()=>{get("/api/races").then(r=>{R(r);D(r[0].date)}).catch(e=>E(e.message))},[]);
 useEffect(()=>{if(!date)return;const c=new AbortController();
 get("/api/replay/"+date+"/"+lap,c.signal).then(f=>{S(f.rows);E("")}).catch(e=>{if(e.name!=="AbortError")E(e.message)});
 return ()=>c.abort()},[date,lap]);
 const first=rows.find(r=>r.driver===a)||rows[0],others=rows.filter(r=>r!==first),second=others.find(r=>r.driver===b)||others[0];
 function card(row,list,set,index){
  if(!row)return h("p",null,"No second observation at this lap.");
  return h("section",{className:"panel rival"},h("div",{className:"eyebrow"},"DRIVER 0"+index),h("select",{"aria-label":"Driver "+index,value:row.driver,onChange:e=>set(e.target.value)},...list.map(r=>h("option",{key:r.driver,value:r.driver},pretty(r.driver)))),h("strong",null,pct(row.probability)),h("small",null,"Chance of pitting in the next three laps"),h("div",{className:"meter"},h("i",{style:{width:pct(row.probability||0)}})),h("p",null,row.age+" laps this stint · "+row.stops+" recorded stops"),h("p",null,row.explanation));
 }
 return h("section",{className:"page"},h("div",{className:"eyebrow"},"HEAD TO HEAD"),h("h1",null,"Driver comparison"),h("div",{className:"controls strip"},h("select",{"aria-label":"Comparison race",value:date,onChange:e=>{D(e.target.value);L(15)}},...races.map(r=>h("option",{key:r.date,value:r.date},r.track+" "+r.date.slice(0,4)))),h("b",null,"Lap "+lap),h("input",{type:"range",min:1,max:races.find(r=>r.date===date)?.distance||57,value:lap,"aria-label":"Comparison lap",onChange:e=>L(+e.target.value)})),err&&h("p",null,err),h("div",{className:"cards"},card(first,rows,A,1),card(second,others,B,2)));
}

function App(){
 const [tab,T]=useState("Race replay");
 return h(React.Fragment,null,h("header",null,h("b",null,h("i",null,"//")," PitWindow"),h("nav",{"aria-label":"Dashboard views"},...["Race replay","Driver comparison","Model lab"].map(t=>h("button",{key:t,"aria-pressed":tab===t,onClick:()=>T(t)},t)))),
 tab==="Race replay"?h(Board):tab==="Driver comparison"?h(Compare):h(Lab));
}
ReactDOM.createRoot(document.getElementById("root")).render(h(App));
