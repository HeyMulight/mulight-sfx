@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "PYEXE=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
set "ENTRY=%USERPROFILE%\.codex\skills\muguang-sound\scripts\muguang.py"
if defined CODEX_HOME set "ENTRY=%CODEX_HOME%\skills\muguang-sound\scripts\muguang.py"
if not exist "%PYEXE%" set "PYEXE=python"
echo 沐光剪辑台将打开浏览器。使用期间请保留这个窗口，关闭窗口即可结束联动。
"%PYEXE%" -B -X utf8 "%ENTRY%" serve . --open
if errorlevel 1 pause
endlocal
