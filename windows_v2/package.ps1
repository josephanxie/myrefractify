$ErrorActionPreference = "Stop"

$projectRoot = "d:\program\refractify\windows_v2"
$buildDir = "$projectRoot\build\release"
$exeName = "RefractifyWindows.exe"
$exePath = "$buildDir\$exeName"
$distDir = "$projectRoot\dist"

Write-Host "Packaging Refractify Windows V2..."

# 1. Clean dist directory
if (Test-Path $distDir) {
    Remove-Item -Recurse -Force $distDir
}
New-Item -ItemType Directory -Force -Path $distDir | Out-Null

# 2. Copy Executable
if (-not (Test-Path $exePath)) {
    Write-Error "Executable not found at $exePath. Please build the project first."
}
Copy-Item $exePath $distDir

# 3. Run windeployqt to bundle dependencies
# Need to find windeployqt. trying standard Qt location or PATH
$windeployqt = "windeployqt"
try {
    $cmd = Get-Command $windeployqt -ErrorAction Stop
} catch {
    # Try logic to find it if not in path (simplification: assume user has it since they dev Qt)
    Write-Warning "windeployqt not found in PATH. Ensure you are running in a Qt Developer Command Prompt."
    exit 1
}

Write-Host "Running windeployqt..."
& $windeployqt "$distDir\$exeName" --release --no-translations --no-opengl-sw --no-system-d3d-compiler

# 4. Copy any other assets if needed (nothing for now, resources embedded in QRC)

Write-Host "Packaging complete. Output in: $distDir"
