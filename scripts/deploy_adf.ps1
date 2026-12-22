# Deploys the definitions in adf/ to Azure Data Factory.
#
#   az login
#   powershell -ExecutionPolicy Bypass -File scripts\deploy_adf.ps1
#
# The files in adf/ hold placeholders such as {{SQL_SERVER}}. This script fills
# them in from local/environment.md, which is never published. No passwords or
# keys are involved: the Data Factory signs in with its own managed identity.

$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$notes = Get-Content (Join-Path $root 'local\environment.md') -Raw

function Get-Setting($label) {
    # Reads the first `value` from a row such as: | Region | ... `value` ... |
    $row = [regex]::Match($notes, "(?m)^\|\s*$([regex]::Escape($label))\s*\|[^``\r\n]*``([^``\r\n]+)``")
    if (-not $row.Success) { throw "'$label' was not found in local/environment.md" }
    $row.Groups[1].Value
}

$values = @{
    '{{SQL_SERVER}}'      = Get-Setting 'SQL server'
    '{{STORAGE_ACCOUNT}}' = Get-Setting 'Storage account'
}
$group = Get-Setting 'Resource group'
$factory = Get-Setting 'Data Factory'
$base = "https://management.azure.com/subscriptions/{subscriptionId}/resourceGroups/$group" +
        "/providers/Microsoft.DataFactory/factories/$factory"

# Order matters: datasets use linked services, and the pipeline uses datasets
$steps = @(
    @{ Folder = 'linkedService'; Type = 'linkedservices' },
    @{ Folder = 'dataset';       Type = 'datasets' },
    @{ Folder = 'pipeline';      Type = 'pipelines' }
)

foreach ($step in $steps) {
    foreach ($file in Get-ChildItem (Join-Path $root "adf\$($step.Folder)") -Filter *.json) {
        $json = [IO.File]::ReadAllText($file.FullName)
        foreach ($key in $values.Keys) { $json = $json.Replace($key, $values[$key]) }
        if ($json -match '\{\{\w+\}\}') { throw "$($file.Name) has an unknown placeholder: $($Matches[0])" }

        $filled = [IO.Path]::GetTempFileName()    # outside the repo, deleted below
        try {
            [IO.File]::WriteAllText($filled, $json)
            az rest --method put --url "$base/$($step.Type)/$($file.BaseName)?api-version=2018-06-01" `
                --body "@$filled" --output none
            if ($LASTEXITCODE -ne 0) { throw "Deploying $($file.Name) failed" }
        }
        finally { Remove-Item $filled }
        Write-Host "Deployed $($step.Folder)/$($file.BaseName)"
    }
}
