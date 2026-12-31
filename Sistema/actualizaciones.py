"""ByotSales release discovery and guarded update preparation (Windows)."""
from __future__ import annotations

import hashlib
import json
import os
import platform
import queue
import re
import ssl
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from tkinter import messagebox

REPO = "OrionByot/ByotSales"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
INSTALL_ROOT = Path(__file__).resolve().parent.parent
VERSION = "2.11.3"
DENIED_VERSIONS = {(2, 10, 1)}
# This is intentionally empty until the publisher's certificate is independently
# verified. Never populate from a downloaded manifest or user-editable settings.
TRUSTED_SIGNER_CERT_SHA256 = frozenset()
MANIFEST_NAME = "manifest.json"
INSTALLER_NAME = "ByotSales-Setup-x64-Offline.exe"
MAX_METADATA = 512 * 1024
MAX_INSTALLER = 512 * 1024 * 1024
CHECK_TIMEOUT = 8
DOWNLOAD_TIMEOUT = 15
DOWNLOAD_DEADLINE = 300
RECHECK_SECONDS = 60
REDIRECT_HOSTS = frozenset({
    "github.com", "release-assets.githubusercontent.com",
    "objects.githubusercontent.com",
})


class UpdateError(Exception):
    pass


@dataclass(frozen=True)
class Asset:
    name: str
    url: str
    size: int


@dataclass(frozen=True)
class Release:
    version: tuple
    tag: str
    notes: str
    manifest: Asset | None
    installer: Asset | None


def version_tuple(value):
    if not isinstance(value, str):
        raise UpdateError("Versión no válida.")
    match = re.fullmatch(r"v?(0|[1-9]\d{0,5})\.(0|[1-9]\d{0,5})\.(0|[1-9]\d{0,5})", value.strip())
    if not match:
        raise UpdateError("Versión estable no válida.")
    return tuple(map(int, match.groups()))


def current_version(root=INSTALL_ROOT):
    try:
        marker = (root / ".rtmoda-version").read_text(encoding="utf-8-sig").strip()
        return max(version_tuple(marker), version_tuple(VERSION))
    except (OSError, UnicodeError, UpdateError):
        return version_tuple(VERSION)


def display_version(version):
    return ".".join(map(str, version))


def _asset(raw, tag, name, cap):
    if not isinstance(raw, list):
        return None
    rows = [r for r in raw if isinstance(r, dict) and r.get("name") == name]
    if len(rows) != 1:
        return None
    row = rows[0]
    expected = f"https://github.com/{REPO}/releases/download/{tag}/{name}"
    size = row.get("size")
    if row.get("browser_download_url") != expected or type(size) is not int or not 0 < size <= cap:
        return None
    if row.get("state") != "uploaded":
        return None
    return Asset(name, expected, size)


def parse_release(raw, installed):
    if not isinstance(raw, dict) or raw.get("draft") is not False or raw.get("prerelease") is not False:
        return None
    tag = raw.get("tag_name")
    if not isinstance(tag, str) or not re.fullmatch(r"v\d{1,6}\.\d{1,6}\.\d{1,6}", tag):
        return None
    version = version_tuple(tag)
    if version in DENIED_VERSIONS or version <= installed or version <= version_tuple(VERSION):
        return None
    if raw.get("html_url") != f"https://github.com/{REPO}/releases/tag/{tag}":
        raise UpdateError("La página de versión no pertenece al repositorio oficial.")
    notes = raw.get("body") or ""
    if not isinstance(notes, str):
        notes = ""
    notes = "".join(c for c in notes if c in "\r\n\t" or 32 <= ord(c) < 127 or ord(c) >= 160)
    return Release(version, tag, notes[:1800], _asset(raw.get("assets"), tag, MANIFEST_NAME, MAX_METADATA),
                   _asset(raw.get("assets"), tag, INSTALLER_NAME, MAX_INSTALLER))


class RestrictedRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, hosts):
        self.hosts = hosts

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urllib.parse.urlsplit(newurl)
        if (parsed.scheme != "https" or parsed.hostname not in self.hosts
                or parsed.username or parsed.password or parsed.port not in (None, 443)):
            raise UpdateError("Redirección de descarga no autorizada.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open(url, *, asset=False):
    # No authentication tokens, cookies, account details, or report data.
    opener = urllib.request.build_opener(RestrictedRedirect(REDIRECT_HOSTS if asset else frozenset()),
                                        urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    request = urllib.request.Request(url, headers={"User-Agent": "ByotSales-Updater",
                                                   "Accept": "application/octet-stream" if asset else "application/vnd.github+json"})
    return opener.open(request, timeout=DOWNLOAD_TIMEOUT if asset else CHECK_TIMEOUT)


def _bounded_read(response, cap, deadline):
    result = bytearray()
    while True:
        if time.monotonic() > deadline:
            raise UpdateError("Tiempo máximo de descarga superado.")
        chunk = response.read(min(65536, cap + 1 - len(result)))
        if not chunk:
            return bytes(result)
        result.extend(chunk)
        if len(result) > cap:
            raise UpdateError("Tamaño de respuesta no permitido.")


def check_release(installed, transport=_open):
    try:
        with transport(API) as response:
            if response.status != 200:
                raise UpdateError("Respuesta de GitHub no disponible.")
            data = _bounded_read(response, MAX_METADATA, time.monotonic() + CHECK_TIMEOUT)
        return parse_release(json.loads(data), installed)
    except urllib.error.HTTPError as error:
        if error.code == 404:  # No published stable release yet.
            return None
        raise UpdateError("GitHub no está disponible temporalmente.") from error
    except (OSError, ValueError, ssl.SSLError) as error:
        raise UpdateError("No fue posible consultar GitHub. Comprueba la conexión.") from error


def installation_enabled(root=INSTALL_ROOT):
    # Source-only pilots and builds with no independently trusted certificate are
    # always preview-only, so they cannot retrieve even the installer manifest.
    return bool(not os.environ.get("BYOTSALES_PILOT") and TRUSTED_SIGNER_CERT_SHA256
                and platform.system() == "Windows" and platform.machine().lower() in {"amd64", "x86_64"}
                and (root / ".rtmoda-version").is_file() and (root / "ByotSales.exe").is_file())


def verify_manifest(data, release):
    try:
        doc = json.loads(data)
        expected = doc["artifacts"][INSTALLER_NAME]
        if (doc["version"] != display_version(release.version) or doc["platform"] != "windows-x64"
                or doc["status"] != "signed" or not re.fullmatch(r"[0-9a-f]{40}", doc["source_commit"])
                or expected["bytes"] != release.installer.size or type(expected["bytes"]) is not int
                or not re.fullmatch(r"[0-9a-fA-F]{64}", expected["sha256"])):
            raise ValueError()
        return expected["sha256"].lower()
    except (KeyError, ValueError, TypeError, AttributeError) as error:
        raise UpdateError("El manifiesto de artefactos firmados de la publicación no es válido.") from error


def _sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for data in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(data)
    return digest.hexdigest()


def verify_signature(path, version, pins=TRUSTED_SIGNER_CERT_SHA256, runner=subprocess.run):
    if not pins:
        raise UpdateError("No hay identidad de firma de confianza configurada.")
    # Use the system executable, a fixed non-interpolated script and an environment
    # variable to avoid PowerShell argument injection through a local filename.
    powershell = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    script = ("$s=Get-AuthenticodeSignature -LiteralPath $env:BYOT_UPDATE_PATH;"
              "if ($s.Status -ne 'Valid' -or !$s.SignerCertificate) {exit 1};"
              "$h=[Security.Cryptography.SHA256]::Create();"
              "$f=([BitConverter]::ToString($h.ComputeHash($s.SignerCertificate.RawData))).Replace('-','').ToLowerInvariant();"
              "$v=(Get-Item -LiteralPath $env:BYOT_UPDATE_PATH).VersionInfo;"
              "Write-Output ($f+'|'+$v.ProductName+'|'+$v.FileMajorPart+'.'+$v.FileMinorPart+'.'+$v.FileBuildPart+'.'+$v.FilePrivatePart)")
    try:
        result = runner([str(powershell), "-NoProfile", "-NonInteractive", "-Command", script],
                        env={**os.environ, "BYOT_UPDATE_PATH": str(path)}, capture_output=True,
                        text=True, timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError) as error:
        raise UpdateError("No fue posible verificar la firma del instalador.") from error
    parts = result.stdout.strip().split("|")
    if (result.returncode or len(parts) != 3 or not re.fullmatch(r"[0-9a-f]{64}", parts[0])
            or parts[0] not in pins):
        raise UpdateError("La firma no pertenece a un editor de confianza.")
    if parts[1] != "ByotSales" or parts[2] != display_version(version) + ".0":
        raise UpdateError("La identidad y versión firmada del ejecutable no coinciden con la publicación.")


def prepare(release, destination, *, confirmed=False, transport=_open, signer=verify_signature, enabled=installation_enabled):
    if not confirmed or not enabled():
        raise UpdateError("Descarga de actualización no autorizada o firma aún no configurada.")
    if (release.version in DENIED_VERSIONS or release.version <= current_version()
            or release.tag != f"v{display_version(release.version)}"
            or release.manifest is None or release.installer is None):
        raise UpdateError("No hay un instalador estable y verificable.")
    # Recheck the trusted official URLs at the download boundary.
    for item, name, cap in ((release.manifest, MANIFEST_NAME, MAX_METADATA), (release.installer, INSTALLER_NAME, MAX_INSTALLER)):
        if (item.name != name or item.url != f"https://github.com/{REPO}/releases/download/{release.tag}/{name}"
                or type(item.size) is not int or not 0 < item.size <= cap):
            raise UpdateError("Archivo de actualización no autorizado.")
    with transport(release.manifest.url, asset=True) as response:
        if response.status != 200:
            raise UpdateError("El manifiesto no está disponible.")
        raw = _bounded_read(response, release.manifest.size, time.monotonic() + CHECK_TIMEOUT)
    if len(raw) != release.manifest.size:
        raise UpdateError("El manifiesto está incompleto.")
    expected = verify_manifest(raw, release)
    path = destination / INSTALLER_NAME
    try:
        deadline = time.monotonic() + DOWNLOAD_DEADLINE
        size = 0
        with transport(release.installer.url, asset=True) as response, path.open("xb") as output:
            if response.status != 200:
                raise UpdateError("El instalador no está disponible.")
            while True:
                if time.monotonic() > deadline:
                    raise UpdateError("Tiempo de descarga superado.")
                chunk = response.read(65536)
                if not chunk:
                    break
                size += len(chunk)
                if size > release.installer.size:
                    raise UpdateError("El instalador excede el tamaño aprobado.")
                output.write(chunk)
        if size != release.installer.size or _sha256(path) != expected:
            raise UpdateError("La suma SHA-256 del instalador no coincide.")
        signer(path, release.version)
        return path, expected
    except Exception:
        path.unlink(missing_ok=True)
        raise


def notice_preferences_path():
    from modulos_rtmoda import INSTALL
    return INSTALL / 'actualizaciones-preferencias.json'


def ignored_release(path=None):
    try:
        path=Path(path or notice_preferences_path())
        value=json.loads(path.read_text(encoding='utf-8')).get('ignorar_version','')
        return value if isinstance(value,str) and re.fullmatch(r'v\d+\.\d+\.\d+',value) else ''
    except (OSError,ValueError,AttributeError,TypeError):
        return ''


def save_ignored_release(tag,path=None):
    if tag and not re.fullmatch(r'v\d+\.\d+\.\d+',tag):raise ValueError('Versión no válida')
    path=Path(path or notice_preferences_path());path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps({'ignorar_version':tag}),encoding='utf-8');os.replace(tmp,path)


def should_offer_notice(release,manual=False,path=None):
    return release is not None and (manual or release.tag!=ignored_release(path))


def release_dialog(root,release,automatic):
    import tkinter as tk
    from tkinter import ttk
    from ventana_area import fit_window
    w=tk.Toplevel(root);w.withdraw();w.title('Actualización disponible');w.resizable(True,True)
    if root.winfo_viewable():w.transient(root)
    result=[False];skip=tk.BooleanVar(value=ignored_release()==release.tag)
    body=ttk.Frame(w,padding=16);body.pack(fill='both',expand=True)
    ttk.Label(body,text='Nueva versión '+release.tag,font=('Segoe UI',16,'bold')).pack(anchor='w')
    ttk.Label(body,text='Puedes continuar usando tu versión actual.',wraplength=470).pack(anchor='w',pady=(4,8))
    notes=ttk.Frame(body);notes.pack(fill='both',expand=True)
    scroll=ttk.Scrollbar(notes);scroll.pack(side='right',fill='y')
    content=tk.Text(notes,height=8,wrap='word',font=('Segoe UI',10),yscrollcommand=scroll.set)
    content.pack(fill='both',expand=True);scroll.configure(command=content.yview)
    content.insert('1.0',release.notes or 'Sin notas de versión.');content.configure(state='disabled')
    if not automatic:
        ttk.Label(body,text='Consulta los archivos oficiales en GitHub. La instalación automática requiere una firma verificada.',wraplength=470).pack(anchor='w',pady=8)
    ttk.Checkbutton(body,text='No volver a mostrar esta versión al iniciar',variable=skip).pack(anchor='w',pady=6)
    def finish(proceed=False):
        try:
            if skip.get():save_ignored_release(release.tag)
            elif ignored_release()==release.tag:save_ignored_release('')
        except OSError as e:messagebox.showerror('Preferencias','No se pudo guardar la preferencia: '+str(e),parent=w);return
        result[0]=proceed;w.destroy()
    buttons=ttk.Frame(body);buttons.pack(fill='x',pady=(6,0))
    ttk.Button(buttons,text='Más tarde',command=finish).pack(side='right')
    ttk.Button(buttons,text='Descargar y verificar' if automatic else 'Abrir descarga oficial',command=lambda:finish(True)).pack(side='right',padx=8)
    w.protocol('WM_DELETE_WINDOW',finish);w.bind('<Escape>',lambda e:finish())
    fit_window(w,root,560,430,(400,300));w.deiconify();w.grab_set();root.wait_window(w)
    return result[0]


class Updater:
    def __init__(self, owner, menu):
        self.owner = owner
        self.root = owner.root
        self.queue = queue.Queue()
        self.last_check = -RECHECK_SECONDS
        self.last_result = None
        self.last_ok = False
        self.busy = False
        self.running = True
        self.started = False
        self.start_job = None
        self.poll_job = None
        menu.add_command(label="Buscar actualizaciones…", command=lambda: self.check(True))
        self.restart_jobs()
        if hasattr(self.root,'bind'):self.root.bind('<Destroy>',self._destroyed,add='+')

    def _destroyed(self,event):
        if event.widget is self.root:self.stop()

    def stop(self):
        self.running=False
        for job in (self.start_job,self.poll_job):
            if job is not None:
                try:self.root.after_cancel(job)
                except Exception:pass
        self.start_job=self.poll_job=None
        # Release a worker waiting for the GUI to process a prepared installer.
        while not self.queue.empty():
            try:kind,value,_=self.queue.get_nowait()
            except queue.Empty:break
            if kind=='prepared':value[3].set()

    def schedule_poll(self):
        if self.running and self.busy and self.poll_job is None:
            self.poll_job=self.root.after(150,self.poll)

    def restart_jobs(self):
        # Switching brands may cancel the root's Tk callbacks. Re-arm the updater
        # once, keeping in-flight state/queue and avoiding repeated network checks.
        for job in (self.start_job, self.poll_job):
            if job is not None:
                try:
                    self.root.after_cancel(job)
                except Exception:
                    pass
        self.start_job = None if self.started else self.root.after(2500, self.startup)
        self.poll_job = None
        self.schedule_poll()

    def startup(self):
        self.start_job = None
        self.started = True
        self.check(False)

    def check(self, manual):
        if not self.running:return
        if self.busy:
            if manual:messagebox.showinfo("Actualizaciones", "Consulta en curso. Espera unos segundos.", parent=self.root)
            return
        if time.monotonic()-self.last_check<RECHECK_SECONDS:
            if manual:
                if self.last_ok:self.present(self.last_result,True)
                else:messagebox.showinfo("Actualizaciones","La consulta reciente no pudo completarse. Intenta en un minuto.",parent=self.root)
            return
        self.busy = True
        self.last_check = time.monotonic()

        def work():
            try:
                self.queue.put(("checked", check_release(current_version()), manual))
            except Exception as error:
                self.queue.put(("error", error, manual))
        threading.Thread(target=work, daemon=True).start()
        self.schedule_poll()

    def poll(self):
        self.poll_job = None
        try:
            kind, value, manual = self.queue.get_nowait()
        except queue.Empty:
            pass
        else:
            self.busy = False
            if kind == "checked":
                self.last_result=value;self.last_ok=True
                self.present(value, manual)
            elif kind == "prepared":
                self.launch(value)
            elif kind == "error":
                self.last_ok=False
                if manual:messagebox.showinfo("Actualizaciones", str(value) if isinstance(value, UpdateError)
                                    else "Error al consultar o verificar la actualización.", parent=self.root)
        self.schedule_poll()

    def present(self, release, manual):
        if release is None:
            if manual:
                messagebox.showinfo("Actualizaciones", "No hay una versión estable más reciente.", parent=self.root)
            return
        if not should_offer_notice(release,manual):return
        automatic=bool(installation_enabled() and release.manifest and release.installer)
        if not release_dialog(self.root,release,automatic):return
        if not automatic:
            import webbrowser
            webbrowser.open(f"https://github.com/{REPO}/releases/tag/{release.tag}")
            return
        self.busy = True

        def work():
            try:
                with tempfile.TemporaryDirectory(prefix="byotsales-update-") as folder:
                    # Keep the folder alive until the GUI thread has processed it.
                    path, digest = prepare(release, Path(folder), confirmed=True)
                    done = threading.Event()
                    self.queue.put(("prepared", (path, digest, release.version, done), True))
                    while not done.wait(.25):
                        if not self.running and not getattr(self,'installer_running',False):break
            except Exception as error:
                self.queue.put(("error", error, True))
        threading.Thread(target=work, daemon=True).start()
        self.schedule_poll()

    def launch(self, prepared):
        path, digest, version, done = prepared
        try:
            if not installation_enabled():
                raise UpdateError("La instalación de actualizaciones sigue deshabilitada.")
            if self.owner.connection_busy() or not self.owner.close_idle_collector():
                raise UpdateError("Termina primero la consulta de reportes.")
            if not messagebox.askyesno("Actualizaciones", "Instalador verificado. ¿Cerrar ByotSales y abrir el instalador oficial?", parent=self.root):
                return
            if self.owner.connection_busy() or not self.owner.close_idle_collector():
                raise UpdateError("Termina primero la consulta de reportes.")
            if _sha256(path) != digest:
                raise UpdateError("La suma del instalador cambió.")
            verify_signature(path, version)
            # The installer has its own UI and process guard; never force-close a
            # busy application or invoke an unattended installation.
            proc = subprocess.Popen([str(path)], cwd=str(path.parent))
            self.installer_running=True
            self.running = False
            self.root.destroy()
            # Keep the verified installer available while it is running; Windows
            # process locking prevents deleting the executable prematurely.
            threading.Thread(target=lambda: (proc.wait(), done.set()), daemon=False).start()
        except Exception as error:
            messagebox.showerror("Actualizaciones", str(error), parent=self.root)
        finally:
            if self.running:
                done.set()


def install(owner, menu):
    """Attach once per Tk root, without any synchronous network call."""
    previous = getattr(owner.root, "_byotsales_updater", None)
    if previous is not None:
        previous.owner = owner
        previous.restart_jobs()
        menu.add_command(label="Buscar actualizaciones…", command=lambda: previous.check(True))
        return previous
    updater = Updater(owner, menu)
    owner.root._byotsales_updater = updater
    return updater
