@echo off
setlocal
cd /d "%~dp0"
for /d %%D in ("%LocalAppData%\Programs\Python\Python*") do (
  if exist "%%~fD\pythonw.exe" (
    "%%~fD\python.exe" -c "import tkinter,ctypes,sys;sys.exit(ctypes.sizeof(ctypes.c_void_p)!=8 or sys.version_info<(3,8))" >nul 2>&1
    if not errorlevel 1 (
      start "" "%%~fD\pythonw.exe" "%~dp0game.py"
      exit /b 0
    )
  )
)
py -3 -c "import tkinter,ctypes,sys;sys.exit(ctypes.sizeof(ctypes.c_void_p)!=8 or sys.version_info<(3,8))" >nul 2>&1
if not errorlevel 1 (
  py -3 "%~dp0game.py"
  exit /b
)
python -c "import tkinter,ctypes,sys;sys.exit(ctypes.sizeof(ctypes.c_void_p)!=8 or sys.version_info<(3,8))" >nul 2>&1
if not errorlevel 1 (
  python "%~dp0game.py"
  exit /b
)
echo Install 64-bit Python 3.8 or later with Tcl/Tk, then run play.cmd again.
pause
exit /b 1
