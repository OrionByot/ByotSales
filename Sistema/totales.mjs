export function parsePortalTotals(cells){
  if(cells.length!==7||cells[0].trim()!=='TOTAL')throw Error('No se identificaron las siete columnas del total de Oechsle.');
  const number=text=>{
    const cleaned=text.replace(/\s/g,'');
    if(!/^-?(?:\d{1,3}(?:,\d{3})*|\d+)(?:\.\d+)?$/.test(cleaned))throw Error('Falta un total numérico explícito en Oechsle.');
    const value=Number(cleaned.replace(/,/g,''));
    if(!Number.isFinite(value))throw Error('Total fuera de rango.');
    return value;
  };
  return {unidades:number(cells[1]),base_unidades:number(cells[2]),centimos:Math.round(number(cells[4])*100),base_centimos:Math.round(number(cells[5])*100)};
}
export async function readPortalTotals(page){
  const footer=page.locator('tfoot.v-grid-footer').filter({visible:true}).filter({hasText:'TOTAL'});
  await footer.waitFor({state:'visible',timeout:30000});
  // Vaadin mantiene tres celdas ocultas por el colspan de TOTAL. No son cifras.
  const cells=await footer.locator('td').filter({visible:true}).allTextContents();
  return parsePortalTotals(cells);
}
