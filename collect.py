"""Download factual race results and stops from Jolpica, using a local cache."""
import csv
import json
import time
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
# year, round, circuit, scheduled laps (Bahrain & Hungary)
CALENDAR = [(2019,2,12),(2020,15,3),(2021,1,11),(2022,1,13),(2023,1,11),(2024,1,13)]
RACES = sorted((year, rnd, track, distance)
               for year, bh, hu in CALENDAR
               for rnd, track, distance in [(bh,"Bahrain",57),(hu,"Hungary",70)])

def fetch(year, rnd, resource):
    cache = ROOT / ".cache" / f"{year}-{rnd}-{resource}.json"
    if cache.exists():
        return json.loads(cache.read_text())
    url = f"https://api.jolpi.ca/ergast/f1/{year}/{rnd}/{resource}/?limit=100"
    for attempt in range(4):
        try:
            with urlopen(Request(url, headers={"User-Agent":"PitWindow-educational/1.0"}),timeout=25) as response:
                data = json.load(response)["MRData"]
            assert int(data["total"]) <= 100, "Response needs pagination"
            race = data["RaceTable"]["Races"][0]
            cache.parent.mkdir(exist_ok=True)
            cache.write_text(json.dumps(race))
            return race
        except (OSError,ValueError):
            if attempt == 3:
                raise
            time.sleep(2**attempt)

def collect():
    rows = []
    for year, rnd, track, distance in RACES:
        result = fetch(year,rnd,"results")
        assert track in result["raceName"] or (track == "Hungary" and "Hungarian" in result["raceName"]), result["raceName"]
        stops = fetch(year,rnd,"pitstops")["PitStops"]
        for driver in result["Results"]:
            name = driver["Driver"]["driverId"]
            laps = int(driver["laps"])
            pits = sorted({int(s["lap"]) for s in stops if s["driverId"] == name and int(s["lap"]) <= laps})
            rows.append([result["date"],track,distance,name,laps," ".join(map(str,pits))])
        print(result["raceName"],year,flush=True)
    path = ROOT / "data/races.csv"
    tmp = path.with_suffix(".tmp")
    with tmp.open("w",newline="") as output:
        writer = csv.writer(output)
        writer.writerow(["date","track","distance","driver","laps","stops"])
        writer.writerows(rows)
    tmp.replace(path)

if __name__ == "__main__":
    collect()
