# Puts the whole demo back to its starting state.
#
#   az login
#   powershell -ExecutionPolicy Bypass -File scripts\reset_demo.ps1
#
# It lists what it will do and asks before changing anything.

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'settings.ps1')
$python = Join-Path $root '.venv\Scripts\python.exe'
$group = Get-Setting 'Resource group'
$server = (Get-Setting 'SQL server') -replace '\..*$'

function Invoke-Step($text, $action) {
    Write-Host "`n== $text"
    $global:LASTEXITCODE = 0
    & $action
    if ($LASTEXITCODE -ne 0) { throw "Stopped at: $text" }
}

# The initial copy is the oldest one with row counts
$counts = az storage blob list --account-name (Get-Setting 'Storage account') --container-name landing `
    --prefix '_counts/' --auth-mode login --query '[].name' --output tsv
if ($LASTEXITCODE -ne 0 -or -not $counts) { throw 'Could not find the initial copy. Nothing was changed.' }
$initial = $counts | ForEach-Object { ($_ -split '/')[-1] -replace '\.parquet$' } | Sort-Object | Select-Object -First 1

Write-Host @"
This will:
  1. Turn off the live generator and the copy trigger
  2. Allow this computer's current internet address through the database firewall
  3. Delete every file copied to Blob Storage after the initial copy ($initial UTC)
  4. Empty both source databases and refill them with the made-up history
  5. Delete every approval and rejection made in the review app
  6. Empty the bronze tables, reload the initial copy, and rebuild silver

Live changes and review decisions can't be recovered afterwards.
"@
if ((Read-Host "Type 'reset' to continue") -ne 'reset') { Write-Host 'Cancelled. Nothing was changed.'; exit 0 }

Invoke-Step 'Turning off the generator' { & (Join-Path $PSScriptRoot 'generator.ps1') off }
Invoke-Step 'Turning off the copy trigger' { & (Join-Path $PSScriptRoot 'trigger.ps1') off }

Invoke-Step 'Waiting for copies and loads in progress' {
    $format = 'yyyy-MM-ddTHH:mm:ssZ'
    for ($i = 0; $i -lt 40; $i++) {
        $filter = @{ lastUpdatedAfter = [datetime]::UtcNow.AddHours(-6).ToString($format)
                     lastUpdatedBefore = [datetime]::UtcNow.AddMinutes(5).ToString($format)
                     filters = @(@{ operand = 'Status'; operator = 'In'; values = @('InProgress', 'Queued') })
                   } | ConvertTo-Json -Depth 5
        if (-not (Invoke-Adf post 'queryPipelineRuns' $filter).value) { break }
        Start-Sleep 15
    }
    Start-Sleep 90      # the last generator tick, and Snowflake loading the last files
}

Invoke-Step 'Allowing this computer through the firewall' {
    $address = (Invoke-RestMethod 'https://api.ipify.org').Trim()
    az sql server firewall-rule update --resource-group $group --server $server --name my-computer `
        --start-ip-address $address --end-ip-address $address --output none
}

Invoke-Step 'Deleting files copied after the initial copy' {
    # The initial run took about a minute, so everything later than 10 minutes on goes
    $after = [datetime]::ParseExact($initial, 'yyyy-MM-ddTHHmmss', [Globalization.CultureInfo]::InvariantCulture).AddMinutes(10)
    $body = @{ after = $after.ToString('yyyy-MM-ddTHH:mm:ssZ') } | ConvertTo-Json
    $run = (Invoke-Adf post 'pipelines/pl_delete_later_files/createRun' $body).runId
    do { Start-Sleep 10; $state = (Invoke-Adf get "pipelineruns/$run").status } while ($state -in 'Queued', 'InProgress')
    if ($state -ne 'Succeeded') { throw "Deleting files ended as $state" }
    Write-Host 'Done'
}

Invoke-Step 'Refilling the source databases' {
    & $python (Join-Path $root 'scripts\generate_history.py') --reset
}

Invoke-Step 'Resetting Snowflake' {
    & $python -W ignore (Join-Path $root 'scripts\run_snowflake.py') (Join-Path $root 'snowflake\reset.sql') "INITIAL_COPY=$initial"
}

Write-Host "`nThe demo is back to its starting state. The generator and trigger are off."
