"""Recover missing official product fields without replacing local corrections."""
import json
from pathlib import Path

FIELDS=('descripcion','marca','estado','sku_padre','linea','estilo','temporada','fuente')

def restore_missing(db,path=None):
    path=Path(path) if path is not None else Path(__file__).with_name('maestro_inicial.json')
    if not path.exists():return 0
    products=json.loads(path.read_text(encoding='utf-8'))['productos']
    existing={r['sku']:dict(r) for r in db.execute('SELECT sku,'+','.join(FIELDS)+' FROM productos')}
    pending=[]
    for row in products:
        old=existing.get(row['sku'])
        values=[(old.get(field) if old and str(old.get(field) or '').strip() else row.get(field)) for field in FIELDS]
        if old is None or any(values[i]!=old.get(field) for i,field in enumerate(FIELDS)):
            pending.append((row['sku'],*values))
    if pending:
        with db:
            db.executemany('INSERT INTO productos(sku,'+','.join(FIELDS)+') VALUES('+','.join('?' for _ in range(len(FIELDS)+1))+') ON CONFLICT(sku) DO UPDATE SET '+','.join(field+'=excluded.'+field for field in FIELDS),pending)
    with db:
        clasificar_lineas_camisa(db)
    return len(pending)


import re

# CAMISAS se conserva como linea provisional cuando no hay una prueba consistente.
_MANGA_CAMISA = re.compile(
    r'\bCAMISAS?\s+M\s*[/.\-]?\s*([CL])\b|\bMANGAS?\s+(CORTA|LARGA)S?\b',
    re.IGNORECASE,
)
_ABREVIATURA_CAMISA = re.compile(r'^\s*(CMC|CML)\b', re.IGNORECASE)


def _tipos_manga(*textos):
    tipos = set()
    for texto in textos:
        if not texto:
            continue
        for letra, palabra in _MANGA_CAMISA.findall(texto):
            tipos.add((letra or palabra[0]).upper())
        abreviatura = _ABREVIATURA_CAMISA.match(texto)
        if abreviatura:
            tipos.add(abreviatura.group(1)[-1].upper())
    return tipos


def clasificar_lineas_camisa(db):
    """Refina solo CAMISAS; no cambia los movimientos ni adivina conflictos."""
    productos = {
        sku: _tipos_manga(descripcion, estilo)
        for sku, descripcion, estilo in db.execute(
            "SELECT sku, descripcion, estilo FROM productos WHERE UPPER(TRIM(linea))='CAMISAS'"
        )
    }
    if not productos:
        return 0
    for sku, descripcion in db.execute(
        """SELECT DISTINCT v.sku, v.descripcion FROM ventas v
           JOIN productos p ON p.sku=v.sku
           JOIN reports r ON r.id=v.report_id AND r.activo=1
           WHERE UPPER(TRIM(p.linea))='CAMISAS'"""
    ):
        productos[sku].update(_tipos_manga(descripcion))
    cambios = [
        ('CAMISA M' + next(iter(tipos)), sku)
        for sku, tipos in productos.items()
        if len(tipos) == 1
    ]
    db.executemany(
        "UPDATE productos SET linea=? WHERE sku=? AND UPPER(TRIM(linea))='CAMISAS'",
        cambios,
    )
    return len(cambios)
