import {dateParts} from './calendario.mjs';
export function requestedDays(request){
  let days=request.dias;
  if(!days){
    dateParts(request.desde);dateParts(request.hasta);
    const from=new Date(request.desde+'T12:00:00Z'),end=new Date(request.hasta+'T12:00:00Z');
    if(from>end||end-from>365*86400000)throw Error('Elige un intervalo de hasta 366 días.');
    days=[];for(let d=from;d<=end;d=new Date(+d+86400000))days.push(d.toISOString().slice(0,10));
  }
  const limit=request.comparar_periodos===true?732:366;
  if(!Array.isArray(days)||!days.length||days.length>limit||new Set(days).size!==days.length)throw Error(`Lista de días inválida; máximo ${limit} días distintos.`);
  for(const day of days)dateParts(day);
  return [...days].sort();
}

export function requestedTasks(request){
  if(request.comparacion){
    if(request.dias?.length||request.periodos?.length)throw Error('La comparación libre se consulta por separado.');
    const r=request.comparacion;
    for(const key of ['inicio','fin','base_inicio','base_fin'])dateParts(r[key]);
    for(const [a,b] of [[r.inicio,r.fin],[r.base_inicio,r.base_fin]]){
      if(a>b||new Date(b+'T12:00:00Z')-new Date(a+'T12:00:00Z')>365*86400000)throw Error('Cada periodo puede abarcar hasta 366 días.');
    }
    return [{inicio:r.inicio,fin:r.fin,base_inicio:r.base_inicio,base_fin:r.base_fin,tipo:'Comparacion'}];
  }
  const periods=request.periodos||[];
  const free=request.comparar_periodos===true;
  if(!Array.isArray(periods)||periods.length>(free?26:13))throw Error('Demasiados intervalos mensuales por actualización.');
  const occupied=new Set();
  const tasks=periods.map(r=>{
    dateParts(r.inicio);dateParts(r.fin);
    if(r.inicio>=r.fin||r.inicio.slice(0,7)!==r.fin.slice(0,7))throw Error('El resumen debe estar dentro de un mismo mes.');
    for(let d=new Date(r.inicio+'T12:00:00Z');d<=new Date(r.fin+'T12:00:00Z');d=new Date(+d+86400000)){
      const day=d.toISOString().slice(0,10);if(occupied.has(day)&&!free)throw Error('Resúmenes mensuales superpuestos.');occupied.add(day);
    }
    return {inicio:r.inicio,fin:r.fin,tipo:'Mensual'};
  });
  const days=Array.isArray(request.dias)&&request.dias.length===0&&tasks.length?[]:requestedDays(request);
  if(new Set([...occupied,...days]).size>(free?732:366))throw Error('El periodo solicitado supera el máximo de días por actualización.');
  return [...tasks,...days.map(day=>({inicio:day,fin:day,tipo:'Diario',verificando:(request.verificar||[]).includes(day)}))];
}
