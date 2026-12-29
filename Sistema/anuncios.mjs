// Solo cierra ventanas informativas tituladas Anuncios; no acepta otros diálogos.
export async function closeAnnouncements(page,options={}){
  const max=options.max??12,quietMs=options.quietMs??2000,timeoutMs=options.timeoutMs??45000;
  const now=options.now??Date.now;
  const pause=options.pause??(ms=>new Promise(resolve=>setTimeout(resolve,ms)));
  const start=now();let quietStart=null,closed=0;
  while(now()-start<timeoutMs){
    const windows=page.locator('.v-window, [role="dialog"]').filter({visible:true}).filter({has:page.getByText('Anuncios',{exact:true})});
    if(await windows.count()===0){
      if(quietStart===null)quietStart=now();
      if(now()-quietStart>=quietMs)return closed;
      await pause(250);continue;
    }
    quietStart=null;
    if(closed>=max)throw Error(`Se alcanzó el límite de ${max} anuncios. Se conservan los datos guardados.`);
    const window=windows.last();
    const candidates=[window.getByRole('button',{name:/^(cerrar|close|x|×)$/i}),window.locator('.v-window-closebox'),window.locator('[aria-label="Cerrar"], [aria-label="Close"], [title="Cerrar"], [title="Close"]')];
    let close=null;
    for(const candidate of candidates){const visible=candidate.filter({visible:true});if(await visible.count()){close=visible.last();break;}}
    if(!close||!await close.isEnabled())throw Error('Oechsle mostró un anuncio sin cierre disponible. No se aceptó ningún otro diálogo.');
    await close.click({timeout:5000});closed++;options.onClose?.(closed);
    await pause(350);
  }
  throw Error('Los anuncios no terminaron dentro del tiempo previsto. Se conservan los datos anteriores.');
}

// A company identifier comes from the authenticated portal, never from source code.
import {createHash} from 'node:crypto';
const normalize=value=>String(value||'').normalize('NFKD').replace(/[\u0300-\u036f]/g,'').replace(/\s+/g,' ').trim().toUpperCase();
export function parseSupplier(value){
  const match=String(value||'').trim().match(/^([^\[\]\r\n]{2,160})\s*\[(\d{4,18})\]$/);
  if(!match)return null;
  const company=normalize(match[1]),code=match[2];
  return {company,code,fingerprint:createHash('sha256').update(company+'|'+code).digest('hex')};
}
export function resolveSupplier(values,headers=[],expected=''){
  const all=new Map();
  for(const value of values){const supplier=parseSupplier(value);if(supplier)all.set(supplier.fingerprint,supplier);}
  const companies=headers.map(text=>normalize(text).replace(/^EMPRESA:\s*/,'').replace(/\s*\[\d{4,18}\]$/,'')).filter(Boolean);
  let candidates=[...all.values()];
  if(companies.length)candidates=candidates.filter(s=>companies.includes(s.company));
  if(expected)candidates=candidates.filter(s=>s.fingerprint===expected||s.code===expected);
  if(candidates.length!==1)return null;
  return candidates[0];
}
export async function selectedSupplier(page,expected=''){
  const fields=await page.locator('input').all(),values=[];
  for(const field of fields)if(await field.isVisible())values.push((await field.inputValue()).trim());
  const headers=[];
  for(const header of await page.getByText(/^Empresa:\s*/i).filter({visible:true}).all()){
    const text=(await header.innerText()).trim();
    if(/^Empresa:\s*[^\r\n]{2,180}$/i.test(text))headers.push(text);
  }
  // Multiple company codes visible, even with one selected header, require explicit identity.
  const unique=new Set(values.map(parseSupplier).filter(Boolean).map(s=>s.fingerprint));
  if(unique.size>1&&!expected)return null;
  return resolveSupplier(values,headers,expected);
}
