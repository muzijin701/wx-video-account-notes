Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Get-SkillRoot { return Split-Path -Parent $PSScriptRoot }
function Get-PlatformId {
    if ($env:PROCESSOR_ARCHITECTURE -ne 'AMD64' -and $env:PROCESSOR_ARCHITEW6432 -ne 'AMD64') {
        throw 'Unsupported architecture. Supported architecture: x64.'
    }
    return 'windows-x64'
}
function Get-RuntimeRoot { Get-PlatformId | Out-Null; return Join-Path (Get-SkillRoot) '.runtime\windows-x64' }
function Get-TargetUvVersion { return '0.11.25' }
function Get-UvArchive { return 'uv-x86_64-pc-windows-msvc.zip' }
function Get-UvUrl { return "https://releases.astral.sh/github/uv/releases/download/$(Get-TargetUvVersion)/$(Get-UvArchive)" }
function Get-UvSha256 { return '15bfd1423b7eaa7aae949922d4712ebaac2bb44a81af64ab59bbe007090cb0d0' }

function Ensure-Directory([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path)) { New-Item -ItemType Directory -Path $Path | Out-Null }
    return (Resolve-Path -LiteralPath $Path).Path
}

function Get-CommandVersionText([string]$FilePath) {
    if (-not (Test-Path -LiteralPath $FilePath)) { return $null }
    try {
        $output = & $FilePath --version 2>$null
        if ($LASTEXITCODE -eq 0) { return ($output -join "`n") }
    } catch { }
    return $null
}

function Get-UvCommand {
    $systemUv = Get-Command uv -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($systemUv) {
        $versionText = Get-CommandVersionText $systemUv.Source
        if ($versionText -match '^uv (\d+\.\d+\.\d+)(?:\s|$)' -and [version]$Matches[1] -ge [version](Get-TargetUvVersion)) {
            return $systemUv.Source
        }
    }
    $root = Join-Path (Get-RuntimeRoot) 'uv'
    $candidate = Get-ChildItem -LiteralPath $root -Filter 'uv.exe' -Recurse -ErrorAction SilentlyContinue |
        Where-Object { (Get-CommandVersionText $_.FullName) -match '^uv 0\.11\.25(?:\s|$)' } | Select-Object -First 1
    if ($candidate) { return $candidate.FullName }
    return $null
}

function Ensure-Uv {
    $uvCommand = Get-UvCommand
    if ($uvCommand) { return $uvCommand }
    $runtimeRoot = Get-RuntimeRoot
    $uvDir = Ensure-Directory (Join-Path $runtimeRoot 'uv')
    $cacheDir = Ensure-Directory (Join-Path $runtimeRoot 'cache')
    if (-not $uvCommand) {
        $archive = Join-Path $cacheDir (Get-UvArchive)
        $temporary = "$archive.tmp"
        try {
            Write-Info "Downloading private uv $(Get-TargetUvVersion)."
            Invoke-WebRequest -Uri (Get-UvUrl) -OutFile $temporary
            if ((Get-FileHash -Algorithm SHA256 -LiteralPath $temporary).Hash.ToLowerInvariant() -ne (Get-UvSha256)) {
                throw 'uv checksum verification failed.'
            }
            Move-Item -LiteralPath $temporary -Destination $archive -Force
            Expand-Archive -LiteralPath $archive -DestinationPath $uvDir -Force
        } finally {
            Remove-Item -LiteralPath $temporary -Force -ErrorAction SilentlyContinue
        }
        $uvCommand = Get-UvCommand
        if (-not $uvCommand) { throw 'Downloaded uv archive did not contain uv.exe.' }
    }
    return $uvCommand
}

function Initialize-PythonEnvironment([string]$UvCommand) {
    # A missing interpreter is expected; use the probe's exit code to decide whether to install.
    $PSNativeCommandUseErrorActionPreference = $false
    $runtimeRoot = Get-RuntimeRoot
    $privateUvRoot = [System.IO.Path]::GetFullPath((Join-Path $runtimeRoot 'uv')) + '\'
    $private = $UvCommand.StartsWith($privateUvRoot, [StringComparison]::OrdinalIgnoreCase)
    $request = 'cpython@3.13'
    $findArgs = @('python', 'find', '--system', '--no-python-downloads', $request)
    if ($private) {
        $env:UV_PYTHON_INSTALL_DIR = Join-Path $runtimeRoot 'python'
        $findArgs += '--managed-python'
    }
    $python = & $UvCommand @findArgs 2>$null
    if ($LASTEXITCODE -ne 0) {
        Invoke-NativeCommand $UvCommand @('python', 'install', '--no-bin', '--no-registry', $request)
        $python = & $UvCommand @findArgs
        if ($LASTEXITCODE -ne 0) { throw 'Could not find a compatible CPython 3.13 interpreter.' }
    }
    if ($private -and -not ([string]$python).StartsWith($env:UV_PYTHON_INSTALL_DIR + '\', [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Private uv selected a Python interpreter outside the Skill runtime.'
    }
    $env:UV_PYTHON = $python
    $env:UV_PROJECT_ENVIRONMENT = Join-Path $runtimeRoot '.venv'
    $env:PYTHONPATH = Get-SkillRoot
}

function Get-VenvPython {
    $candidate = Join-Path (Get-RuntimeRoot) '.venv\Scripts\python.exe'
    if (Test-Path -LiteralPath $candidate) { return (Resolve-Path -LiteralPath $candidate).Path }
    return $null
}

function Invoke-NativeCommand([string]$FilePath, [string[]]$Arguments = @()) {
    & $FilePath @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Command failed with exit code ${LASTEXITCODE}: $FilePath $($Arguments -join ' ')" }
}

function Write-Info([string]$Message) { [Console]::Error.WriteLine("[wx-video-account-notes] $Message") }
