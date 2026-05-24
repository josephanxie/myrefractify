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

# 2. Copy Executable and Dependencies from build/release
# Since windeployqt failed earlier but build/release seems populated with DLLs, 
# we will manually copy necessary files and filter out build artifacts.

if (-not (Test-Path $buildDir)) {
    Write-Error "Build directory not found at $buildDir. Please build the project first."
}

Write-Host "Copying files from build directory..."
$exclude = @(
    "*.ninja*", 
    "CMake*", 
    "*_autogen", 
    "*.tga", 
    "*.lib", 
    "*.exp", 
    "*.obj",
    "*.ilk",
    "*.pdb"
)

Get-ChildItem -Path $buildDir -Recurse | ForEach-Object {
    $relPath = $_.FullName.Substring($buildDir.Length + 1)
    $destPath = Join-Path $distDir $relPath
    
    # Check exclusions
    $skip = $false
    foreach ($pattern in $exclude) {
        if ($_.Name -like $pattern) { $skip = $true; break }
    }
    
    if (-not $skip) {
        if ($_.PSIsContainer) {
            New-Item -ItemType Directory -Force -Path $destPath | Out-Null
        }
        else {
            Copy-Item $_.FullName $destPath -Force
        }
    }
}

Write-Host "Packaging complete. Output in: $distDir"

