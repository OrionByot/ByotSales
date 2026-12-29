export function informationWindow(page){
  return page.locator('.v-window').filter({visible:true}).filter({has:page.locator('.v-window-header').filter({hasText:/^Informaci[oó]n$/i})});
}
export async function keepEmptyReport(page,notify=()=>{}){
  const window=informationWindow(page);
  if(await window.count()===0)return null;
  const text=(await window.innerText()).replace(/\s+/g,' ').trim();
  notify('Aviso de Oechsle: '+text);
  const normalized=text.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
  if(!/no existen (?:datos|locales) que cumplan con el criterio de busqueda definido/.test(normalized)||!normalized.includes('filtrar nuevamente'))throw Error('Oechsle requiere revisión: '+text);
  // No se cambia el alcance elegido. La ausencia de locales NO confirma ventas cero.
  await window.getByRole('button',{name:/^no$/i}).click({timeout:5000});
  await window.waitFor({state:'hidden',timeout:5000});
  return text;
}
