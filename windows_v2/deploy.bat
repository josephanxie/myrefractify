@echo off
set QT_BIN=d:\program\refractify\Qt\6.8.0\msvc2022_64\bin
set BUILD_DIR=d:\program\refractify\windows_v2\build\release
set EXE_PATH=%BUILD_DIR%\RefractifyWindows.exe

if not exist "%EXE_PATH%" (
    echo Error: Executable not found at %EXE_PATH%
    echo Please build the project first.
    exit /b 1
)

echo Deploying Qt dependencies...
"%QT_BIN%\windeployqt.exe" --release "%EXE_PATH%"
if %errorlevel% neq 0 (
    echo Error running windeployqt
    exit /b %errorlevel%
)

echo Deployment complete. You can now run the executable.
