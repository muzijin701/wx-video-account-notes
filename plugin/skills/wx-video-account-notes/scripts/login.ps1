param(
    [Parameter(Mandatory = $true, Position = 0)][ValidateSet('start', 'wait', 'status', 'foreground')][string]$Command,
    [Parameter(Mandatory = $false)][string]$LoginId
)

. (Join-Path $PSScriptRoot 'common.ps1')
$skillRoot = Get-SkillRoot
$runtimeRoot = Get-RuntimeRoot
$uvCommand = Ensure-Uv
$venvPython = Get-VenvPython
if (-not $uvCommand -or -not $venvPython) { throw 'Private runtime is not initialized. Run scripts/bootstrap.ps1 first.' }

$env:PYTHONPATH = $skillRoot
$env:UV_PROJECT_ENVIRONMENT = Join-Path $runtimeRoot '.venv'
$arguments = @('run', '--locked', '--project', $skillRoot, 'python', '-X', 'utf8',
    '-m', 'runtime.login', $Command, '--skill-root', $skillRoot)
if ($LoginId) { $arguments += @('--login-id', $LoginId) }
& $uvCommand @arguments
exit $LASTEXITCODE
