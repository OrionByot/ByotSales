using System;
using System.IO;
using System.Windows.Forms;
using System.Threading;
using Microsoft.Win32;
static class Uninstall {
 [STAThread] static void Main(){
   string root=AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\');
   string legal=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),@"Programs\ByotSales");
   if(!root.Equals(legal,StringComparison.OrdinalIgnoreCase)){MessageBox.Show("Ruta de instalacion no valida.");return;}
   if(MessageBox.Show("Desinstalar ByotSales? Se conservaran las bases de datos, los reportes y tus preferencias.","ByotSales",MessageBoxButtons.YesNo,MessageBoxIcon.Question)!=DialogResult.Yes)return;
   try{
     ProcessGuard.RequireClosed(root);
     foreach(var n in new[]{"Sistema","runtime","ByotSales.exe",".rtmoda-version",".runtime-sha256"}){
       string p=Path.Combine(root,n);if(Directory.Exists(p))Directory.Delete(p,true);else if(File.Exists(p))File.Delete(p);
     }
     foreach(var f in new[]{Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),"ByotSales.lnk"),Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs),@"ByotSales\ByotSales.lnk")})if(File.Exists(f))File.Delete(f);
     Registry.CurrentUser.DeleteSubKeyTree(@"Software\Microsoft\Windows\CurrentVersion\Uninstall\ByotSales",false);
     MessageBox.Show("Desinstalado. Tus datos se conservan en "+root,"ByotSales");
   }catch(Exception e){MessageBox.Show(e.Message,"ByotSales");}
 }
}





