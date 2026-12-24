#!/bin/bash
# Runs the bulk decryptor batches: starts the app (it checks the default
# Frida port while starting, so the server is started only afterwards),
# attaches once and lets every remaining batch run in that session. When the
# app goes away, the agent stops responding (the job is recorded and skipped,
# its decryptor is not invoked again) or the attach fails, the app is
# relaunched and the run continues where it stopped.
#
# Usage: run_all_bulk.sh <batch name> [...]        (jobs are frida/<name>.jobs.json)
H="C:/Users/user/.zcode/workspace/draft-bf832e45-8e35-4b05-9678-c4df287d4247/analysis/frida"
ADB=/c/LDPlayer/LDPlayer14/adb.exe; E="-s emulator-5554"

app_pid() { "$ADB" $E shell "ps -A -o PID,NAME | grep -w com.dunamu.exchange | awk '{print \$1}' | head -1" | tr -d '\r'; }
frida_up() { "$ADB" $E shell "su -c 'pidof frida-server'" 2>/dev/null | tr -d '\r' | grep -c '[0-9]'; }
field() { python -I -c "import json,sys; print(json.load(open(sys.argv[1], encoding='utf-8')).get(sys.argv[2], ''))" "$1" "$2"; }

launch() {
  "$ADB" $E shell "su -c 'pkill -9 -x frida-server'" >/dev/null 2>&1
  "$ADB" $E shell "am force-stop com.dunamu.exchange" >/dev/null 2>&1
  sleep 3
  # The app aborts itself in every Activity.onResume, so only a service is started:
  # the process then has no screen but carries every class and decryptor.
  "$ADB" $E shell "su -c 'cmd deviceidle tempwhitelist -s com.dunamu.exchange 14400'" >/dev/null 2>&1
  "$ADB" $E shell "su -c 'am startservice -n com.dunamu.exchange/com.google.firebase.messaging.FirebaseMessagingService'" >/dev/null 2>&1
  stable=0; last=""
  for i in $(seq 1 15); do
    sleep 2
    p=$(app_pid)
    if [ -n "$p" ] && [ "$p" = "$last" ]; then stable=$((stable+1)); else stable=0; fi
    last="$p"
    [ "$stable" -ge 3 ] && break
  done
  if [ "$stable" -ge 3 ] && [ -n "$last" ]; then
    sleep 5
    "$ADB" $E shell "su -c 'nohup /data/local/tmp/frida-server -D >/data/local/tmp/frida.log 2>&1 &'" >/dev/null 2>&1
    sleep 4
    if [ "$(app_pid)" != "$last" ]; then echo "app gone when the Frida server started"; return 1; fi
    echo "$(date +%H:%M:%S) headless app $last ready"
    return 0
  fi
  echo "launch failed (pid '$last')"
  return 1
}

run_session() {   # $1 = max seconds, rest = runner arguments after the pid
  local secs pid
  secs="$1"; shift
  rm -f "$H/stall.json"
  pid=$(app_pid)
  if [ -z "$pid" ] || [ "$(frida_up)" != "1" ]; then
    launch || { echo "app did not come up"; return 9; }
    pid=$(app_pid)
  fi
  echo "$(date +%H:%M:%S) app $pid, runner $secs $*"
  python -I "$H/run_bulk.py" "$secs" "$pid" "$@" 2>&1 | tee -a "$H/bulk_run.log"
  return "${PIPESTATUS[0]}"
}

handle_stall() {   # records the job the agent stopped responding in
  local b job out
  b=$(field "$H/stall.json" batch)
  job=$(field "$H/stall.json" job)
  out="$H/$b.jsonl"
  if [ "$MODE" = "main" ]; then
    echo "$job" >> "$out.skipped"; echo "$((job+1))" > "$out.from"
  else
    echo "$job" >> "$out.givenup"
  fi
  python -I -c "import json,sys; d=json.load(open(sys.argv[1], encoding='utf-8')); print(d['cls'] + '|' + ','.join(d['types']))" \
    "$H/stall.json" >> "$out.avoid"
  echo "$(date +%H:%M:%S) $MODE pass: stalled in $b job $job ($(field "$H/stall.json" cls).$(field "$H/stall.json" method)); relaunching"
}

BATCHES=("$@")
MODE=main
for round in $(seq 1 80); do
  run_session 3000 "${BATCHES[@]}"
  rc=$?
  [ "$rc" = "0" ] && break
  [ "$rc" = "9" ] && { echo "stopping"; exit 1; }
  [ -f "$H/stall.json" ] && handle_stall
done

# Second chance for the jobs skipped because the agent stopped responding in them.
MODE=retry
for round in 1 2 3; do
  run_session 900 --retry "${BATCHES[@]}"
  rc=$?
  [ "$rc" = "0" ] && break
  [ "$rc" = "9" ] && { echo "stopping"; exit 1; }
  [ -f "$H/stall.json" ] && handle_stall
done
echo "$(date +%H:%M:%S) ALL-BATCHES-FINISHED"
