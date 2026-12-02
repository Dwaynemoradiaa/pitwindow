# PitWindow

PitWindow is a Formula 1 race centre for tracking race weekends, comparing laps and exploring pit-stop forecasts. The React interface and FastAPI backend run together. The interviewer demo works between races and includes real onboard recordings from the Qatar Grand Prix.

## Try it on Windows

1. Extract the ZIP into its own folder. Open the folder containing `app.py`.
2. Double-click **Start PitWindow.cmd**. The first launch creates a Python environment and installs the dependencies. Python 3.12 is recommended.
3. The race centre opens in your browser. Leave the terminal open while using it. Press **Ctrl+C** in that window to stop the server.

Open **Telemetry → Featured laps**, pick Lando Norris or Max Verstappen, and press **Play**. Use the slider to inspect braking points and gear changes. Open **Calendar → 2026 → Qatar Grand Prix → Lap by lap** to see all the drivers crossing the line. Change the timezone at the top of the page to see session starts in your local time or UTC.

## Race coverage

| View | What it shows |
| --- | --- |
| Race centre | The next Grand Prix, countdown to a confirmed race start, upcoming weekends and the latest finish |
| Calendar | Season and date filters, sprint and Grand Prix schedules, local start times, and per-weekend calendar export |
| Weekend | Session schedule, race classification with driver photos, and lap-by-lap order and times |
| Live timing | ESPN’s public session order checked every 30 seconds. Live, scheduled, delayed and final are distinct feed states |
| Telemetry | Choose a completed weekend or the packaged Qatar replay. Play, pause or scrub timestamped speed, throttle, gear, RPM and brake signals. Race control shows timestamped messages |
| Strategy lab | The original pit forecast, driver comparison, per-lap explanations and held-out model evaluation |

The included calendars cover 2023–2027. Future sessions without a published start time show **Time TBC**. For the current and next season, the backend rechecks the schedule as visitors use the app and caches it for 15 minutes. Additional season coverage, classifications, laps and telemetry load from the providers when available. A supported weekend can have a schedule before results or onboard data are published.

The packaged Qatar session includes Norris’s lap 41 and Verstappen’s lap 57, their synchronized telemetry, the session roster and an excerpt of race-control messages. The telemetry archive aligns the channels to a common time base and can interpolate values between original measurements. A separate saved timing chart covers the field on Qatar laps 1–3. Other laps are requested from the timing provider. A snapshot retains its source date and remains available during provider outages.

## Data sources

- Season schedules and lap records come from Jolpica. The published Formula 1 calendar supplies future dates where available. The saved season files identify the source and retrieval date. [Jolpica](https://github.com/jolpica/jolpica-f1) · [Formula 1 calendar](https://www.formula1.com/en/racing/2027)
- OpenF1 supplies race sessions, grid information, car telemetry and race control. Historical API access starts in 2023. For active-session car speeds, configure a subscribed OpenF1 account on the server with `OPENF1_USERNAME` and `OPENF1_PASSWORD`. The server handles token refresh. A short-lived `OPENF1_ACCESS_TOKEN` can also be supplied. The public timing board uses its own feed. [OpenF1](https://openf1.org/) · [Authentication](https://openf1.org/auth.html) · [ESPN scoreboard](https://site.api.espn.com/apis/site/v2/sports/racing/f1/scoreboard)
- The bundled Qatar onboard recordings come from TracingInsights / FastF1, with individual source URLs and channel descriptions in `data/weekend_sample.json`. Qatar’s saved lap order comes from the FIA timing chart. [Onboard archive](https://huggingface.co/buckets/tracinginsights/2026/tree/Qatar%20Grand%20Prix/Race) · [FIA race history chart](https://www.fia.com/sites/default/files/2026_22_qat_f1_r0_timing_racehistorychart_v01.pdf)
- Driver photos have per-image author and license credits in `web/photo-credits.html`. React and React DOM ship under the MIT license in `web/vendor/LICENSE.react`. The race-car cover is an original illustration. PitWindow is an independent project.

## Model and evaluation

A logistic regression estimates whether a driver will make a recorded pit entry in the next three laps. Inputs cover stint age, race progress, previous stops and circuit. Inference only uses information available at the selected lap. The replay suppresses a forecast when the scheduled race has fewer than three laps left.

Training uses Bahrain and Hungary from 2019–2022. The 2023 season supplies the alert thresholds. The two 2024 races provide an out-of-sample evaluation. The model trains on 8,834 windows and uses 2,190 for validation. The 2,364 held-out driver-lap windows include 244 positives. Overlapping windows can describe the same stop. These metrics describe the two evaluated circuits.

| 2024 Bahrain and Hungary | Precision | Recall | Average precision | False alerts |
| --- | ---: | ---: | ---: | ---: |
| Logistic regression | 40.3% | 68.9% | 0.521 | 249 |
| Stint-age rule | 16.9% | 70.9% | 0.206 | 853 |

The Race Analyst explains feature contributions in log-odds. To ask free-form questions using a local LLM, run Ollama with a chat model and set `OLLAMA_MODEL` before starting the app. The assistant uses the selected driver’s lap evidence. The forecast bot runs from the terminal and can post alerts to your own Telegram chat when configured.

## Run and deploy

From the folder containing `app.py` in an active Python environment:

```sh
python -m pip install -r requirements.txt
python -m uvicorn app:app
```

Open `http://127.0.0.1:8000`. The interactive API reference is at `/docs`. The Windows launcher uses port 8020 by default and opens a free port if that one is occupied. Node is unnecessary to run the app.

For the existing Render Python web service, keep the build command `pip install -r requirements.txt` and start command `python -m uvicorn app:app --host 0.0.0.0 --port $PORT`. The public demo and recorded traces work without OpenF1 credentials. A local Ollama installation is optional for developer use.

```sh
python -m unittest -v
python train.py
python bot.py 2024-07-21
```

Run `collect.py` to refresh the historical model dataset, then retrain and restart the API to use new parameters. The original `/api/races`, `/api/replay`, `/api/metrics` and `/api/engineer` endpoints serve the strategy archive. The race centre uses `/api/v2`.
