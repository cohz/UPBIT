#!/bin/bash
# Starts the app without any Activity (it aborts itself in every Activity.onResume)
# and then the Frida server: only a service is started, so the process has no screen
# but carries every class and decryptor. Prints the pid.
H="C:/Users/user/.zcode/workspace/draft-bf832e45-8e35-4b05-9678-c4df287d4247/analysis/frida"
ADB=/c/LDPlayer/LDPlayer14/adb.exe; E="-s emulator-5554"

app_pid() { "$ADB" $E shell "ps -A -o PID,NAME | grep -w com.dunamu.exchange | awk '{print \$1}'" | tr -d '\r' | head -1; }
frida_up() { "$ADB" $E shell "su -c 'pidof frida-server'" 2>/dev/null | tr -d '\r' | grep -c '[0-9]'; }

"$ADB" $E shell "su -c 'pkill -9 -x frida-server'" >/dev/null 2>&1
"$ADB" $E shell "am force-stop com.dunamu.exchange" >/dev/null 2>&1
sleep 3
# The temp whitelist must be set after the force-stop (force-stop clears it).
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
if [ "$stable" -lt 3 ] || [ -z "$last" ]; then echo "launch failed (pid '$last')"; exit 1; fi
sleep 5
"$ADB" $E shell "su -c 'nohup /data/local/tmp/frida-server -D >/data/local/tmp/frida.log 2>&1 &'" >/dev/null 2>&1
sleep 4
if [ "$(app_pid)" != "$last" ] || [ "$(frida_up)" != "1" ]; then echo "app gone or frida not up (pid '$last')"; exit 1; fi
echo "$last"
