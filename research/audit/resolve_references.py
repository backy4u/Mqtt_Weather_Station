import json,re,sys,time,urllib.request,urllib.parse
from concurrent.futures import ThreadPoolExecutor
refs=json.load(open('refs.json'))
def get(url,accept=None):
    for i in range(4):
        try:
            r=urllib.request.Request(url,headers={'User-Agent':'ref-audit/1.0'})
            return urllib.request.urlopen(r,timeout=30).read().decode('utf8','ignore')
        except Exception as e:
            err=e; time.sleep(2+3*i)
    return 'ERR '+str(err)
def res(key):
    kind,id_=key.split('|',1)
    if kind=='doi':
        if id_.lower().startswith(('10.7937','10.18112')): return key,{'skip':'DataCite (checked at TCIA/OpenNeuro)'}
        t=get('https://api.crossref.org/works/'+urllib.parse.quote(id_))
        if t.startswith('ERR'): return key,{'error':t}
        m=json.loads(t)['message']
        return key,{'title':(m.get('title') or [''])[0],'year':(m.get('issued',{}).get('date-parts') or [[None]])[0][0],
                    'first':(m.get('author') or [{}])[0].get('family',''),'journal':(m.get('container-title') or [''])[0],
                    'vol':m.get('volume'),'page':m.get('page') or m.get('article-number')}
    t=get('https://export.arxiv.org/api/query?id_list='+id_)
    if '<entry>' not in t: return key,{'error':t[:200]}
    e=t.split('<entry>')[1]
    if '<title>Error</title>' in e: return key,{'error':'arXiv: no such id'}
    title=' '.join(re.search(r'<title>(.*?)</title>',e,re.S).group(1).split())
    names=re.findall(r'<name>(.*?)</name>',e)
    return key,{'title':title,'year':int(re.search(r'<published>(\d{4})',e).group(1)),'first':names[0].split()[-1] if names else ''}
with ThreadPoolExecutor(6) as ex: out=dict(ex.map(res,refs))
json.dump(out,open('resolved.json','w'),indent=1)
print('done',len(out),'errors',sum('error' in v for v in out.values()))
