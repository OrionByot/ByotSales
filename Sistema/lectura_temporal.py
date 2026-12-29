"""Reutiliza selecciones y conciliaciones únicamente dentro de una lectura."""
from contextlib import contextmanager
from contextvars import ContextVar

_current=ContextVar('rt_lectura_actual',default=None)

@contextmanager
def read_pass(db):
    token=_current.set((db,{}))
    try:yield
    finally:_current.reset(token)

def memo(db,key,compute):
    active=_current.get()
    if active is None or active[0] is not db:return compute()
    cache=active[1]
    if key not in cache:cache[key]=compute()
    return cache[key]
