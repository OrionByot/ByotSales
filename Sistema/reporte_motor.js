// Explorador local. Solo contiene el periodo y los productos incluidos al exportar.
(()=>{
 if(!D.movimientos||!D.reportes)return;
 const origin={desde:D.desde,hasta:D.hasta,meses:[...D.meses],filtros:{...D.filtros},escala:D.escala},dayMS=86400000;
 const asDate=s=>new Date(s+'T12:00:00Z'),iso=d=>d.toISOString().slice(0,10),plus=(s,n)=>iso(new Date(+asDate(s)+n*dayMS));
 const days=(a,b)=>{const out=[];for(let d=a;d<=b;d=plus(d,1))out.push(d);return out;};
 const reports=D.reportes.map(r=>({...r,days:days(r.inicio,r.fin),baseDays:r.base_inicio&&r.base_fin?days(r.base_inicio,r.base_fin):[]}));
 const zeroDays=new Set(D.dias_cero_verificados||[]),pairedZeros=D.dias_cero_base||{},cutoff=D.fecha_corte||new Date().toISOString().slice(0,10);
 const records=D.movimientos.map(r=>Object.fromEntries(D.columnas.map((key,i)=>[key,r[i]])));
 const dims={tienda:'Tienda',linea:'Línea',modelo:'Modelo',color:'Color',talla:'Talla',temporada:'Temporada',sku_padre:'Familia de producto',familia:'Familia / estilo'};
 const state={desde:origin.desde,hasta:origin.hasta,grain:origin.escala,detailGrain:D.detail_grain||origin.escala,months:new Set(),filters:Object.fromEntries(Object.keys(dims).map(k=>[k,[]])),multi:Object.fromEntries(Object.keys(dims).map(k=>[k,false]))};
 state.baseOffset=Number(D.base_offset)||1;
 const monthOptions=[...new Set(days(origin.desde,origin.hasta).map(s=>s.slice(0,7)))].filter(m=>!origin.meses.length||origin.meses.includes(m));state.months=new Set(monthOptions);
 const initialFilters=D.filtros_iniciales||{};
 for(const key of Object.keys(dims)){const raw=initialFilters[key];if(raw&&raw!=='Todas'){state.filters[key]=(Array.isArray(raw)?raw:[raw]).filter(v=>v&&v!=='Todas');state.multi[key]=state.filters[key].length>1;}}
 if(D.meses_iniciales?.length)state.months=new Set(D.meses_iniciales.filter(m=>monthOptions.includes(m)));

 const style=document.createElement('style');style.textContent=`
 .explorer{position:relative;z-index:10;box-shadow:0 5px 22px #17315b10;padding:16px 20px}.explorer .tools{gap:10px}.explorer label{font-size:12px;color:var(--muted);display:flex;flex-direction:column;gap:5px}.explorer select{max-width:175px;min-width:110px}.explorer input[type=date]{width:150px}.filter-grid{display:grid;grid-template-columns:repeat(6,1fr);gap:10px;margin-top:12px}.filter-grid select{max-width:none;width:100%}.month-list{display:flex;gap:7px;flex-wrap:wrap;margin-top:12px}.month-list button{padding:6px 11px;font-size:12px}.month-list button[aria-pressed=true]{background:var(--accent);color:var(--card);border-color:var(--accent)}.scope-chips{display:flex;gap:7px;flex-wrap:wrap;margin-top:10px}.scope-chips button{padding:5px 10px;font-size:12px;background:var(--bg)}.full-charts{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:16px}.full-charts .card{margin:0;min-width:0}.full-charts .wide{grid-column:1/-1}.full-charts svg rect{cursor:pointer}.mode-tag{display:inline-block;background:var(--bg);border-radius:8px;padding:8px 12px;color:var(--muted);font-size:13px}.compare-ring{float:right;width:65px;height:65px;border-radius:50%;display:grid;place-items:center;border:5px solid var(--accent);font-size:12px;font-weight:700;margin-top:5px}.cards .value{font-size:26px}.export-scope{font-size:12px;color:var(--muted)}.detail-nav{display:flex;gap:12px;align-items:center;margin:10px 0 14px}.filter-error{color:#c94850;font-weight:650}.analysis-note{margin:0 0 14px}.model-focus{border-left:4px solid var(--accent);padding:12px 16px;background:var(--bg);margin:12px 0}.explorer details{margin-top:10px}.explorer summary{cursor:pointer;color:var(--accent);font-size:13px}
 @media(max-width:1100px){.filter-grid{grid-template-columns:repeat(3,1fr)}.explorer{position:static}.cards .value{font-size:23px}}@media(max-width:700px){.full-charts{grid-template-columns:1fr}.filter-grid{grid-template-columns:1fr 1fr}.explorer{padding:14px}.explorer select{min-width:0}.compare-ring{width:50px;height:50px;font-size:10px}.cards{grid-template-columns:1fr 1fr}.cards .value{font-size:21px}}@media print{.explorer{position:static;box-shadow:none}.filter-grid,.month-list,.scope-chips{display:none}}
 `;document.head.append(style);
 const panel=add(document.createDocumentFragment(),'section',null,'card explorer');document.querySelector('header').after(panel);
 panel.id='export-filters';panel.hidden=true;
 const headerActions=add(document.querySelector('header'),'div',null,'header-actions');headerActions.append($('theme'));
 const filtersToggle=add(headerActions,'button','Filtros y opciones');filtersToggle.setAttribute('aria-controls',panel.id);filtersToggle.setAttribute('aria-expanded','false');
 function showFilters(open){panel.hidden=!open;filtersToggle.setAttribute('aria-expanded',String(open));filtersToggle.textContent=open?'Cerrar filtros':'Filtros y opciones';if(open)panel.scrollIntoView({block:'nearest'});}
 filtersToggle.addEventListener('click',()=>showFilters(panel.hidden));
 const head=add(panel,'div',null,'tools spread');let priceMode=D.modo_precio==='sin_ceros'?'sin_ceros':'neto';const net=()=>priceMode==='neto',modeLabel=()=>net()?'Cálculo anterior (neto)':'Cálculo nuevo (sin ceros)';const priceSwitch=add(head,'button',modeLabel());priceSwitch.addEventListener('click',()=>{priceMode=net()?'sin_ceros':'neto';priceSwitch.textContent=modeLabel();refresh();});
 let conIgv=Boolean(D.precio_con_igv);
 const iva=add(head,'button',conIgv?'Con IGV ✓':'Con IGV');iva.setAttribute('aria-pressed',String(conIgv));
 iva.title='Simula 18 % sobre el precio promedio original; no cambia ventas ni tu participación.';
 iva.addEventListener('click',()=>{conIgv=!conIgv;iva.textContent=conIgv?'Con IGV ✓':'Con IGV';iva.setAttribute('aria-pressed',String(conIgv));refresh();});
 const shownPrice=p=>p==null||!conIgv?p:p*1.18;
 const priceSuffix=()=>conIgv?' con IGV':'';
 add(head,'strong','Explorar el reporte');const reset=add(head,'button','Restablecer filtros');
 const controls=add(panel,'div',null,'tools');const inputs={};
 for(const [key,label,type] of [['desde','Desde','date'],['hasta','Hasta','date'],['grain','Agrupar por','select']]){const lab=add(controls,'label',label),input=add(lab,type==='date'?'input':'select');inputs[key]=input;if(type==='date'){input.type='date';input.min=origin.desde;input.max=origin.hasta;input.value=state[key];}else{for(const val of ['Día','Semana','Mes','Trimestre','Año']){const o=add(input,'option',val);o.value=val;}input.value=state.grain;}input.id='explore-'+key;input.addEventListener('change',()=>{state[key]=input.value;refresh();});}
 const baseChoice=add(headerActions,'select');baseChoice.id='base-year-select';baseChoice.setAttribute('aria-label','Comparar contra');
 for(const offset of [1,...Object.keys(D.historico_multianual||{}).map(Number).sort((a,b)=>a-b)]){const o=add(baseChoice,'option','');o.value=offset;}
 function labelBase(offset){const a=Number(state.desde.slice(0,4)),b=Number(state.hasta.slice(0,4));return a===b?String(a-offset):'hace '+offset+' año'+(offset===1?'':'s');}
 function syncBaseChoice(){for(const o of baseChoice.options)o.textContent='Contra '+labelBase(Number(o.value));baseChoice.value=String(state.baseOffset);}
 baseChoice.addEventListener('change',()=>{state.baseOffset=Number(baseChoice.value);refresh();});syncBaseChoice();
 const collapse=add(panel,'details');collapse.open=true;add(collapse,'summary','Filtros de producto, tienda y meses');const grid=add(collapse,'div',null,'filter-grid'),boxes={};
 const choices={};let changedDimension=null;
 const advanced=add(grid,'details');advanced.style.gridColumn='1 / -1';add(advanced,'summary','Filtros avanzados');const advancedGrid=add(advanced,'div',null,grid.className);const primaryKeys=new Set(['tienda','linea','modelo','color','talla']);
 for(const [key,label] of Object.entries(dims)){const lab=add(primaryKeys.has(key)?grid:advancedGrid,'label',label);if(primaryKeys.has(key))grid.insertBefore(lab,advanced);const wrap=add(lab,'div',null,'filter-control'),box=add(wrap,'select'),toggle=add(wrap,'button','Varias');box.id='filter-'+key;boxes[key]=box;box.addEventListener('change',()=>{state.filters[key]=box.value==='Todas'?[]:[box.value];changedDimension=key;refresh();});const popup=add(wrap,'details',null,'multi-choice');popup.style.display='none';const summary=add(popup,'summary','Todas'),options=add(popup,'div',null,'multi-options');choices[key]={popup,summary,options,toggle};toggle.id='multi-'+key;toggle.type='button';toggle.setAttribute('aria-pressed','false');toggle.addEventListener('click',e=>{e.preventDefault();state.multi[key]=!state.multi[key];if(!state.multi[key]&&state.filters[key].length>1)state.filters[key]=state.filters[key].slice(0,1);changedDimension=key;refresh();if(state.multi[key])popup.open=true;});popup.addEventListener('toggle',()=>{if(popup.open)for(const [other,choice] of Object.entries(choices))if(other!==key)choice.popup.open=false;});}
 const months=add(collapse,'div',null,'month-list');for(const m of monthOptions){const button=add(months,'button',m.slice(5)+'/'+m.slice(0,4));button.dataset.month=m;button.setAttribute('aria-pressed','true');button.addEventListener('click',()=>{state.months.has(m)?state.months.delete(m):state.months.add(m);refresh();});}
 const chips=add(panel,'div',null,'scope-chips'),message=add(panel,'div',null,'export-scope');
 const chartGrid=add(document.createDocumentFragment(),'section',null,'full-charts');document.querySelector('.graphs').before(chartGrid);
 const chartNames={tienda:'Tiendas',linea:'Ventas por línea',modelo:'Modelos',color:'Colores',talla:'Tallas vendidas'};
 const jump=add(document.body,'button','Filtros ↑');jump.style.cssText='position:fixed;right:18px;bottom:18px;z-index:15;box-shadow:0 4px 16px #0002';jump.addEventListener('click',()=>{showFilters(true);panel.scrollIntoView({behavior:'smooth',block:'start'});});
 const liveReset=add(document.body,'button','Limpiar','live-reset');liveReset.hidden=true;
 liveReset.style.cssText='position:fixed;left:18px;bottom:18px;z-index:25;background:#f2ca5d;color:#322400;border:1px solid #d7a51d;box-shadow:0 4px 16px #0003';
 liveReset.addEventListener('click',()=>{for(const key of Object.keys(dims))state.filters[key]=[];refresh();});
 const gold='#d7a51d', isSelected=(key,name)=>state.filters[key]?.includes(name);
 const chartLevel={tienda:0,linea:1,modelo:2,familia:3,color:4,talla:4};
 const level=key=>chartLevel[key]??-1;
 const chartMatches=(row,key)=>Object.entries(state.filters).every(([k,vals])=>k===key||!vals.length||vals.includes(dimValue(row,k)));
 function selectRow(key,name){
  if(!state.filters[key])return;
  const values=state.filters[key],sl=values.includes(name);
  lastSelection[key]=name;changedDimension=key;
  state.filters[key]=state.multi[key]?(sl?values.filter(v=>v!==name):[...values,name]):(sl?[]:[name]);
  refresh();
 }
 const valueDiff=(a,b)=>a!=null&&b>0?((a-b)/b):null;
 function rankInfo(r){
  const pair=(label,a,b,fmt)=>label+': '+fmt(a)+' · base: '+fmt(b);
  const equal=r.comparable;
  return [r.etiqueta,'',pair('Ventas',r.total,equal?r.base:null,money),
    pair('Unidades',r.unidades,equal?r.base_unidades:null,num),
    pair('Precio promedio'+priceSuffix(),shownPrice(r.precio_medio),shownPrice(r.precio_base),money),
    equal?'Variación: '+pct(valueDiff(r.total,r.base))+' ventas · '+pct(valueDiff(r.unidades,r.base_unidades))+' unidades · '+pct(valueDiff(r.precio_medio,r.precio_base))+' precio':'Sin comparación válida',
    '', 'Clic: filtrar o quitar selección.'].join('\n');
 }
 function chartRows(key,field){
  return [...(chartContext[key]||rankings[key]||[])].sort((a,b)=>(a[field]==null)-(b[field]==null)||(b[field]??0)-(a[field]??0)||String(a.etiqueta).localeCompare(String(b.etiqueta),'es',{numeric:true}));
 }
 const metricOptions=[['soles','Ventas en soles'],['unidades','Unidades'],['precio','Precio promedio']];
 const metricValue=v=>metricOptions.some(([k])=>k===v)?v:'soles';
 const metricField=v=>v==='unidades'?'unidades':v==='precio'?'precio_medio':'total';
 const metricBase=v=>v==='unidades'?'base_unidades':v==='precio'?'precio_base':'base';
 const metricFmt=(v,n)=>v==='unidades'?num(n):money(v==='precio'?shownPrice(n):n);
 function revealRank(graph,behavior='smooth',returnFirst=false){
  if(graph.classList.contains('store-columns')||!graph.clientHeight)return;
  const element=graph.querySelector('[aria-pressed="true"][data-last-selection="true"]')||graph.querySelector('[aria-pressed="true"]');
  const motion=window.matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':behavior;
  if(!element){if(returnFirst&&graph.scrollTop>0)graph.scrollTo({top:0,behavior:motion});return;}
  const box=graph.getBoundingClientRect(),row=element.getBoundingClientRect();
  const top=row.top<box.top?row.top-box.top:row.bottom>box.bottom?row.bottom-box.bottom:0;
  if(Math.abs(top)>1)graph.scrollTo({top:graph.scrollTop+top,behavior:motion});
 }
 let activeRank=null;const firstRankClick=new WeakSet();
 const rankCard=graph=>graph.closest('.card');
 function deactivateRank(){
  if(!activeRank)return;
  const graph=activeRank;activeRank=null;graph.classList.remove('scroll-active');rankCard(graph)?.classList.remove('rank-active-card');
  revealRank(graph,'smooth',true);
 }
 function activateRank(graph){
  if(activeRank===graph)return;
  deactivateRank();if(graph.classList.contains('store-columns'))return;
  activeRank=graph;graph.classList.add('scroll-active');rankCard(graph)?.classList.add('rank-active-card');
 }
 function protectSelection(graph){
  graph.classList.add('scroll-gated');graph.tabIndex=0;
  graph.addEventListener('pointerdown',e=>{firstRankClick.delete(graph);if(e.pointerType==='touch'||e.pointerType==='pen')return;if(activeRank!==graph&&!graph.classList.contains('store-columns'))firstRankClick.add(graph);activateRank(graph);});
   graph.addEventListener('click',e=>{if(firstRankClick.has(graph)){firstRankClick.delete(graph);if(e.detail>0){e.preventDefault();e.stopImmediatePropagation();}}},{capture:true});
  graph.addEventListener('focusin',()=>activateRank(graph));
  graph.addEventListener('keydown',e=>{if(e.key==='Escape'){deactivateRank();e.preventDefault();}});
 }
 document.addEventListener('pointerdown',e=>{if(activeRank&&!activeRank.contains(e.target))deactivateRank();},{capture:true});
 document.addEventListener('focusin',e=>{if(activeRank&&!activeRank.contains(e.target))deactivateRank();},{capture:true});
 document.addEventListener('wheel',e=>{if(activeRank&&!activeRank.contains(e.target))deactivateRank();},{capture:true,passive:true});
 const charts={},chartMetric={},lastSelection={};
 window.rtRankUI={selected:isSelected,rows:chartRows,info:rankInfo,select:(key,r)=>selectRow(key,r.etiqueta),price:shownPrice,format:metricFmt,reveal:revealRank,lastSelection};
 let storeVariation=String(D.store_mode||'').startsWith('Variación');
 const chartControls=add(document.createDocumentFragment(),'div',null,'tools dashboard-controls');
 chartGrid.before(chartControls);const perf=add(chartControls,'span','Respecto al año anterior: ','performance-legend');for(const [label,color] of [['<90%','red'],['90% a <100%','yellow'],['100% a 110%','green'],['>110%','accent']]){const x=add(perf,'span',label);x.style.color='var(--'+color+')';}add(perf,'span','Sin comparación');
 for(const [key,title] of Object.entries(chartNames)){
   const card=add(chartGrid,'section',null,'card chart-card chart-'+key),header=add(card,'div',null,'tools spread');add(header,'h2',title);
   const controls=add(header,'div',null,'tools chart-metric-controls');const toggle=add(controls,'select');toggle.setAttribute('aria-label','Métrica de '+title);
   const legacy=key==='tienda'&&D.store_mode?(/unidades/i.test(D.store_mode)?'unidades':/precio/i.test(D.store_mode)?'precio':'soles'):D.metric;
   chartMetric[key]=metricValue(key==='tienda'&&D.store_mode?legacy:D.chart_metrics?.[key]||(key==='talla'?'unidades':legacy));
   if(key==='tienda'){
     toggle.setAttribute('aria-label','Modo de tiendas');
     for(const [mode,label] of [['actual','Participación'],['variacion','Variación']])for(const [val,caption] of [['soles','Soles'],['unidades','Unidades'],['precio','Precio promedio']]){const o=add(toggle,'option',label+' · '+caption);o.value=mode+':'+val;}
     toggle.value=(storeVariation?'variacion':'actual')+':'+chartMetric[key];
     toggle.addEventListener('change',()=>{const [mode,metric]=toggle.value.split(':');storeVariation=mode==='variacion';chartMetric[key]=metricValue(metric);drawCharts();});
   }else{
     for(const [val,label] of metricOptions){const o=add(toggle,'option',label);o.value=val;}
     toggle.value=chartMetric[key];toggle.addEventListener('change',()=>{chartMetric[key]=toggle.value;drawCharts();});
   }
   const infoButton=add(controls,'button','Detalle');infoButton.type='button';infoButton.hidden=true;
   infoButton.setAttribute('aria-label','Ver información de '+title);
   infoButton.addEventListener('click',()=>{const selected=chartRows(key,metricField(chartMetric[key])).filter(r=>isSelected(key,r.etiqueta));if(selected.length)showDetails(title,selected.map(rankInfo).join('\n\n'));});
   const graph=add(card,'div',null,'rank-chart');graph.id='chart-'+key;graph.tabIndex=0;graph.setAttribute('aria-label',title+(key==='tienda'?' · todas las tiendas':' · pulsa para activar desplazamiento interno'));if(key!=='tienda')protectSelection(graph);else graph.classList.add('store-columns');charts[key]={graph,toggle,card,infoButton};
 }
 protectSelection($('ranking'));
 const trendCard=$('trend').closest('.card');trendCard.classList.add('trend-card');chartGrid.insertBefore(trendCard,charts.talla.card);
 $('metric').value=metricValue(D.chart_metrics?.tendencia||D.metric);

 const trendScale=add(trendCard.querySelector('.tools'),'select');trendScale.setAttribute('aria-label','Escala de evolución');for(const v of ['Día','Semana','Mes','Trimestre','Año']){const o=add(trendScale,'option',v);o.value=v;}trendScale.value=state.grain;
 trendScale.addEventListener('change',()=>{state.grain=trendScale.value;inputs.grain.value=state.grain;refresh();});
 const redrawTrend=()=>{if($('trend').clientWidth>0)drawTrend();};let trendWidth=0;if(window.ResizeObserver)new ResizeObserver(()=>{const w=$('trend').clientWidth;if(w!==trendWidth){trendWidth=w;redrawTrend();}}).observe($('trend'));

 const focus=add(document.createDocumentFragment(),'div',null,'model-focus');$('averages').parentElement.after(focus);
 const detailsCard=$('details').closest('.card'),nav=add(document.createDocumentFragment(),'div',null,'detail-nav');detailsCard.querySelector('.table-wrap').before(nav);add(nav,'label','Ver detalle de');const detailGroup=add(nav,'select');detailGroup.id='detail-group';for(const [key,label] of [['periodo','Periodos'],['tienda','Tiendas'],['modelo','Modelos'],['color','Colores'],['talla','Tallas'],['linea','Líneas'],['familia','Familias / estilos'],['sku','SKU'],['sku_padre','SKU padre'],['temporada','Temporadas']]){const option=add(detailGroup,'option',label);option.value=key;}
 const detailScale=add(nav,'select');detailScale.setAttribute('aria-label','Desglose de detalle');for(const v of ['Día','Semana','Mes','Trimestre','Año']){const o=add(detailScale,'option',v);o.value=v;}detailScale.value=state.detailGrain;
 detailScale.addEventListener('change',()=>{state.detailGrain=detailScale.value;refresh();});
 detailGroup.addEventListener('change',renderDetail);$('search').placeholder='Buscar en el detalle';$('search').addEventListener('input',renderDetail);
 let detailRows=[],filtered=[],chosen=[],rankings={},chartContext={},periodRecords=[],activeRecords=[],historicalMovementRows=[];
 const dialog=add(document.body,'dialog');dialog.id='value-detail';dialog.style.cssText='background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:14px;max-width:620px;width:calc(100% - 30px);padding:24px';const dialogHead=add(dialog,'div',null,'tools spread'),dialogTitle=add(dialogHead,'h2'),closeDialog=add(dialogHead,'button','Cerrar'),dialogBody=add(dialog,'div');dialogBody.style.cssText='white-space:pre-wrap;line-height:1.65;max-height:65vh;overflow:auto';closeDialog.addEventListener('click',()=>dialog.close());dialog.addEventListener('click',e=>{if(e.target===dialog)dialog.close();});
 function showDetails(title,body){dialogTitle.textContent=title;dialogBody.textContent=body+'\n\nPeriodo: '+date(D.desde)+' al '+date(D.hasta)+'\nFiltros: '+Object.entries(D.filtros).filter(([k,v])=>v&&v!=='Todas').map(([k,v])=>(labels[k]||k)+': '+v).join(' · ');if(dialog.open)dialog.close();dialog.showModal();}
 function metricDetails(key){const baseDates=compactDates([...chosen.flatMap(r=>r.baseDays),...D.filas.filter(r=>r.zero_status==='verificado'&&pairedZeros[r.inicio]).map(r=>pairedZeros[r.inicio])]);const values={sales:['Ventas netas','Ventas: '+money(K.ventas)+'\nBase: '+money(K.ventas_base)+'\nFechas base: '+(baseDates||'No identificadas')+'\nActual / base: '+pct(K.indice_ventas)+'\n\nSuma de importes netos de los reportes incluidos. Incluye devoluciones y ajustes. Es el importe anterior a aplicar tu participación.'],units:['Unidades netas','Unidades: '+num(K.unidades)+'\nBase: '+num(K.unidades_base)+'\nActual / base: '+pct(K.indice_unidades)+'\n\nSe suman las unidades reportadas, conservando el signo de las devoluciones.'],share:['Tu participación · participación','Ventas: '+money(K.ventas)+'\nTu participación: '+money(K.participacion_importe)+'\nImporte restante: '+money(K.resto_importe)+'\n\nFórmula: ventas netas × participación, redondeadas una vez a céntimos. No descuenta costos ni otros ajustes de liquidación.'],coverage:['Cobertura y calidad','Cobertura general: '+K.dias+'/'+K.dias_solicitados+' días\nDetalle diario: '+K.dias_diarios+'/'+K.dias_solicitados+' días\nResúmenes mensuales: '+K.resumenes_mensuales+'\nMeses por conciliar: '+K.meses_por_conciliar+'\n\nLos resúmenes no se suman junto con sus días ni se distribuyen artificialmente entre fechas. Un día sin archivo no se convierte en cero.'],price:['Promedio de venta por unidad','Importe considerado: '+money(K.precio_importe)+'\nUnidades consideradas: '+num(K.precio_unidades)+'\nPromedio'+priceSuffix()+': '+money(shownPrice(K.precio_medio))+'\n\nConsulta el botón de cálculo para saber si estás viendo el promedio neto o sin ceros.'],income:['Ingreso por unidad','Precio por unidad: '+money(K.precio_medio)+'\nPor unidad según participación: '+money(K.participacion_por_unidad)+'\nPeriodo base según participación: '+money(K.participacion_por_unidad_base)+'\n\nFórmula: Se usa la misma base que en el precio por unidad. En modo neto, divide la participación total entre las unidades netas. No equivale a utilidad.']};return values[key];}
 function attachMetric(el,key){const [title,body]=metricDetails(key);el.title=body;el.style.cursor='pointer';el.setAttribute('role','button');el.setAttribute('tabindex','0');el.setAttribute('aria-label','Ver detalle: '+title);el.addEventListener('click',()=>showDetails(...metricDetails(key)));el.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();showDetails(...metricDetails(key));}});}
 const multiStyle=document.createElement('style');multiStyle.textContent='.filter-control{display:flex;gap:5px;align-items:start;position:relative}.filter-control select{min-width:0;max-width:none;width:100%}.filter-control>button{padding:9px 6px;font-size:11px;white-space:nowrap}.multi-choice{position:relative;flex:1;min-width:0;margin:0!important}.multi-choice summary{border:1px solid var(--line);border-radius:7px;padding:9px;background:var(--card);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin:0!important}.multi-options{position:absolute;top:100%;left:0;min-width:240px;max-height:260px;overflow:auto;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:8px;box-shadow:0 8px 24px #0002;z-index:30}.multi-options label{display:flex!important;flex-direction:row!important;align-items:center;padding:6px;cursor:pointer;color:var(--ink)!important}.multi-options input{width:auto!important;margin:0 7px 0 0}.multi-options button{font-size:12px;width:100%;margin-bottom:4px}';document.head.append(multiStyle);
 const dimValue=(row,key)=>row[key]||(['temporada','sku_padre','categoria','tienda'].includes(key)?'':key==='linea'?'Sin ficha':'Sin clasificar');
 function matches(row,except){return Object.entries(state.filters).every(([key,vals])=>key===except||!vals.length||vals.includes(dimValue(row,key)));}
 function updateBoxes(){for(const key of Object.keys(dims)){const selected=state.filters[key],values=[...new Set(periodRecords.filter(r=>matches(r,key)).map(r=>dimValue(r,key)).filter(Boolean))].sort((a,b)=>a.localeCompare(b,'es',{numeric:true}));for(const value of selected)if(!values.includes(value))values.unshift(value);boxes[key].replaceChildren();for(const value of ['Todas',...values]){const option=add(boxes[key],'option',value);option.value=value;}boxes[key].value=selected[0]||'Todas';const choice=choices[key];boxes[key].style.display=state.multi[key]?'none':'';choice.popup.style.display=state.multi[key]?'block':'none';choice.toggle.textContent=state.multi[key]?'Varias ✓':'Varias';choice.toggle.setAttribute('aria-pressed',String(state.multi[key]));choice.summary.textContent=selected.length?selected.join(' + '):'Todas';choice.options.replaceChildren();const all=add(choice.options,'button','Quitar selección');all.type='button';all.addEventListener('click',e=>{e.preventDefault();state.filters[key]=[];refresh();});for(const value of values){const label=add(choice.options,'label'),check=add(label,'input');check.type='checkbox';check.value=value;check.checked=selected.includes(value);check.setAttribute('aria-label',value);add(label,'span',value);check.addEventListener('change',()=>{state.filters[key]=check.checked?[...new Set([...state.filters[key],value])]:state.filters[key].filter(v=>v!==value);changedDimension=key;refresh();});}}}
 function chooseReports(start,end,grain){
  const candidates=reports.filter(r=>r.inicio>=start&&r.fin<=end&&r.days.every(day=>state.months.has(day.slice(0,7)))&&(grain!=='Día'||r.inicio===r.fin));
  candidates.sort((a,b)=>a.fin.localeCompare(b.fin)||a.inicio.localeCompare(b.inicio)||a.id-b.id);
  const scores=[[0,0,0,0]],chosenPaths=[[]],greater=(a,b)=>{for(let i=0;i<a.length;i++)if(a[i]!==b[i])return a[i]>b[i];return false;};
  for(let i=0;i<candidates.length;i++){
   const r=candidates[i],n=r.days.length;let low=0,high=i;
   while(low<high){const mid=(low+high)>>1;if(candidates[mid].fin<r.inicio)low=mid+1;else high=mid;}
   const prior=scores[low],score=[prior[0]+n,prior[1]+(r.conciliado?n:0),prior[2]+(r.inicio===r.fin?n:0),prior[3]+r.id];
   if(greater(score,scores.at(-1))){scores.push(score);chosenPaths.push([...chosenPaths[low],r]);}
   else{scores.push(scores.at(-1));chosenPaths.push(chosenPaths.at(-1));}
  }
  let selected=[...chosenPaths.at(-1)];
  if(['Mes','Trimestre','Año'].includes(grain)){const locked=new Set();for(const r of candidates.filter(r=>r.resumen_mensual&&r.conciliado).sort((a,b)=>b.days.length-a.days.length||b.id-a.id)){if(r.days.some(d=>locked.has(d)))continue;const ds=new Set(r.days),conflicts=selected.filter(s=>s.days.some(d=>ds.has(d)));if(conflicts.some(s=>s.days.some(d=>!ds.has(d))))continue;const detail=candidates.filter(s=>s.inicio===s.fin&&s.conciliado&&s.inicio>=r.inicio&&s.fin<=r.fin);selected=selected.filter(s=>!s.days.some(d=>ds.has(d))).concat(r.detalle_completo&&r.detalle_coincide?detail:[r]);r.days.forEach(d=>locked.add(d));}}
  return selected;
 }
 function buckets(grain=state.grain){const out=[];for(let current=state.desde;current<=state.hasta;){const d=asDate(current),year=d.getUTCFullYear(),month=d.getUTCMonth();let end,label;
   if(grain==='Día'){end=current;label=date(current);}else if(grain==='Semana'){const start=plus(current,-((d.getUTCDay()+6)%7));end=plus(start,6);label='Semana '+date(start);}else if(grain==='Mes'){end=iso(new Date(Date.UTC(year,month+1,0,12)));label=String(month+1).padStart(2,'0')+'/'+year;}else if(grain==='Trimestre'){const first=Math.floor(month/3)*3;end=iso(new Date(Date.UTC(year,first+3,0,12)));label='T'+(Math.floor(month/3)+1)+' '+year;}else{end=year+'-12-31';label=String(year);}
   const last=end<state.hasta?end:state.hasta;if(days(current,last).some(day=>state.months.has(day.slice(0,7))))out.push({inicio:current,fin:last,periodo:label});current=plus(end,1);
  }return out;
 }
 const compactDates=values=>{const ds=[...new Set(values)].sort(),groups=[];for(const d of ds){if(groups.length&&plus(groups.at(-1)[1],1)===d)groups.at(-1)[1]=d;else groups.push([d,d]);}return groups.map(([a,b])=>date(a)+(a===b?'':' al '+date(b))).join(', ');};
 function comparison(rs,zeros=[]){
  const seen=new Set();let prior=true;
  const invalid=reason=>({ok:false,prior:false,reason});
  for(const r of rs){
   if(!r.base_inicio||!r.base_fin)return invalid('Faltan fechas del periodo base');
   if(r.days.length!==r.baseDays.length)return invalid('Los periodos base tienen distinta duración');
   for(const d of r.baseDays){if(seen.has(d))return invalid('Hay fechas superpuestas en el periodo base');seen.add(d);}
   for(const [a,b] of [[r.inicio,r.base_inicio],[r.fin,r.base_fin]]){const [y,m,d]=a.split('-').map(Number),last=new Date(Date.UTC(y-1,m,0)).getUTCDate(),prev=(y-1)+'-'+String(m).padStart(2,'0')+'-'+String(Math.min(d,last)).padStart(2,'0');if(prev!==b)prior=false;}
  }
  if(zeros.length){
   if(!prior)return invalid('Los días con cero verificado requieren una base anual equivalente');
   for(const z of zeros){const b=pairedZeros[z];if(!b)return invalid('Falta la fecha base del cero verificado');if(seen.has(b))return invalid('Hay fechas superpuestas en el periodo base');seen.add(b);}
  }
  const ok=!!(rs.length||zeros.length);
  return {ok,prior:ok&&prior,reason:ok?'Comparación sobre los mismos días disponibles':'No hay reportes disponibles'};
 }
 const blank=()=>({centimos:0,base_centimos:0,unidades:0,base_unidades:0}),sum=(a,r)=>{for(const key of ['centimos','base_centimos','unidades','base_unidades'])a[key]+=Number(r[key]||0);return a;};
 function paidPrice(rows){
  const groups=new Map();for(const row of rows){const key=JSON.stringify([row.sku,row.tienda]);if(!groups.has(key))groups.set(key,blank());sum(groups.get(key),row);}
  const total=blank();for(const g of groups.values()){
   if(g.centimos>0&&g.unidades>0){total.centimos+=g.centimos;total.unidades+=g.unidades;}
   if(g.base_centimos>0&&g.base_unidades>0){total.base_centimos+=g.base_centimos;total.base_unidades+=g.base_unidades;}
  }
  return {...total,actual:total.unidades?total.centimos/100/total.unidades:null,base:total.base_unidades?total.base_centimos/100/total.base_unidades:null};
 }
 const ratio=(amount,units)=>units>0?amount/units:null;
 const unitIncome=price=>price==null?null:price*(D.participacion??100)/100;
 const shareCents=n=>Math.sign(n)*Math.round(Math.abs(n)*(D.participacion??100)/100);
 function historyCurve(rows,byReport,offset=1,grain=state.grain){
  const history=offset===1?D.historico_anual:D.historico_multianual?.[offset];if(!history)return null;
  const previous=(s,monthEnd=false)=>{
    const [y,m,d]=s.split('-').map(Number),limit=new Date(Date.UTC(y-offset,m,0)).getUTCDate();
    return (y-offset)+'-'+String(m).padStart(2,'0')+'-'+String(monthEnd?limit:Math.min(d,limit)).padStart(2,'0');
  };
  const pool=history.map(r=>({...r,days:days(r.inicio,r.fin)}));
  const months=new Set([...state.months].map(m=>(Number(m.slice(0,4))-offset)+m.slice(4)));
  return rows.map(row=>{
    const result={...row,base_soles:null,base_unidades:null,precio_base:null,fechas_base:'',base_cobertura:'Sin datos',_historySelected:[],_historyCovered:0,_historyExpected:0};
    if(row.inicio===row.fin&&row.inicio.endsWith('-02-29')&&new Date(Date.UTC(Number(row.inicio.slice(0,4))-offset,2,0)).getUTCDate()!==29)return result;
    const dt=asDate(row.fin),monthEnd=row.inicio!==row.fin&&dt.getUTCDate()===new Date(Date.UTC(dt.getUTCFullYear(),dt.getUTCMonth()+1,0)).getUTCDate();
    const first=previous(row.inicio),last=previous(row.fin,monthEnd);
    const eligible=pool.filter(r=>r.inicio>=first&&r.fin<=last&&(grain!=='Día'||r.inicio===r.fin)&&r.days.every(d=>months.has(d.slice(0,7))));
    eligible.sort((a,b)=>a.fin.localeCompare(b.fin)||a.inicio.localeCompare(b.inicio)||a.id-b.id||a.source.localeCompare(b.source));
    const score=[[0,0,0,0]], choices=[[]];
    const greater=(a,b)=>{for(let i=0;i<a.length;i++)if(a[i]!==b[i])return a[i]>b[i];return false;};
    for(const [i,r] of eligible.entries()){
      let low=0,high=i;
      while(low<high){const mid=(low+high)>>1;if(eligible[mid].fin<r.inicio)low=mid+1;else high=mid;}
      const n=r.days.length,s=score[low],candidate=[s[0]+n,s[1]+(['actual','actual_zero'].includes(r.source)?n:0),s[2]-1,s[3]+r.id];
      if(greater(candidate,score.at(-1))){score.push(candidate);choices.push([...choices[low],r]);}
      else{score.push(score.at(-1));choices.push(choices.at(-1));}
    }
    const selected=choices.at(-1);const expected=days(first,last).filter(d=>months.has(d.slice(0,7))).length;result._historySelected=selected;result._historyCovered=score.at(-1)[0];result._historyExpected=expected;
    if(!selected.length)return result;
    const items=selected.filter(r=>r.source==='actual'||r.source==='base').flatMap(r=>(byReport.get(r.id)||[]).map(v=>r.source==='actual'?v:{...v,centimos:v.base_centimos,unidades:v.base_unidades}));
    const total=items.reduce(sum,blank());
    const price=net()?ratio(total.centimos/100,total.unidades):paidPrice(items).actual;
    return {...result,base_soles:total.centimos/100,base_unidades:total.unidades,precio_base:price,
      fechas_base:compactDates(selected.flatMap(r=>r.days)),base_cobertura:score.at(-1)[0]+'/'+days(first,last).filter(d=>months.has(d.slice(0,7))).length+' días'};
  });
 }
 function calculate(){filtered=records.filter(r=>matches(r));const totals=new Map(),byReport=new Map();for(const row of filtered){if(!totals.has(row.report_id)){totals.set(row.report_id,blank());byReport.set(row.report_id,[]);}sum(totals.get(row.report_id),row);byReport.get(row.report_id).push(row);}
  const ids=new Set(),covered=new Set(),requested=new Set(),dailyCovered=new Set(),summaryZeros=new Set();
  const makeRows=(grain,collect=false)=>buckets(grain).map(bucket=>{
   const rs=chooseReports(bucket.inicio,bucket.fin,grain),total=blank(),req=days(bucket.inicio,bucket.fin).filter(d=>state.months.has(d.slice(0,7))),cov=new Set(rs.flatMap(r=>r.days)),zeros=req.filter(d=>zeroDays.has(d)&&!cov.has(d)),cmp=comparison(rs,zeros);
   const crossing=[...reports,...(D.intervalos_sin_desglose||[])].some(r=>r.inicio<=bucket.fin&&r.fin>=bucket.inicio),zeroStatus=!rs.length?(zeros.length?'verificado':grain==='Día'&&bucket.inicio<cutoff&&!crossing?'provisional':''):'';
   zeros.forEach(d=>cov.add(d));if(collect){req.forEach(d=>requested.add(d));cov.forEach(d=>covered.add(d));zeros.forEach(d=>summaryZeros.add(d));}
   const dr=chooseReports(bucket.inicio,bucket.fin,'Día');if(collect){dr.flatMap(r=>r.days).forEach(d=>dailyCovered.add(d));req.filter(d=>zeroDays.has(d)).forEach(d=>dailyCovered.add(d));}
   for(const r of rs){if(collect)ids.add(r.id);sum(total,totals.get(r.id)||blank());}
   let status=cov.size+'/'+req.length+' días';
   if(rs.some(r=>r.resumen_mensual))status+=' · resumen mensual · detalle '+new Set([...dr.flatMap(r=>r.days),...req.filter(d=>zeroDays.has(d))]).size+'/'+req.length;
   if(!rs.length)status=zeroStatus?status+(zeroStatus==='verificado'?' · cero verificado':' · sin registro (provisional)'):crossing?'Sin desglose':'Sin datos';
   else if(zeros.length)status+=' · '+zeros.length+' cero(s) verificado(s)';
   const price=net()?null:paidPrice(rs.flatMap(r=>byReport.get(r.id)||[]));
   return {...bucket,precio_medio:net()?ratio(total.centimos/100,total.unidades):price.actual,precio_base:cmp.ok?(net()?ratio(total.base_centimos/100,total.base_unidades):price.base):null,zero_status:zeroStatus,
    unidades:rs.length||zeroStatus?total.unidades:null,soles:rs.length||zeroStatus?total.centimos/100:null,base_unidades:cmp.ok?total.base_unidades:null,base_soles:cmp.ok?total.base_centimos/100:null,cobertura:status,
    fechas_actuales:compactDates([...rs.flatMap(r=>r.days),...zeros]),fechas_base:cmp.ok?compactDates([...rs.flatMap(r=>r.baseDays),...zeros.map(d=>pairedZeros[d])]):''};
  });
  const summary=makeRows(D.grain_summary||origin.escala,true),curve=state.grain===(D.grain_summary||origin.escala)?summary:makeRows(state.grain);
  const offset=state.baseOffset,summaryGrain=D.grain_summary||origin.escala,detail=state.detailGrain===state.grain?curve:makeRows(state.detailGrain);
  D.filas=offset>1?(historyCurve(detail,byReport,offset,state.detailGrain)||detail):detail;
  D.curva=historyCurve(curve,byReport,offset,state.grain)||curve;
  chosen=reports.filter(r=>ids.has(r.id));let cmp=comparison(chosen,[...summaryZeros]);const active=filtered.filter(r=>ids.has(r.report_id)),total=active.reduce(sum,blank()),hasValues=ids.size||summaryZeros.size,sales=hasValues?total.centimos/100:null,units=hasValues?total.unidades:null,share=hasValues?shareCents(total.centimos)/100:null;
  let priorRecords=[],priorAll=[],price=net()?null:paidPrice(active);
  if(offset>1){
   const rows=historyCurve(summary,byReport,offset,summaryGrain)||[],picked=rows.flatMap(r=>r._historySelected||[]),hc=rows.reduce((t,r)=>t+(r._historyCovered||0),0),he=rows.reduce((t,r)=>t+(r._historyExpected||0),0);
   const sourceMap=new Map();for(const r of picked){if(r.source!=='actual'&&r.source!=='base')continue;if(!sourceMap.has(r.id))sourceMap.set(r.id,new Set());sourceMap.get(r.id).add(r.source);}
   priorAll=records.flatMap(v=>[...(sourceMap.get(v.report_id)||[])].map(source=>({...v,centimos:0,unidades:0,base_centimos:source==='actual'?v.centimos:v.base_centimos,base_unidades:source==='actual'?v.unidades:v.base_unidades,_pastSource:source})));
   priorRecords=priorAll.filter(r=>matches(r));const past=priorRecords.reduce(sum,blank());total.base_centimos=past.base_centimos;total.base_unidades=past.base_unidades;
   cmp={ok:!!(hasValues&&requested.size&&covered.size===requested.size&&he&&hc===he),prior:true,reason:'Comparar contra '+labelBase(offset)+' · cobertura base '+hc+'/'+he+' días. '+(hc===he&&covered.size===requested.size?'Periodos homologados completos.':'Falta cobertura; no se calcula variación.')};
   if(!net())price=paidPrice([...active.map(r=>({...r,base_centimos:0,base_unidades:0})),...priorRecords]);
  }
  K.base_label=labelBase(offset);K.base_historica=offset>1;
  activeRecords=active;
  historicalMovementRows=offset>1&&cmp.ok?priorRecords:[];
  const salesIndex=cmp.ok&&total.base_centimos>0?total.centimos/total.base_centimos:null,unitsIndex=cmp.ok&&total.base_unidades>0?total.unidades/total.base_unidades:null;
  Object.assign(K,{ventas:sales,unidades:units,ventas_base:cmp.ok?total.base_centimos/100:null,unidades_base:cmp.ok?total.base_unidades:null,base_comparable:cmp.ok,base_anio_anterior:cmp.prior,motivo_base:cmp.reason,indice_ventas:salesIndex,indice_unidades:unitsIndex,
   crecimiento_ventas:salesIndex==null?null:salesIndex-1,crecimiento_unidades:unitsIndex==null?null:unitsIndex-1,reportes:chosen.length,conciliados:chosen.filter(r=>r.conciliado).length,
   precio_medio:net()?ratio(sales,units):price.actual,precio_base:cmp.ok?(net()?ratio(total.base_centimos/100,total.base_unidades):price.base):null,precio_importe:net()?sales:price.centimos/100,precio_unidades:net()?units:price.unidades,
   participacion_importe:share,resto_importe:hasValues?(total.centimos-shareCents(total.centimos))/100:null,participacion_por_unidad:net()?ratio(share,units):unitIncome(price.actual),participacion_por_unidad_base:cmp.ok?(net()?ratio(shareCents(total.base_centimos)/100,total.base_unidades):unitIncome(price.base)):null,
   dias:covered.size,dias_solicitados:requested.size,dias_diarios:dailyCovered.size,cobertura_completa:covered.size===requested.size&&requested.size>0,resumenes_mensuales:chosen.filter(r=>r.resumen_mensual).length,meses_por_conciliar:chosen.filter(r=>r.resumen_mensual&&r.detalle_completo&&!r.detalle_coincide).length,sku:hasValues?new Set(active.filter(r=>r.unidades||r.centimos).map(r=>r.sku)).size:null,tiendas:hasValues?new Set(active.filter(r=>r.unidades||r.centimos).map(r=>r.tienda)).size:null});

  function groupRows(key,source){const group=new Map();for(const row of source){const label=row[key]||(key==='linea'?'Sin ficha':'Sin clasificar');if(!group.has(label))group.set(label,{etiqueta:label,...blank(),pendientes:0,rows:[]});const item=group.get(label);sum(item,row);item.rows.push(row);item.pendientes+=row.pendiente||0;}return [...group.values()].map(({rows,...r})=>({...r,precio_medio:net()?ratio(r.centimos/100,r.unidades):paidPrice(rows).actual,precio_base:cmp.ok?(net()?ratio(r.base_centimos/100,r.base_unidades):paidPrice(rows).base):null,total:r.centimos/100,base:r.base_centimos/100,comparable:cmp.ok}));}
  function pairSource(current,past){return offset>1?[...current.map(r=>({...r,base_centimos:0,base_unidades:0})),...(cmp.ok?past:[])]:current;}
  rankings={};chartContext={};
  const activePeriod=periodRecords,scopes=new Map();
  for(const key of Object.keys(chartNames)){
   rankings[key]=groupRows(key,pairSource(active,priorRecords));
   if(!state.filters[key]?.length)continue;
   const l=key;
   if(!scopes.has(l))scopes.set(l,activePeriod.filter(r=>chartMatches(r,key)));
   chartContext[key]=groupRows(key,pairSource(scopes.get(l),priorAll.filter(r=>chartMatches(r,key))));
  }
  for(const key of ['familia','sku','sku_padre','temporada','categoria'])rankings[key]=groupRows(key,pairSource(active,priorRecords));
  D.rankings=rankings;D.desde=state.desde;D.hasta=state.hasta;D.escala=state.grain;D.meses=[...state.months].sort();D.filtros={...origin.filtros,...Object.fromEntries(Object.entries(state.filters).filter(([k,v])=>v.length).map(([k,v])=>[k,v.length===1?v[0]:v]))};
 }
 function renderSummary(){
  $('cards').replaceChildren();
  const list=[
  ['Ventas en soles',money(K.ventas),'Anterior: '+money(K.ventas_base),K.indice_ventas,'Venta / unidad',money(shownPrice(K.precio_medio)),'sales'],
  ['Unidades vendidas',num(K.unidades),'Anterior: '+num(K.unidades_base),K.indice_unidades,'Tiendas con ventas',num(K.tiendas),'units'],
  isExcelComercial?['Precio por unidad',money(shownPrice(K.precio_medio)),'Según el método de precio elegido',null,'Promedio base',money(shownPrice(K.precio_base)),'price']:['Tu ingreso',money(K.participacion_importe),'Sobre las ventas netas del reporte',null,'Tu ingreso / unidad',money(K.participacion_por_unidad),'share'],
  ['Cobertura',K.dias+' / '+K.dias_solicitados+' días','Cobertura general del periodo',null,'Resúmenes mensuales',num(K.resumenes_mensuales),'coverage']];
  for(const [title,value,caption,index,foot,footValue,key] of list){
   const card=add($('cards'),'div',null,'card summary-card');add(card,'small',title,'summary-title');
   add(card,'strong',value,'value summary-value');add(card,'div',caption,'subvalue summary-base');
   if(index!=null){const ring=add(card,'span',pct(index),'compare-ring');ring.style.borderColor=indexColor(index);ring.style.color=indexColor(index);
    const delta=add(card,'strong',(index>1?'▲ ':index<1?'▼ ':'= ')+(index>1?'+':'')+num((index-1)*100,2)+'%','summary-delta');delta.style.color=indexColor(index);
   }
   let sub='';
   if(key==='sales'&&K.ventas_base!=null)sub='Diferencia: '+money(K.ventas-K.ventas_base);
   if(key==='units'&&K.unidades_base!=null)sub='Diferencia: '+num(K.unidades-K.unidades_base)+' unidades';
   if(key==='share')sub='Importe restante: '+money(K.resto_importe);
   if(key==='coverage')sub='Detalle diario: '+K.dias_diarios+' / '+K.dias_solicitados;
   if(!sub&&(key==='sales'||key==='units'))sub='Sin comparación válida';
   const dif=add(card,'div',sub,'subvalue summary-diff');if(index!=null)dif.style.color=indexColor(index);
   const footer=add(card,'div',null,'summary-footer');add(footer,'span',foot);add(footer,'strong',footValue);
  }
   $('averages').replaceChildren();for(const [label,value] of [['Precio promedio de venta por unidad'+priceSuffix(),money(shownPrice(K.precio_medio))],...(!isExcelComercial?[['Ingreso por unidad',money(K.participacion_por_unidad)]]:[])]){const span=add($('averages'),'span',label);add(span,'strong',value);if(label.startsWith('Precio')){const delta=K.precio_medio!=null&&K.precio_base>0?(K.precio_medio/K.precio_base-1)*100:null;add(span,'small',(K.base_anio_anterior?'Año pasado: ':'Periodo base: ') +money(shownPrice(K.precio_base))+(delta==null?'':' · '+(delta>=0?'+':'')+num(delta,2)+'%'));}else{add(span,'small',(K.base_anio_anterior?'Año pasado: ':'Periodo base: ')+money(K.participacion_por_unidad_base));}}
  $('comparison').replaceChildren();for(const [label,actual,base,index] of [['Ventas',K.ventas,K.ventas_base,K.indice_ventas],['Unidades',K.unidades,K.unidades_base,K.indice_unidades]]){const p=add($('comparison'),'p',label+': '+(label==='Ventas'?money(actual):num(actual))+' · Base: '+(label==='Ventas'?money(base):num(base))),b=add(p,'strong',' · '+pct(index));b.style.color=indexColor(index);}if(!K.base_comparable)add($('comparison'),'p',K.motivo_base);
  [...$('cards').children].forEach((el,i)=>attachMetric(el,['sales','units',isExcelComercial?'price':'share','coverage'][i]));[...$('averages').children].forEach((el,i)=>attachMetric(el,i?'income':'price'));
  text('coverage','Cobertura '+K.dias+'/'+K.dias_solicitados+' días. Detalle diario '+K.dias_diarios+'/'+K.dias_solicitados+'. Resúmenes mensuales en uso: '+K.resumenes_mensuales+'.'+(K.meses_por_conciliar?' Hay diferencias por conciliar.':'')+(!K.cobertura_completa?' El periodo tiene cobertura parcial.':''));
  text('scope',date(state.desde)+' al '+date(state.hasta)+' · Escala: '+state.grain);text('filters',Object.entries(D.filtros).filter(([k,v])=>v&&v!=='Todas').map(([k,v])=>(labels[k]||k)+': '+v).join(' · ')||'Todos los productos y tiendas');
  text(message.id='interactive-state',num(K.sku)+' SKU con movimiento · '+num(K.tiendas)+' tiendas · Puedes combinar filtros o tocar las barras. Contenido disponible: '+date(origin.desde)+' al '+date(origin.hasta)+'.');
  chips.replaceChildren();for(const [key,values] of Object.entries(state.filters))for(const value of values){const chip=add(chips,'button',dims[key]+': '+value+' ×');chip.addEventListener('click',()=>{state.filters[key]=state.filters[key].filter(v=>v!==value);refresh();});}
  const model=state.filters.modelo;focus.classList.toggle('no-model',!model.length);focus.replaceChildren();if(model.length){add(focus,'strong','Análisis de '+(model.length>1?'modelos ':'modelo ')+model.join(' + '));add(focus,'div',num(K.unidades)+' unidades · '+money(K.ventas)+' en ventas · Promedio'+priceSuffix()+': '+money(shownPrice(K.precio_medio))+(isExcelComercial?'':' · Tu ingreso por unidad: '+money(K.participacion_por_unidad)));add(focus,'small','Los gráficos de colores, tallas, tiendas y evolución corresponden a este modelo y los demás filtros elegidos.');}else{add(focus,'strong','Explora un modelo');add(focus,'div','Elígelo en los filtros o toca su barra para ver qué colores, tallas y tiendas lo venden más.');}
 }
 function drawCharts(){for(const [key,{graph,toggle,infoButton}] of Object.entries(charts)){
  const stores=key==='tienda',delta=stores&&storeVariation,metric=chartMetric[key],field=metricField(metric),base=metricBase(metric),price=metric==='precio';
  let all=chartRows(key,field);
  if(delta)all=all.sort((a,b)=>{const x=a.comparable&&a[base]!=null&&a[field]!=null?a[field]-a[base]:null,y=b.comparable&&b[base]!=null&&b[field]!=null?b[field]-b[base]:null;return (x==null)-(y==null)||(x!=null&&y!=null?((x>=0)-(y>=0)||(x<0?x-y:y-x)):0)||String(a.etiqueta).localeCompare(String(b.etiqueta));});
  const scrollTop=graph.scrollTop,scrollLeft=graph.scrollLeft;
  const rows=all,total=price?null:all.reduce((acc,r)=>acc+Number(r[field]||0),0);
  graph.replaceChildren();infoButton.hidden=true;if(!rows.length){add(graph,'div',delta?'Sin datos comparables para calcular la variación.':'Sin datos para los filtros elegidos.','empty');continue;}
  graph.classList.toggle('store-columns',stores);if(stores)graph.style.setProperty('--stores',Math.max(1,rows.length));
  const vals=rows.map(r=>delta?(r.comparable&&r[field]!=null&&r[base]!=null?r[field]-r[base]:null):r[field]),known=vals.filter(v=>v!=null),lo=Math.min(0,...known),hi=Math.max(0,...known),span=hi-lo||1,zero=(0-lo)/span*100;
  if(stores)add(graph,'div',delta?'Actual menos base · rojo: caída · verde: aumento':(price?'Precio promedio'+priceSuffix():'Participación en '+(metric==='unidades'?'unidades':'soles'))+' · '+rows.length+' tiendas','chart-caption');
  rows.forEach((r,i)=>{
   const value=vals[i],selected=isSelected(key,r.etiqueta),color=delta?(value==null?'var(--muted)':value<0?'var(--red,#c94850)':value>0?'var(--green,#299264)':'var(--muted)'):indexColor(r.comparable&&r[base]>0&&r[field]!=null?r[field]/r[base]:null);
   const button=add(graph,'button',null,'bar-row');button.type='button';button.dataset.value=r.etiqueta;button.dataset.dimension=key;button.dataset.lastSelection=String(lastSelection[key]===r.etiqueta);button.setAttribute('aria-pressed',String(selected));
   button.title=rankInfo(r)+(stores&&!delta&&!price&&total>0?'\nParticipación: '+pct(value/total):'');
   const rowHead=add(button,'span',null,'bar-heading');add(rowHead,'span',r.etiqueta,'bar-name');add(rowHead,'strong',(delta&&value>0?'+':'')+metricFmt(metric,value),'bar-value');
   const track=add(button,'span',null,'bar-track'),pos=value==null?zero:(value-lo)/span*100;track.style.setProperty('--bottom',Math.min(zero,pos)+'%');track.style.setProperty('--zero',zero+'%');track.style.setProperty('--lo',Math.min(zero,pos)+'%');track.style.setProperty('--size',(value==null?0:Math.abs(value)/span*100)+'%');track.style.setProperty('--bar',color);
   if(stores&&!delta&&!price&&total>0)add(button,'span',pct(value/total),'bar-share');
   if(r.comparable&&r[base]>0&&r[field]!=null&&!delta){const badge=add(button,'span',pct(r[field]/r[base]),'bar-index');badge.style.color=color;}
   button.addEventListener('click',()=>selectRow(key,r.etiqueta));
   button.addEventListener('contextmenu',e=>{e.preventDefault();showDetails(r.etiqueta,rankInfo(r));});
  });
  const selectedRows=rows.filter(r=>isSelected(key,r.etiqueta));
  infoButton.hidden=!selectedRows.length;
  graph.scrollTop=scrollTop;graph.scrollLeft=scrollLeft;if(activeRank===graph&&stores)deactivateRank();if(!stores)requestAnimationFrame(()=>revealRank(graph));
 }}
  function renderDetail(){
  const group=detailGroup.value,q=$('search').value.trim().toLocaleLowerCase(),head=$('details').closest('table').querySelector('thead tr');
  const period=group==='periodo';
  const headings=[period?'Periodo':'Nombre','Unidades actuales','Unidades base','Ventas actuales S/','Ventas base S/','Precio promedio actual S/'+priceSuffix(),'Precio promedio base S/'+priceSuffix(),period?'Tu participación S/':'Variación ventas',period?'Cobertura':'Ingreso por unidad'];const omit=isExcelComercial?(period?[7]:[8]):[];
  head.replaceChildren();headings.forEach((t,i)=>{if(!omit.includes(i))add(head,'th',t);});$('details').replaceChildren();detailRows=[];
  function append(vals,formatted,tip,key,value){
   detailRows.push(vals.filter((_,i)=>!omit.includes(i)));const tr=add($('details'),'tr');
   formatted.forEach((v,i)=>{if(!omit.includes(i)){const td=add(tr,'td',v);td.dataset.label=headings[i];}});
   tr.title=tip||formatted.map((cell,i)=>headings[i]+': '+cell).join('\n');
   if(key){
    tr.dataset.value=value;
    const selected=isSelected(key,value);
    if(selected)for(const cell of tr.cells){cell.style.boxShadow='inset 0 -1px #d7a51d';}
    tr.style.cursor='pointer';tr.tabIndex=0;tr.setAttribute('aria-selected',String(selected));
    tr.addEventListener('click',()=>selectRow(key,value));
    tr.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();selectRow(key,value);}});
   }
  }
  const decimal=v=>v==null?'—':num(v,2);
  if(period){
   for(const r of D.filas.filter(r=>(r.periodo+' '+r.inicio+' '+r.fin+' '+r.cobertura).toLocaleLowerCase().includes(q))){
    const vals=[r.periodo,r.unidades,r.base_unidades,r.soles,r.base_soles,shownPrice(r.precio_medio),shownPrice(r.precio_base),share(r),r.cobertura];
    append(vals,[vals[0],num(vals[1]),num(vals[2]),...vals.slice(3,8).map(decimal),vals[8]],null);
   }
  }else for(const r of [...(rankings[group]||[])].sort((a,b)=>b.total-a.total).filter(r=>String(r.etiqueta).toLocaleLowerCase().includes(q))){
   const change=r.comparable?valueDiff(r.total,r.base):null;
   const income=net()?ratio(shareCents(r.centimos)/100,r.unidades):unitIncome(r.precio_medio);
   const vals=[r.etiqueta,r.unidades,r.comparable?r.base_unidades:null,r.total,r.comparable?r.base:null,shownPrice(r.precio_medio),shownPrice(r.precio_base),change,income];
   append(vals,[vals[0],num(vals[1]),num(vals[2]),...vals.slice(3,7).map(decimal),pct(change),decimal(income)],rankInfo(r),state.filters[group]?group:null,r.etiqueta);
  }
 }

 const movementsCard=add(document.querySelector('main'),'section',null,'card movements-card');
 movementsCard.hidden=true;add(movementsCard,'h2','Ventas por fecha, tienda y SKU');
 add(movementsCard,'p','Detalle del reporte original: fecha o intervalo reportado, no tickets ni ventas individuales. Se conservan las devoluciones y los valores base cuando son comparables.','muted');
 const movementControls=add(movementsCard,'div',null,'tools movement-controls');
 const movementQuery=add(movementControls,'input');movementQuery.type='search';movementQuery.placeholder='Buscar SKU, tienda, fecha, modelo, color...';movementQuery.setAttribute('aria-label','Buscar movimientos');
 const movementOrder=add(movementControls,'select');movementOrder.setAttribute('aria-label','Ordenar movimientos');
 for(const [value,title] of [['fecha','Fecha reciente'],['sku','SKU'],['tienda','Tienda'],['venta','Mayor importe'],['unidades','Más unidades'],['precio','Mayor precio']]){const o=add(movementOrder,'option',title);o.value=value;}
 const movementCSV=add(movementControls,'button','Descargar CSV');movementCSV.type='button';
 const movementStatus=add(movementsCard,'p',null,'muted');
 const movementWrap=add(movementsCard,'div',null,'table-wrap movement-table');
 const movementTable=add(movementWrap,'table'),movementHead=add(add(movementTable,'thead'),'tr'),movementBody=add(movementTable,'tbody');
 const movementCols=[['fecha','Fecha / rango actual'],['fecha_base','Fecha / rango base'],['tienda','Tienda'],['sku','SKU'],['descripcion','Descripción'],['modelo','Modelo'],['linea','Línea'],['color','Color'],['talla','Talla'],['temporada','Temporada'],['unidades','Unid. actual'],['venta','Importe actual S/'],['precio','S/ por unid. actual'],['unidades_base','Unid. base'],['venta_base','Importe base S/'],['precio_base','S/ por unid. base'],['variacion','Var. precio %']];
 for(const [,caption] of movementCols)add(movementHead,'th',caption);
 const movementMore=add(movementsCard,'button','Mostrar más');movementMore.type='button';
 let movementRows=[],movementOffset=0,movementTimer=0;
 const fmtMovement=(key,val)=>val==null?'–':key==='variacion'?(val>=0?'+':'')+num(val,2)+'%':['venta','precio','venta_base','precio_base'].includes(key)?num(val,2):['unidades','unidades_base'].includes(key)?num(val,Number.isInteger(val)?0:2):String(val);
 const spanDate=(a,b)=>a?(a===b||!b?a:a+' a '+b):null;
 function renderMovements(){
  const selectedReports=new Map(chosen.map(r=>[r.id,r])),comparable=K.base_comparable&&state.baseOffset===1;
  const tokens=movementQuery.value.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean);
  movementRows=activeRecords.filter(r=>r.centimos||r.unidades||(comparable&&(r.base_centimos||r.base_unidades))).map(r=>{
   const rep=selectedReports.get(r.report_id),price=r.unidades>0&&r.centimos>0?r.centimos/100/r.unidades:null,prior=comparable&&r.base_unidades>0&&r.base_centimos>0?r.base_centimos/100/r.base_unidades:null;
   return {...r,fecha:spanDate(rep?.inicio,rep?.fin),fecha_base:comparable?spanDate(rep?.base_inicio,rep?.base_fin):null,venta:r.centimos==null?null:r.centimos/100,precio:price,unidades_base:comparable?r.base_unidades:null,venta_base:comparable&&r.base_centimos!=null?r.base_centimos/100:null,precio_base:prior,variacion:price!=null&&prior>0?(price/prior-1)*100:null};
  }).concat(historicalMovementRows.map(r=>{const pool=D.historico_multianual?.[state.baseOffset]||[],period=pool.find(x=>x.id===r.report_id&&x.source===r._pastSource);return {...r,fecha:null,fecha_base:spanDate(period?.inicio,period?.fin),unidades:null,venta:null,precio:null,venta_base:r.base_centimos/100,precio_base:r.base_unidades>0&&r.base_centimos>0?r.base_centimos/100/r.base_unidades:null,variacion:null};})).filter(r=>!tokens.length||tokens.every(t=>[r.fecha,r.fecha_base,r.tienda,r.sku,r.descripcion,r.modelo,r.linea,r.color,r.talla,r.temporada].join(' ').toLocaleLowerCase().includes(t)));
  const order=movementOrder.value,alphabetic=['sku','tienda'].includes(order);
  movementRows.sort((a,b)=>alphabetic?String(a[order]||'').localeCompare(String(b[order]||''),'es',{numeric:true}):order==='fecha'?String(b.fecha||'').localeCompare(String(a.fecha||'')):(b[order]??-Infinity)-(a[order]??-Infinity));
  movementBody.replaceChildren();movementOffset=0;appendMovements();
 }
 function appendMovements(){
  for(const r of movementRows.slice(movementOffset,movementOffset+100)){
   const tr=add(movementBody,'tr');for(const [key,caption] of movementCols){const td=add(tr,'td',fmtMovement(key,r[key]));td.dataset.label=caption;}
   tr.tabIndex=0;tr.setAttribute('aria-label','Detalle de '+r.sku+' en '+r.tienda);
   const open=()=>showDetails('SKU '+r.sku,movementCols.map(([key,caption])=>caption+': '+fmtMovement(key,r[key])).join('\n'));
   tr.addEventListener('click',open);tr.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();open();}});
  }
  movementOffset=Math.min(movementOffset+100,movementRows.length);movementStatus.textContent=num(movementOffset)+' de '+num(movementRows.length)+' registros · toque una fila para ver detalle';movementMore.hidden=movementOffset===movementRows.length;
 }
 movementMore.addEventListener('click',appendMovements);
 movementQuery.addEventListener('input',()=>{clearTimeout(movementTimer);movementTimer=setTimeout(renderMovements,150);});
 movementOrder.addEventListener('change',renderMovements);
 movementCSV.addEventListener('click',()=>{const quote=v=>'"'+String(typeof v==='string'&&/^[\s]*[=+@-]/.test(v)?"'"+v:v??'').replaceAll('"','""')+'"',rows=[movementCols.map(c=>c[1]),...movementRows.map(r=>movementCols.map(c=>r[c[0]]))],url=URL.createObjectURL(new Blob(['\ufeff'+rows.map(r=>r.map(quote).join(';')).join('\r\n')],{type:'text/csv;charset=utf-8'})),link=document.createElement('a');link.href=url;link.download='Movimientos_ByotSales.csv';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
 const oldCSV=$('csv'),newCSV=oldCSV.cloneNode(true);oldCSV.replaceWith(newCSV);newCSV.addEventListener('click',()=>{const quote=v=>'"'+String(typeof v==='string'&&/^[\s]*[=+@-]/.test(v)?"'"+v:v??'').replaceAll('"','""')+'"',headers=[...$('details').closest('table').querySelectorAll('th')].map(e=>e.textContent),lines=[['Desde',D.desde,'Hasta',D.hasta,'Escala',D.escala],['Filtros',JSON.stringify(D.filtros),'Meses',D.meses.join(', '),'Cálculo',modeLabel()],headers,...detailRows],blob=new Blob(['\ufeff'+lines.map(r=>r.map(quote).join(';')).join('\r\n')],{type:'text/csv;charset=utf-8'}),url=URL.createObjectURL(blob),link=document.createElement('a');link.href=url;link.download='Detalle_filtrado_ByotSales.csv';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
 function refresh(){syncBaseChoice();for(const button of months.children)button.setAttribute('aria-pressed',String(state.months.has(button.dataset.month)));if(!state.desde||!state.hasta||state.desde>state.hasta||state.desde<origin.desde||state.hasta>origin.hasta){message.textContent='Elige un intervalo válido dentro del contenido exportado.';message.classList.add('filter-error');return;}if(!state.months.size){message.textContent='Selecciona al menos un mes.';message.classList.add('filter-error');return;}const periodIds=new Set(buckets(D.grain_summary||origin.escala).flatMap(b=>chooseReports(b.inicio,b.fin,D.grain_summary||origin.escala).map(r=>r.id)));periodRecords=records.filter(r=>periodIds.has(r.report_id));const priority=[...(changedDimension?[changedDimension]:[]),...Object.keys(dims).filter(k=>k!==changedDimension)],accepted={};changedDimension=null;for(const key of priority){if(!state.filters[key].length)continue;const choices=new Set(periodRecords.filter(r=>Object.entries(accepted).every(([k,vals])=>!vals.length||vals.includes(dimValue(r,k)))).map(r=>dimValue(r,key)));state.filters[key]=state.filters[key].filter(v=>choices.has(v));accepted[key]=state.filters[key];}updateBoxes();message.classList.remove('filter-error');liveReset.hidden=!Object.values(state.filters).some(v=>v.length);calculate();renderSummary();drawTrend();drawRanking();drawCharts();renderDetail();}
 reset.addEventListener('click',()=>{state.desde=origin.desde;state.hasta=origin.hasta;state.grain=origin.escala;state.months=new Set(monthOptions);for(const key of Object.keys(dims))state.filters[key]=[];for(const key of ['desde','hasta','grain'])inputs[key].value=state[key];$('search').value='';refresh();});
 $('metric').addEventListener('change',renderDetail);
 const comparisonCard=$('comparison').closest('.card'),rankingCard=$('ranking').closest('.card'),navTabs=add(document.createDocumentFragment(),'nav',null,'report-tabs'),main=document.querySelector('main');
 const overview=[chartControls,$('cards'),focus,chartGrid],quality=[$('averages').parentElement,comparisonCard],rank=[rankingCard],detail=[detailsCard];
 if(isExcelComercial){comparisonCard.querySelectorAll('p.muted').forEach((e,i)=>{if(i===0)e.textContent='Importes comerciales netos de devoluciones y notas de crédito. El precio promedio requiere unidades positivas.';});}
 const variance=add(document.createDocumentFragment(),'section',null,'card variance-panel');detailsCard.before(variance);

 add(variance,'h2','Variación de ventas');add(variance,'p','Qué elementos explican las caídas, cuáles compensan el resultado y dónde conviene prestar atención. Los aportes describen el cambio, no demuestran sus causas comerciales.','muted');
 const varianceNote=add(variance,'p',null,'muted'),varianceKpis=add(variance,'div',null,'cards variance-summary'),varianceBoard=add(variance,'div',null,'variance-board'),varianceViews={};
 for(const [key,title] of [['tienda','Tiendas'],['linea','Líneas'],['modelo','Modelos'],['color','Colores']]){
  const card=add(varianceBoard,'section',null,'card variance-card variance-'+key),head=add(card,'div',null,'tools spread');
  add(head,'h2','Variación por '+title.toLowerCase());const controls=add(head,'div',null,'tools');
  const metric=add(controls,'select');metric.setAttribute('aria-label','Variación por '+title);
  for(const [v,l] of [['soles','Soles'],['unidades','Unidades']]){const o=add(metric,'option',l);o.value=v;}
  const detailBtn=add(controls,'button','Detalle');detailBtn.hidden=true;detailBtn.type='button';
  const summary=add(card,'p',null,'variance-totals'),priority=add(card,'div',null,'variance-priority'),rows=add(card,'div',null,'rank-chart');rows.dataset.variance=key;
  if(key!=='tienda')protectSelection(rows);else rows.classList.add('store-columns');
  varianceViews[key]={metric,summary,priority,rows,detailBtn,selection:[]};metric.addEventListener('change',paintVariance);
  detailBtn.addEventListener('click',()=>{const v=varianceViews[key];if(v.selection.length)showDetails('Variación: '+title,v.selection.join('\n\n'));});
 }
 function varianceData(key,u,useContext=true){
  if(!K.base_comparable||!K.base_anio_anterior)return null;
  const field=u?'unidades':'total',base=u?'base_unidades':'base';
  const source=useContext&&chartContext[key]?chartContext[key]:rankings[key]||[];
  if(source.some(r=>!r.comparable||r[field]==null||r[base]==null))return null;
  const n=v=>u?Math.round(v*1e6):Math.round(v*100),div=u?1e6:100;
  const actual=useContext&&chartContext[key]?source.reduce((t,r)=>t+n(r[field]),0):K[u?'unidades':'ventas']==null?null:n(K[u?'unidades':'ventas']);
  const previous=useContext&&chartContext[key]?source.reduce((t,r)=>t+n(r[base]),0):K[u?'unidades_base':'ventas_base']==null?null:n(K[u?'unidades_base':'ventas_base']);
  const arr=source.map(r=>({original:r,name:r.etiqueta,a:n(r[field]),b:n(r[base])})).filter(r=>r.a||r.b).map(r=>({...r,v:r.a-r.b})).sort((a,b)=>(a.v<0?0:a.v>0?1:2)-(b.v<0?0:b.v>0?1:2)||Math.abs(b.v)-Math.abs(a.v)||a.name.localeCompare(b.name,'es'));
  if(actual==null||previous==null||Math.abs(arr.reduce((t,r)=>t+r.a,0)-actual)>(u?10:0)||Math.abs(arr.reduce((t,r)=>t+r.b,0)-previous)>(u?10:0))return null;
  const gains=arr.reduce((t,r)=>t+Math.max(0,r.v),0),losses=arr.reduce((t,r)=>t+Math.max(0,-r.v),0),net=actual-previous;
  return {actual:actual/div,base:previous/div,gains:gains/div,losses:losses/div,net:net/div,arr:arr.map(r=>({...r,a:r.a/div,b:r.b/div,v:r.v/div,share:r.v<0?(losses?-r.v/losses:null):r.v>0?(gains?r.v/gains:null):null,netShare:net?r.v/net:null}))};
 }
 function variancePriority(data,sign){
  const rows=data.arr.filter(r=>r.v*sign>0).sort((a,b)=>Math.abs(b.v)-Math.abs(a.v)||a.name.localeCompare(b.name,'es'));
  const total=rows.reduce((sum,r)=>sum+Math.abs(r.v),0),priority=[];let accumulated=0;
  const result=rows.map(r=>{const before=accumulated;accumulated+=Math.abs(r.v);const item={...r,cumulative:total?accumulated/total:null,priority:total>0&&before/total<.8-1e-12};if(item.priority)priority.push(item);return item;});
  return {rows:result,priority,count:priority.length,total_count:rows.length,share:total?priority.reduce((t,r)=>t+Math.abs(r.v),0)/total:null};
 }
 function paintVariance(){
  varianceKpis.replaceChildren();
  const store=varianceData('tienda',false,false);
  varianceNote.textContent=K.base_comparable&&K.base_anio_anterior?'Comparación contra '+labelBase(state.baseOffset)+' · '+K.dias+'/'+K.dias_solicitados+' días · Rojo: caída · Verde: aumento':'Sin comparación anual válida. '+(K.motivo_base||'Selecciona un periodo con datos comparables.');
  const lead=store?.arr.filter(r=>r.v<0).sort((a,b)=>a.v-b.v)[0];
  const signed=(fmt,v)=>v==null?'–':(v>0?'+':'')+fmt(v);
  for(const [label,value,caption] of [['Diferencia neta',signed(money,store?.net),'Actual menos '+labelBase(state.baseOffset)],['Periodo actual',money(store?.actual),'Ventas registradas'],[labelBase(state.baseOffset),money(store?.base),'Mismos días comparables'],['Mayor caída por tienda',lead?.name||'–',lead?signed(money,lead.v)+' · '+pct(lead.share)+' de las caídas':'Sin caída identificada']]){const c=add(varianceKpis,'div',null,'card');add(c,'small',label);add(c,'strong',value,'value');add(c,'div',caption,'subvalue');}
  for(const [key,view] of Object.entries(varianceViews)){
   const {metric,summary,priority,rows,detailBtn}=view,scroll=rows.scrollTop,u=metric.value==='unidades',fmt=u?num:money,data=varianceData(key,u);
   rows.replaceChildren();priority.replaceChildren();detailBtn.hidden=true;view.selection=[];
   if(!data){summary.textContent='El desglose no cuadra con totales o no existe comparación anual válida; no se estima.';continue;}
   summary.textContent='Neta: '+signed(fmt,data.net)+' · Aumentos: '+signed(fmt,data.gains)+' · Caídas: '+signed(fmt,-data.losses)+(chartContext[key]?' · contexto del gráfico':'');
   const priorities=[[-1,'Atención prioritaria','var(--red)'],[1,'Compensaciones','var(--green)']].map(([sign,label,color])=>({label,color,...variancePriority(data,sign)}));
   const priorityNames=new Map(priorities.flatMap(g=>g.rows.map(r=>[r.name,r])));
   for(const g of priorities){
    const line=add(priority,'div',null,'priority-summary');const title=add(line,'strong',g.count?g.label+': '+g.count+' de '+g.total_count+' explican '+pct(g.share):g.label+': sin cambios');title.style.color=g.color;
    if(g.count)add(line,'div',g.priority.slice(0,3).map(x=>x.name).join(', ')+(g.count>3?' y '+(g.count-3)+' más':''));
   }
   if(data.losses)add(priority,'p','Los aumentos compensan '+pct(data.gains/data.losses)+' de las caídas.','muted');
   const allDetails=add(priority,'button','Ver desglose completo');allDetails.type='button';allDetails.addEventListener('click',()=>showDetails('Prioridades de variación',priorities.map(g=>g.label+'\n'+g.rows.map(r=>(r.priority?'Prioridad · ':'')+r.name+' | '+signed(fmt,r.v)+' | Aporte: '+pct(r.share)+' | Acumulado: '+pct(r.cumulative)).join('\n')).join('\n\n')));
   if(key==='tienda')rows.style.setProperty('--stores',Math.max(1,data.arr.length));
   const max=Math.max(1,...data.arr.map(r=>Math.abs(r.v)));
   for(const x of data.arr){
    const detail=rankInfo(x.original)+'\nDiferencia: '+signed(fmt,x.v)+'\n'+(x.share==null?'–':pct(x.share))+(x.v<0?' de las caídas.':' de los aumentos.')+'\n'+(x.netShare==null?'–':pct(x.netShare))+' de la variación neta (puede superar 100 % por compensaciones).';
    const button=add(rows,'button',null,'bar-row');button.type='button';button.dataset.value=x.name;button.dataset.lastSelection=String(lastSelection[key]===x.name);button.setAttribute('aria-pressed',String(isSelected(key,x.name)));button.title=detail;
    const h=add(button,'span',null,'bar-heading');add(h,'span',x.name,'bar-name');add(h,'strong',signed(fmt,x.v),'bar-value');
    const bar=add(button,'span',null,'bar-track');bar.style.setProperty('--zero','50%');bar.style.setProperty('--lo',x.v<0?(50-50*Math.abs(x.v)/max)+'%':'50%');bar.style.setProperty('--bottom',x.v<0?(50-50*Math.abs(x.v)/max)+'%':'50%');bar.style.setProperty('--size',(50*Math.abs(x.v)/max)+'%');bar.style.setProperty('--bar',x.v<0?'var(--red,#c94850)':'var(--green,#299264)');
    const rankPriority=priorityNames.get(x.name);add(button,'span',(rankPriority?.priority?'Prioridad · ':'')+(x.share==null?'–':pct(x.share))+(x.v<0?' de las caídas':' de los aumentos'),'bar-share');
    if(rankPriority)add(button,'span','Acumulado '+pct(rankPriority.cumulative),'bar-index');
    button.addEventListener('click',()=>selectRow(key,x.name));button.addEventListener('contextmenu',e=>{e.preventDefault();showDetails(x.name,detail);});
    if(isSelected(key,x.name))view.selection.push(detail);
   }
   detailBtn.hidden=!view.selection.length;if(!data.arr.length)add(rows,'p','No hay cambios con este filtro.','muted');rows.scrollTop=scroll;requestAnimationFrame(()=>revealRank(rows));
  }
 }
 window.rtVariance=(key,units=false)=>{const data=varianceData(key,units,false);return data?{...data,priorities:{losses:variancePriority(data,-1),gains:variancePriority(data,1)}}:null;};
 const graphsShell=document.querySelector('.graphs');graphsShell.after(navTabs);graphsShell.parentElement.insertBefore(navTabs,$('cards'));
 // Move cards out of the old two-column wrapper so each tab occupies the full report width.
 graphsShell.before(rankingCard,comparisonCard);graphsShell.remove();
 const reportPages=[['Panel visual',overview],...(!isExcelComercial?[['Variación de ventas',[variance]]]:[]),['Detalle por periodo',detail],['Ventas por SKU',[movementsCard]],['KPI y calidad',quality],['Rankings completos',rank]];
 let currentPage=0;
 function selectPage(i){deactivateRank();currentPage=i;reportPages.forEach(([title,sections],j)=>{for(const section of sections)section.hidden=j!==i;navTabs.children[j].setAttribute('aria-pressed',String(j===i));});if(isExcelComercial)variance.hidden=true;if(i===0)requestAnimationFrame(()=>{redrawTrend();for(const c of Object.values(charts))revealRank(c.graph);});if(reportPages[i][0]==='Rankings completos')requestAnimationFrame(()=>revealRank($('ranking')));if(reportPages[i][0]==='Variación de ventas')paintVariance();if(reportPages[i][0]==='Ventas por SKU')renderMovements();}
 reportPages.forEach(([title],i)=>{const btn=add(navTabs,'button',title);btn.addEventListener('click',()=>selectPage(i));});
 // Use the same calculation engine for both exports; only the layout changes.
 if(mobileReport){collapse.open=true;}
 const note=$('notice');note.classList.add('export-notice');document.querySelector('footer').before(note);
 $('filters').classList.add('scope-line');
 const kpiTable=add(comparisonCard,'div',null,'kpi-list');const kpiRows=[
 ['Ventas netas','ventas','Importes netos del periodo, incluidas devoluciones.',money],
 ['Unidades netas','unidades','Unidades con ajustes y devoluciones.',num],
 ['Ventas del periodo base','ventas_base','Solo si las fechas base son comparables.',money],
 ['Unidades del periodo base','unidades_base','Solo si las fechas base son comparables.',num],
 ['Precio promedio actual','precio_medio','Precio por unidad según el método elegido.',v=>money(shownPrice(v))],
 ['Precio promedio base','precio_base','Precio por unidad del periodo base.',v=>money(shownPrice(v))],
 ['Actual / base ventas','indice_ventas','100 % equivale al periodo base.',pct],
 ['Actual / base unidades','indice_unidades','100 % equivale al periodo base.',pct],
 ['Reportes incluidos','reportes','Reportes vigentes seleccionados para cubrir el intervalo.',num],
 ['Reportes conciliados','conciliados','Reportes seleccionados conciliados con su fuente.',num],
 ['Variación de ventas','crecimiento_ventas','Variación porcentual del periodo contra su base.',pct],
 ['Variación de unidades','crecimiento_unidades','Variación porcentual de unidades contra su base.',pct],
 ['SKU con movimiento','sku','SKU con unidades o importes distintos de cero.',num],
 ['Tiendas con movimiento','tiendas','Tiendas con unidades o importes distintos de cero.',num],
 ['Resúmenes mensuales','resumenes_mensuales','No se duplican los resúmenes con sus días.',num],
 ['Meses por conciliar','meses_por_conciliar','Diferencias pendientes de revisión.',num]];
 if(!isExcelComercial)kpiRows.splice(2,0,['Tu ingreso','participacion_importe','Participación del importe neto, no equivale a utilidad.',money],['Importe restante','resto_importe','Diferencia entre ventas y participación.',money]);
 function paintKpi(){kpiTable.replaceChildren();for(const [title,key,def,fmt] of kpiRows){const row=add(kpiTable,'div',null,'kpi-row');add(row,'strong',title);add(row,'strong',fmt(K[key]));add(row,'small',def);}}

 const oldRefresh=refresh;refresh=function(){oldRefresh();paintKpi();if(currentPage===1&&!isExcelComercial)paintVariance();if(reportPages[currentPage][0]==='Ventas por SKU')renderMovements();trendScale.value=state.grain;detailScale.value=state.detailGrain;};
 refresh();selectPage(0);
 // Estado de solo lectura para verificación local y accesibilidad de los cálculos.
 window.rtReport=()=>({kpis:{...K},filas:D.filas.map(r=>({...r})),curva:D.curva?.map(r=>({...r})),filtros:{...state.filters},meses:[...state.months],grain:state.grain,baseOffset:state.baseOffset,movimientos:activeRecords.length});
})();
