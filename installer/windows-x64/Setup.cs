using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Security.Cryptography;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;
using System.Drawing;
using System.Net;
using System.Collections.Generic;
static class Setup {
 static string Root = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),@"Programs\ByotSales");
 static readonly string[] Managed = { "Sistema", "runtime", "ByotSales.exe", "ByotSales-Uninstall.exe", ".rtmoda-version", ".runtime-sha256" };
 static bool testing=false;
 static Action<string> status=Console.WriteLine;
 static bool Exists(string p){return File.Exists(p)||Directory.Exists(p);}
 static void Move(string a,string b){if(Directory.Exists(a))Directory.Move(a,b);else File.Move(a,b);}
 static void Erase(string p){if(Directory.Exists(p))Directory.Delete(p,true);else if(File.Exists(p))File.Delete(p);}
 static string SHA(Stream s){using(var h=SHA256.Create())return BitConverter.ToString(h.ComputeHash(s)).Replace("-","").ToLowerInvariant();}
 static Stream OpenResource(string source,string stage){
   var embedded=Assembly.GetExecutingAssembly().GetManifestResourceStream(source);
   if(embedded!=null)return embedded;
   if(source!="RTModa.Runtime.zip")throw new Exception("Paquete incompleto.");
   string beside=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"ByotSales-Runtime-windows-x64.zip");
   if(File.Exists(beside))return File.OpenRead(beside);
   if(testing)throw new Exception("Las pruebas requieren paquete local.");
   status("Descargando dependencias verificadas desde GitHub...");
   string output=Path.Combine(stage,".runtime-download.zip");
   ServicePointManager.SecurityProtocol=SecurityProtocolType.Tls12;
      var req=(HttpWebRequest)WebRequest.Create(Payload.RuntimeUrl);
   req.UserAgent="ByotSales-Setup/"+Payload.Version;req.AllowAutoRedirect=true;req.Timeout=120000;req.ReadWriteTimeout=120000;
   using(var response=req.GetResponse())using(var input=response.GetResponseStream())using(var file=File.Create(output)){
      long n=0,last=-1,total=response.ContentLength;byte[] buffer=new byte[65536];int amount;
      while((amount=input.Read(buffer,0,buffer.Length))>0){
        file.Write(buffer,0,amount);n+=amount;
        if(n>1000000000L)throw new Exception("La descarga supera el limite permitido.");
        long percent=total>0?Math.Min(100,n*100/total):n/1048576;
        if(percent!=last){last=percent;status(total>0?"Descargando dependencias: "+percent+" %":"Descargando dependencias: "+percent+" MB");}
      }
   }
   return File.OpenRead(output);
 }
 static void Extract(string source,string expected,string stage) {
   using(var zstream=OpenResource(source,stage)){
     if(zstream==null)throw new Exception("Paquete incompleto: "+source);
     if(SHA(zstream)!=expected)throw new Exception("Error de integridad: "+source);
     zstream.Position=0;
     using(var zip=new ZipArchive(zstream,ZipArchiveMode.Read)){
       foreach(var e in zip.Entries){
         string dest=Path.GetFullPath(Path.Combine(stage,e.FullName.Replace('/','\\')));
         if(!dest.StartsWith(Path.GetFullPath(stage).TrimEnd('\\')+"\\",StringComparison.OrdinalIgnoreCase))throw new Exception("Ruta invalida en paquete.");
         if(string.IsNullOrEmpty(e.Name))Directory.CreateDirectory(dest);
         else {Directory.CreateDirectory(Path.GetDirectoryName(dest));using(var input=e.Open())using(var output=File.Create(dest))input.CopyTo(output);}
       }
     }
   }
 }
 static bool Reparse(string p){return (File.GetAttributes(p)&FileAttributes.ReparsePoint)!=0;}
 static void CopySafe(string src,string dst){if(!Directory.Exists(src))return;if(Reparse(src))throw new Exception("No se admiten enlaces en la migracion.");Directory.CreateDirectory(dst);foreach(var f in Directory.GetFiles(src)){if(Reparse(f))throw new Exception("No se admiten enlaces en la migracion.");File.Copy(f,Path.Combine(dst,Path.GetFileName(f)),false);}foreach(var d in Directory.GetDirectories(src))CopySafe(d,Path.Combine(dst,Path.GetFileName(d)));}
 static string[] MigrationFolders(string source){
   var result=new List<string>();
   foreach(var n in new[]{"datos","reportes crudos","Reportes exportados","marcas","marcas.json"})
     if(Exists(Path.Combine(source,n)))result.Add(n);
   foreach(var sub in Directory.GetDirectories(source)){
    string n=Path.GetFileName(sub);
    if(n=="Sistema"||n=="runtime"||n=="marcas"||Reparse(sub))continue;
    if(!File.Exists(Path.Combine(sub,@"datos\rtmoda.sqlite")))continue;
    foreach(var data in new[]{"datos","reportes crudos","Reportes exportados"})
       if(Directory.Exists(Path.Combine(sub,data)))result.Add(Path.Combine(n,data));
   }
   return result.ToArray();
 }
 static void CopyMigrationItem(string src,string dst){
   if(File.Exists(src)){
     if(Reparse(src))throw new Exception("No se admiten enlaces en la migracion.");
     Directory.CreateDirectory(Path.GetDirectoryName(dst));File.Copy(src,dst,false);
   }else CopySafe(src,dst);
 }
 static void Install(string migrate,bool requestClose=false){
   if(!requestClose)ProcessGuard.RequireClosed(Root,migrate);
   else if(!string.IsNullOrWhiteSpace(migrate))ProcessGuard.RequireClosed(migrate);
   string parent=Path.GetDirectoryName(Root);Directory.CreateDirectory(parent);
   string stage=Path.Combine(parent,".rtmoda-stage-"+Guid.NewGuid().ToString("N"));
   string backup=Path.Combine(parent,"ByotSales - respaldo "+DateTime.Now.ToString("yyyyMMdd-HHmmss")+"-"+Guid.NewGuid().ToString("N").Substring(0,6));
   bool first=!File.Exists(Path.Combine(Root,".rtmoda-version")); Version current,targetVersion; if(!first && Version.TryParse(File.ReadAllText(Path.Combine(Root,".rtmoda-version")).Trim(),out current) && Version.TryParse(Payload.Version,out targetVersion) && current>targetVersion)throw new Exception("Ya hay una version mas reciente instalada. No se aplicara una version anterior.");
   if(Directory.Exists(Root)&&Reparse(Root))throw new Exception("La ruta de instalacion no puede ser un enlace.");
   Directory.CreateDirectory(stage);
   var movedOld=new List<string>();var movedNew=new List<string>();var imported=new List<string>();bool committed=false;
   try{
     status("Verificando y preparando el programa...");
     Extract("RTModa.App.zip",Payload.AppHash,stage);
     bool reuse=File.Exists(Path.Combine(Root,".runtime-sha256"))&&File.ReadAllText(Path.Combine(Root,".runtime-sha256")).Trim()==Payload.RuntimeHash&&File.Exists(Path.Combine(Root,@"runtime\python\pythonw.exe"))&&File.Exists(Path.Combine(Root,@"runtime\node\node.exe"));
     if(!reuse){ status("Verificando e instalando dependencias...");Extract("RTModa.Runtime.zip",Payload.RuntimeHash,stage);File.WriteAllText(Path.Combine(stage,".runtime-sha256"),Payload.RuntimeHash);}
     File.WriteAllText(Path.Combine(stage,".rtmoda-version"),Payload.Version);
     if(requestClose)ProcessGuard.RequestCloseTarget(Root,status);
     if(!string.IsNullOrWhiteSpace(migrate)){
       if(!first)throw new Exception("La migracion solo esta disponible en una instalacion nueva.");
       string old=Path.GetFullPath(migrate).TrimEnd('\\'),dest=Path.GetFullPath(Root).TrimEnd('\\');
       if(old.Equals(dest,StringComparison.OrdinalIgnoreCase)||old.StartsWith(dest+"\\",StringComparison.OrdinalIgnoreCase)||dest.StartsWith(old+"\\",StringComparison.OrdinalIgnoreCase))throw new Exception("La carpeta anterior debe ser distinta.");
       if(!File.Exists(Path.Combine(old,@"Sistema\app.py")))throw new Exception("Selecciona la carpeta principal de RT Moda / ByotSales anterior.");
       foreach(string n in MigrationFolders(old)){
          if(Exists(Path.Combine(Root,n)))throw new Exception("Ya existen datos en destino. No se sobrescribiran.");
          CopyMigrationItem(Path.Combine(old,n),Path.Combine(stage,"migration",n));
       }
     }
     ProcessGuard.RequireClosed(Root,migrate); status("Aplicando cambios sin modificar tus datos...");
     Directory.CreateDirectory(Root);
     foreach(string n in Managed){
       string from=Path.Combine(stage,n),to=Path.Combine(Root,n);if(!Exists(from))continue;
       if(Exists(to)){Directory.CreateDirectory(backup);Move(to,Path.Combine(backup,n));movedOld.Add(n);}
       Move(from,to);movedNew.Add(n);
     }
     if(Directory.Exists(Path.Combine(stage,"migration")))foreach(string n in MigrationFolders(Path.Combine(stage,"migration"))){
       string from=Path.Combine(stage,"migration",n),to=Path.Combine(Root,n);
       if(Exists(from)){if(Exists(to))throw new Exception("Datos de destino cambiaron durante la instalacion.");Directory.CreateDirectory(Path.GetDirectoryName(to));Move(from,to);imported.Add(n);}
     }
     committed=true;
   }catch{
     for(int i=imported.Count-1;i>=0;i--)Erase(Path.Combine(Root,imported[i]));
     for(int i=movedNew.Count-1;i>=0;i--)Erase(Path.Combine(Root,movedNew[i]));
     for(int i=movedOld.Count-1;i>=0;i--){string n=movedOld[i];Move(Path.Combine(backup,n),Path.Combine(Root,n));}
     throw;
   }finally{if(Directory.Exists(stage))Erase(stage);}
   if(committed&&testing){RegisterShortcuts(Path.Combine(Root,"_test-shortcuts","Desktop"),Path.Combine(Root,"_test-shortcuts","StartMenu"));}
   if(committed&&!testing){try{Register();}catch(Exception ex){status("Aplicacion instalada, pero no se pudo crear un acceso: "+ex.Message);throw;}}
   status(first?"Instalacion completada.":"Actualizacion completada.");
 }
 static void Shortcut(string file,string target){
   Type t=Type.GetTypeFromProgID("WScript.Shell");dynamic shell=Activator.CreateInstance(t);dynamic s=shell.CreateShortcut(file);s.TargetPath=target;s.WorkingDirectory=Root;s.IconLocation=target+",0";s.Save(); dynamic verified=shell.CreateShortcut(file);if(!File.Exists(file)||!Path.GetFullPath((string)verified.TargetPath).Equals(Path.GetFullPath(target),StringComparison.OrdinalIgnoreCase)||!Path.GetFullPath((string)verified.WorkingDirectory).Equals(Path.GetFullPath(Root),StringComparison.OrdinalIgnoreCase))throw new IOException("No se pudo verificar el acceso directo: "+file);
 }
 static void RegisterShortcuts(string desktop,string programs){
   string exe=Path.Combine(Root,"ByotSales.exe");
   if(!File.Exists(exe))throw new IOException("No se encuentra ByotSales.exe.");
   string menu=Path.Combine(programs,"ByotSales");Directory.CreateDirectory(menu);Directory.CreateDirectory(desktop);
   Shortcut(Path.Combine(menu,"ByotSales.lnk"),exe);Shortcut(Path.Combine(desktop,"ByotSales.lnk"),exe);
 }
 static void Register(){
   RegisterShortcuts(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),Environment.GetFolderPath(Environment.SpecialFolder.Programs));
   string exe=Path.Combine(Root,"ByotSales.exe");
   using(var k=Registry.CurrentUser.CreateSubKey(@"Software\Microsoft\Windows\CurrentVersion\Uninstall\ByotSales")){
    k.SetValue("DisplayName","ByotSales");k.SetValue("DisplayVersion",Payload.Version);k.SetValue("Publisher","ByotSales");
    k.SetValue("InstallLocation",Root);k.SetValue("DisplayIcon",exe);k.SetValue("UninstallString","\""+Path.Combine(Root,"ByotSales-Uninstall.exe")+"\"");k.SetValue("NoModify",1);k.SetValue("NoRepair",1);
   }
 }
 static void TestRoot(string p){
   string full=Path.GetFullPath(p);string tmp=Path.GetFullPath(Path.GetTempPath()).TrimEnd('\\')+"\\";
   if(!full.StartsWith(tmp,StringComparison.OrdinalIgnoreCase)||full==tmp.TrimEnd('\\'))throw new Exception("Solo se permiten pruebas bajo TEMP.");
   Root=full;testing=true;
 }
 [STAThread] static int Main(string[] args){
  try{
   if(args.Length>=2&&(args[0]=="--test-install"||args[0]=="--test-install-close")){TestRoot(args[1]);Install(args.Length==3?args[2]:null,args[0]=="--test-install-close");return 0;}
   if(!Environment.Is64BitOperatingSystem||Environment.OSVersion.Version.Major<10)throw new Exception("Esta version requiere Windows 10/11 de 64 bits.");
   Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
   var form=new Form{Text="ByotSales | Instalador",Width=590,Height=390,StartPosition=FormStartPosition.CenterScreen,FormBorderStyle=FormBorderStyle.FixedDialog,MaximizeBox=false,MinimizeBox=false,BackColor=Color.White,Font=new Font("Segoe UI",10)};
   var title=new Label{Text=File.Exists(Path.Combine(Root,".rtmoda-version"))?"Actualizar ByotSales":"Instalar ByotSales",Font=new Font("Segoe UI",23,FontStyle.Bold),Left=24,Top=20,Width=530,Height=48,ForeColor=Color.FromArgb(20,41,64)};
   var details=new Label{Text="Version "+Payload.Version+"  |  Windows x64\nPython y Node.js verificados (incluidos o por descarga).\nTus bases de datos, informes y preferencias se conservan.\nDestino: "+Root,Left=27,Top=80,Width=525,Height=100};
   var choose=new Button{Text="Importar datos anteriores (opcional)",Left=26,Top=180,Width=320,Height=38,Enabled=!File.Exists(Path.Combine(Root,".rtmoda-version"))};
   string migration=null;choose.Click+=(s,e)=>{using(var f=new FolderBrowserDialog()){f.Description="Selecciona la carpeta anterior de RT Moda / ByotSales";if(f.ShowDialog()==DialogResult.OK){migration=f.SelectedPath;choose.Text="Datos anteriores seleccionados";}}};
   var msg=new Label{Left=27,Top=228,Width=525,Height=52,Text="El actualizador cerrara de forma segura solo esta instalacion. Al terminar podras abrir ByotSales. No detendra operaciones en curso ni otras copias."};
   var go=new Button{Text=title.Text,Left=345,Top=289,Width=205,Height=44,BackColor=Color.FromArgb(20,91,150),ForeColor=Color.White,FlatStyle=FlatStyle.Flat};
   var close=new Button{Text="Cancelar",Left=230,Top=289,Width=105,Height=44};
   bool busy=false,installed=false;form.FormClosing+=(s,e)=>{if(busy)e.Cancel=true;};
   close.Click+=(s,e)=>form.Close();go.Click+=(s,e)=>{if(installed){try{Process.Start(Path.Combine(Root,"ByotSales.exe"));form.Close();}catch(Exception ex){MessageBox.Show(ex.Message);}return;}busy=true;go.Enabled=false;close.Enabled=false;choose.Enabled=false;status=t=>form.Invoke((Action)(()=>{msg.Text=t;}));new Thread(()=>{try{Install(migration,true);form.Invoke((Action)(()=>{busy=false;installed=true;go.Text="Abrir ByotSales";go.Enabled=true;close.Enabled=true;close.Text="Cerrar";msg.Text="Listo. Accesos directos verificados en el escritorio y menu Inicio.";}));}catch(Exception ex){form.Invoke((Action)(()=>{busy=false;go.Enabled=true;close.Enabled=true;choose.Enabled=!File.Exists(Path.Combine(Root,".rtmoda-version"));msg.Text=ex.Message;}));}}){IsBackground=true}.Start();};
   form.Controls.AddRange(new Control[]{title,details,choose,msg,go,close});Application.Run(form);return 0;
  }catch(Exception ex){if(testing)Console.Error.WriteLine(ex);else MessageBox.Show(ex.Message,"ByotSales");return 1;}
 }
}







