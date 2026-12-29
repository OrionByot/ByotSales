from pathlib import Path
import shutil

def node_runtime(root):
    portable=Path(root)/'runtime'/'node'/'node.exe'
    if portable.exists():return portable
    found=shutil.which('node')
    if found:return Path(found)
    raise RuntimeError('Instala Node.js o las dependencias oficiales de ByotSales.')
