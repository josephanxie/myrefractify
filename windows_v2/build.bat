call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat"
if %errorlevel% neq 0 exit /b %errorlevel%

echo "Configuring CMake..."
"C:\Program Files\CMake\bin\cmake.exe" --preset windows-msvc-release
if %errorlevel% neq 0 exit /b %errorlevel%

echo "Building Project..."
"C:\Program Files\CMake\bin\cmake.exe" --build build/release
if %errorlevel% neq 0 exit /b %errorlevel%

echo "Build Complete!"
