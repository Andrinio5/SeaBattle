@echo off
setlocal
rem Use the tools installed with Visual Studio, including from a normal command prompt.
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
if not exist "%VSWHERE%" goto :no_tools
for /f "usebackq delims=" %%V in (`"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "BS_VS=%%V"
if not defined BS_VS goto :no_tools
call "%BS_VS%\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
if not exist "%~dp0build\msvc" mkdir "%~dp0build\msvc"
pushd "%~dp0build\msvc" || exit /b 1
set "BS_FLAGS=/nologo /std:c++17 /EHsc /permissive- /utf-8 /O2 /MT /W4 /I..\..\include /I..\..\src"
cl %BS_FLAGS% /DBS_BUILD_DLL /LD ..\..\src\board.cpp ..\..\src\strategy.cpp ..\..\src\game.cpp ..\..\src\api.cpp /Fe:battleship.dll /link /IMPLIB:battleship.lib /INCREMENTAL:NO
if errorlevel 1 goto :failed
cl %BS_FLAGS% ..\..\tests\core_checks.cpp board.obj strategy.obj battleship.lib /Fe:bs_checks.exe /link /INCREMENTAL:NO
if errorlevel 1 goto :failed
cl %BS_FLAGS% ..\..\tests\strategy_experiment.cpp board.obj strategy.obj /Fe:bs_experiment.exe /link /INCREMENTAL:NO
if errorlevel 1 goto :failed
bs_checks.exe
if errorlevel 1 goto :failed
if not exist "..\..\bin" mkdir "..\..\bin"
copy /y battleship.dll "..\..\bin\" >nul || goto :failed
copy /y bs_checks.exe "..\..\bin\" >nul || goto :failed
copy /y bs_experiment.exe "..\..\bin\" >nul || goto :failed
popd
exit /b 0

:failed
popd
exit /b 1

:no_tools
echo Required: Visual Studio with Desktop development with C++.
exit /b 1
