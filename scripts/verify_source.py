"""Verify the exact committed public source files and neutral seed data."""
import subprocess,hashlib,json
from pathlib import PurePosixPath
def git(*args):return subprocess.check_output(['git',*args])
m=json.loads(git('show','HEAD:SOURCE-MANIFEST.json'))
tracked=set(git('ls-tree','-r','--name-only','HEAD').decode('utf8').splitlines())
listed={f['path'] for f in m['files']}
assert tracked==listed|{'SOURCE-MANIFEST.json'},'Source manifest does not cover the complete public repository'
assert len(listed)==len(m['files']),'Duplicate manifest path'
for f in m['files']:
    name=f['path'];path=PurePosixPath(name)
    assert not path.is_absolute() and '..' not in path.parts
    assert path.suffix.lower() not in {'.sqlite','.db','.exe','.zip','.dll','.xlsx','.xls','.pem','.pfx','.key','.log'}
    payload=git('show','HEAD:'+name)
    assert len(payload)==f['size'] and hashlib.sha256(payload).hexdigest()==f['sha256'],name
    if path.suffix=='.py':compile(payload,name,'exec')
for name in ('Sistema/diccionario_inicial.json','Sistema/maestro_inicial.json','Sistema/maestro_tipos_catalogo.json'):
    assert all(v in ([],{}) for v in json.loads(git('show','HEAD:'+name)).values()),'Non-empty private seed'
print('Verified',len(listed),'public source files')
