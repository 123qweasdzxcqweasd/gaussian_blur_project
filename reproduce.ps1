[CmdletBinding(DefaultParameterSetName = 'NewRun')]
param(
    [Parameter(ParameterSetName = 'NewRun')]
    [ValidateSet('quick', 'full')]
    [string]$Profile = 'full',
    [Parameter(ParameterSetName = 'NewRun')]
    [string]$PythonExecutable = '',
    [Parameter(ParameterSetName = 'NewRun')]
    [string]$Compiler = '',
    [Parameter(Mandatory, ParameterSetName = 'Resume')]
    [ValidatePattern('^(quick|full)_[0-9]{8}_[0-9]{6}_[0-9]{3}$')]
    [string]$ResumeRunId
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Get-Sha256([string]$Path) {
    $stream = [System.IO.File]::OpenRead($Path)
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try {
        [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-', '').ToLowerInvariant()
    } finally {
        $sha.Dispose()
        $stream.Dispose()
    }
}

$project = $PSScriptRoot
$resume = $PSCmdlet.ParameterSetName -eq 'Resume'
$runId = if ($resume) { $ResumeRunId } else { '{0}_{1}' -f $Profile, (Get-Date -Format 'yyyyMMdd_HHmmss_fff') }
if ($resume) { $Profile = $runId.Split('_')[0] }
$runWork = Join-Path $project "work/repro/$runId"
$runProject = Join-Path $runWork 'project'
$stagedArchive = Join-Path $runWork ('archive_' + [Guid]::NewGuid().ToString('N'))
$archiveParent = Join-Path $project 'experiments/reproductions'
$archive = Join-Path $archiveParent $runId
$reportSource = Join-Path $project 'scripts/make_report.py'

if (Test-Path -LiteralPath $archive) {
    throw "Archive already exists: $archive"
}
if (-not (Test-Path -LiteralPath $reportSource -PathType Leaf)) {
    throw 'Missing scripts/make_report.py in the project root. Restore it from the repository or extract the repair package into this folder.'
}
if ($resume) {
    if (-not (Test-Path -LiteralPath $runProject -PathType Container)) {
        throw "Run workspace not found: $runProject"
    }
} else {
    if (Test-Path -LiteralPath $runWork) { throw "Run directory already exists: $runWork" }
    $inputs = @('run_all.ps1', 'requirements.txt', 'src/gaussian.cpp',
        'scripts/run.py', 'scripts/build.py', 'scripts/bootstrap_toolchain.py',
        'scripts/verify_inputs.py', 'scripts/summarize.py', 'scripts/make_report.py',
        'data/originals/coffee.png', 'data/originals/chelsea.png', 'data/originals/astronaut.png')
    foreach ($source in $inputs) {
        if (-not (Test-Path -LiteralPath (Join-Path $project $source) -PathType Leaf)) {
            throw "Missing project input: $source"
        }
    }

    if ($PythonExecutable) {
        $PythonExecutable = (Get-Command -Name $PythonExecutable -CommandType Application).Source
    } elseif (-not (Get-Command py.exe -ErrorAction SilentlyContinue)) {
        $localPython = Join-Path $project '.venv/Scripts/python.exe'
        if (Test-Path -LiteralPath $localPython -PathType Leaf) { $PythonExecutable = $localPython }
    }
    if ($Compiler) {
        $Compiler = (Get-Command -Name $Compiler -CommandType Application).Source
    }

    New-Item -ItemType Directory -Path $runProject | Out-Null
    foreach ($source in @('run_all.ps1', 'requirements.txt', 'src', 'scripts', 'data')) {
        Copy-Item -LiteralPath (Join-Path $project $source) -Destination $runProject -Recurse -Force
    }
    foreach ($source in $inputs) {
        if (-not (Test-Path -LiteralPath (Join-Path $runProject $source) -PathType Leaf)) {
            throw "Required file was not copied to the run workspace: $source"
        }
    }

    $arguments = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
        (Join-Path $runProject 'run_all.ps1'), '-Profile', $Profile)
    if ($PythonExecutable) { $arguments += @('-PythonExecutable', $PythonExecutable) }
    if ($Compiler) { $arguments += @('-Compiler', $Compiler) }

    $previousCompiler = $env:CXX
    try {
        # Let the compiler probe reuse the local portable compiler if usable.
        $cachedCompiler = Join-Path $project 'work/toolchain/w64devkit/bin/g++.exe'
        if (-not $Compiler -and -not $previousCompiler -and (Test-Path -LiteralPath $cachedCompiler -PathType Leaf)) {
            $env:CXX = $cachedCompiler
        }
        Write-Host "Run workspace: $runProject"
        & powershell.exe @arguments
        if ($LASTEXITCODE -ne 0) {
            throw "Reproduction failed. Inspect $runProject. If measurements and figures are complete, use -ResumeRunId $runId to retry the report and archive."
        }
    } finally {
        $env:CXX = $previousCompiler
    }
}

$resultDir = Join-Path $runProject 'results'
$environment = Get-Content -LiteralPath (Join-Path $resultDir 'environment.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$findings = Get-Content -LiteralPath (Join-Path $resultDir 'findings.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$timings = @(Import-Csv -LiteralPath (Join-Path $resultDir 'timings.csv') -Encoding UTF8)
$pipeline = @(Import-Csv -LiteralPath (Join-Path $resultDir 'pipeline.csv') -Encoding UTF8)
$scaling = @(Import-Csv -LiteralPath (Join-Path $resultDir 'scaling.csv') -Encoding UTF8)
$expectedCases = if ($Profile -eq 'full') { 27 } else { 3 }
$expectedRepeats = if ($Profile -eq 'full') { 10 } else { 3 }
$expectedConfigurations = $expectedCases * 7

if ($environment.profile -ne $Profile -or $environment.compute_repeats -ne $expectedRepeats -or
    $findings.compute_cases -ne $expectedCases -or $findings.compute_groups -ne $expectedConfigurations -or
    $findings.compute_rows -ne $timings.Count -or $timings.Count -ne $expectedConfigurations * $expectedRepeats -or
    $pipeline.Count -ne 6 * $expectedRepeats -or $scaling.Count -ne 4 * $expectedRepeats -or
    $findings.correctness.checks -ne 240 -or $findings.correctness.passed -ne 240 -or
    $findings.large_correctness_checks -ne $expectedConfigurations -or -not $findings.all_large_passed) {
    throw "Incomplete measurement or correctness checks. Inspect the workspace: $runProject"
}

foreach ($sourceHash in $environment.source_hashes.PSObject.Properties) {
    $sourceFile = Join-Path $runProject $sourceHash.Name
    $digest = Get-Sha256 $sourceFile
    if ($digest -ne $sourceHash.Value) { throw "Measured source hash mismatch: $($sourceHash.Name)" }
}

if ($resume) {
    $runPython = Join-Path $runProject '.venv/Scripts/python.exe'
    if (-not (Test-Path -LiteralPath $runPython -PathType Leaf)) {
        throw "Run Python environment not found: $runPython"
    }
    $reportScript = Join-Path $runProject 'scripts/make_report.py'
    if (-not (Test-Path -LiteralPath $reportScript -PathType Leaf)) {
        Copy-Item -LiteralPath $reportSource -Destination $reportScript -Force
    }
    Write-Host "Resuming report generation from saved measurements: $runId"
    & $runPython $reportScript
    if ($LASTEXITCODE -ne 0) { throw "Report generation failed. Saved measurements remain in $resultDir" }
}

# Stage only completed outputs and build provenance. Toolchains, the venv,
# image intermediates and CPU-specific binaries stay in the work directory.
New-Item -ItemType Directory -Path $stagedArchive, "$stagedArchive/build", "$stagedArchive/data" | Out-Null
foreach ($source in @('results', 'figures', 'report', 'requirements.txt',
    'data/manifest.json', 'build/build.json', 'build/vectorization.txt')) {
    Copy-Item -LiteralPath (Join-Path $runProject $source) `
        -Destination (Join-Path $stagedArchive $source) -Recurse
}

$utf8 = New-Object System.Text.UTF8Encoding($false)
$summary = [ordered]@{
    run_id = $runId
    purpose = 'Independent reproduction run'
    mode = $Profile
    measured_at = $environment.timestamp
    completed_at = (Get-Date).ToString('o')
    compute_records = $timings.Count
    pipeline_records = $pipeline.Count
    scaling_records = $scaling.Count
    small_checks_passed = $findings.correctness.passed
    large_checks_passed = $findings.large_correctness_checks
    tile = $environment.tile
    v3_compute_geomean_speedup = $findings.overall_geomean_speedup.V3
    v3_pipeline_speedup = ($findings.pipeline | Where-Object version -eq 'V3').speedup_vs_V0
}
[System.IO.File]::WriteAllText((Join-Path $stagedArchive 'reproduction.json'),
    (($summary | ConvertTo-Json -Depth 4) + "`n"), $utf8)

$hashes = [ordered]@{}
foreach ($file in (Get-ChildItem -LiteralPath $stagedArchive -Recurse -File | Sort-Object FullName)) {
    $relative = $file.FullName.Substring($stagedArchive.Length + 1).Replace('\', '/')
    $hashes[$relative] = [ordered]@{
        bytes = $file.Length
        sha256 = Get-Sha256 $file.FullName
    }
}
[System.IO.File]::WriteAllText((Join-Path $stagedArchive 'FILE_HASHES.json'),
    (($hashes | ConvertTo-Json -Depth 4) + "`n"), $utf8)

New-Item -ItemType Directory -Path $archiveParent -Force | Out-Null
if (Test-Path -LiteralPath $archive) { throw "Archive already exists: $archive" }
$resolvedStage = (Resolve-Path -LiteralPath $stagedArchive).Path
$resolvedWork = (Resolve-Path -LiteralPath $runWork).Path.TrimEnd('\') + '\'
$resolvedParent = (Resolve-Path -LiteralPath $archiveParent).Path.TrimEnd('\') + '\'
$resolvedProject = (Resolve-Path -LiteralPath $project).Path.TrimEnd('\') + '\'
if (-not $resolvedStage.StartsWith($resolvedWork, [StringComparison]::OrdinalIgnoreCase) -or
    -not $resolvedWork.StartsWith($resolvedProject, [StringComparison]::OrdinalIgnoreCase) -or
    -not $resolvedParent.StartsWith($resolvedProject, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Run or archive paths are outside the project.'
}
Move-Item -LiteralPath $resolvedStage -Destination (Join-Path $resolvedParent $runId)

Write-Host "Reproduction complete ($Profile)."
Write-Host "Archive to review and commit: experiments/reproductions/$runId"
Write-Host "Working directory: $runWork"
