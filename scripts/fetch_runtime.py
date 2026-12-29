"""Download locked official Windows x64 dependencies; never install into user/system directories."""
import argparse, base64, hashlib, json, os, pathlib, shutil, subprocess, tarfile, urllib.request, zipfile
LOCK=pathlib.Path(__file__).with_name("runtime-lock.json")
def digest(path, algorithm):
    with path.open("rb") as f: return hashlib.file_digest(f,algorithm).digest()
def verified(path,record):
    if "sha256" in record and digest(path,"sha256").hex()!=record["sha256"]: raise RuntimeError("SHA-256 mismatch: "+path.name)
    if "sha512" in record and base64.b64encode(digest(path,"sha512")).decode()!=record["sha512"]: raise RuntimeError("SHA-512 mismatch: "+path.name)
def download(record,path):
    if not path.exists():
        request=urllib.request.Request(record["url"],headers={"User-Agent":"ByotSales-build/2.10.1"})
        with urllib.request.urlopen(request,timeout=90) as response, path.open("wb") as stream:
            if not response.url.startswith("https://"): raise RuntimeError("Non-HTTPS redirect")
            shutil.copyfileobj(response,stream)
    verified(path,record)
def verify_signature(path,subject):
    env=os.environ|{"BYOT_VERIFY_FILE":str(path),"BYOT_EXPECTED_SIGNER":subject}
    command="$s=Get-AuthenticodeSignature -LiteralPath $env:BYOT_VERIFY_FILE; if($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notlike ('*CN='+$env:BYOT_EXPECTED_SIGNER+',*')){throw ('Invalid signer: '+$s.Status+' '+$s.SignerCertificate.Subject)}; Write-Host ('Verified '+$s.SignerCertificate.Subject)"
    subprocess.run([shutil.which("pwsh.exe") or "powershell.exe","-NoProfile","-NonInteractive","-Command",command],env=env,check=True)
def safe_target(root,name):
    relative=pathlib.PurePosixPath(name)
    if relative.is_absolute() or ".." in relative.parts or "\\" in name or ":" in name: raise RuntimeError("Invalid archive path: "+name)
    return root.joinpath(*relative.parts)
def unpack_tgz(package,root):
    root.mkdir(parents=True,exist_ok=True)
    with tarfile.open(package,"r:gz") as tar:
        for entry in tar:
            if not entry.name.startswith("package/"): raise RuntimeError("Unexpected npm archive root")
            if entry.isdir(): continue
            if not entry.isfile(): raise RuntimeError("Unexpected non-file npm archive member")
            target=safe_target(root,entry.name[len("package/"):]);target.parent.mkdir(parents=True,exist_ok=True)
            with tar.extractfile(entry) as source,target.open("wb") as output:shutil.copyfileobj(source,output)
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--work",type=pathlib.Path,required=True);args=parser.parse_args()
    work=args.work.resolve(); runtime=work/"runtime"
    if runtime.exists(): raise RuntimeError("Runtime folder already exists; use a new work directory.")
    downloads=work/"downloads";downloads.mkdir(parents=True,exist_ok=True)
    records=json.loads(LOCK.read_text(encoding="utf-8-sig"))
    files={key:downloads/(key+extension) for key,extension in {"python":".exe","node":".zip","playwright":".tgz","pillow":".whl","resvg":".tgz","resvg-native":".tgz"}.items()}
    for key,path in files.items():download(records[key],path)
    python=runtime/"python";node=runtime/"node";python.mkdir(parents=True);node.mkdir(parents=True)
    verify_signature(files["python"],records["python"]["signer"])
    # The exact pinned, signed Burn bundle contains this cabinet; only the four named MSI payloads are used.
    rec=records["python"];blob=files["python"].read_bytes();cab=downloads/"python-embedded.cab"
    contents=blob[rec["cab_offset"]:rec["cab_offset"]+rec["cab_length"]]
    if contents[:4]!=b"MSCF" or len(contents)!=rec["cab_length"]:raise RuntimeError("Unexpected Python cabinet")
    cab.write_bytes(contents);embedded=downloads/"embedded";embedded.mkdir()
    subprocess.run(["expand.exe","-F:*",str(cab),str(embedded)],check=True)
    for payload,name in [("a1","core"),("a3","exe"),("a7","lib"),("a13","tcltk")]:
        msi=downloads/(name+".msi");shutil.copyfile(embedded/payload,msi);verify_signature(msi,rec["signer"])
        log=downloads/(name+".log")
        subprocess.run(f'msiexec.exe /a "{msi}" /qn TARGETDIR="{python}" /l*v "{log}"',check=True)
    verify_signature(python/"python.exe",rec["signer"])
    prefix="node-v"+records["node"]["version"]+"-win-x64/"
    with zipfile.ZipFile(files["node"]) as archive:
        for name in ("node.exe","LICENSE","README.md"):
            (node/name).write_bytes(archive.read(prefix+name))
    verify_signature(node/"node.exe",records["node"]["signer"])
    modules=node/"node_modules"
    for key,name in [("playwright","playwright-core"),("resvg","@resvg/resvg-js"),("resvg-native","@resvg/resvg-js-win32-x64-msvc")]:
        unpack_tgz(files[key],modules/name)
    shutil.copyfile(modules/"@resvg/resvg-js/LICENSE",modules/"@resvg/resvg-js-win32-x64-msvc/LICENSE")
    site=python/"Lib/site-packages";site.mkdir(exist_ok=True)
    with zipfile.ZipFile(files["pillow"]) as archive:
        for item in archive.infolist():
            if item.is_dir():continue
            target=safe_target(site,item.filename);target.parent.mkdir(parents=True,exist_ok=True)
            with archive.open(item) as source,target.open("wb") as output:shutil.copyfileobj(source,output)
    # MSI files generated by administrative extraction are not part of the runtime package.
    for item in python.glob("*.msi"):item.unlink()
    shutil.copyfile(LOCK,runtime/"DEPENDENCY-LOCK.json")
    (runtime/"THIRD-PARTY-NOTICES.txt").write_text(
      "Official pinned dependencies verified using the hashes in DEPENDENCY-LOCK.json. Python and Node Authenticode verified.\n"
      "Python/Tcl: python/LICENSE.txt and python/tcl/tk8.6/license.terms\n"
      "Node: node/LICENSE\nPlaywright: node/node_modules/playwright-core/LICENSE, NOTICE, ThirdPartyNotices.txt\n"
      "Pillow: python/Lib/site-packages/pillow-13.0.0.dist-info/licenses/LICENSE\n"
      "resvg-js: MPL-2.0 LICENSE in both resvg directories; corresponding source URL in lock file.\n"
      "No npm hooks executed and no user profiles or database files included.\n",encoding="utf8")
    subprocess.run([str(python/"python.exe"),"-B","-c","import ssl,sqlite3,tkinter,PIL;print('Python dependencies OK',PIL.__version__)"],check=True)
    subprocess.run([str(node/"node.exe"),"-e","const a=require(process.argv[1]);const {Resvg}=require(process.argv[2]);console.log(typeof a.chromium.launch,typeof Resvg)",str(modules/"playwright-core"),str(modules/"@resvg/resvg-js")],check=True)
if __name__=="__main__":main()


