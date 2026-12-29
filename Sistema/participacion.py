"""Reparto de los importes reportados; redondeo monetario a céntimos."""
from decimal import Decimal,ROUND_HALF_UP

def ingreso_por_unidad(precio, porcentaje=None):
    """Participación sobre el precio ponderado, sin redondeos intermedios."""
    if porcentaje is None:
        from app import MODULE
        porcentaje=MODULE.porcentaje if MODULE else 100
    return None if precio is None else precio*porcentaje/100

def split_cents(cents,percentage=None):
    if percentage is None:
        from app import MODULE
        percentage=MODULE.porcentaje if MODULE else 100
    rate=Decimal(str(percentage))
    if not rate.is_finite() or not 0<=rate<=100:raise ValueError('El porcentaje debe estar entre 0 y 100.')
    share=int((Decimal(cents)*rate/100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
    return share,int(cents)-share
