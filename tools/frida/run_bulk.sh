#!/bin/bash
# Launches the app with the Frida server stopped (the app checks the default
# Frida port while starting), then runs the given bulk batches one after the
# other, relaunching the app when the process is gone.
#
# Usage: run_bulk.sh <batch name> [...]        (batch files are frida/<name>.js)
H="C:/Users/user/.zcode/workspace/draft-bf832e45-8e35-4b05-9678-c4df287d4247/analysis/frida"
ADB=/c/LDPlayer/LDPlayer14/adb.exe; E="-s emulator-5554"

resumed() { "$ADB" $E shell "dumpsys activity activities 2>/dev/null | grep -E 'topResumedActivity' | head -1" | tr -d '\r' | grep -c "com.dunamu.exchange/"; }
app_pid() { "$ADB" $E shell "ps -A -o PID,NAME | grep -w com.dunamu.exchange | awk '{print \$1}' | head -1" | tr -d '\r'; }
frida_up() { "$ADB" $E shell "su -c 'pidof frida-server'" 2>/dev/null | tr -d '\r' | grep -c '[0-9]'; }

launch() {
  "$ADB" $E shell "su -c 'pkill -9 -f frida-server'" >/dev/null 2>&1; sleep 1
  PID=""
  for attempt in 1 2 3 4; do
    "$ADB" $E shell "am force-stop com.dunamu.exchange" | tr -d '\r'; sleep 1
    "$ADB" $E shell "su -c 'kill -9 \$(pidof com.dunamu.exchange) 2>/dev/null'" >/dev/null 2>&1
    sleep 2
    "$ADB" $E shell "am start -n com.dunamu.exchange/.korea.ui.main.view.KoreaSplashActivity >/dev/null 2>&1" | tr -d '\r'
    for i in 1 2 3 4 5 6 7 8; do
      sleep 2
      [ "$(resumed)" = "1" ] && break
    done
    PID=$(app_pid)
    [ -n "$PID" ] && [ "$(resumed)" = "1" ] && break
    echo "launch attempt $attempt failed (pid '$PID', resumed $(resumed))"
    PID=""
  done
  [ -z "$PID" ] && return 1
  "$ADB" $E shell "su -c 'nohup /data/local/tmp/frida-server -D >/data/local/tmp/frida.log 2>&1 &'" | tr -d '\r'; sleep 4
  echo "app pid $PID up (attempt $attempt)"
  return 0
}

for batch in "$@"; do
  OUT="$H/$batch.jsonl"
  if grep -q '"type": "done"' "$OUT" 2>/dev/null; then echo "$batch already done"; continue; fi
  rm -f "$OUT"
  for round in 1 2 3; do
    PID=$(app_pid)
    if [ -z "$PID" ] || [ "$(frida_up)" != "1" ]; then
      launch || { echo "app did not come up"; exit 1; }
      PID=$(app_pid)
    fi
    sleep 6
    python -I "$H/run_bulk.py" "$H/$batch.js" 260 "$OUT" "$PID" >"$H/$batch.err" 2>&1
    tail -1 "$H/$batch.err"
    if grep -q '"type": "done"' "$OUT" 2>/dev/null; then
      echo "$batch done in round $round: $(grep -c '"type": "str"' "$OUT") strings, $(grep -c '"type": "err"' "$OUT") errors"
      break
    fi
    echo "$batch round $round incomplete; relaunching"
    tail -2 "$H/$batch.err"
  done
done
echo ALL-BATCHES-FINISHED
