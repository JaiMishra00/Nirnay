@echo off & goto :launcher
r"""
:launcher
setlocal
title Nirnay
set "NIRNAY_LAUNCH_MODE="
if /i "%~1"=="--tutorial" set "NIRNAY_LAUNCH_MODE=--tutorial"
pushd "%~dp0" || exit /b 1

where /q npm.cmd
if errorlevel 1 (
    echo Install Node.js 22.12 or later, then run this file again.
    goto failed
)

set "NIRNAY_UV=uv.exe"
where /q uv.exe
if errorlevel 1 (
    if not exist ".day1-tools\Scripts\uv.exe" (
        echo Install uv and Python 3.13, then run this file again.
        goto failed
    )
    set "NIRNAY_UV=%CD%\.day1-tools\Scripts\uv.exe"
)
if not defined UV_CACHE_DIR set "UV_CACHE_DIR=%CD%\.uv-cache"

cd frontend || goto failed
echo Installing frontend dependencies...
call npm.cmd install --no-save --prefer-offline --no-audit --no-fund || goto failed
echo Building the frontend...
call npm.cmd run build || goto failed

cd ..\backend || goto failed
echo Installing backend dependencies...
"%NIRNAY_UV%" sync --locked || goto failed

"%NIRNAY_UV%" run --locked python -x "%~f0" %NIRNAY_LAUNCH_MODE%
if "%ERRORLEVEL%"=="2" goto already_running
if errorlevel 1 goto failed
popd
exit /b 0

:already_running
pause
popd
exit /b 0

:failed
echo.
echo Nirnay could not start. See the message above.
pause
popd
exit /b 1
"""

# The batch section installs dependencies. Python -x skips its first line.
import errno
import http.client
import json
import msvcrt
import socket
import sys
import webbrowser
from pathlib import Path

import uvicorn

BACKEND = Path(__file__).resolve().parent / "backend"
sys.path.insert(0, str(BACKEND))

from app.cases.seed import seed_library
from app.main import FRONTEND_DIST, app, create_app


HOST = "127.0.0.1"
TUTORIAL_PATH = "/tutorial"


def running_nirnay(port, path="/"):
    connection = http.client.HTTPConnection(HOST, port, timeout=2)
    try:
        connection.request("GET", "/openapi.json")
        response = connection.getresponse()
        if response.status != 200:
            return False
        spec = json.loads(response.read())
        if spec.get("info", {}).get("title") != app.title or "/api/account" not in spec.get("paths", {}):
            return False

        connection.request("GET", "/api/model-status")
        response = connection.getresponse()
        if response.status != 200 or json.loads(response.read()) != {"mode": app.state.settings.model_mode}:
            return False

        connection.request("GET", path)
        response = connection.getresponse()
        return response.status == 200 and response.read() == (FRONTEND_DIST / "index.html").read_bytes()
    except (OSError, http.client.HTTPException, ValueError, AttributeError):
        return False
    finally:
        connection.close()


def open_tutorial(port):
    url = f"http://{HOST}:{port}{TUTORIAL_PATH}"
    try:
        if webbrowser.open(url):
            return True
    except (OSError, webbrowser.Error):
        pass
    print(f"Could not open a browser automatically. Open {url}.", flush=True)
    return False


class TutorialServer(uvicorn.Server):
    async def startup(self, sockets=None):
        await super().startup(sockets=sockets)
        if self.started:
            open_tutorial(self.config.port)


def already_running(port, tutorial):
    path = TUTORIAL_PATH if tutorial else "/"
    if not running_nirnay(port, path):
        return None
    url = f"http://{HOST}:{port}{TUTORIAL_PATH if tutorial else ''}"
    print(f"Nirnay is already running. Open {url}.", flush=True)
    return 0 if tutorial and open_tutorial(port) else 2


def main(tutorial=False):
    preferred_port = app.state.settings.port
    next_port = preferred_port + 1 if preferred_port < 65535 else preferred_port - 1
    original_database = app.state.database_path
    alternate_database = original_database.parent / f"nirnay-port-{next_port}" / original_database.name
    for port in (preferred_port, next_port):
        result = already_running(port, tutorial)
        if result is not None:
            return result

    for port in (preferred_port, next_port, 0):
        with socket.socket() as listener:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            try:
                listener.bind((HOST, port))
            except OSError as error:
                if error.errno != errno.EADDRINUSE and getattr(error, "winerror", None) not in (10013, 10048):
                    raise
                result = already_running(port, tutorial)
                if result is not None:
                    return result
                continue

            actual_port = listener.getsockname()[1]
            original_lock = original_database.with_name(original_database.name + "-launcher")
            database = original_database
            if alternate_database.is_file() or (actual_port != preferred_port and not original_lock.is_file()):
                database = alternate_database
            if actual_port != preferred_port:
                print(f"Port {preferred_port} is unavailable. Using port {actual_port}.", flush=True)

            database.parent.mkdir(parents=True, exist_ok=True)
            with database.with_name(database.name + "-launcher").open("a+b") as lock:
                try:
                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                except OSError:
                    print("This database is in use by another Nirnay launcher. Close that launcher before switching models.", flush=True)
                    return 1
                print(f"Added {seed_library(database)} case versions to the library.", flush=True)
                url = f"http://{HOST}:{actual_port}{TUTORIAL_PATH if tutorial else ''}"
                print(f"Open {url}. Model mode: {app.state.settings.model_mode}. Press Ctrl+C to stop the server.", flush=True)
                server_app = app if database == original_database else create_app(database_path=database)
                server_class = TutorialServer if tutorial else uvicorn.Server
                server = server_class(uvicorn.Config(server_app, host=HOST, port=actual_port))
                server.run(sockets=[listener])
                return 0 if server.started else 1

    print("Could not bind a local port for Nirnay.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(tutorial="--tutorial" in sys.argv[1:]))
