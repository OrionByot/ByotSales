using System;
using System.IO;
using System.Diagnostics;
using System.Windows.Forms;
static class Launcher {
 [STAThread] static void Main(string[] args) {
  try {
   string root=AppDomain.CurrentDomain.BaseDirectory;
   var p=new ProcessStartInfo(Path.Combine(root,@"runtime\python\pythonw.exe"), "\""+Path.Combine(root,@"Sistema\app.py")+"\""+(args.Length>0?" "+string.Join(" ",Array.ConvertAll(args,a=>"\""+a.Replace("\"","\\\"")+"\"")):""));
   p.WorkingDirectory=root; p.UseShellExecute=false; p.CreateNoWindow=true; Process.Start(p);
  } catch(Exception e) { MessageBox.Show(e.Message,"ByotSales",MessageBoxButtons.OK,MessageBoxIcon.Error); }
 }
}

