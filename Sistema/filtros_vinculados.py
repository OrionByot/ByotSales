"""Contextual facets from the reports used by the current query."""
from filtros import filter_values,sql_filters,dimension_expr

ORDER=('tienda','linea','modelo','color','talla','temporada','sku_padre','familia','categoria')

def report_ids(db,start,end,months=None,extra_ranges=()):
    from app import buckets,selected_reports
    ids=set()
    for first,last,selected_months in [(start,end,months)]+[(a,b,None) for a,b in extra_ranges]:
        for a,b,_ in buckets(first,last,'Año'):
            ids.update(r['id'] for r in selected_reports(db,a.isoformat(),b.isoformat(),'Año',selected_months)[0])
    return sorted(ids)

def linked_choices(db,ids,selections,changed=None,fixed=None,load_options=True):
    """Prioritize the user's last choice, then remove incompatible older values.

    Each list excludes its own filter, allowing additional choices in multi mode.
    Different dimensions intersect; values within one dimension form a union.
    """
    keys=[key for key in ORDER if key in selections]
    selected={key:filter_values(selections[key]) for key in keys}
    removed=[]
    def available(key,scope,requested=None):
        if not ids:return []
        expression=dimension_expr(key)
        args=list(ids)
        where='v.report_id IN ('+','.join('?' for _ in ids)+')'
        context={k:v for k,v in scope.items() if k!=key}
        context.update(fixed or {})
        where+=sql_filters(context,args)
        if requested is not None:
            where+=' AND '+expression+' IN ('+','.join('?' for _ in requested)+')'
            args.extend(requested)
        return [r[0] for r in db.execute('SELECT DISTINCT '+expression+' FROM ventas v LEFT JOIN productos p ON p.sku=v.sku WHERE '+where+' AND '+expression+" IS NOT NULL AND TRIM("+expression+")!='' ORDER BY "+expression,args)]
    if ids:
        accepted={}
        priority=([changed] if changed in keys else [])+[k for k in keys if k!=changed]
        for key in priority:
            if not selected[key]:continue
            allowed=set(available(key,accepted,selected[key]))
            kept=[value for value in selected[key] if value in allowed]
            if kept!=selected[key]:removed.append(key)
            selected[key]=kept
            if kept:accepted[key]=kept
    # With no reports preserve the user's selection, but do not invent choices.
    choices={key:available(key,selected) for key in keys} if load_options else {}
    return choices,selected,removed

def refresh_linked_filters(owner,start,end,months=None):
    selections={k:v.get() for k,v in owner.filters.items()}
    sidebar=getattr(owner,'filter_sidebar',None)
    load_options=sidebar is None or sidebar.opened
    owner._linked_filter_range=(start,end,months)
    if not load_options and not any(filter_values(v) for v in selections.values()):
        owner._changed_filter=None
        sidebar.dependency_note.set('')
        sidebar.update_caption()
        return
    extra=[]
    if getattr(owner,'is_custom_comparison',lambda:False)():
        ranges=owner.comparison_ranges();extra=[(ranges['base_inicio'],ranges['base_fin'])]
    ids=report_ids(owner.db,start,end,months,extra)
    offset=getattr(owner,'active_history_offset',lambda:1)()
    if not extra and offset>1:
        from curva_anual import prior_bounds,candidates,choose
        from periodos import period_days
        bounds=prior_bounds(start,end,offset)
        if bounds:
            earlier=None if months is None else {(y-offset,m) for y,m in months}
            selected,covered=choose(candidates(owner.db,*bounds),*bounds,'A\u00f1o',earlier)
            if covered==len(period_days(*bounds,earlier)):
                ids=sorted(set(ids)|{r['id'] for r in selected if r['id']})

    choices,selected,removed=linked_choices(owner.db,ids,selections,getattr(owner,'_changed_filter',None),load_options=load_options)
    owner._changed_filter=None
    for key,box in owner.filter_boxes.items():
        if key in choices:box['values']=['Todas']+choices[key]
        if filter_values(owner.filters[key].get())!=selected[key]:owner.filters[key].set(selected[key] or 'Todas')
    sidebar=getattr(owner,'filter_sidebar',None)
    if sidebar is not None:
        labels={'tienda':'Tienda','linea':'Línea','modelo':'Modelo','color':'Color','talla':'Talla','temporada':'Temporada','sku_padre':'Familia','familia':'Estilo','categoria':'Categoría'}
        sidebar.dependency_note.set('Se ajustaron opciones incompatibles: '+', '.join(labels[k] for k in removed)+'.' if removed else '')
        sidebar.update_caption()
