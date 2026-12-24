# Lists (and with -Kill stops) the processes of the bulk Frida runs.
param([switch]$Kill)
$procs = Get-CimInstance Win32_Process | Where-Object {
    ($_.Name -eq 'bash.exe' -and $_.CommandLine -match 'run_bulk\.sh|run_all_bulk\.sh|run_agent\.sh') -or
    ($_.Name -eq 'python.exe' -and $_.CommandLine -match 'run_bulk\.py|run_frida\.py')
}
foreach ($p in $procs) {
    $cmd = $p.CommandLine
    if ($cmd.Length -gt 120) { $cmd = $cmd.Substring($cmd.Length - 120) }
    Write-Output ("{0} {1} {2}" -f $p.ProcessId, $p.Name, $cmd)
    if ($Kill) { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue }
}
