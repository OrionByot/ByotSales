"""Carpeta de originales accesible desde la carpeta del programa."""
from pathlib import Path
import hashlib,shutil
import json,zipfile
from datetime import date

def raw_reports_folder(root):
    root=Path(root);folder=root/'reportes crudos';folder.mkdir(exist_ok=True)
    seen={hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.iterdir() if p.is_file() and p.suffix.lower() in ('.zip','.xls','.xlsx','.csv')}
    for previous in (root/'datos'/'descargas',root/'datos'/'originales'):
        if not previous.exists():continue
        for file in previous.iterdir():
            if not file.is_file() or file.name.startswith('diagnostico_'):continue
            if file.name.endswith('.periodo.json'):
                target=folder/file.name
                if not target.exists():shutil.copy2(file,target)
                continue
            if file.suffix.lower() not in ('.zip','.xls','.xlsx','.csv'):continue
            digest=hashlib.sha256(file.read_bytes()).hexdigest()
            if digest in seen:continue
            target=folder/file.name
            if target.exists():target=folder/(file.stem+'_'+digest[:10]+file.suffix)
            shutil.copy2(file,target);seen.add(digest)
    return folder

def store_daily_zip(root,source,day,base_day=''):
    day=date.fromisoformat(day).isoformat()
    if base_day:base_day=date.fromisoformat(base_day).isoformat()
    source=Path(source)
    if source.suffix.lower()!='.zip' or not zipfile.is_zipfile(source):raise ValueError('Selecciona un ZIP válido descargado de Oechsle.')
    folder=raw_reports_folder(root);name=source.name if source.name.startswith(day+'_') else day+'_'+source.name
    target=folder/name;digest=hashlib.sha256(source.read_bytes()).hexdigest()
    if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest()!=digest:target=folder/(target.stem+'_'+digest[:10]+target.suffix)
    if source.resolve()!=target.resolve() and not target.exists():shutil.copy2(source,target)
    return target

def write_manual_period(file,day,base_day=''):
    sidecar=Path(str(file)+'.periodo.json')
    if not sidecar.exists():sidecar.write_text(json.dumps({'inicio':day,'fin':day,'base_inicio':base_day or None,'base_fin':base_day or None,'fuente':'Carga manual; fechas indicadas por el usuario','tipo':'Diario','conciliado_con_portal':False},ensure_ascii=False,indent=2),encoding='utf-8')
