param(
    [string]$InputSvg = "$PSScriptRoot\..\docs\assets\release-v0.1.0-header.svg",
    [string]$OutputPng = [IO.Path]::ChangeExtension($InputSvg, 'png')
)

$ErrorActionPreference = 'Stop'
$source = (Resolve-Path -LiteralPath $InputSvg).ProviderPath
$destination = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputPng)
if ($source -notlike '*.svg' -or $destination -notlike '*.png') {
    throw 'Expected an SVG input and a PNG output.'
}

$browser = @(
    "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe"
    "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe"
    "$env:ProgramFiles\Google\Chrome\Application\chrome.exe"
    "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe"
    "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe"
) | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
if (!$browser) { throw 'Install Microsoft Edge or Google Chrome.' }

$temp = Join-Path ([IO.Path]::GetTempPath()) ("m3pod-" + [guid]::NewGuid())
$shot = Join-Path $temp 'header.png'
New-Item -ItemType Directory -Path $temp | Out-Null
try {
    $arguments = @(
        '--headless=new', '--no-first-run', '--no-default-browser-check'
        '--window-size=1600,640', '--force-device-scale-factor=2'
        ('--user-data-dir="{0}\profile"' -f $temp)
        ('--screenshot="{0}"' -f $shot)
        ([uri]$source).AbsoluteUri
    )
    $process = Start-Process -FilePath $browser -ArgumentList $arguments -WindowStyle Hidden -Wait -PassThru
    if ($process.ExitCode -ne 0 -or !(Test-Path -LiteralPath $shot)) {
        throw "Browser failed to render the header (exit $($process.ExitCode))."
    }

    Add-Type -AssemblyName System.Drawing
    $image = [Drawing.Image]::FromFile($shot)
    try {
        if ($image.Width -ne 3200 -or $image.Height -ne 1280) {
            throw "Unexpected screenshot size: $($image.Width)x$($image.Height)"
        }
    } finally {
        $image.Dispose()
    }
    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($destination)) | Out-Null
    [IO.File]::Copy($shot, $destination, $true)
    Write-Output $destination
} finally {
    if ((Resolve-Path -LiteralPath $temp).ProviderPath -eq $temp) {
        Remove-Item -LiteralPath $temp -Recurse -Force
    }
}
