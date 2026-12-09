<#
.SYNOPSIS
  Loop-GPU pilot: one command. Sets up a private Python and packages inside this folder, finds the Visual Studio
  C compiler, checks the GPU, verifies every back end, runs the benchmark, writes results\.

.DESCRIPTION
  Run from PowerShell in this folder:
      powershell -ExecutionPolicy Bypass -File .\run_pilot.ps1
  Options:
      -Quick             books of 11,200 and 100,000 policies only, best of 3 (about a quarter of the time)
      -GpuRoute X        auto (default: CuPy, then cuda-bindings), cupy, driver, or none (CPU only)
      -Python PATH       use this python.exe (3.13 preferred) instead of downloading the private Python
      -MaxRepSeconds S   when one run is long, fewer warm repetitions (at least 2) so that they take about
                         S seconds in total (default 300; 0 = always 5)
  Everything it installs is under .pilot_env\ (private Python, packages, caches); build\ holds compiled code;
  results\ holds what to send back. Nothing is installed system-wide and no administrator rights are needed.
  Fails soft: a step that fails is logged with its error text and the remaining steps still run.
#>
[CmdletBinding()]
param(
    [switch]$Quick,
    [ValidateSet('auto', 'cupy', 'driver', 'none')][string]$GpuRoute = 'auto',
    [string]$Python = '',
    [double]$MaxRepSeconds = 300
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Here
$EnvDir = Join-Path $Here '.pilot_env'
$Results = Join-Path $Here 'results'
$WinDir = Join-Path $Here 'windows'
New-Item -ItemType Directory -Force -Path $EnvDir, $Results | Out-Null
$SetupLog = Join-Path $Results 'pilot_setup_log.txt'
$SetupJson = Join-Path $Results 'pilot_setup.json'
Set-Content -Path $SetupLog -Value '' -Encoding UTF8
$Setup = [ordered]@{ started = (Get-Date).ToUniversalTime().ToString('s') + 'Z'; steps = [ordered]@{} }
$T0 = Get-Date

function Log([string]$msg) {
    $line = '[{0}] {1}' -f (Get-Date -Format 'HH:mm:ss'), $msg
    Write-Host $line
    Add-Content -Path $SetupLog -Value $line -Encoding UTF8
}

function Save-Setup {
    $Setup | ConvertTo-Json -Depth 6 | Set-Content -Path $SetupJson -Encoding UTF8
}

# Run a native program; log its output; return its exit code (never throws on stderr output).
function Invoke-Logged([string]$exe, [string[]]$arguments) {
    Log ("> " + $exe + ' ' + ($arguments -join ' '))
    $old = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        & $exe @arguments 2>&1 | ForEach-Object { $s = "$_"; Write-Host $s; Add-Content -Path $SetupLog -Value $s -Encoding UTF8 }
        $code = $LASTEXITCODE
    } catch {
        Log ("ERROR: " + $_.Exception.Message)
        $code = -1
    } finally {
        $ErrorActionPreference = $old
    }
    return $code
}

Log "loop-GPU pilot: folder $Here"
Log ("Windows: " + [Environment]::OSVersion.VersionString + "; PowerShell " + $PSVersionTable.PSVersion)
try {
    $bat = Get-CimInstance -ClassName Win32_Battery -ErrorAction SilentlyContinue
    if ($bat) {
        $ac = ($bat.BatteryStatus -eq 2)
        $Setup.on_ac_power = $ac
        if (-not $ac) { Log "WARNING: running on battery; plug in for representative timings" }
    }
} catch { }

