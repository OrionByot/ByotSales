using System;
using System.Diagnostics;
using System.IO;
using System.Collections.Generic;
using System.Threading;
static class ProcessGuard {
 static string Canonical(string p){return Path.GetFullPath(p).TrimEnd(Path.DirectorySeparatorChar,Path.AltDirectorySeparatorChar);}
 internal static bool IsInside(string executable,string root){
   if(string.IsNullOrWhiteSpace(executable)||string.IsNullOrWhiteSpace(root))return false;
   return Canonical(executable).StartsWith(Canonical(root)+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase);
 }
 // Request a normal Windows close only for this installation. Never terminate
 // processes, close unrelated portable copies, or bypass the app's busy guard.
 internal static void RequestCloseTarget(string target,Action<string> status,int waitSeconds=45){
   string root=Canonical(target);
   var requested=new HashSet<int>();
   var deadline=DateTime.UtcNow.AddSeconds(waitSeconds);
   while(true){
     bool running=false;
     foreach(var name in new[]{"pythonw","python","node","ByotSales","RT Moda"}){
       foreach(var process in Process.GetProcessesByName(name)){
         try{
           var main=process.MainModule;if(main==null)continue;string file=main.FileName;
           if(!IsInside(file,root))continue;
           running=true;
           if(name=="node"||requested.Contains(process.Id))continue;
           process.Refresh();
           string title=process.MainWindowTitle??"";
           if(process.MainWindowHandle!=IntPtr.Zero &&
              (title.StartsWith("ByotSales",StringComparison.OrdinalIgnoreCase)||title.StartsWith("RT Moda",StringComparison.OrdinalIgnoreCase))){
             if(process.CloseMainWindow())requested.Add(process.Id);
           }
         }catch(System.ComponentModel.Win32Exception){}catch(InvalidOperationException){}
         finally{process.Dispose();}
       }
     }
     if(!running)return;
     if(DateTime.UtcNow>=deadline)throw new InvalidOperationException("ByotSales sigue ocupado o tiene una ventana abierta. Termina la operacion y vuelve a pulsar Actualizar; no se modificaron los archivos.");
     status("Esperando el cierre seguro de ByotSales. Si hay una tarea en curso, termina esa tarea.");
     Thread.Sleep(350);
   }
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
