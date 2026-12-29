import json
from pathlib import Path

PALETTES={
 'Claro':dict(bg='#d4d2cb',card='#e4e1d9',ink='#253448',muted='#4d5968',navy='#18324a',accent='#245f95',line='#a8afb5',red='#a02e3c',yellow='#805600',green='#1c6e4e',selected='#c4d1dd'),
 'Oscuro':dict(bg='#111827',card='#1c2738',ink='#e9eff8',muted='#a6b5c9',navy='#edf4ff',accent='#79b4ff',line='#3c4c63',red='#ff7b83',yellow='#f5c75e',green='#57ce93',selected='#34577f'),
 'Azul':dict(bg='#d5e2eb',card='#e4edf3',ink='#16374d',muted='#46657b',navy='#073e67',accent='#24658c',line='#a8bfce',red='#a02e3c',yellow='#805600',green='#1c6e4e',selected='#bed3e3'),
}

VISION_MODES=('Estándar','Protanopía','Deuteranopía','Tritanopía','Monocromático')

def _preferences(root):
 try:
  data=json.loads((Path(root)/'datos'/'preferencias.json').read_text(encoding='utf-8'))
  return data if isinstance(data,dict) else {}
 except (OSError,ValueError,TypeError):return {}

def _save(root,key,value):
 data=_preferences(root);data[key]=value
 file=Path(root)/'datos'/'preferencias.json';file.parent.mkdir(parents=True,exist_ok=True)
 file.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')

def load_vision(root):
 value=_preferences(root).get('vision','Estándar')
 return value if value in VISION_MODES else 'Estándar'

def save_vision(root,name):
 if name not in VISION_MODES:raise ValueError('Adaptación visual desconocida')
 _save(root,'vision',name)

def palette_for(theme,vision='Estándar'):
 if theme not in PALETTES:raise ValueError('Tema desconocido')
 if vision not in VISION_MODES:raise ValueError('Adaptación visual desconocida')
 p=dict(PALETTES[theme]);dark=theme=='Oscuro'
 # These are display palettes, not a simulation of how someone sees or a treatment.
 light={
  'Protanopía':('#9c3d10','#735500','#28518c','#673a9b','#9c4a00'),
  'Deuteranopía':('#963600','#765900','#006963','#235b9c','#9c4a00'),
  'Tritanopía':('#98233f','#895100','#00645d','#983658','#006963'),
 }
 night={
  'Protanopía':('#ffb173','#e6cc79','#a8c5ff','#d7b4ff','#ffc083'),
  'Deuteranopía':('#ffb173','#e6cc79','#83dcd1','#8ac7ff','#ffc083'),
  'Tritanopía':('#ffa6be','#f4c49a','#83d9cf','#ffb0d1','#8de2d6'),
 }
 if vision in light:
  for key,value in zip(('red','yellow','green','accent','base'),(night if dark else light)[vision]):p[key]=value
 elif vision=='Monocromático':
  p.update(dict(bg='#181818',card='#282828',ink='#eeeeee',muted='#b8b8b8',navy='#eeeeee',line='#555555',selected='#454545') if dark else dict(bg='#d2d2d2',card='#e1e1e1',ink='#2c2c2c',muted='#555555',navy='#242424',line='#a3a3a3',selected='#c7c7c7'))
  for key in ('red','yellow','green','accent'):p[key]='#e0e0e0' if dark else '#363636'
  p['base']='#b1b1b1' if dark else '#666666'
 else:p['base']='#b1bed0' if dark else '#626877'
 p['bar_secondary']=p['base']
 if vision=='Monocromático':p['series']=[p['accent']]*8
 else:p['series']=[p['accent'],p['base'],p['green'],p['red'],p['yellow'],p['ink'],p['muted'],p['navy']]
 return p

def load_theme(root):
 name=_preferences(root).get('tema','Claro')
 return name if isinstance(name,str) and name in PALETTES else 'Claro'

def save_theme(root,name):
 if name not in PALETTES:raise ValueError('Tema desconocido')
 _save(root,'tema',name)
