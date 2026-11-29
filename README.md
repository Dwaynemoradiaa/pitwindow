# PitWindow
**Can a model call a Formula 1 pit stop three laps before it happens?**

PitWindow replays historical races through a React dashboard and a FastAPI service. Select a race, press **Replay**, and click a driver to inspect their forecast. The alert bot watches the same predictions. The included data and model let you run the core app offline after installing dependencies.

## Run locally
Use Python 3.12. Open a terminal in the folder containing this README.
```sh
python -m venv .venv
```
Activate with `.venv\Scripts\activate.bat` in Windows Command Prompt, `.\.venv\Scripts\Activate.ps1` in PowerShell, or `source .venv/bin/activate` on macOS/Linux.
```sh
python -m pip install -r requirements.txt
python -m uvicorn app:app
```
Open http://127.0.0.1:8000 for race replay or http://127.0.0.1:8000/docs for the interactive API. Use the 2024 races for an out-of-sample demo.

## Data and model
The snapshot contains the Bahrain and Hungarian Grands Prix from 2019–2024. Each CSV row records one driver's completed laps and recorded pit laps. The collector retrieves race results and stops from [Jolpica F1](https://github.com/jolpica/jolpica-f1). The bundled observations are race facts. The project is independent of Formula 1.

At the end of lap L, the model estimates whether a recorded pit entry occurs on L+1, L+2 or L+3. It can see laps since the most recent stop, squared stint age, race progress, scheduled laps remaining, known stops and circuit. Stint age is a proxy for tyre age. No compound, weather, live telemetry, future stop or retirement time is a model input. Race distance uses the scheduled distance. A driver disappears after their last recorded lap. No forecast is issued in the last two laps or on the final lap.

Training uses 2019–2022. The 2023 season selects the F1-score-maximizing threshold separately for logistic regression and the stint-age baseline. All 2024 observations are held out. Each driver-lap with three subsequent completed laps is one evaluation window. Overlapping windows can refer to the same stop. Retirements censor some windows. Dashboard and evaluation precision are per window, while the bot groups consecutive alerts. The dataset covers only two circuits, and recorded pit entries may include unusual race interruptions.

## Commands
```sh
python train.py
python -m unittest -v
python bot.py 2024-07-21
```
Restart the API after retraining. To refresh the snapshot, run `python collect.py` first. Downloads are cached locally. Remove .cache to re-fetch. The bot prints newly opened alert windows to the terminal. To send them to your own Telegram chat, configure TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in your environment and add `--telegram --delay 2`. Keep credentials out of Git.

## Race analyst
The default explanation is calculated directly from the logistic model. It groups feature contributions in log-odds and identifies the largest shift relative to average training features. For free-form questions, start Ollama locally with a chat model installed, set OLLAMA_MODEL to its name, and restart the API. The server sends the selected driver's lap snapshot and your question to localhost:11434. The panel labels the active mode and falls back to the feature explanation if Ollama is offline.

## API
| Route | Returns |
|---|---|
| GET /api/races | Available races and scheduled distances |
| GET /api/replay/{date}/{lap} | Driver forecasts, evidence and resolved prior alerts |
| GET /api/metrics | Both test reports, model parameters and thresholds |
| GET /api/engineer/{date}/{lap}/{driver}?question=... | Explanation grounded in the current lap |

## Source and credits
The F1 dashboard shared at [willx.tech](https://willx.tech) inspired the domain choice. PitWindow's forecasting, evaluation, interface and replay implementation were written for this project. React and React DOM 18.3.1 are bundled under their MIT license in web/vendor. The UI requires no Node installation or external CDN.

## Publish
Create an empty GitHub repository named **pitwindow**, then run these from this folder:
```sh
git init -b main
git add .
git commit -m "Build PitWindow historical F1 pit-stop forecasting dashboard"
git remote add origin https://github.com/YOUR-USERNAME/pitwindow.git
git push -u origin main
```

## Packaged backtest results
The model trained on 8,834 windows, used 2,190 windows for threshold selection, and scored 2,364 unseen windows. The test set contains 244 positive windows.

| 2024 Bahrain + Hungary | Precision | Recall | Average precision | False alerts |
|---|---:|---:|---:|---:|
| Logistic regression | 40.3% | 68.9% | 0.521 | 249 |
| Stint-age rule | 16.9% | 70.9% | 0.206 | 853 |

The model misses 76 positive windows. The age rule misses 71. This comparison describes the two held-out races. Broader track coverage and season-by-season testing are needed before generalizing.
