#!/bin/bash
# Launches the app (Frida server stopped) and starts the server only when the
# process has been stable for a few seconds; prints the app pid.
H="C:/Users/user/.zcode/workspace/draft-bf832e45-8e35-4b05-9678-c4df287d4247/analysis/frida"
ADB=/c/LDPlayer/LDPlayer14/adb.exe; E="-s emulator-5554"
app_pid() { "$ADB" $E shell "ps -A -o PID,NAME | grep -w com.dunamu.exchange | awk '{print \$1}' | head -1" | tr -d '\r'; }
"$ADB" $E shell "su -c 'pkill -9 -f frida-server'" >/dev/null 2>&1
"$ADB" $E shell "am force-stop com.dunamu.exchange" >/dev/null 2>&1
"$ADB" $E shell "su -c 'kill -9 \$(pidof com.dunamu.exchange) 2>/dev/null'" >/dev/null 2>&1
sleep 3
for attempt in 1 2 3 4 5; do
  "$ADB" $E shell "am start -n com.dunamu.exchange/.korea.ui.main.view.KoreaSplashActivity" >/dev/null 2>&1
  stable=0; last=""
  for i in $(seq 1 25); do
    sleep 2
    p=$(app_pid)
    if [ -n "$p" ] && [ "$p" = "$last" ]; then stable=$((stable+1)); else stable=0; fi
    last="$p"
    [ "$stable" -ge 4 ] && break
  done
  if [ "$stable" -ge 4 ]; then
    sleep 8
    [ "$(app_pid)" != "$last" ] && { echo "app changed process during start-up" >&2; continue; }
    "$ADB" $E shell "su -c 'nohup /data/local/tmp/frida-server -D >/data/local/tmp/frida.log 2>&1 &'" >/dev/null 2>&1
    sleep 5
    [ "$(app_pid)" != "$last" ] && { echo "app died when the Frida server started" >&2; continue; }
    echo "$last"
    exit 0
  fi
  echo "launch attempt $attempt: app not stable (pid '$last')" >&2
  "$ADB" $E shell "am force-stop com.dunamu.exchange" >/dev/null 2>&1
  sleep 2
done
exit 1
