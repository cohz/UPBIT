param([string]$cmd, [string]$a1, [string]$a2, [string]$a3, [string]$a4)
# Controls the LDPlayer window: restore/minimize, capture (PrintWindow),
# list child windows, click and drag by window messages.
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System; using System.Runtime.InteropServices; using System.Text;
public class LD {
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out R r);
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int cmd);
  [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint flags);
  [DllImport("user32.dll")] public static extern bool EnumChildWindows(IntPtr h, EnumProc cb, IntPtr lp);
  [DllImport("user32.dll")] public static extern int GetClassName(IntPtr h, StringBuilder sb, int n);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint msg, IntPtr wp, IntPtr lp);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [StructLayout(LayoutKind.Sequential)] public struct R { public int L, T, Rr, B; }
  public delegate bool EnumProc(IntPtr h, IntPtr lp);
  public static System.Collections.Generic.List<string> Kids(IntPtr h) {
    var l = new System.Collections.Generic.List<string>();
    EnumChildWindows(h, delegate(IntPtr c, IntPtr p) {
      R r; GetWindowRect(c, out r); var sb = new StringBuilder(128); GetClassName(c, sb, 128);
      l.Add(c.ToInt64() + " " + sb.ToString() + " " + (r.Rr - r.L) + "x" + (r.B - r.T) + " at " + r.L + "," + r.T);
      return true; }, IntPtr.Zero);
    return l; }
  public static IntPtr Lp(int x, int y) { return (IntPtr)((y << 16) | (x & 0xFFFF)); }
}
"@
[LD]::SetProcessDPIAware() | Out-Null
$p = Get-Process dnplayer | Select-Object -First 1
$h = $p.MainWindowHandle
$r = New-Object LD+R
[LD]::GetWindowRect($h, [ref]$r) | Out-Null
$w = $r.Rr - $r.L
$hh = $r.B - $r.T
# Mouse messages go to the render child; its offset turns image coordinates into client ones.
$target = $h
$offx = 0
$offy = 0
foreach ($k in [LD]::Kids($h)) {
  $parts = $k.Split(" ")
  if ($parts[1] -eq "RenderWindow") {
    $target = [IntPtr][int64]$parts[0]
    $at = $parts[4].Split(",")
    $offx = [int]$at[0] - $r.L
    $offy = [int]$at[1] - $r.T
  }
}

function Save-Shot($path) {
  $bmp = New-Object System.Drawing.Bitmap $w, $hh
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $hdc = $g.GetHdc()
  [LD]::PrintWindow($h, $hdc, 2) | Out-Null
  $g.ReleaseHdc($hdc)
  $bmp.Save($path)
  return $bmp
}

if ($cmd -eq "restore") {
  if ([LD]::IsIconic($h)) { [LD]::ShowWindow($h, 9) | Out-Null; Start-Sleep -Seconds 2 }
  [LD]::GetWindowRect($h, [ref]$r) | Out-Null
  $w = $r.Rr - $r.L
  Write-Output ("rect {0}x{1} at {2},{3}" -f ($r.Rr - $r.L), ($r.B - $r.T), $r.L, $r.T)
}
elseif ($cmd -eq "minimize") {
  [LD]::ShowWindow($h, 6) | Out-Null
  Write-Output "minimized"
}
elseif ($cmd -eq "kids") {
  [LD]::Kids($h)
}
elseif ($cmd -eq "capture") {
  $bmp = Save-Shot $a1
  Write-Output ("saved {0}x{1}" -f $w, $hh)
}
elseif ($cmd -eq "click") {
  $x = [int]$a1 - $offx; $y = [int]$a2 - $offy
  [LD]::PostMessage($target, 0x0200, [IntPtr]0, [LD]::Lp($x, $y)) | Out-Null
  Start-Sleep -Milliseconds 80
  [LD]::PostMessage($target, 0x0201, [IntPtr]1, [LD]::Lp($x, $y)) | Out-Null
  Start-Sleep -Milliseconds 120
  [LD]::PostMessage($target, 0x0202, [IntPtr]0, [LD]::Lp($x, $y)) | Out-Null
  Write-Output "clicked $a1,$a2"
}
elseif ($cmd -eq "drag") {
  $x1 = [int]$a1 - $offx; $y1 = [int]$a2 - $offy; $x2 = [int]$a3 - $offx; $y2 = [int]$a4 - $offy
  [LD]::PostMessage($target, 0x0200, [IntPtr]0, [LD]::Lp($x1, $y1)) | Out-Null
  Start-Sleep -Milliseconds 60
  [LD]::PostMessage($target, 0x0201, [IntPtr]1, [LD]::Lp($x1, $y1)) | Out-Null
  Start-Sleep -Milliseconds 80
  $steps = 12
  for ($i = 1; $i -le $steps; $i++) {
    $xx = $x1 + [int](($x2 - $x1) * $i / $steps)
    $yy = $y1 + [int](($y2 - $y1) * $i / $steps)
    [LD]::PostMessage($target, 0x0200, [IntPtr]1, [LD]::Lp($xx, $yy)) | Out-Null
    Start-Sleep -Milliseconds 25
  }
  Start-Sleep -Milliseconds 80
  [LD]::PostMessage($target, 0x0202, [IntPtr]0, [LD]::Lp($x2, $y2)) | Out-Null
  Write-Output "dragged"
}
elseif ($cmd -eq "fg") {
  Write-Output ("foreground={0} target={1}" -f [LD]::GetForegroundWindow(), $h)
}
