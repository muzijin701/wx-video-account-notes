param(
    [Parameter(Mandatory = $true)][string]$ShareUrl,
    [Parameter(Mandatory = $false)][string]$OutputDir
)

. (Join-Path $PSScriptRoot 'common.ps1')
$skillRoot = Get-SkillRoot
$uvCommand = Ensure-Uv
$venvPython = Get-VenvPython
if (-not $uvCommand -or -not $venvPython) { throw 'Private runtime is not initialized. Run scripts/bootstrap.ps1 first.' }

Initialize-PythonEnvironment $uvCommand
$arguments = @('run', '--locked', '--no-python-downloads', '--project', $skillRoot, 'python', '-X', 'utf8', '-m', 'runtime.pipeline', '--skill-root', $skillRoot, '--share-url', $ShareUrl)
if ($OutputDir) { $arguments += @('--output-dir', $OutputDir) }
& $uvCommand @arguments
exit $LASTEXITCODE
