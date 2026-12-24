#!/bin/bash
# Launches the app with the Frida server stopped (the app checks the default
# Frida port while starting), then attaches the given agent and browses the
# app's screens while the agent collects data.
#
# Usage: run_agent.sh <agent.js> <tag> [attach_seconds] [crawl_seconds]
AGENT="$1"; TAG="$2"; SECS="${3:-170}"; CRAWL="${4:-130}"
H="C:/Users/user/.zcode/workspace/draft-bf832e45-8e35-4b05-9678-c4df287d4247/analysis/frida"
ADB=/c/LDPlayer/LDPlayer14/adb.exe; E="-s emulator-5554"

resumed() { "$ADB" $E shell "dumpsys activity activities 2>/dev/null | grep -E 'topResumedActivity' | head -1" | tr -d '\r' | grep -c "com.dunamu.exchange/"; }
app_pid() { "$ADB" $E shell "ps -A -o PID,NAME | grep -w com.dunamu.exchange | awk '{print \$1}' | head -1" | tr -d '\r'; }

"$ADB" $E shell "su -c 'pkill -9 -f frida-server'" >/dev/null 2>&1; sleep 1
PID=""
for attempt in 1 2 3; do
  "$ADB" $E shell "am force-stop com.dunamu.exchange" | tr -d '\r'; sleep 1
  # A process left stopped by an earlier Frida session keeps the package alive.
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
[ -z "$PID" ] && { echo "app did not come up"; exit 1; }
echo "app pid $PID up after attempt $attempt"
"$ADB" $E shell "su -c 'nohup /data/local/tmp/frida-server -D >/data/local/tmp/frida.log 2>&1 &'" | tr -d '\r'; sleep 3

rm -f "$H/$TAG.jsonl" "$H/$TAG".jsonl.*.bin
python -I "$H/run_frida.py" "$H/$AGENT" "$SECS" "$H/$TAG.jsonl" emulator-5554 "$PID" >"$H/$TAG.err" 2>&1 &
FR=$!
sleep 16
grep -o '"text": "[^"]*"' "$H/$TAG.jsonl" 2>/dev/null | cut -c1-170 | head -12
python -I "$H/ui_crawl.py" "$CRAWL" 80 "$H/crawl_$TAG.log" 2>/dev/null | tail -1
sleep 4
ls -la "$H"/"$TAG".jsonl* 2>/dev/null | awk '{print $5, $9}'
python -I -c "
import json,collections,sys
c=collections.Counter()
for l in open(sys.argv[1],encoding='utf-8',errors='replace'):
    try: c[json.loads(l).get('type')]+=1
    except Exception: c['bad']+=1
print(dict(c))
" "$H/$TAG.jsonl" 2>&1 | tail -1
grep "^tap" "$H/crawl_$TAG.log" 2>/dev/null | cut -c1-60 | head -40
tail -2 "$H/$TAG.err" 2>/dev/null
kill $FR 2>/dev/null
