// Conector en segundo plano de Oechsle. No almacena credenciales.
import path from 'node:path';
import fs from 'node:fs/promises';
import readline from 'node:readline';
import {closeAnnouncements,selectedSupplier} from './anuncios.mjs';
import {setReportRange} from './calendario.mjs';
import {readPortalTotals} from './totales.mjs';
import {downloadSourceZip,dismissDownloadedDialog,exportWindow} from './archivo.mjs';
import {LivePreview} from './vista.mjs';
import {requestedTasks} from './solicitud.mjs';
import {browserRuntime,browserExecutable} from './entorno.mjs';
import {keepEmptyReport,informationWindow} from './dialogos.mjs';
import {classifyCredentialError,CredentialRejected,isCredentialRejected,credentialEvent} from './credenciales.mjs';
const {chromium}=browserRuntime();
const tell=(mensaje,extra={})=>process.stdout.write(JSON.stringify({mensaje,...extra})+'\n');
let stage='Abriendo Oechsle',stageStart=Date.now(),stopping=false,busy=false,dayContext='',activeTask=null;
const progress=(message,estado='Consultando')=>{stage=(dayContext?dayContext+' · ':'')+message;stageStart=Date.now();tell(stage,activeTask?{periodo:activeTask,estado}:{});};
const heartbeat=setInterval(()=>{if(busy)tell(`${stage} · ${Math.floor((Date.now()-stageStart)/1000)} s`)},15000);
heartbeat.unref();
const browser=await chromium.launch({headless:true,executablePath:browserExecutable()});
const context=await browser.newContext({acceptDownloads:true,locale:'es-PE'});
const page=await context.newPage();page.setDefaultTimeout(10000);
let authenticated=false;
let expectedSupplier='',sessionSupplier='';
const live=new LivePreview(page,async()=>authenticated&&new URL(page.url()).origin==='https://b2b.intercorpretail.pe'&&await page.getByRole('menuitem',{name:/^Comercial/}).isVisible()&&await page.locator('input[type=password]').filter({visible:true}).count()===0,png=>tell('',{vista_png:png}));
await page.goto('https://b2b.intercorpretail.pe/Oechsle/BBRe-commerce/main');
tell('Conexión preparada. El acceso automático comenzará al pulsar ACTUALIZAR REPORTES.');
async function login(access){
  authenticated=false;
  const menu=page.getByRole('menuitem',{name:/^Comercial/});
  if(await menu.isVisible()){authenticated=true;await clearAnnouncements();return;}
  if(!access?.usuario||!access?.clave)throw Error('Configura la cuenta de Oechsle en el programa.');
  try{
    await page.locator('#username').waitFor({state:'visible',timeout:45000});
    const destination=new URL(page.url());
    if(destination.protocol!=='https:'||destination.hostname!=='ssoinretail.bbr.cl'||!destination.pathname.startsWith('/auth/realms/ifh/'))throw Error('Destino no autorizado');
    await page.locator('#username').fill(access.usuario);
    await page.locator('#password').fill(access.clave);
    await page.getByRole('button',{name:'Ingresar',exact:true}).click();
    // Recognize rejection only from visible sign-in feedback, not a timeout or network error.
    const deadline=Date.now()+60000;
    while(Date.now()<deadline){
      if(await menu.isVisible())break;
      const here=new URL(page.url());
      if(here.protocol==='https:'&&here.hostname==='ssoinretail.bbr.cl'&&here.pathname.startsWith('/auth/realms/ifh/')){
        const feedback=page.locator('#input-error,#kc-feedback-text,.alert-error,[role=alert]').filter({visible:true});
        for(const element of await feedback.all()){
          const kind=classifyCredentialError(await element.innerText().catch(()=>''));
          if(kind)throw new CredentialRejected(kind);
        }
      }
      await page.waitForTimeout(250);
    }
    if(!await menu.isVisible())throw Error('Acceso no confirmado');
    authenticated=true;
    tell('Acceso automático confirmado. Preparando los reportes.');
  }catch(e){if(isCredentialRejected(e))throw e;throw Error('No se pudo iniciar sesión automáticamente. Revisa la cuenta guardada, la conexión o una posible verificación adicional de Oechsle.');}
  await clearAnnouncements();
}
async function clearAnnouncements(){return closeAnnouncements(page,{onClose:n=>tell(`Cerrando anuncio informativo ${n} de Oechsle…`)});}
function parse(s){const [y,m,d]=s.split('-').map(Number);return {y,m,d};}
function previousYear(s){const {y,m,d}=parse(s);const last=new Date(Date.UTC(y-1,m,0)).getUTCDate();return `${y-1}-${String(m).padStart(2,'0')}-${String(Math.min(d,last)).padStart(2,'0')}`;}
function fmt(s){const {y,m,d}=parse(s);return `${String(d).padStart(2,'0')}-${String(m).padStart(2,'0')}-${y}`;}
async function dateInputs(){
  const all=await page.locator('input').all();const found=[];
  for(const el of all){if(await el.isVisible() && /^\d{2}-\d{2}-\d{4}$/.test(await el.inputValue()))found.push(el);}
  if(found.length!==4)throw Error('Abre los filtros de Comparativo de Ventas. Se necesitan sus cuatro fechas visibles.');
  return found;
}
async function collect(task,folder){
  const day=task.inicio,end=task.fin,monthly=task.tipo==='Mensual',label=day===end?day:day+' al '+end;
  await clearAnnouncements();
  const commercial=page.getByRole('menuitem',{name:/^Comercial/});
  progress('Preparando el reporte del '+label);
  await commercial.waitFor({state:'visible',timeout:45000});
  let generate=page.getByRole('button',{name:/Generar Informe/}).filter({visible:true});
  if(await page.getByText(/^Empresa:\s*/i).filter({visible:true}).count()===0 && await generate.count()===0){
    await commercial.click();
    const option=page.getByText('Comparativo de Ventas',{exact:true}).filter({visible:true});
    await option.waitFor({state:'visible'});await option.click();
  }
  generate=page.getByRole('button',{name:/Generar Informe/}).filter({visible:true});
  if(!await generate.isVisible()){
    const header=page.getByText(/^Empresa:\s*/i).filter({visible:true});
    if(await header.count()===1)await header.click();
  }
  await generate.waitFor({state:'visible'});
  await clearAnnouncements();
  const supplier=await selectedSupplier(page,expectedSupplier||sessionSupplier);
  if(!supplier)throw Error('No se pudo confirmar un proveedor único y autorizado. Revisa el proveedor seleccionado en Oechsle; si tienes más de uno, configura su código en la marca. No se importaron ventas.');
  if(sessionSupplier&&supplier.fingerprint!==sessionSupplier)throw Error('El proveedor cambió durante la sesión. Se rechazó el reporte para proteger los datos de la marca.');
  sessionSupplier=supplier.fingerprint;
  const checked=await page.getByRole('checkbox').all();
  for(const el of checked){if(await el.isVisible() && await el.isChecked())throw Error('Desmarca filtros de productos activos o locales con venta en ambos periodos para mantener el mismo alcance.');}
  const base=task.base_inicio||previousYear(day),baseEnd=task.base_fin||previousYear(end);
  const archiveLabel=task.tipo==='Comparacion'?'comparacion_'+day+'_'+end+'_base_'+base+'_'+baseEnd:(monthly?day+'_'+end:day);
  await setReportRange(page,day,base,progress,end,baseEnd);
  await clearAnnouncements();await generate.click();progress('Generando '+label+' en Oechsle','Generando');
  const details=page.getByText(new RegExp(`Período Base: ${fmt(base)} a ${fmt(baseEnd)}.*Período a Comparar: ${fmt(day)} a ${fmt(end)}`));
  await details.waitFor({state:'visible',timeout:180000});
  const summary=(await details.innerText()).replace(/\s+/g,' ');
  for(const expected of ['Cat. Prod. Oechsle: TODAS','Marca: TODAS','Cat. Local Oechsle: TODAS']){
    if(!summary.includes(expected))throw Error('El alcance del reporte cambió. Selecciona todas las categorías, marcas y locales.');
  }
  const exportButton=page.locator('.bbr-popupbutton').filter({visible:true});
  await exportButton.waitFor({state:'visible',timeout:180000});
  const deadline=Date.now()+180000;
  while(!await exportButton.isEnabled()){
    if(Date.now()>deadline)throw Error('Oechsle no terminó de generar el reporte. No se registró como ventas cero.');
    await new Promise(r=>setTimeout(r,1000));
  }
  const emptyMessage=await keepEmptyReport(page,progress);
  const totals=await readPortalTotals(page);
  await clearAnnouncements();
  await exportButton.click();
  progress('Descargando el ZIP del '+label,'Descargando');
  const source=page.getByRole('button',{name:'Descargar Dato Fuente Período',exact:true});
  if(emptyMessage&&!await source.isEnabled()&&Object.values(totals).every(v=>v===0)){
    await page.keyboard.press('Escape');
    await fs.mkdir(folder,{recursive:true});
    const evidence=path.join(folder,archiveLabel+'_sin_datos_oechsle.json');
    await fs.writeFile(evidence,JSON.stringify({inicio:day,fin:end,base_inicio:base,base_fin:baseEnd,estado:'Sin registros y totales visibles en cero',aviso:emptyMessage,totales_visibles:totals,fuente:'Consulta al portal Oechsle',registrado:new Date().toISOString()},null,2));
    tell(label+': Oechsle no ofrece registros y confirma totales cero. Se conserva la evidencia, sin crear movimientos.',{...(monthly?{}:{sin_datos:day}),periodo:task,estado:'Sin datos',evidencia:evidence,motivo:emptyMessage,proveedor:sessionSupplier});
    return 'sin_datos';
  }
  await source.click();
  const {download,ready}=await downloadSourceZip(page,context,message=>progress(message,'Descargando'));
  const failure=await download.failure();if(failure)throw Error('Descarga incompleta: '+failure);
  if(!/^ComparativoVentas\(dtofte\).*\.zip$/i.test(download.suggestedFilename()))throw Error('El archivo recibido no es el ZIP de ventas esperado.');
  await fs.mkdir(folder,{recursive:true});const out=path.join(folder,`${archiveLabel}${monthly?'_mensual':''}_${path.basename(download.suggestedFilename())}`);await download.saveAs(out);
  await fs.writeFile(out+'.periodo.json',JSON.stringify({inicio:day,fin:end,base_inicio:base,base_fin:baseEnd,fuente:'Oechsle',tipo:task.tipo,totales:totals},null,2));
  tell('Descargado '+label,{archivo:out,fecha:day,hasta:end,base,base_hasta:baseEnd,tipo:task.tipo,totales:totals,periodo:task,estado:'Validando',proveedor:sessionSupplier});
  await dismissDownloadedDialog(page,ready);
  return 'archivo';
}
const lines=readline.createInterface({input:process.stdin,crlfDelay:Infinity});
lines.on('line',line=>{
  try{
    const control=JSON.parse(line);
    if(typeof control.vista==='boolean')live.setEnabled(control.vista);
    if(control.cancelar){stopping=true;lines.close();process.stdin.destroy();browser.close().catch(()=>{});}
  }catch{}
});
lines.on('close',()=>{stopping=true;live.close();browser.close().catch(()=>{})});
try{
  for await(const line of lines){
    if(stopping)break;
    let request;
    try{
      busy=true;
      request=JSON.parse(line);
      if(typeof request.vista==='boolean')continue;
      const access=request.acceso;delete request.acceso;
      expectedSupplier=String(access?.proveedor||'');
      if(expectedSupplier&&!/^(?:[0-9a-f]{64}|\d{4,18})$/.test(expectedSupplier))throw Error('Código de proveedor inválido.');
      const tasks=requestedTasks(request);
      const monthlyCount=tasks.filter(t=>t.tipo==='Mensual').length;
      await login(access);
      let ok=0,failed=0,noData=0;
      let dailyStarted=false;
      for(const [index,task] of tasks.entries()){
        if(stopping)break;
        activeTask=task;const day=task.inicio;
        if(task.tipo==='Diario'&&!dailyStarted){dailyStarted=true;if(monthlyCount)tell('Resúmenes procesados. Completando el detalle diario en segundo plano.',{fase:'diaria'});}
        dayContext=task.tipo==='Comparacion'?'Comparación de periodos':task.tipo==='Mensual'?`Resumen mensual ${index+1} de ${monthlyCount}`:`Día ${index-monthlyCount+1} de ${tasks.length-monthlyCount}`;
        progress('Iniciando '+task.inicio+(task.fin!==task.inicio?' al '+task.fin:''),task.verificando?'Verificando':'Consultando');
        let recovered=false;
        for(let attempt=0;attempt<2;attempt++){
          try{
            if(!await page.getByRole('menuitem',{name:/^Comercial/}).isVisible())await login(access);
            await dismissDownloadedDialog(page);
            const outcome=await collect(task,request.carpeta);if(outcome==='sin_datos')noData++;else ok++;break;
          }
          catch(e){
            if(stopping)break;
            if(isCredentialRejected(e))throw e;
            const exportDialog=page.locator('.v-window').filter({visible:true}).filter({has:page.locator('.v-window-header').filter({hasText:/^Formato de Descarga$/})});
            if(await exportDialog.count()===1)await exportDialog.getByRole('button',{name:/^cancelar$/i}).click({timeout:3000}).catch(()=>{});
            const ready=exportWindow(page,'Descargar Archivo');
            if(await ready.count()===1)await ready.locator('.v-window-closebox').click({timeout:3000}).catch(()=>{});
            const information=informationWindow(page);
            if(await information.count())throw Error('Oechsle requiere revisión antes de continuar: '+(await information.innerText()).replace(/\s+/g,' '));
            const disconnected=await page.getByText(/Se perdió conexión con el servidor/).filter({visible:true}).count().catch(()=>0);
            if(!attempt&&disconnected){
              recovered=true;progress('Oechsle perdió conexión. Recuperando el día '+day);
              try{
                await page.getByRole('button',{name:'Refrescar',exact:true}).click({timeout:5000});
                await login(access);continue;
              }catch(retryError){if(isCredentialRejected(retryError))throw retryError;}
            }
            failed++;tell('No se actualizó '+day+' en «'+stage+'»: '+e.message+'. Se conserva la versión anterior.',{periodo:task,estado:'Error'});if(/proveedor/i.test(e.message))throw Error('No se puede continuar sin confirmar el proveedor de esta marca.');break;
          }
        }
      }
      tell(stopping?'Actualización detenida. Se conservan los reportes ya validados.':`Descarga terminada: ${ok} archivos enviados a validación, ${noData} consultas sin datos en Oechsle, ${failed} consultas con error.`,{fin:true});
    }catch(e){const auth=credentialEvent(e);if(auth)tell('Oechsle rechazó el acceso. Los datos anteriores se conservan.',auth);else tell('Descarga detenida: '+e.message+' Revisa la sesión y los filtros. Los datos anteriores se conservan.',{fin:true});}
    finally{busy=false;dayContext='';activeTask=null;}
  }
}finally{live.close();clearInterval(heartbeat);process.stdin.destroy();await browser.close();}
