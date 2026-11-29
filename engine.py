"""Lap-end observations shared by training, backtesting and replay."""
import csv
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FEATURES = ["stint_age","stint_age_squared","race_fraction","laps_remaining","stops_so_far","hungary"]

def load_races():
    races = {}
    with (ROOT / "data/races.csv").open() as source:
        for row in csv.DictReader(source):
            race = races.setdefault(row["date"],dict(track=row["track"], distance=int(row["distance"]),drivers={}))
            race["drivers"][row["driver"]] = (int(row["laps"]), list(map(int,row["stops"].split())))
    return races

def observe(race, stops, lap):
    seen = [stop for stop in stops if stop <= lap]
    age = lap - (seen[-1] if seen else 0)
    distance = race["distance"]
    return [age, age**2, lap/distance, distance-lap, len(seen), int(race["track"]=="Hungary")]

def samples(races, years):
    for date,race in races.items():
        if int(date[:4]) in years:
            for laps,stops in race["drivers"].values():
                # Require three observed subsequent laps, even for retired cars.
                for lap in range(1,laps-2):
                    yield observe(race,stops,lap), int(any(lap < s <= lap+3 for s in stops))

def score(model, features):
    effects = [w*(v-m)/s for v,m,s,w in zip(features, model["mean"],model["scale"],model["weights"])]
    logit = model["bias"] + sum(effects)
    return 1/(1+math.exp(-max(-50,min(50,logit)))), effects
