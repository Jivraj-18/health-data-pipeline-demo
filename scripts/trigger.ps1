# Turns the automatic copying of changes on or off, or shows recent runs.
#
#   powershell -ExecutionPolicy Bypass -File scripts\trigger.ps1 on
#   powershell -ExecutionPolicy Bypass -File scripts\trigger.ps1 off
#   powershell -ExecutionPolicy Bypass -File scripts\trigger.ps1 status
#
# Turn it off after every demo: each window costs money and keeps the databases
# awake.
#
# It stops by itself: no window starts after the time limit, which is 30 minutes
# unless you choose another with -Minutes. Azure enforces that.
#
# A stopped tumbling window trigger replays every window it missed when it is
# started again. To avoid that, "on" always makes a new trigger that starts now,
# and first runs one copy that covers everything since the last file.

param(
    [Parameter(Mandatory)][ValidateSet('on', 'off', 'status')][string]$Action,
    [ValidateRange(5, 1440)][int]$WindowMinutes = 5,       # 5 is the least Azure allows
    [ValidateRange(0, 60)][int]$LookbackMinutes = 2,
    [ValidateRange(5, 240)][int]$Minutes = 30
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'settings.ps1')
$name = 'tr_incremental'
$format = 'yyyy-MM-ddTHH:mm:ssZ'
$utc = [Globalization.CultureInfo]::InvariantCulture

function Get-Trigger { (Invoke-Adf get 'triggers').value | Where-Object name -eq $name }

function Stop-Trigger {
    $trigger = Get-Trigger
    if ($trigger -and $trigger.properties.runtimeState -ne 'Stopped') {
        Invoke-Adf post "triggers/$name/stop" | Out-Null
        for ($i = 0; $i -lt 30 -and (Get-Trigger).properties.runtimeState -ne 'Stopped'; $i++) { Start-Sleep 5 }
        if ((Get-Trigger).properties.runtimeState -ne 'Stopped') { throw 'The trigger did not stop' }
    }
}

function Get-LastCopyTime {
    # Files are named after the time they cover up to
    $names = az storage blob list --account-name (Get-Setting 'Storage account') --container-name landing `
        --auth-mode login --num-results '*' --query '[].name' --output tsv
    if ($LASTEXITCODE -ne 0) { throw 'Could not list the files' }
    $latest = $names | Where-Object { $_ -notlike '_counts/*' } |
        ForEach-Object { ($_ -split '/')[-1] -replace '\.parquet$' } | Sort-Object | Select-Object -Last 1
    if (-not $latest) { throw 'No files found. Run pl_full_copy first.' }
    [datetime]::ParseExact($latest, 'yyyy-MM-ddTHHmmss', $utc)
}

if ($Action -eq 'on') {
    Stop-Trigger
    if (Get-Trigger) { Invoke-Adf delete "triggers/$name" | Out-Null }

    $now = [datetime]::UtcNow
    $start = $now.Date.AddMinutes([math]::Floor($now.TimeOfDay.TotalMinutes / $WindowMinutes) * $WindowMinutes)
    $last = Get-LastCopyTime
    if ($last -lt $start) {
        $catchUp = @{ windowStart = $last.ToString($format); windowEnd = $start.ToString($format)
                      lookbackMinutes = $LookbackMinutes } | ConvertTo-Json
        Invoke-Adf post 'pipelines/pl_incremental/createRun' $catchUp | Out-Null
        "Catching up on changes from $($last.ToString('HH:mm:ss')) on $($last.ToString('MMM d')) to $($start.ToString('HH:mm')) UTC"
    }

    # Whole windows only, plus one more to collect the last changes
    $end = $start.AddMinutes(([math]::Ceiling($Minutes / $WindowMinutes) + 2) * $WindowMinutes)
    $json = [IO.File]::ReadAllText((Join-Path $root "adf\trigger\$name.json"))
    $json = $json.Replace('{{WINDOW_MINUTES}}', "$WindowMinutes").Replace('{{LOOKBACK_MINUTES}}', "$LookbackMinutes").
        Replace('{{START_TIME}}', $start.ToString($format)).Replace('{{END_TIME}}', $end.ToString($format))
    Invoke-Adf put "triggers/$name" $json | Out-Null
    Invoke-Adf post "triggers/$name/start" | Out-Null
    "First scheduled copy: about $($start.AddMinutes($WindowMinutes).AddSeconds(30).ToString('HH:mm:ss')) UTC, then every $WindowMinutes minutes"
    "Stops by itself after the window ending $($end.ToString('HH:mm')) UTC"
}
elseif ($Action -eq 'off') { Stop-Trigger }

$trigger = Get-Trigger
$ended = $trigger -and ([datetime]$trigger.properties.typeProperties.endTime).ToUniversalTime() -lt [datetime]::UtcNow
'Trigger: ' + $(if (-not $trigger) { 'not created (off)' } elseif ($ended) { 'finished (time limit reached)' } else { $trigger.properties.runtimeState })

if ($Action -eq 'status') {
    $filter = @{ lastUpdatedAfter = [datetime]::UtcNow.AddDays(-1).ToString($format)
                 lastUpdatedBefore = [datetime]::UtcNow.AddMinutes(5).ToString($format)
                 filters = @(@{ operand = 'PipelineName'; operator = 'Equals'; values = @('pl_incremental') })
                 orderBy = @(@{ orderBy = 'RunStart'; order = 'DESC' }) } | ConvertTo-Json -Depth 5
    'Latest runs (UTC):'
    $runs = (Invoke-Adf post 'queryPipelineRuns' $filter).value | Select-Object -First 5
    foreach ($run in $runs) { '{0}  window up to {1}' -f $run.status, $run.parameters.windowEnd }
    if (-not $runs) { 'None in the last day' }
}
