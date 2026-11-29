# Lists every top-level window on the sim's hidden desktop(s) (CirithSimDesk_*): class, title, buttons. Used to find blocking dialogs.
Add-Type @'
using System; using System.Text; using System.Collections.Generic; using System.Runtime.InteropServices;
public class LW {
  public delegate bool EP(IntPtr h, IntPtr l); public delegate bool DP(string n, IntPtr l);
  [DllImport("user32.dll")] static extern bool EnumDesktops(IntPtr ws, DP p, IntPtr l);
  [DllImport("user32.dll")] static extern IntPtr GetProcessWindowStation();
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern IntPtr OpenDesktop(string n, int f, bool i, uint a);
  [DllImport("user32.dll")] static extern bool EnumDesktopWindows(IntPtr d, EP p, IntPtr l);
  [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr h, EP p, IntPtr l);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
  public static List<string> All() {
    var r = new List<string>(); var names = new List<string>();
    EnumDesktops(GetProcessWindowStation(), (n, l) => { names.Add(n); return true; }, IntPtr.Zero);
    foreach (var n in names) { if (!n.StartsWith("CirithSimDesk")) continue; var d = OpenDesktop(n, 0, false, 0x1FF); if (d == IntPtr.Zero) continue;
      EnumDesktopWindows(d, (h, l) => { var c = new StringBuilder(80); GetClassName(h, c, 80); var t = new StringBuilder(200); GetWindowText(h, t, 200); var s = n + " | " + c + " | " + t + " | vis=" + IsWindowVisible(h);
        if (c.ToString() == "#32770") EnumChildWindows(h, (ch, l2) => { var cc = new StringBuilder(80); GetClassName(ch, cc, 80); var tt = new StringBuilder(400); GetWindowText(ch, tt, 400); s += "\n      " + cc + ": " + tt; return true; }, IntPtr.Zero);
        r.Add(s); return true; }, IntPtr.Zero); }
    return r; }
}
'@
[LW]::All()
