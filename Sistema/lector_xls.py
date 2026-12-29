import struct as s

def read_xls(payload):
    b=payload
    if len(b)<512 or len(b)>50_000_000 or b[:8]!=bytes.fromhex('d0cf11e0a1b11ae1'):
     raise ValueError('Cabecera XLS inválida o archivo mayor de 50 MB.')
    shift=s.unpack_from('<H',b,30)[0]
    if shift not in (9,12):raise ValueError('Tamaño de sector XLS inválido.')
    sector=1<<shift
    def sec(i):
     part=b[(i+1)*sector:(i+2)*sector]
     if len(part)!=sector:raise ValueError('Sector XLS fuera del archivo.')
     return part
    fat=[]
    for i in s.unpack_from('<109I',b,76):
     if i<0xfffffffa: fat+=list(s.unpack('<%dI'%(sector//4),sec(i)))
    def chain(i):
     out=bytearray(); seen=set()
     while i<0xfffffffa:
      if i in seen or i>=len(fat):raise ValueError('Cadena de sectores XLS inválida.')
      seen.add(i);out+=sec(i);i=fat[i]
      if len(out)>50_000_000:raise ValueError('Flujo XLS demasiado grande.')
     return bytes(out)
    directory=chain(s.unpack_from('<I',b,48)[0]); stream=None
    for p in range(0,len(directory)-127,128):
     d=directory[p:p+128]; ln=s.unpack_from('<H',d,64)[0]
     name=d[:max(0,ln-2)].decode('utf-16le',errors='replace')
     if name in ('Workbook','Book'): stream=chain(s.unpack_from('<I',d,116)[0])[:s.unpack_from('<Q',d,120)[0]]
    if stream is None:raise ValueError("No se encontró el libro XLS.")
    records=[]; p=0
    while p+4<=len(stream):
     rid,ln=s.unpack_from('<HH',stream,p)
     if p+4+ln>len(stream):raise ValueError('Registro XLS truncado.')
     records.append((rid,stream[p+4:p+4+ln]));p+=4+ln
     if len(records)>4_000_000:raise ValueError('XLS con demasiados registros.')
    strings=[]
    class Chunks:
     def __init__(self,chunks): self.chunks=chunks;self.i=0;self.p=0
     def read(self,n):
      out=b''
      while n:
       while self.i<len(self.chunks) and self.p==len(self.chunks[self.i]):self.i+=1;self.p=0
       if self.i>=len(self.chunks):raise ValueError('Cadena de texto XLS truncada.')
       take=min(n,len(self.chunks[self.i])-self.p)
       out+=self.chunks[self.i][self.p:self.p+take];self.p+=take;n-=take
      return out
     def chars(self,n,wide):
      out=''
      while n:
       if self.i>=len(self.chunks):raise ValueError('Cadena de texto XLS truncada.')
       if self.p==len(self.chunks[self.i]):
        self.i+=1;self.p=0;wide=bool(self.read(1)[0]&1)
       count=min(n,(len(self.chunks[self.i])-self.p)//(2 if wide else 1))
       if not count:raise ValueError('Split unicode code unit')
       out+=self.read(count*(2 if wide else 1)).decode('utf-16le' if wide else 'latin1',errors='replace');n-=count
      return out
    for i,(rid,d) in enumerate(records):
     if rid!=0xfc:continue
     chunks=[d];j=i+1
     while j<len(records) and records[j][0]==0x3c:chunks.append(records[j][1]);j+=1
     reader=Chunks(chunks);total,unique=s.unpack('<II',reader.read(8))
     if unique>4_000_000:raise ValueError("Demasiadas cadenas de texto XLS.")
     for _ in range(unique):
      ln,flags=s.unpack('<HB',reader.read(3));rich=s.unpack('<H',reader.read(2))[0] if flags&8 else 0;ext=s.unpack('<I',reader.read(4))[0] if flags&4 else 0
      strings.append(reader.chars(ln,bool(flags&1)));reader.read(rich*4+ext)
    def rk(raw):
     value=(s.unpack('<i',s.pack('<I',raw))[0]>>2) if raw&2 else s.unpack('<d',s.pack('<II',0,raw&0xfffffffc))[0]
     return value/100 if raw&1 else value
    cells={}
    for rid,d in records:
     if rid==0xfd:
      row,col,xf,idx=s.unpack('<HHHI',d);cells[row,col]=strings[idx]
     elif rid==0x203:
      row,col,xf,v=s.unpack('<HHHd',d);cells[row,col]=v
     elif rid==0x27e:
      row,col,xf,raw=s.unpack('<HHHI',d);cells[row,col]=rk(raw)
     elif rid==0xbd:
      row,col=s.unpack_from('<HH',d)
      for off in range(4,len(d)-2,6):cells[row,col+(off-4)//6]=rk(s.unpack_from('<I',d,off+2)[0])
    if not cells: raise ValueError('El XLS no contiene celdas legibles.')
    width=max(c for r,c in cells)+1
    height=max(r for r,c in cells)+1
    if width>256 or height*width>4_000_000:
     raise ValueError('XLS supera 256 columnas o 4 millones de celdas.')
    data=[[cells.get((row,col),None) for col in range(width)] for row in range(height)]
    return data
