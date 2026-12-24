import java_eval as E
from java_exec import Java
src = r"""
int i12 = ExpandableListView.getPackedPositionGroup(0L) - 118;
int i13 = (byte) (MotionEvent.axisFromString("") - 29);
int i14 = Long.compare(0L, 0L) + 881489859;
int i15 = -1612851008 - (ViewConfiguration.getLongPressTimeout() >> 16);
int i17 = (short) 0;
char[] cArr = new char[]{'ⷌ', '䒫', '\ue843', '㥓'};
int i4 = (ViewConfiguration.getMaximumDrawingCacheSize() >> 24) + 1128573741;
char[] cArr3 = {'\u0000', '\u0000', 'a', (char) (i17 + 66)};
int i5 = (char) (TextUtils.lastIndexOf("", (char) 48, 0, 0) + 21481);
int i9 = (ViewConfiguration.getScrollBarSize() >> 8) + 11;
int z = (int) ((long) -79 - (KeyEvent.getDeadChar(0, 0)));
int w = (int) 4365734509704844720L;
int v = 127 - (ViewConfiguration.getLongPressTimeout() >> 16);
byte[] b = new byte[]{-123, -126, (byte) (200 + 100), (byte) 300};
int t = 2 % 2;
boolean q = 0.0f > 0.0f ? true : 0.0f == 0.0f ? false : true;
long u = (long) -1 >>> 1;
int s = -5 >> 1;
int r = -7 / 2;
int m = -7 % 3;
int i2 = pLfJ + 41;
if (i2 % 2 != 0) { int i7 = 63 / 0; v = 5; }
Object[] objArr = new Object[1];
Object[] objArr2 = objArr;
try { int i16 = 414 - (ViewConfiguration.getTapTimeout() >> 16); z = i16; } catch (Exception e) { z = 1; }
int k = 0;
for (int n = 0; n < 5; n++) { k += n; }
while (k > 10) { k--; }
int[] arr = new int[3];
arr[1] = 77;
System.arraycopy(arr, 0, arr, 1, 1);
String str = "a" + 12 + 'c' + true;
String h = String.format("%02x:%d:%s", 255, 7, "ab");
int len = str.length();
int[][] mm = {{1,2},{3}};
Object[] anon = new Runnable() { public void run() { int zzz = 1; } };
int after = 9;
L0088: {
    Object[] objArr9 = new Object[2];
    try { int i19 = 1; objArr9[0] = "x"; break L0088; } catch (Throwable th5) { break L0088; }
}
Object alias = objArr9;
int lp = 0;
do { lp++; if (lp > 3) break; } while (true);
int sw = 3;
switch (sw) { case 1: sw = 1; break; default: sw = 2; }
int fin = sw + lp;
Object nul = null;
boolean isn = nul == null;
float fv = TypedValue.complexToFraction(0, 0.0f, 0.0f);
int gv = (int) (fv > 0.0f ? 1 : fv == 0.0f ? 0 : -1);
double dv = CdmaCellLocation.convertQuartSecToDecDegrees(0);
StringBuilder sbr = new StringBuilder();
sbr.append("x");
sbr.append(12);
String joined = sbr.toString() + "y";
int[] cp = Arrays.copyOf(arr, 5);
"""
t = Java(E.tokenize(src))
env = {}
while not t.eof():
    t.statement(env, True)
for k in ("i12","i13","i14","i15","i17","i4","i5","i9","z","w","v","t","q","u","s","r","m","k","len","after","lp","fin","isn","gv","joined"):
    print(k, env.get(k))
print("cArr", [hex(x.v) for x in env["cArr"].a], "cArr3", [hex(x.v) for x in env["cArr3"].a], "b", [x.v for x in env["b"].a])
print("arr", [x.v for x in env["arr"].a], repr(env["str"]), repr(env["h"]), [[y.v for y in x.a] for x in env["mm"].a])
print("objArr9", env["objArr9"].a, "cp", [x.v for x in env["cp"].a], "dv", env["dv"].v, "errors", t.errors)
