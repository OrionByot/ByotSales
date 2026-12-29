// El exportador puede entregar el ZIP en la página actual o abrir otra ventana.
export function validateExportUrl(href){
  const url=new URL(href,'https://b2b.intercorpretail.pe/Oechsle/BBRe-commerce/main');
  if(url.origin!=='https://b2b.intercorpretail.pe'||url.username||url.password)throw Error('El enlace del archivo no corresponde al portal autorizado de Oechsle.');
  return url.href;
}
export function exportWindow(page,title){
  return page.locator('.v-window').filter({visible:true}).filter({has:page.locator('.v-window-header').filter({hasText:new RegExp('^'+title+'$')})});
}
export async function downloadSourceZip(page,context,notify=()=>{}){
  const format=exportWindow(page,'Formato de Descarga');
  await format.waitFor({state:'visible',timeout:10000});
  await format.getByText('Archivo Excel (xls)',{exact:true}).click();
  if(!await format.getByRole('radio',{name:'Archivo Excel (xls)',exact:true}).isChecked())throw Error('No se confirmó el formato Excel.');
  await format.getByRole('button',{name:/^seleccionar$/i}).click();
  notify('Esperando el enlace del archivo completo');
  const ready=exportWindow(page,'Descargar Archivo');
  await ready.waitFor({state:'visible',timeout:120000});
  const link=ready.getByRole('link',{name:/^ComparativoVentas\(dtofte\).*\.zip$/i});
  await link.waitFor({state:'visible',timeout:10000});
  const href=await link.getAttribute('href');
  if(!href)throw Error('El enlace de descarga no tiene una dirección verificable.');
  validateExportUrl(href);
  notify('Recibiendo el ZIP de Oechsle');
  const download=await receiveDownload(context,()=>link.click());
  return {download,ready};
}
export async function dismissDownloadedDialog(page,ready=exportWindow(page,'Descargar Archivo')){
  try{
    if(!await ready.isVisible())return;
    await ready.locator('.v-window-closebox').click({timeout:1500}).catch(()=>{});
    if(await ready.isVisible()){
      await page.keyboard.press('Escape').catch(()=>{});
      await ready.waitFor({state:'hidden',timeout:2000}).catch(()=>{});
    }
  }catch{} // Solo limpieza visual: nunca invalida un ZIP guardado.
}
export async function receiveDownload(context,trigger,{timeout=120000}={}){
  let timer,resolveDownload,rejectDownload;
  const tracked=new Set();
  const pending=new Promise((resolve,reject)=>{resolveDownload=resolve;rejectDownload=reject});
  pending.catch(()=>{});
  const received=download=>resolveDownload(download);
  const track=page=>{tracked.add(page);page.on('download',received)};
  context.on('page',track);
  for(const page of context.pages())track(page);
  timer=setTimeout(()=>rejectDownload(Error('Oechsle no entregó el ZIP en dos minutos. Vuelve a actualizar para reintentar.')),timeout);
  try{await trigger();return await pending}
  finally{clearTimeout(timer);context.off('page',track);for(const page of tracked)page.off('download',received)}
}
