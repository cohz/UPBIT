"""Walks through the app's screens on the emulator with adb (uiautomator dump +
input tap) so that the string decryptor hooks attached by Frida see as many
strings as possible. Guest mode: nothing is ordered, withdrawn or changed.

Usage: python ui_crawl.py <seconds> <max_taps>
"""
import hashlib
import re
import subprocess
import sys
import time

ADB = r"C:\LDPlayer\LDPlayer14\adb.exe"
SERIAL = "emulator-5554"
PACKAGE = "com.dunamu.exchange"
LAUNCH = "am start -n %s/.korea.ui.main.view.KoreaSplashActivity" % PACKAGE

# Buttons that leave the app or start a sign-in flow, or that touch orders.
SKIP = ("카카오", "구글", "네이버", "Apple", "애플", "페이코", "전자지갑", "로그인", "회원가입",
        "매수", "매도", "주문", "출금", "이체", "송금", "삭제", "해지", "탈퇴", "로그아웃")
W, H = 1080, 1920


def sh(cmd, timeout=25):
    return subprocess.run([ADB, "-s", SERIAL, "shell", cmd], capture_output=True,
                          timeout=timeout).stdout.decode("utf-8", "replace")


def foreground():
    out = sh("dumpsys activity activities | grep -E 'topResumedActivity|ResumedActivity' | head -2")
    # System permission dialogs belong to the app's flow as well.
    return any(p in out for p in (PACKAGE, "permissioncontroller", "com.android.systemui"))


def dump():
    sh("uiautomator dump /data/local/tmp/ui.xml >/dev/null 2>&1")
    return sh("cat /data/local/tmp/ui.xml")


NODE = re.compile(r"<node [^>]*>")


def attr(node, name):
    m = re.search(r' %s="([^"]*)"' % name, node)
    return m.group(1) if m else ""


def parse(xml):
    nodes = []
    for m in NODE.finditer(xml):
        node = m.group(0)
        b = re.search(r' bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', node)
        if not b:
            continue
        x1, y1, x2, y2 = (int(b.group(i)) for i in range(1, 5))
        nodes.append({
            "text": attr(node, "text"), "desc": attr(node, "content-desc"),
            "cls": attr(node, "class"), "clickable": attr(node, "clickable") == "true",
            "scrollable": attr(node, "scrollable") == "true",
            "x1": x1, "y1": y1, "x2": x2, "y2": y2,
        })
    return nodes


def main():
    budget = float(sys.argv[1]) if len(sys.argv) > 1 else 360
    max_taps = int(sys.argv[2]) if len(sys.argv) > 2 else 120
    end = time.time() + budget
    seen = {}
    taps = 0
    relaunches = 0
    log = open(sys.argv[3] if len(sys.argv) > 3 else "crawl.log", "w", encoding="utf-8")

    def back():
        sh("input keyevent 4")

    while time.time() < end and taps < max_taps:
        if not foreground():
            relaunches += 1
            log.write("not foreground (%d)\n" % relaunches)
            if relaunches > 40:
                break
            back()
            time.sleep(1.2)
            if not foreground():
                sh("input keyevent 3")
                time.sleep(0.8)
                sh(LAUNCH)
                time.sleep(3)
            continue
        xml = dump()
        nodes = parse(xml)
        signature = hashlib.md5(xml[:20000].encode("utf-8", "replace")).hexdigest()
        cands = []
        for n in nodes:
            area = (n["x2"] - n["x1"]) * (n["y2"] - n["y1"])
            if not n["clickable"] or area > 0.5 * W * H or area < 400:
                continue
            label = (n["text"] + " " + n["desc"]).strip()
            if label and any(k in label for k in SKIP):
                continue
            if n["y2"] > H - 60 and not label:
                continue  # bottom edge
            cands.append(n)
        cands.sort(key=lambda n: (n["y1"], n["x1"]))
        state = seen.get(signature, 0)
        if state >= len(cands):
            scrollable = any(n["scrollable"] for n in nodes)
            key = "s" + signature
            scrolls = seen.get(key, 0)
            if scrollable and scrolls < 3:
                seen[key] = scrolls + 1
                sh("input swipe 540 1500 540 600 250")
                time.sleep(1.5)
                continue
            log.write("back at %s (cands %d)\n" % (signature[:8], len(cands)))
            back()
            time.sleep(1.5)
            continue
        c = cands[state]
        seen[signature] = state + 1
        cx, cy = (c["x1"] + c["x2"]) // 2, (c["y1"] + c["y2"]) // 2
        label = (c["text"] or c["desc"])[:40]
        log.write("tap (%d,%d) %s\n" % (cx, cy, label))
        sh("input tap %d %d" % (cx, cy))
        taps += 1
        time.sleep(2.4)

    log.write("done: taps=%d relaunches=%d screens=%d\n" % (taps, relaunches, len(seen)))
    log.close()
    print("taps", taps, "relaunches", relaunches, "screens", len(seen))


if __name__ == "__main__":
    main()
