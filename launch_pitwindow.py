"""Start the local demo on an available loopback port and open its race centre."""
import socket
import threading
import time
import webbrowser
from urllib.request import urlopen

import uvicorn


def open_when_ready(url):
    for _ in range(80):
        try:
            with urlopen(url + '/api/metrics', timeout=0.4) as response:
                if response.status == 200:
                    webbrowser.open(url)
                    return
        except OSError:
            pass
        time.sleep(0.2)


def main():
    with socket.socket() as listener:
        try:
            listener.bind(('127.0.0.1', 8020))
        except OSError:
            listener.bind(('127.0.0.1', 0))
        listener.listen(128)
        url = f'http://127.0.0.1:{listener.getsockname()[1]}'
        print(f'Open {url} if your browser does not open. Press Ctrl+C here to stop.', flush=True)
        threading.Thread(target=open_when_ready, args=(url,), daemon=True).start()
        uvicorn.Server(uvicorn.Config('app:app')).run(sockets=[listener])


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        pass
