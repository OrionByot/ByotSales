"""Build unsigned ByotSales Windows x64 artifacts from an audited source tree and verified runtime."""
import argparse, hashlib, json, pathlib, re, subprocess, zipfile
HERE=pathlib.Path(__file__).resolve().parent
VERSION="2.10.1"
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--source",type=pathlib.Path,default=HERE.parents[1]);parser.add_argument("--runtime-root",type=pathlib.Path,required=True);parser.add_argument("--out",type=pathlib.Path,required=True);parser.add_argument("--commit",default="local-test");args=parser.parse_args()
    src=args.source.resolve();runtime=args.runtime_root.resolve()/"runtime";out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    if args.commit!="local-test" and not re.fullmatch("[0-9a-f]{40}",args.commit):raise RuntimeError("Invalid source commit")
    if not (runtime/"DEPENDENCY-LOCK.json").is_file():raise RuntimeError("Verified dependency lock missing from runtime")
    csc=pathlib.Path(r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe")
    icon=src/"Sistema/RTModa-logo.ico"
    branding=out/"AssemblyInfo.cs"
    branding.write_text("""using System.Reflection;
[assembly: AssemblyTitle("ByotSales")]
[assembly: AssemblyProduct("ByotSales")]
[assembly: AssemblyCompany("ByotSales")]
[assembly: AssemblyDescription("ByotSales sales analytics")]
[assembly: AssemblyCopyright("ByotSales contributors - GPL-3.0")]
[assembly: AssemblyVersion("2.10.1.0")]
[assembly: AssemblyFileVersion("2.10.1.0")]
[assembly: AssemblyInformationalVersion("2.10.1")]
""",encoding="utf8")
    def compile(name,inputs,refs=(),resources=()):
        command=[str(csc),"/nologo","/target:winexe","/platform:x64","/optimize+", "/win32manifest:"+str(HERE/"Windows.manifest"),"/win32icon:"+str(icon),"/out:"+str(out/name)]
        command+=["/reference:"+v for v in refs]+["/resource:"+str(out/file)+","+resource for file,resource in resources]
        command+=[str(HERE/input) if input!="Payload.cs" else str(out/input) for input in inputs]+[str(branding)]
        subprocess.run(command,check=True)
    compile("ByotSales.exe",["Launcher.cs"],["System.Windows.Forms.dll"])
    compile("ByotSales-Uninstall.exe",["Uninstall.cs","ProcessGuard.cs"],["System.Windows.Forms.dll"])
    safe_json={"diccionario_inicial.json":"reglas","maestro_inicial.json":"productos","maestro_tipos_catalogo.json":"productos"}
    supported={".py",".mjs",".js",".html",".css",".png",".svg",".ico",".json",".md"}
    def write(z,path,name):
        info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
        with path.open("rb") as source,z.open(info,"w") as destination:
            while True:
                chunk=source.read(1024*1024)
                if not chunk:break
                destination.write(chunk)
    with zipfile.ZipFile(out/"app.zip","w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for f in sorted((src/"Sistema").iterdir()):
            if not f.is_file() or f.name.startswith(("test_","pruebas_")) or f.suffix.lower() not in supported:continue
            if f.suffix.lower()==".json":
                if f.name not in safe_json:raise RuntimeError("Unapproved JSON seed: "+f.name)
                seed=json.loads(f.read_text(encoding="utf-8-sig"))
                if seed.get(safe_json[f.name]) not in ([],{}):raise RuntimeError("Non-empty business seed: "+f.name)
            write(z,f,"Sistema/"+f.name)
        for name in ("LICENSE","PRIVACY.md","DEPENDENCIAS.md","CODE_SIGNING.md"):
            write(z,src/name,"Sistema/"+name)
        for name in ("ByotSales.exe","ByotSales-Uninstall.exe"):write(z,out/name,name)
    runtime_name="ByotSales-Runtime-windows-x64.zip"
    with zipfile.ZipFile(out/runtime_name,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for f in sorted(runtime.rglob("*")):
            if not f.is_file() or "__pycache__" in f.parts or f.suffix.lower() in {".pyc",".pyo",".msi",".log"}:continue
            if f.suffix.lower() in {".db",".sqlite",".pem",".key"} or "codex" in f.name.lower():raise RuntimeError("Unexpected runtime private/config file: "+f.name)
            write(z,f,f.relative_to(runtime.parent).as_posix())
    def sha(name):
        with (out/name).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
    (out/"Payload.cs").write_text('static class Payload { public const string Version="'+VERSION+'", AppHash="'+sha("app.zip")+'", RuntimeHash="'+sha(runtime_name)+'", RuntimeUrl="https://github.com/OrionByot/ByotSales/releases/download/v'+VERSION+'/'+runtime_name+'"; }',encoding="utf8")
    refs=["System.Windows.Forms.dll","System.Drawing.dll","System.IO.Compression.dll","System.IO.Compression.FileSystem.dll","Microsoft.CSharp.dll"]
    compile("ByotSales-Setup-x64-Offline.exe",["Setup.cs","ProcessGuard.cs","Payload.cs"],refs,[("app.zip","RTModa.App.zip"),(runtime_name,"RTModa.Runtime.zip")])
    compile("ByotSales-Setup-x64.exe",["Setup.cs","ProcessGuard.cs","Payload.cs"],refs,[("app.zip","RTModa.App.zip")])
    names=("ByotSales-Setup-x64.exe","ByotSales-Setup-x64-Offline.exe",runtime_name,"ByotSales.exe","ByotSales-Uninstall.exe")
    manifest={name:{"bytes":(out/name).stat().st_size,"sha256":sha(name)} for name in names}
    (out/"manifest.json").write_text(json.dumps({"version":VERSION,"platform":"windows-x64","source_commit":args.commit,"status":"unsigned","artifacts":manifest},indent=2),encoding="utf8")
    (out/"SHA256SUMS.txt").write_text("".join(meta["sha256"]+"  "+name+"\n" for name,meta in manifest.items()),encoding="ascii")
    print(json.dumps(manifest,indent=2))
if __name__=="__main__":main()
