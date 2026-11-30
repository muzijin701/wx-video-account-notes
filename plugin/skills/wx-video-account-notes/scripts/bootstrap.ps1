param([switch]$PruneCache)

. (Join-Path $PSScriptRoot 'common.ps1')

$skillRoot = Get-SkillRoot
$runtimeRoot = Ensure-Directory (Get-RuntimeRoot)
$uvCommand = Ensure-Uv
Initialize-PythonEnvironment $uvCommand
$bootstrapArgs = @('run', '--locked', '--no-python-downloads', '--project', $skillRoot, '--link-mode', 'copy', (Join-Path $skillRoot 'runtime\bootstrap.py'), '--skill-root', $skillRoot, '--runtime-root', $runtimeRoot)
if ($PruneCache) { $bootstrapArgs += '--prune-cache' }
Invoke-NativeCommand $uvCommand $bootstrapArgs
Write-Info 'Bootstrap complete.'
