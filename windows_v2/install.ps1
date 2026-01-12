$ErrorActionPreference = "Stop"

$scriptDir = $PSScriptRoot
$distDir = "$projectRoot\build\release"
$installDir = "$env:LOCALAPPDATA\RefractifyWindows"
$exePath = "$installDir\RefractifyWindows.exe"
$shortcutPath = "$env:USERPROFILE\Desktop\Refractify V2.lnk"

Write-Host "Installing Refractify Windows V2..."

$distDir = "$projectRoot\build\release"
# Note: Copied from build dir which seems to have DLLs ready
if (-not (Test-Path $distDir)) {
    Write-Error "Build directory 'build/release' not found. Please build first."
}

# 2. Copy files to Install Directory
if (Test-Path $installDir) {
    Write-Host "Cleaning implementation directory..."
    Remove-Item -Recurse -Force $installDir
}
New-Item -ItemType Directory -Force -Path $installDir | Out-Null

Write-Host "Copying files to $installDir..."
Copy-Item "$distDir\*" $installDir -Recurse

# 3. Create Desktop Shortcut
Write-Host "Creating Desktop Shortcut..."
$WshShell = New-Object -comObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut($shortcutPath)
$Shortcut.TargetPath = $exePath
$Shortcut.WorkingDirectory = $installDir
$Shortcut.Description = "Refractify Windows V2 - Glass Blur Overlay"
$Shortcut.Save()

Write-Host "Installation Successful!"
Write-Host "You can verify the installation by running the shortcut on your desktop."
