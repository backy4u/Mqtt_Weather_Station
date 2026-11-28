import json,re,sys,time,urllib.request,urllib.parse,os
from concurrent.futures import ThreadPoolExecutor
S=os.path.dirname(os.path.abspath(__file__))
PART={'van','der','de','von','da','di','le','la','del','den','dos','du','ten','ter'}
def get(u):
    for i in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'ref-audit/1.0'}),timeout=40).read().decode('utf8','ignore')
        except Exception: time.sleep(2+2*i)
    return ''
def initials(given):
    given=re.sub('[\u2010\u2011\u2012\u2013]','-',given)
    out=[]
    for part in re.split(r'[\s.]+',given.strip()):
        if not part: continue
        sub=[s for s in part.split('-') if s]
        out.append('-'.join(s[0].upper()+'.' for s in sub if s[0].isalpha()))
    return ''.join(out)
def fam(f): return f.title() if f.isupper() and len(f)>2 else f
def crossref(doi):
    t=get('https://api.crossref.org/works/'+urllib.parse.quote(doi))
    try: a=json.loads(t)['message'].get('author',[])
    except Exception: return None
    res=[]
    for x in a:
        if 'family' in x:
            f=fam(x['family']); g=x.get('given','')
            m=re.match(r'^((?:[A-Z]\.\s*)+)(.+)$',f)      # initial misplaced into the family field
            if m: f=m.group(2); g=(g+' '+m.group(1)).strip()
            res.append(f"{f} {initials(g)}".strip())
        elif 'name' in x: res.append(x['name'])
    return res
def arxiv(i):
    t=get('https://export.arxiv.org/api/query?id_list='+i)
    if '<entry>' not in t: return None
    names=re.findall(r'<name>(.*?)</name>',t.split('<entry>')[1])
    res=[]
    for n in names:
        toks=n.split()
        k=len(toks)-1
        while k>1 and toks[k-1].lower() in PART: k-=1
        res.append(f"{' '.join(toks[k:])} {initials(' '.join(toks[:k]))}")
    return res
ids=set()
for k in ['a1','a2','a3']:
    t=open(f'{S}/{k}_refs.md').read()
    ids|={('doi',d.rstrip('.')) for d in re.findall(r'10\.\d{4,9}/[^\s,;)\]]+',t)}
    ids|={('arxiv',a) for a in re.findall(r'arXiv[:\s]*(\d{4}\.\d{4,5})',t)}
def look(x):
    kind,i=x
    if kind=='doi' and i.lower().startswith(('10.7937','10.18112','10.22937')): return x,None
    return x,(crossref(i) if kind=='doi' else arxiv(i))
with ThreadPoolExecutor(6) as ex: res=dict(ex.map(look,sorted(ids)))
# authors confirmed from the providers' own pages (TCIA, OpenNeuro API, KoreaScience, NER 2025 programme)
manual={('doi','10.7937/tcia.bdgf-8v37'):['Calabrese E.','Villanueva-Meyer J.','Rudie J.','Rauschecker A.','Baid U.','Bakas S.','Cha S.','Mongan J.','Hess C.'],
        ('doi','10.7937/TCIA.709X-DN49'):['Bakas S.','Sako C.','Akbari H.','Bilello M.'],
        ('doi','10.7937/v8h6-8x67'):['Adewole M.','Rudie J.D.','Gbadamosi A.','Zhang D.'],
        ('doi','10.18112/openneuro.ds007045.v2.0.1'):['Filimonova E.','Leone A.','Carbone F.','Zoli M.'],
        ('doi','10.22937/IJCSNS.2025.25.7.4'):['Khand Q.U.','Khan S.','Manzoor A.','Khan M.A.','Qureshi M.B.']}
out={f'{k}|{i}':v for (k,i),v in res.items()}
for (k,i),v in manual.items(): out[f'{k}|{i}']=v
json.dump(out,open(f'{S}/authors.json','w'),indent=0,ensure_ascii=False)
miss=[k for k,v in out.items() if not v]
print(len(out),'ids; missing authors:',miss)
