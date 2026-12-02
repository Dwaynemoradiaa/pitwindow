import json
from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from pit_api import router as pit_router
from providers import FeedError
from raceweek import identity
from engine import ROOT, FEATURES, load_races, observe, score

app = FastAPI(title="PitWindow",version="2.0")
app.include_router(pit_router)

@app.exception_handler(FeedError)
async def feed_error(_request, exc):
    status = {"unknown":404, "invalid":422, "scheduled":409, "off_track":409,
              "unpublished":404, "rate_limited":429, "access_required":403}.get(exc.kind,503)
    headers = {"Retry-After":"60"} if status in (429,503) else None
    return JSONResponse({"code":exc.kind, "detail":str(exc)},status_code=status,headers=headers)

races = load_races()
model = json.loads((ROOT/"data/model.json").read_text())

@app.get("/api/races")
def calendar():
    return [dict(date=d,track=r["track"],distance=r["distance"]) for d,r in sorted(races.items(),reverse=True)]

@app.get("/api/metrics")
def metrics():
    return model

@app.get("/api/replay/{date}/{lap}")
def replay(date:str,lap:int,driver:str|None=Query(None)):
    race = races.get(date)
    if not race or not 1 <= lap <= race["distance"]:
        raise HTTPException(404,"Unknown race or lap")
    if driver and driver not in race["drivers"]:
        raise HTTPException(404,"Unknown driver")
    rows = []
    for name,(completed,stops) in race["drivers"].items():
        if (driver and name!=driver) or completed < lap:
            continue
        x = observe(race,stops,lap)
        probability,effects = score(model,x)
        active = lap <= race["distance"]-3
        previous = lap-3
        verdict = None
        if previous >= 1:
            old,_ = score(model,observe(race,stops,previous))
            if old >= model["threshold"]:
                verdict = "Hit" if any(previous<s<=lap for s in stops) else "Miss"
        # Group the two age terms and the correlated race-progress terms.
        grouped = {"stint age":effects[0]+effects[1],"race stage":effects[2]+effects[3],
                   "previous stops":effects[4],"circuit":effects[5]}
        factor = max(grouped,key=lambda k:abs(grouped[k]))
        explanation = (f"At lap {lap}, {name.replace('_',' ')} has completed {x[0]} laps since the start or last stop. "
                       f"The largest contribution relative to the training average is {factor} "
                       f"({grouped[factor]:+.2f} log-odds).")
        rows.append(dict(driver=name,person=identity(name, year=date[:4]),age=x[0],stops=x[4],probability=round(probability,4) if active else None,
                         alert=active and probability>=model["threshold"],verdict=verdict,explanation=explanation))
    return dict(lap=lap,track=race["track"],rows=sorted(rows,key=lambda r:-(r["probability"] or 0)))

@app.get("/api/engineer/{date}/{lap}/{driver}")
def engineer(date:str,lap:int,driver:str,question:str=Query(min_length=1,max_length=400)):
    import os
    from urllib.request import Request,urlopen
    from urllib.error import URLError
    frame = replay(date,lap,driver)
    if not frame["rows"]:
        raise HTTPException(404,"No observation for this driver at this lap")
    facts = frame["rows"][0]
    fallback = facts["explanation"] + (" Three-lap probability: "+format(facts["probability"],".1%")+"."
                if facts["probability"] is not None else " Fewer than three scheduled laps remain.")
    llm = os.getenv("OLLAMA_MODEL")
    if not llm:
        return dict(mode="Model explanation",answer=fallback)
    payload = dict(model=llm,stream=False,messages=[
        dict(role="system",content="You are a race analyst. Answer briefly, using only the supplied lap snapshot. State when data is missing. Scores estimate a stop in the next three laps. Verdict describes a forecast three laps ago."),
        dict(role="user",content=json.dumps(dict(snapshot=facts,question=question)))])
    req = Request("http://127.0.0.1:11434/api/chat",data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"})
    try:
        with urlopen(req,timeout=30) as res:
            return dict(mode=llm,answer=json.load(res)["message"]["content"])
    except (URLError,TimeoutError,KeyError,ValueError):
        return dict(mode="Local AI unavailable · model explanation",answer=fallback)

app.mount("/",StaticFiles(directory=ROOT/"web",html=True),name="dashboard")
