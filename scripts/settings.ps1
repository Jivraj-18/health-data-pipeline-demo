# Shared by the other scripts: reads private values from local/environment.md,
# and calls Azure Data Factory.

$root = Split-Path $PSScriptRoot -Parent

if (-not (Get-Command az -ErrorAction SilentlyContinue)) {
    # A terminal opened before az was installed doesn't know where it is
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
    if (-not (Get-Command az -ErrorAction SilentlyContinue)) { throw 'Azure CLI (az) was not found' }
}
$notes = Get-Content (Join-Path $root 'local\environment.md') -Raw

function Get-Setting($label) {
    # Reads the first `value` from a row such as: | Region | ... `value` ... |
    $row = [regex]::Match($notes, "(?m)^\|\s*$([regex]::Escape($label))\s*\|[^``\r\n]*``([^``\r\n]+)``")
    if (-not $row.Success) { throw "'$label' was not found in local/environment.md" }
    $row.Groups[1].Value
}

function Invoke-Adf($method, $path, $body) {
    # Calls Data Factory and returns the answer, or stops with the error
    $url = 'https://management.azure.com/subscriptions/{subscriptionId}/resourceGroups/' + (Get-Setting 'Resource group') +
           '/providers/Microsoft.DataFactory/factories/' + (Get-Setting 'Data Factory') + "/${path}?api-version=2018-06-01"
    $callArgs = @('rest', '--method', $method, '--url', $url, '--output', 'json')
    $file = $null
    try {
        if ($body) {
            if ($body -match '\{\{\w+\}\}') { throw "Unknown placeholder: $($Matches[0])" }
            $file = [IO.Path]::GetTempFileName()      # outside the repo, deleted below
            [IO.File]::WriteAllText($file, $body)
            $callArgs += @('--body', "@$file")
        }
        $answer = & az @callArgs | Out-String
        if ($LASTEXITCODE -ne 0) { throw "Data Factory call failed: $method $path" }
        if ($answer.Trim()) { $answer | ConvertFrom-Json }
    }
    finally { if ($file) { Remove-Item $file } }
}
