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
    setFrame(null);setAnswer(null);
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
    h("header",null,h("b",null,"Pit",h("i",null,"Window")),h("span",null,"Formula 1  /  Strategy replay")),
    h("h1",null,race.track+" Grand Prix"),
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
        h("td",null,r.age),h("td",{className:r.alert?"risk":""},pct(r.probability)),h("td",null,r.verdict||"—")))))),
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
ReactDOM.createRoot(document.getElementById("root")).render(h(Board));
