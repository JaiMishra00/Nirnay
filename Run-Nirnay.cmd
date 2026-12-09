@echo off & goto :launcher
r"""
:launcher
setlocal
title Nirnay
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
set "DECISION_ROOM_MODEL_MODE=fake"

cd frontend || goto failed
echo Installing frontend dependencies...
call npm.cmd install --no-save --prefer-offline --no-audit --no-fund || goto failed
echo Building the frontend...
call npm.cmd run build || goto failed

cd ..\backend || goto failed
echo Installing backend dependencies...
"%NIRNAY_UV%" sync --locked || goto failed

"%NIRNAY_UV%" run --locked python -x "%~f0"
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
import socket
import sys
from pathlib import Path

import uvicorn

BACKEND = Path(__file__).resolve().parent / "backend"
sys.path.insert(0, str(BACKEND))

from app.cases.seed import seed_case
from app.main import FRONTEND_DIST, app, create_app


HOST = "127.0.0.1"


def running_nirnay(port):
    connection = http.client.HTTPConnection(HOST, port, timeout=2)
    try:
        connection.request("GET", "/openapi.json")
        response = connection.getresponse()
        if response.status != 200:
            return False
        spec = json.loads(response.read())
        if spec.get("info", {}).get("title") != app.title or "/api/drafts" not in spec.get("paths", {}):
            return False

        connection.request("GET", "/api/model-status")
        response = connection.getresponse()
        if response.status != 200 or json.loads(response.read()) != {"mode": "fake"}:
            return False

        connection.request("GET", "/")
        response = connection.getresponse()
        return response.status == 200 and response.read() == (FRONTEND_DIST / "index.html").read_bytes()
    except (OSError, http.client.HTTPException, ValueError, AttributeError):
        return False
    finally:
        connection.close()


def main():
    preferred_port = app.state.settings.port
    next_port = preferred_port + 1 if preferred_port < 65535 else preferred_port - 1
    for port in (preferred_port, next_port, 0):
        with socket.socket() as listener:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            try:
                listener.bind((HOST, port))
            except OSError as error:
                if error.errno != errno.EADDRINUSE and getattr(error, "winerror", None) not in (10013, 10048):
                    raise
                if running_nirnay(port):
                    print(f"Nirnay is already running. Open http://{HOST}:{port}.", flush=True)
                    return 2
                continue

            actual_port = listener.getsockname()[1]
            server_app = app
            database = app.state.database_path
            if actual_port != preferred_port:
                print(f"Port {preferred_port} is unavailable. Using port {actual_port} and a separate demo database.", flush=True)
                database = database.parent / f"nirnay-port-{actual_port}" / database.name
                server_app = create_app(database_path=database)

            database.parent.mkdir(parents=True, exist_ok=True)
            print("Curated case seeded." if seed_case(database) else "Curated case already seeded.", flush=True)
            print(f"Open http://{HOST}:{actual_port}. Press Ctrl+C to stop the server.", flush=True)
            server = uvicorn.Server(uvicorn.Config(server_app, host=HOST, port=actual_port))
            server.run(sockets=[listener])
            return 0 if server.started else 1

    print("Could not bind a local port for Nirnay.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
