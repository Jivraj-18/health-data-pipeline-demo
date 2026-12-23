# Prepares the demo from a terminal. The same as "Prepare demo" in the panel.
#
#   az login
#   powershell -ExecutionPolicy Bypass -File scripts\reset_demo.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\reset_demo.ps1 -KeepLiveData
#
# It lists what it will do and asks before changing anything.

param([switch]$KeepLiveData)

$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent

$source = if ($KeepLiveData) { 'Leave the source databases as they are, including live changes' }
          else { 'Empty both source databases and refill them with the original data' }
Write-Host @"
This will:
  1. Turn off the live generator and the copy trigger
  2. Delete every copied file from Blob Storage
  3. Delete the pipeline and its settings from Data Factory
  4. Delete the demo database in Snowflake, with every table and review decision
  5. $source
  6. Check that everything is ready

Live changes and review decisions can't be recovered afterwards.
"@
if ((Read-Host "Type 'reset' to continue") -ne 'reset') { Write-Host 'Cancelled. Nothing was changed.'; exit 0 }

$options = @('prepare')
if ($KeepLiveData) { $options += '--keep-live-data' }
& (Join-Path $root '.venv\Scripts\python.exe') -W ignore (Join-Path $root 'panel\cli.py') @options
exit $LASTEXITCODE
