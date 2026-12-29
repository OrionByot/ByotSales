const months=['enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre'];
const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms));
export function dateParts(iso){
  if(!/^\d{4}-\d{2}-\d{2}$/.test(iso))throw Error('Fecha no válida');
  const [year,month,day]=iso.split('-').map(Number);
  if(new Date(Date.UTC(year,month-1,day)).toISOString().slice(0,10)!==iso)throw Error('Fecha fuera del calendario');
  return {year,month,day};
}
export function dateText(iso){const {year,month,day}=dateParts(iso);return `${String(day).padStart(2,'0')}-${String(month).padStart(2,'0')}-${year}`;}
export async function reportDateInputs(page){
  const all=await page.locator('input.v-datefield-textfield').filter({visible:true}).all();
  if(all.length!==4)throw Error('El formulario no tiene sus cuatro fechas visibles.');
  return all;
}
export async function setReportRange(page,current,base,notify=()=>{},currentEnd=current,baseEnd=base){
  for(const [start,end,target,last] of [[0,1,current,currentEnd],[2,3,base,baseEnd]]){
    const inputs=await reportDateInputs(page);
    const [d,m,y]=(await inputs[start].inputValue()).split('-');
    const order=target<`${y}-${m}-${d}`?[start,end]:[end,start];
    for(const index of order)await setReportDate(page,index,index===start?target:last,notify);
  }
}
export async function setReportDate(page,index,iso,notify=()=>{}){
  const target=dateParts(iso),expected=dateText(iso);const start=Date.now();
  notify(`${['Inicio actual','Fin actual','Inicio base','Fin base'][index]}: ${expected}`);
  const inputs=await reportDateInputs(page);const input=inputs[index];
  if(await page.locator('.v-datefield-popup').filter({visible:true}).count()){
    await page.keyboard.press('Escape');
    await page.locator('.v-datefield-popup').filter({visible:true}).waitFor({state:'hidden',timeout:2500});
  }
  if(await input.inputValue()===expected)return;
  await input.locator('..').getByRole('button').click({timeout:5000});
  const popup=page.locator('.v-datefield-popup').filter({visible:true});
  await popup.waitFor({state:'visible',timeout:5000});
  for(let step=0;step<=36;step++){
    if(Date.now()-start>25000)throw Error('El calendario no confirmó la fecha en 25 segundos.');
    const header=(await popup.locator('td.v-datefield-calendarpanel-month').innerText({timeout:3000})).trim().toLowerCase();
    const match=header.match(/^(.+?)\s+(\d{4})$/);
    const month=match?months.indexOf(match[1])+1:0;
    if(!month)throw Error('No se pudo reconocer el mes mostrado por Oechsle.');
    const difference=(target.year-Number(match[2]))*12+target.month-month;
    if(!difference)break;
    if(step===36)throw Error('El calendario está a más de tres años de la fecha solicitada.');
    await popup.getByRole('button',{name:difference>0?'Next month':'Previous month',exact:true}).click({timeout:3000});
    const deadline=Date.now()+3000;
    while((await popup.locator('td.v-datefield-calendarpanel-month').innerText())===header){if(Date.now()>deadline)throw Error('El calendario no cambió de mes.');await pause(100);}
  }
  // No depende de índices de semana ni de identificadores reutilizados por Vaadin.
  const day=popup.locator('.v-datefield-calendarpanel-day:not(.v-datefield-calendarpanel-day-offmonth)').filter({hasText:new RegExp(`^${target.day}$`)});
  if(await day.count()!==1)throw Error('El día solicitado no se identificó de forma única.');
  await day.click({timeout:5000});
  const deadline=Date.now()+5000;
  while(await input.inputValue()!==expected){if(Date.now()>deadline)throw Error('Oechsle no confirmó '+expected+' en el campo de fecha.');await pause(100);}
  await popup.waitFor({state:'hidden',timeout:3000});
}