# ------------------------------------------------------------------------------------------------- 1. Python
$PyVersion = '3.13.17'
$PySha256 = 'dce409744b088f94c6e37ba41f8100c384c27e029e843237364c602d30d475e5'
$PyUrl = "https://api.nuget.org/v3-flatcontainer/python/$PyVersion/python.$PyVersion.nupkg"
$BasePy = $null
$Setup.steps.python = [ordered]@{}
if ($Python -ne '') {
    $BasePy = $Python
    $Setup.steps.python.source = "given: $Python"
} else {
    $exe = Join-Path $EnvDir 'python\tools\python.exe'
    if (Test-Path $exe) {
        $BasePy = $exe
        $Setup.steps.python.source = "private NuGet Python $PyVersion (already present)"
    } else {
        try {
            [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
            $pkg = Join-Path $EnvDir "python.$PyVersion.zip"
            Log "downloading the private Python $PyVersion (NuGet package 'python', 14.8 MB) from api.nuget.org"
            Invoke-WebRequest -Uri $PyUrl -OutFile $pkg -UseBasicParsing
            $h = (Get-FileHash -Algorithm SHA256 -Path $pkg).Hash.ToLower()
            if ($h -ne $PySha256) { Remove-Item $pkg -Force; throw "SHA-256 mismatch for the Python package: $h" }
            Expand-Archive -Path $pkg -DestinationPath (Join-Path $EnvDir 'python') -Force
            Remove-Item $pkg -Force
            $BasePy = $exe
            $Setup.steps.python.source = "private NuGet Python $PyVersion (downloaded, SHA-256 verified)"
        } catch {
            Log ("private Python could not be set up: " + $_.Exception.Message)
            $Setup.steps.python.nuget_error = $_.Exception.Message
        }
    }
    if (-not $BasePy) {
        # fallback: an installed Python, 3.13 first
        foreach ($v in @('-3.13', '-3.12', '-3.11')) {
            try {
                $p = (& py $v -c "import sys; print(sys.executable)" 2>$null)
                if ($LASTEXITCODE -eq 0 -and $p) { $BasePy = $p.Trim(); break }
            } catch { }
        }
        if (-not $BasePy) {
            $c = Get-Command python.exe -ErrorAction SilentlyContinue
            if ($c -and ($c.Source -notmatch 'WindowsApps')) { $BasePy = $c.Source }
        }
        if ($BasePy) { $Setup.steps.python.source = "installed Python: $BasePy (fallback)" }
    }
}
if (-not $BasePy) {
    Log "FATAL: no Python available (the private download failed and none is installed). Install Python 3.13 from python.org or run with -Python C:\path\to\python.exe"
    $Setup.fatal = 'no Python'
    Save-Setup
    exit 1
}
$PyVer = (& $BasePy -c "import sys; print('%d.%d.%d' % sys.version_info[:3])").Trim()
Log "Python: $BasePy ($PyVer)"
$Setup.steps.python.version = $PyVer
$Hashed = $PyVer.StartsWith('3.13.')

# ------------------------------------------------------------------------------------------------- 2. packages
$Venv = Join-Path $EnvDir 'venv'
$VPy = Join-Path $Venv 'Scripts\python.exe'
if (-not (Test-Path $VPy)) {
    $code = Invoke-Logged $BasePy @('-m', 'venv', $Venv)
    if ($code -ne 0) { Log "FATAL: could not create the virtual environment"; $Setup.fatal = 'venv'; Save-Setup; exit 1 }
}
$env:PIP_CACHE_DIR = Join-Path $EnvDir 'pip_cache'
$env:PIP_DISABLE_PIP_VERSION_CHECK = '1'
$env:PYTHONNOUSERSITE = '1'
$env:PYTHONUTF8 = '1'
$env:CUPY_CACHE_DIR = Join-Path $EnvDir 'cupy_cache'

function Install-Req([string]$name) {
    $req = Join-Path $WinDir "requirements-$name.txt"
    if ($Hashed) {
        $code = Invoke-Logged $VPy @('-m', 'pip', 'install', '--no-input', '--only-binary=:all:', '--require-hashes', '-r', $req)
    } else {
        # another Python version: the hashes are for CPython 3.13 wheels; install the same versions without hashes
        $specs = Select-String -Path $req -Pattern '^([A-Za-z0-9_.\-]+==[^ \\]+)' | ForEach-Object { $_.Matches[0].Groups[1].Value }
        $code = Invoke-Logged $VPy (@('-m', 'pip', 'install', '--no-input', '--only-binary=:all:') + $specs)
    }
    $Setup.steps["packages_$name"] = [ordered]@{ ok = ($code -eq 0); exit_code = $code; hashed = $Hashed }
    if ($code -ne 0) { Log "package set '$name' could not be installed (exit $code); continuing" }
    return ($code -eq 0)
}
$okBase = Install-Req 'base'
if (-not $okBase) { Log "FATAL: numpy could not be installed"; $Setup.fatal = 'base packages'; Save-Setup; exit 1 }
if ($GpuRoute -ne 'none') {
    if ($GpuRoute -in @('auto', 'cupy')) { [void](Install-Req 'cupy') }
    if ($GpuRoute -in @('auto', 'driver')) { [void](Install-Req 'driver') }
}

# ------------------------------------------------------------------------------------------------- 3. C compiler
$Setup.steps.compiler = [ordered]@{}
try {
    $cands = @()
    $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    if (Test-Path $vswhere) {
        $ip = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
        if ($ip) { $cands += (Join-Path ($ip | Select-Object -First 1) 'VC\Auxiliary\Build\vcvars64.bat') }
    }
    foreach ($root in @(${env:ProgramFiles(x86)}, $env:ProgramFiles)) {
        foreach ($ver in @('2022', '2019')) {
            foreach ($ed in @('BuildTools', 'Community', 'Professional', 'Enterprise')) {
                $cands += (Join-Path $root "Microsoft Visual Studio\$ver\$ed\VC\Auxiliary\Build\vcvars64.bat")
            }
        }
    }
    $vcvars = $cands | Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $vcvars) { throw "vcvars64.bat not found (vswhere and the standard Visual Studio 2022/2019 paths)" }
    Log "Visual Studio environment: $vcvars"
    $envOut = cmd.exe /c "`"$vcvars`" >nul 2>&1 && set"
    foreach ($line in $envOut) {
        if ($line -match '^([^=]+)=(.*)$') { Set-Item -Path ("env:" + $matches[1]) -Value $matches[2] }
    }
    $cl = Get-Command cl.exe -ErrorAction SilentlyContinue
    if (-not $cl) { throw "cl.exe not on PATH after vcvars64.bat" }
    $clVer = (cmd.exe /c "cl.exe 2>&1" | Select-Object -First 1)
    Log "C compiler: $($cl.Source) -- $clVer"
    $Setup.steps.compiler = [ordered]@{ ok = $true; vcvars = $vcvars; cl = $cl.Source; version = "$clVer" }
} catch {
    Log ("C compiler not set up: " + $_.Exception.Message)
    $Setup.steps.compiler = [ordered]@{ ok = $false; error = $_.Exception.Message }
}
Save-Setup

# ------------------------------------------------------------------------------------------------- 4. the pilot
$args2 = @('-m', 'pilot.run_all', '--out', $Results, '--build', (Join-Path $Here 'build'), '--compiler', 'cl',
           '--gpu-route', $GpuRoute, '--setup-log', $SetupLog, '--setup-json', $SetupJson,
           '--max-rep-s', "$MaxRepSeconds")
if ($Quick) { $args2 += '--quick' }
$code = Invoke-Logged $VPy $args2
$mins = [math]::Round(((Get-Date) - $T0).TotalMinutes, 1)
Log "finished in $mins minutes (exit $code)"
Log "send back: results\pilot_results.json, results\pilot_table.md, results\pilot_log.txt (and results\pilot_setup_log.txt)"
