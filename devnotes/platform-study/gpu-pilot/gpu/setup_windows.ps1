<#
.SYNOPSIS
  GPU pilot set-up on Windows: checks or installs what gpu\run_gpu_pilot.py needs, prints versions and nvidia-smi.
.DESCRIPTION
  Run from devnotes\platform-study\gpu-pilot in a clone under C:\claude:
      powershell -ExecutionPolicy Bypass -File gpu\setup_windows.ps1
  - Git and Python 3.12+: checked; installed with winget if missing (per user where winget allows).
  - A virtual environment gpu\.venv with numpy, psutil, the CuPy build matching the driver's CUDA major version
    (13: cupy-cuda13x 14.2.0 with NVIDIA's NVRTC, runtime-header and crt wheels 13.5; 12: cupy-cuda12x with the
    cu12 wheels) and cuda-bindings (route a's fallback). No CUDA Toolkit is installed or needed.
  - The .NET 10 SDK 10.0.405 into C:\claude\dotnet with Microsoft's dotnet-install.ps1 (no administrator rights).
  Writes gpu\results-windows\setup.txt with everything it printed.
#>
param([string]$Work = 'C:\claude', [string]$Python = '')
$ErrorActionPreference = 'Continue'
$ProgressPreference = 'SilentlyContinue'
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$Out = Join-Path $Here 'results-windows'
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$LogFile = Join-Path $Out 'setup.txt'
Set-Content -Path $LogFile -Value '' -Encoding UTF8
function Log([string]$m) { Write-Host $m; Add-Content -Path $LogFile -Value $m -Encoding UTF8 }
function Run([string]$exe, [string[]]$a) {
    Log ("> " + $exe + ' ' + ($a -join ' '))
    & $exe @a 2>&1 | ForEach-Object { Log "$_" }
    return $LASTEXITCODE
}

Log "GPU pilot set-up, $(Get-Date -Format s)"
Log ("Windows: " + [Environment]::OSVersion.VersionString)

# ---- NVIDIA driver
$smi = Get-Command nvidia-smi.exe -ErrorAction SilentlyContinue
if (-not $smi) { Log "WARNING: nvidia-smi not found: is the NVIDIA GPU enabled (not only the integrated GPU)?"; $cudaMajor = 13 }
else {
    $txt = (& nvidia-smi) -join "`n"
    Log $txt
    $m = [regex]::Match($txt, 'CUDA Version:\s*(\d+)\.(\d+)')
    $cudaMajor = if ($m.Success) { [int]$m.Groups[1].Value } else { 13 }
    Log "driver CUDA major version: $cudaMajor"
}

# ---- Git
if (-not (Get-Command git.exe -ErrorAction SilentlyContinue)) {
    Log "Git not found: installing with winget"
    [void](Run 'winget' @('install', '--id', 'Git.Git', '-e', '--silent', '--accept-package-agreements', '--accept-source-agreements'))
} else { Log ("Git: " + (git --version)) }

# ---- Python 3.12+
$py = $null
if ($Python -ne '') { $py = $Python }
else {
    foreach ($v in @('-3.13', '-3.12', '-3.14')) {
        try { $p = (& py $v -c "import sys; print(sys.executable)" 2>$null); if ($LASTEXITCODE -eq 0 -and $p) { $py = $p.Trim(); break } } catch { }
    }
}
if (-not $py) {
    Log "Python 3.12+ not found: installing Python 3.13 with winget"
    [void](Run 'winget' @('install', '--id', 'Python.Python.3.13', '-e', '--silent', '--scope', 'user', '--accept-package-agreements', '--accept-source-agreements'))
    try { $py = (& py -3.13 -c "import sys; print(sys.executable)").Trim() } catch { }
    if (-not $py) { $py = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe' }
}
Log "Python: $py ($(& $py --version))"

# ---- virtual environment and packages
$venv = Join-Path $Here '.venv'
$vpy = Join-Path $venv 'Scripts\python.exe'
if (-not (Test-Path $vpy)) { [void](Run $py @('-m', 'venv', $venv)) }
$env:PIP_DISABLE_PIP_VERSION_CHECK = '1'
[void](Run $vpy @('-m', 'pip', 'install', '--only-binary=:all:', 'numpy==2.5.3', 'psutil==7.2.2'))
if ($cudaMajor -ge 13) {
    $code = Run $vpy @('-m', 'pip', 'install', '--only-binary=:all:', 'cupy-cuda13x==14.2.0', 'cuda-pathfinder==1.9.1',
                       'nvidia-cuda-nvrtc==13.5.79', 'nvidia-cuda-runtime==13.5.76', 'nvidia-cuda-crt==13.5.79')
    $code2 = Run $vpy @('-m', 'pip', 'install', '--only-binary=:all:', 'cuda-bindings==13.5.1')
} else {
    Log "driver reports CUDA $cudaMajor.x: installing the CUDA 12 builds"
    $code = Run $vpy @('-m', 'pip', 'install', '--only-binary=:all:', 'cupy-cuda12x', 'nvidia-cuda-nvrtc-cu12', 'nvidia-cuda-runtime-cu12')
    $code2 = Run $vpy @('-m', 'pip', 'install', '--only-binary=:all:', 'cuda-bindings<13')
}
if ($code -ne 0) { Log "WARNING: CuPy route packages failed to install (route a will try the cuda-bindings fallback)" }

# ---- .NET 10 SDK
$dotnetDir = Join-Path $Work 'dotnet'
$dotnet = Join-Path $dotnetDir 'dotnet.exe'
if (-not (Test-Path $dotnet)) {
    $inst = Join-Path $Work 'dotnet-install.ps1'
    Invoke-WebRequest -Uri 'https://dot.net/v1/dotnet-install.ps1' -OutFile $inst -UseBasicParsing
    & powershell -ExecutionPolicy Bypass -File $inst -Version 10.0.405 -InstallDir $dotnetDir -NoPath 2>&1 | ForEach-Object { Log "$_" }
}
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
Log (".NET SDK: " + (& $dotnet --version))

# ---- check: the GPU from Python
$chk = @'
import json
try:
    import cupy
    p = cupy.cuda.runtime.getDeviceProperties(0)
    print("CuPy", cupy.__version__, "GPU", p["name"].decode() if isinstance(p["name"], bytes) else p["name"],
          "cc", p["major"], p["minor"], "memory MB", cupy.cuda.runtime.memGetInfo()[1] // 2**20,
          "NVRTC", cupy.cuda.nvrtc.getVersion())
    k = cupy.RawKernel(r'extern "C" __global__ void f(double* y){ int i = threadIdx.x; y[i] = pow(1.0 + i, 1.0 / 12.0); }', "f")
    y = cupy.zeros(32); k((1,), (32,), (y,)); print("double-precision kernel ran:", float(y[5]))
except Exception as e:
    print("CuPy check FAILED:", type(e).__name__, e)
'@
$chkFile = Join-Path $Out 'check_gpu.py'
Set-Content -Path $chkFile -Value $chk -Encoding UTF8
[void](Run $vpy @($chkFile))
Log ""
Log "Set-up done. Next:"
Log "  `$env:PILOT_DOTNET = '$dotnet'"
Log "  $vpy gpu\run_gpu_pilot.py"
