"""Print new alert windows or send them to an explicitly configured Telegram chat."""
import argparse
import json
import os
import time
from urllib.request import Request,urlopen
from urllib.parse import urlencode
from app import races,replay

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("date",choices=sorted(races))
    parser.add_argument("--telegram",action="store_true")
    parser.add_argument("--delay",type=float,default=0)
    args = parser.parse_args()
    if args.delay < 0:
        parser.error("--delay must be nonnegative")
    token,chat = os.getenv("TELEGRAM_BOT_TOKEN"),os.getenv("TELEGRAM_CHAT_ID")
    if args.telegram and not (token and chat):
        parser.error("Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID")
    previous = set()
    for lap in range(1,races[args.date]["distance"]+1):
        rows = replay(args.date,lap,None)["rows"]
        current = {r["driver"] for r in rows if r["alert"]}
        messages = [f'{r["driver"]} · {r["probability"]:.0%}' for r in rows if r["driver"] in current-previous]
        if messages:
            message = f'{args.date} | Lap {lap} | Pit window opens: '+", ".join(messages)
            print(message,flush=True)
            if args.telegram:
                req = Request(f"https://api.telegram.org/bot{token}/sendMessage",
                              data=urlencode(dict(chat_id=chat,text=message)).encode())
                with urlopen(req,timeout=15) as res:
                    if not json.load(res)["ok"]:
                        raise RuntimeError("Telegram rejected message")
                time.sleep(1.1)
        previous = current
        time.sleep(args.delay)
if __name__ == "__main__":
    main()
