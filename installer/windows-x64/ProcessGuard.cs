using System;
using System.Diagnostics;
using System.IO;
using System.Collections.Generic;
static class ProcessGuard {
 static string Canonical(string p){return Path.GetFullPath(p).TrimEnd(Path.DirectorySeparatorChar,Path.AltDirectorySeparatorChar);}
 internal static bool IsInside(string executable,string root){
   if(string.IsNullOrWhiteSpace(executable)||string.IsNullOrWhiteSpace(root))return false;
   return Canonical(executable).StartsWith(Canonical(root)+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase);
 }
 internal static void RequireClosed(string target,string migration=null){
   var roots=new List<string>{Canonical(target)};
   if(!string.IsNullOrWhiteSpace(migration))roots.Add(Canonical(migration));
   foreach(var name in new[]{"pythonw","python","node","ByotSales","RT Moda"}){
     foreach(var process in Process.GetProcessesByName(name)){
       string file=null;try{file=process.MainModule.FileName;}catch(System.ComponentModel.Win32Exception){}catch(InvalidOperationException){}finally{process.Dispose();}
       foreach(var root in roots)if(IsInside(file,root))
         throw new InvalidOperationException("Cierra ByotSales o RT Moda en la carpeta siguiente y vuelve a intentar. No cerraremos tus aplicaciones automaticamente:\n"+root);
     }
   }
 }
}
