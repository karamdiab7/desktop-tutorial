@echo off
setlocal
REM ============================================================
REM  777Uni - one-click local launcher (Windows)
REM  Double-click this file to start the local server AND open
REM  the site in your browser. Close this window (or press any
REM  key) when you're done to stop the server.
REM ============================================================

title 777Uni launcher
cd /d "%~dp0"

echo(
echo   777Uni  -  Local launcher
echo   =============================
echo(

REM --- 1. check Python is available ---------------------------
where python >nul 2>nul
if errorlevel 1 (
  echo   [X] Python is not installed.
  echo       Open Microsoft Store, install "Python 3", then run this again.
  echo(
  pause
  exit /b 1
)

REM --- 2. stop any server already running on port 8000 --------
REM (avoids "address already in use" if this was run before and
REM  the old window is still open)
for /f "tokens=5" %%p in ('netstat -aon ^| findstr ":8000" ^| findstr "LISTENING"') do (
  taskkill /PID %%p /F >nul 2>nul
)

REM --- 3. start the server in its own (minimized) window -------
REM  tools/serve.py, not "python -m http.server": the built-in sends no
REM  Cache-Control at all, so the browser invents its own freshness rule and
REM  can serve a page from disk cache without asking. An edit is then live in
REM  the file, committed, and simply not on screen. serve.py tells the browser
REM  to revalidate HTML every time (a 304, so it costs nothing) while letting
REM  the ?v= versioned scripts cache for a year.
echo   Starting local server on port 8000...
REM  Relative path on purpose: step 1 already did cd /d "%~dp0", and nesting
REM  quotes inside cmd /c "..." is where this line would otherwise break on a
REM  folder with a space in its name.
start "777Uni Local Server" /min cmd /c "python tools\serve.py 8000"

REM --- 4. wait for it to come up, then open the browser ---------
timeout /t 2 /nobreak >nul
start "" "http://localhost:8000/Home.dc.html"

echo(
echo   =============================
echo   777Uni is running at:
echo     http://localhost:8000/Home.dc.html
echo(
echo   Keep this window open while you use the site.
echo   Press any key here to STOP the server and close everything.
echo(
pause >nul

REM --- 5. clean up: stop the server window ---------------------
taskkill /FI "WINDOWTITLE eq 777Uni Local Server*" /T /F >nul 2>nul
echo   Server stopped.
timeout /t 1 /nobreak >nul
