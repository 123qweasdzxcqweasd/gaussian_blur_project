param(
    [ValidateSet('full','quick')][string]$Profile='full',
    [string]$PythonExecutable='',
    [string]$Compiler=''
)
$ErrorActionPreference='Stop'
$projectRoot=$PSScriptRoot
Set-Location -LiteralPath $projectRoot
$venvPython=Join-Path $projectRoot '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $venvPython)) {
    if ($PythonExecutable) { & $PythonExecutable -m venv '.venv' }
    elseif (Get-Command py.exe -ErrorAction SilentlyContinue) { & py.exe -3.12 -m venv '.venv' }
    else { & python.exe -m venv '.venv' }
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 environment creation failed. Pass -PythonExecutable explicitly.' }
}
& $venvPython -m pip install -r 'requirements.txt'
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
$setupArgs=@('scripts/bootstrap_toolchain.py')
if ($Compiler) { $setupArgs+=@('--compiler',$Compiler) }
& $venvPython @setupArgs
if ($LASTEXITCODE -ne 0) { throw 'OpenMP compiler setup failed.' }
$compilerPath=(Get-Content -LiteralPath 'work/compiler_path.txt' -Raw -Encoding UTF8).Trim()
& $venvPython 'scripts/verify_inputs.py'
if ($LASTEXITCODE -ne 0) { throw 'Source image verification failed.' }
& $venvPython 'scripts/run.py' --stage all --profile $Profile --compiler $compilerPath
if ($LASTEXITCODE -ne 0) { throw 'Experiment failed; see the preceding error.' }
Write-Host 'Finished. See report/ and results/.'
