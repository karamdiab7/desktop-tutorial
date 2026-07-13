@echo off
setlocal enabledelayedexpansion
REM ============================================================
REM  777Uni - one-click question uploader (Windows)
REM  Double-click this file to load every *.admin.json in this
REM  folder into Supabase. Safe to run repeatedly (no duplicates).
REM ============================================================

title 777Uni question uploader
cd /d "%~dp0\..\.."

echo(
echo   777Uni  -  Question uploader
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

REM --- 2. get the service_role key ----------------------------
REM Stored once in a local file next to this script (keyfile.txt),
REM which is git-ignored so it is never committed.
set "KEYFILE=%~dp0keyfile.txt"
if exist "%KEYFILE%" (
  set /p SUPABASE_SERVICE_KEY=<"%KEYFILE%"
  echo   [ok] Using saved key.
) else (
  echo   First time setup.
  echo   Paste your Supabase service_role key ^(Project Settings ^> API ^> service_role^).
  echo   It is saved locally only in keyfile.txt and never uploaded anywhere.
  echo(
  set /p SUPABASE_SERVICE_KEY=  Key:
  >"%KEYFILE%" echo !SUPABASE_SERVICE_KEY!
  echo   [ok] Key saved for next time.
)

echo(
echo   Loading questions... this can take a minute.
echo(

REM --- 3. run the loader --------------------------------------
python "%~dp0load_questions.py"
set "RESULT=%errorlevel%"

echo(
if "%RESULT%"=="0" (
  echo   =============================
  echo   Done. You can close this window.
) else (
  echo   [X] Something went wrong ^(see the messages above^).
  echo       If the key was wrong, delete keyfile.txt in this folder and run again.
)
echo(
pause
