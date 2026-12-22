# Deploys functions/live_generator to the Azure Function app.
#
#   az login
#   powershell -ExecutionPolicy Bypass -File scripts\deploy_generator.ps1
#
# The app's name comes from local/environment.md. Settings such as
# GENERATOR_ENABLED live in Azure and are not changed by a deploy.

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'settings.ps1')

$build = Join-Path ([IO.Path]::GetTempPath()) "live_generator_$([guid]::NewGuid().ToString('N'))"
$zip = "$build.zip"
New-Item -ItemType Directory $build | Out-Null
try {
    foreach ($name in 'function_app.py', 'live.py', 'host.json', 'requirements.txt') {
        Copy-Item (Join-Path $root "functions\live_generator\$name") $build
    }
    Copy-Item (Join-Path $root 'scripts\generate_history.py') $build     # shared logic
    Compress-Archive -Path "$build\*" -DestinationPath $zip
    az functionapp deployment source config-zip --resource-group (Get-Setting 'Resource group') `
        --name (Get-Setting 'Function app') --src $zip --build-remote true --output none
    if ($LASTEXITCODE -ne 0) { throw 'Deploying the generator failed' }
    Write-Host 'Deployed the live generator'
}
finally {
    Remove-Item -Recurse -Force $build
    if (Test-Path $zip) { Remove-Item $zip }
}
