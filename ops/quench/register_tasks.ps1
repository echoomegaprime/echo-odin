<#
.SYNOPSIS
Render, and with -Apply register, the self-healing OdinApi, OdinMonitor and GodsEyeView scheduled tasks.

.DESCRIPTION
All three tasks are resident: one long-running process each. They used to be
registered with a logon trigger only, no execution time limit element and the
default priority. Task Scheduler applied its 72-hour default limit and stopped
them (GodsEyeView on 2026-12-06, OdinApi and OdinMonitor on 2026-12-08), and
nothing started them again until a manual start. This script defines the
tasks so that cannot happen:

  ExecutionTimeLimit PT0S    no time limit (the task may run indefinitely)
  RestartOnFailure           -RestartCount attempts, one minute apart
  MultipleInstancesPolicy    IgnoreNew: a running instance is never doubled
  LogonTrigger               start when the user signs in
  TimeTrigger + Repetition   every -RepeatMinutes, indefinitely (no Duration).
                             With IgnoreNew this does nothing while the task runs
                             and restarts it within one interval if it has stopped
                             for any reason, including a stop that
                             RestartOnFailure does not cover.
  Battery settings           start and keep running on battery power
  Priority 4                 normal CPU, I/O and memory priority. Task Scheduler's
                             default (7) runs the process BelowNormal with low I/O
                             and MEMORY_PRIORITY_LOW; on a loaded host that stretched
                             the API's 2 ms /status to 2-80 s.

Each task keeps its live action. The Odin tasks run pythonw on the .pyw
launchers in -RuntimeDir; GodsEyeView runs gev-start.cmd from -GevDir under
conhost --headless. Only settings and triggers change.

A boot trigger is not used: the tasks run with the interactive user's token
(LogonType InteractiveToken), so they can only run while that user is signed in.

The default is PRINT-ONLY. Each definition is printed and checked against the
Task Scheduler schema (ITaskDefinition.XmlText parses it; nothing is
registered). -Apply exports each existing task to -BackupDir and then
registers the new definition with Register-ScheduledTask -Xml -Force. A
running instance is not stopped or started.

.EXAMPLE
pwsh -File ops/quench/register_tasks.ps1 -RuntimeDir <dir holding the .pyw launchers> -GevDir <God's Eye View checkout>

.EXAMPLE
pwsh -File ops/quench/register_tasks.ps1 -RuntimeDir <dir> -GevDir <dir> -Apply -BackupDir <backup dir>

.EXAMPLE
pwsh -File ops/quench/register_tasks.ps1 -RuntimeDir <dir> -Task OdinApi,OdinMonitor
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)] [string] $RuntimeDir,
    [string] $PythonW,
    [string] $GevDir,
    [string[]] $Task = @('OdinApi', 'OdinMonitor', 'GodsEyeView'),
    [ValidateRange(1, 1440)] [int] $RepeatMinutes = 5,
    [ValidateRange(1, 999)] [int] $RestartCount = 10,
    [switch] $Apply,
    [string] $BackupDir
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$Launchers = [ordered]@{
    OdinApi     = 'start-odin-api_hidden.pyw'
    OdinMonitor = 'run_odin_monitor_hidden.pyw'
    GodsEyeView = 'gev-start.cmd'
}
$Descriptions = @{
    OdinApi     = 'Odin API (resident HTTP service). Self-healing registration from echo-odin ops/quench/register_tasks.ps1.'
    OdinMonitor = 'Odin monitor (resident 5-minute model tick). Self-healing registration from echo-odin ops/quench/register_tasks.ps1.'
    GodsEyeView = "God's Eye View globe (resident Vite server). Self-healing registration from echo-odin ops/quench/register_tasks.ps1."
}

function Stop-WithUsage([string] $Message) {
    [Console]::Error.WriteLine("register_tasks: $Message")
    exit 2
}

