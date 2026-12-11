@echo off
setlocal
title Nirnay Guided Demo
pushd "%~dp0frontend" || exit /b 1
where /q npm.cmd || goto failed
call npm.cmd ci --prefer-offline --no-audit --no-fund || goto failed
call npm.cmd run build:tutorial || goto failed
echo The guided demo will open in your browser. Press Ctrl+C to stop the server.
call npm.cmd run preview:tutorial -- --open || goto failed
popd
exit /b 0

:failed
echo Could not start the guided demo. Check the output above and verify Node.js and npm are installed.
pause
popd
exit /b 1
