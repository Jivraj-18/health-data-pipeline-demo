# Turns the live data generator on or off, or shows what it is doing.
#
#   powershell -ExecutionPolicy Bypass -File scripts\generator.ps1 on
#   powershell -ExecutionPolicy Bypass -File scripts\generator.ps1 off
#   powershell -ExecutionPolicy Bypass -File scripts\generator.ps1 status
#   powershell -ExecutionPolicy Bypass -File scripts\generator.ps1 on -BadRows
#   powershell -ExecutionPolicy Bypass -File scripts\generator.ps1 on -Minutes 60
#
# It stops by itself after 30 minutes unless you choose another time. Azure
# enforces that, so it works even if this computer is off.
#
# Turn it off after every demo. While it is on, both databases stay awake and
# use up their free monthly hours.

param(
    [Parameter(Mandatory)][ValidateSet('on', 'off', 'status')][string]$Action,
    [switch]$BadRows,
    [ValidateRange(5, 240)][int]$Minutes = 30
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'settings.ps1')
$group = Get-Setting 'Resource group'
$app = Get-Setting 'Function app'

if ($Action -ne 'status') {
    $enabled = if ($Action -eq 'on') { 'true' } else { 'false' }
    $bad = if ($Action -eq 'on' -and $BadRows) { 'true' } else { 'false' }
    az functionapp config appsettings set --name $app --resource-group $group `
        --settings "GENERATOR_ENABLED=$enabled" "BAD_ROWS=$bad" `
        "GENERATOR_UNTIL=$([datetime]::UtcNow.AddMinutes($Minutes).ToString('yyyy-MM-ddTHH:mm:ssZ'))" --output none
    if ($LASTEXITCODE -ne 0) { throw 'Changing the setting failed' }
}

$settings = az functionapp config appsettings list --name $app --resource-group $group --output json |
    Out-String | ConvertFrom-Json
if (-not $settings) { throw 'Could not read the settings' }
foreach ($name in 'GENERATOR_ENABLED', 'GENERATOR_UNTIL', 'BAD_ROWS', 'ROWS_PER_TICK', 'GENERATOR_SCHEDULE') {
    '{0,-20}{1}' -f $name, ($settings | Where-Object name -eq $name).value
}

if ($Action -eq 'status') {
    ''
    'Latest log lines (they take a few minutes to appear):'
    $query = "traces | where timestamp > ago(1d) and message startswith 'Generator tick' " +
             "| top 5 by timestamp desc | project timestamp, message"
    $rows = az monitor app-insights query --app (Get-Setting 'Application Insights') --resource-group $group `
        --analytics-query $query --query 'tables[0].rows' --output json | Out-String | ConvertFrom-Json
    if ($rows) { foreach ($row in $rows) { '{0}  {1}' -f $row[0], $row[1] } } else { 'None in the last day' }
}
