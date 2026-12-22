# Deploys the definitions in adf/ to Azure Data Factory.
#
#   az login
#   powershell -ExecutionPolicy Bypass -File scripts\deploy_adf.ps1
#
# The files in adf/ hold placeholders such as {{SQL_SERVER}}. This script fills
# them in from local/environment.md, which is never published. No passwords or
# keys are involved: the Data Factory signs in with its own managed identity.
#
# The trigger is not deployed here. scripts/trigger.ps1 creates it when needed.

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'settings.ps1')

$values = @{
    '{{SQL_SERVER}}'      = Get-Setting 'SQL server'
    '{{STORAGE_ACCOUNT}}' = Get-Setting 'Storage account'
}

# Order matters: datasets use linked services, and the pipelines use datasets
$steps = @(
    @{ Folder = 'linkedService'; Type = 'linkedservices' },
    @{ Folder = 'dataset';       Type = 'datasets' },
    @{ Folder = 'pipeline';      Type = 'pipelines' }
)

foreach ($step in $steps) {
    foreach ($file in Get-ChildItem (Join-Path $root "adf\$($step.Folder)") -Filter *.json) {
        $json = [IO.File]::ReadAllText($file.FullName)
        foreach ($key in $values.Keys) { $json = $json.Replace($key, $values[$key]) }
        Invoke-Adf put "$($step.Type)/$($file.BaseName)" $json | Out-Null
        Write-Host "Deployed $($step.Folder)/$($file.BaseName)"
    }
}
