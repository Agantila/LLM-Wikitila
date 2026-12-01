@echo off
rem LLM-Wikitila CLI fuer Windows (cmd und PowerShell): bequemer Aufruf des Hauptwerkzeugs.
rem Interpreter wie im Wrapper wikitila: PYTHON (Vorgabe, darf Argumente enthalten), dann py -3, dann python.
rem Jeder Kandidat wird durch einen echten Aufruf geprueft: Unter Windows 11 ist python3 oft nur der
rem Alias des Microsoft Store und startet kein Python.
rem Bewusst ohne Klammernbloecke: Darin wuerde ERRORLEVEL zu frueh aufgeloest.
rem In rem-Zeilen keine Sonderzeichen: cmd wertet dort Weiterleitungen aus.
setlocal
if "%PYTHON%"=="" goto choose
%PYTHON% "%~dp0wikitila.py" %*
exit /b %ERRORLEVEL%
:choose
py -3 -c "import sys; assert sys.version_info >= (3, 11)" >nul 2>&1
if errorlevel 1 goto fallback
py -3 "%~dp0wikitila.py" %*
exit /b %ERRORLEVEL%
:fallback
python "%~dp0wikitila.py" %*
exit /b %ERRORLEVEL%
