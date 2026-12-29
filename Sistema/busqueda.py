"""Matching and responsive searches shared by data selectors."""
import unicodedata

def search_key(value):
    return ' '.join(''.join(c for c in unicodedata.normalize('NFKD',str(value or '')) if not unicodedata.combining(c)).casefold().split())

def matches(value,query):
    value=search_key(value)
    return all(word in value for word in search_key(query).split())

def live_search(widget,variable,callback,delay=180):
    pending=[None]
    def run():pending[0]=None;callback()
    def changed(*_):
        if pending[0] is not None:widget.after_cancel(pending[0])
        pending[0]=widget.after(delay,run)
    trace=variable.trace_add('write',changed)
    def cleanup(event):
        if event.widget is not widget:return
        if pending[0] is not None:widget.after_cancel(pending[0]);pending[0]=None
        variable.trace_remove('write',trace)
    widget.bind('<Destroy>',cleanup,add='+')