# Accept -Task OdinApi,OdinMonitor as one argument too (pwsh -File passes it as a single string).
$Task = @($Task | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ })
foreach ($name in $Task) {
    if (-not $Launchers.Contains($name)) {
        Stop-WithUsage "unknown task '$name'; choose from $($Launchers.Keys -join ', ')."
    }
}
if ($Task -contains 'GodsEyeView' -and -not $GevDir) {
    Stop-WithUsage '-GevDir is required for GodsEyeView (the folder holding gev-start.cmd), or pass -Task OdinApi,OdinMonitor.'
}
if ($Apply -and -not $BackupDir) {
    Stop-WithUsage '-Apply needs -BackupDir: each existing task is exported there before it is replaced.'
}
if (-not $PythonW) {
    $found = Get-Command pythonw.exe -ErrorAction SilentlyContinue
    if (-not $found) { Stop-WithUsage 'pythonw.exe is not on PATH; pass -PythonW.' }
    $PythonW = $found.Source
}
$RuntimeDir = $RuntimeDir.TrimEnd('\')
if ($GevDir) { $GevDir = $GevDir.TrimEnd('\') }
$System32 = 'C:\Windows\System32'  # as the live GodsEyeView task spells it

function ConvertTo-XmlText([string] $Value) { [System.Security.SecurityElement]::Escape($Value) }

function Get-TaskAction([string] $Name) {
    if ($Name -eq 'GodsEyeView') {
        $script = $GevDir + '\' + $Launchers[$Name]
        return @{
            Command   = Join-Path $System32 'conhost.exe'
            Arguments = '--headless "' + (Join-Path $System32 'cmd.exe') + '" /c ""' + $script + '""'
            WorkDir   = $null
            Launcher  = $script
        }
    }
    $launcher = $RuntimeDir + '\' + $Launchers[$Name]
    return @{
        Command   = $PythonW
        Arguments = '"' + $launcher + '"'
        WorkDir   = $RuntimeDir
        Launcher  = $launcher
    }
}

function New-OdinTaskXml([string] $Name) {
    $user = ConvertTo-XmlText ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name)
    $act = Get-TaskAction $Name
    $command = ConvertTo-XmlText $act.Command
    $arguments = ConvertTo-XmlText $act.Arguments
    $workdir = ''
    if ($act.WorkDir) {
        $workdir = "`n      <WorkingDirectory>" + (ConvertTo-XmlText $act.WorkDir) + '</WorkingDirectory>'
    }
    $description = ConvertTo-XmlText $Descriptions[$Name]
    $start = (Get-Date).ToString('yyyy-MM-ddTHH:mm:ss')
    @"
<Task version="1.3" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>$description</Description>
    <URI>\$Name</URI>
  </RegistrationInfo>
  <Principals>
    <Principal id="Author">
      <UserId>$user</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <Enabled>true</Enabled>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Priority>4</Priority>
    <RestartOnFailure>
      <Interval>PT1M</Interval>
      <Count>$RestartCount</Count>
    </RestartOnFailure>
  </Settings>
  <Triggers>
    <LogonTrigger>
      <Enabled>true</Enabled>
      <UserId>$user</UserId>
    </LogonTrigger>
    <TimeTrigger>
      <StartBoundary>$start</StartBoundary>
      <Enabled>true</Enabled>
      <Repetition>
        <Interval>PT${RepeatMinutes}M</Interval>
        <StopAtDurationEnd>false</StopAtDurationEnd>
      </Repetition>
    </TimeTrigger>
  </Triggers>
  <Actions Context="Author">
    <Exec>
      <Command>$command</Command>
      <Arguments>$arguments</Arguments>$workdir
    </Exec>
  </Actions>
</Task>
"@
}

function Test-TaskXml([string] $Xml) {
    # Parse with the Task Scheduler itself; this registers nothing.
    $service = New-Object -ComObject Schedule.Service
    $service.Connect()
    $definition = $service.NewTask(0)
    $definition.XmlText = $Xml
}

$definitions = [ordered]@{}
foreach ($name in $Launchers.Keys) {
    if ($Task -notcontains $name) { continue }
    $xml = New-OdinTaskXml $name
    Test-TaskXml $xml
    $definitions[$name] = $xml
    Write-Output "=== task $name ==="
    Write-Output $xml
    Write-Output "=== end $name ==="
    Write-Output "schema-valid: $name"
}

if (-not $Apply) {
    Write-Output 'print-only: nothing was registered. Re-run with -Apply -BackupDir <dir> to register these definitions.'
    exit 0
}

foreach ($name in $definitions.Keys) {
    $act = Get-TaskAction $name
    if (-not (Test-Path -LiteralPath $act.Launcher)) { Stop-WithUsage "launcher not found: $($act.Launcher)" }
    if (-not (Test-Path -LiteralPath $act.Command)) { Stop-WithUsage "program not found: $($act.Command)" }
}
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
$stamp = (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ')
foreach ($name in $definitions.Keys) {
    if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
        $backup = Join-Path $BackupDir "$name.pre-register-$stamp.xml"
        Export-ScheduledTask -TaskName $name | Out-File -FilePath $backup -Encoding unicode
        Write-Output "backed up $name -> $backup"
    }
    Register-ScheduledTask -TaskName $name -Xml $definitions[$name] -Force | Out-Null
    $live = Get-ScheduledTask -TaskName $name
    $triggers = ($live.Triggers | ForEach-Object { $_.CimClass.CimClassName }) -join ','
    Write-Output ("registered {0}: limit={1} priority={2} instances={3} restart={4}x{5} triggers={6}" -f $name,
        $live.Settings.ExecutionTimeLimit, $live.Settings.Priority, $live.Settings.MultipleInstances,
        $live.Settings.RestartCount, $live.Settings.RestartInterval, $triggers)
}
