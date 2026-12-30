"""Stockage local indépendant des modules d'apprentissage."""
import csv, hashlib, io, json, re, sqlite3, unicodedata, uuid
from contextlib import contextmanager
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABELS = ('DAR','FR','MIX','AMB','OTHER')
SETS = ('messages',)
TOKEN = re.compile(r"https?://\S+|www\.\S+|[^\W_]+(?:['’][^\W_]+)*|[^\s]", re.I)
FILES = ('human_annotations.csv','human_annotations.jsonl','gold_test.jsonl',
         'annotation_statistics.json','flagged_sentences.csv')
def now():
    return datetime.now(timezone.utc).isoformat()
def stamp():
    return datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')
def dump(x):
    return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def identity(s):
    text=unicodedata.normalize('NFKC',s).casefold().replace('’',"'")
    return ' '.join(TOKEN.findall(text))
def risks(s,ts):
    problems=[]
    if ''.join(s.split())!=''.join(ts):problems.append('Texte et tokens différents')
    if any(t in ("'","’","-","_") for t in ts):problems.append('Séparateur isolé')
    if any(len(t)>35 for t in ts):problems.append('Token long')
    if re.search(r'[\u200b\u200d\ufffd]',s):problems.append('Caractère spécial')
    return problems
def empty(n):
    return dict(labels=['']*n,dates=['']*n,active=0,validated=False,flag=False,
                problem=False,skipped=False,comment='',seconds=0,undo=[],redo=[],updated='')
def accepted(a):
    return a['validated'] and all(a['labels']) and not any(a[k] for k in ('flag','problem','skipped'))
def status(a):
    if a['problem']:return 'tokenization'
    if a['flag']:return 'flagged'
    if a['skipped']:return 'skipped'
    return 'validated' if accepted(a) else 'incomplete'
def check(a,n):
    if set(a)!=set(empty(n)) or len(a['labels'])!=n or len(a['dates'])!=n:raise ValueError('Format invalide')
    if any(l not in ('',*LABELS) for l in a['labels']):raise ValueError('Étiquette invalide')
    if not 0<=a['active']<n or not 0<=a['seconds']<1e9:raise ValueError('Position invalide')
    if any(type(a[k])!=bool for k in ('flag','skipped','problem','validated')):raise ValueError('Statut invalide')
    if a['validated'] and not accepted(a):raise ValueError('Phrase incomplète ou à revoir')
    if not isinstance(a['comment'],str) or len(a['comment'])>4000:raise ValueError('Commentaire trop long')

class Store:
    def __init__(self,folder):
        self.folder=Path(folder)
        self.folder.mkdir(exist_ok=True,parents=True)
        self.path=self.folder/'annotations.sqlite3'
        if self.path.exists():self.backup()
        with self.db() as c:
            c.executescript('''
                CREATE TABLE IF NOT EXISTS items(
                    id INTEGER PRIMARY KEY,collection TEXT,sid TEXT UNIQUE,
                    sentence TEXT,token_list TEXT,signature TEXT,state TEXT,
                    revision INTEGER DEFAULT 0, last_request TEXT);
                CREATE INDEX IF NOT EXISTS signatures ON items(signature);
                CREATE TABLE IF NOT EXISTS resume(collection TEXT PRIMARY KEY, current INTEGER);
                CREATE TABLE IF NOT EXISTS journal(
                    id INTEGER PRIMARY KEY,item INTEGER,previous TEXT,changed TEXT);
                CREATE TABLE IF NOT EXISTS freezes(collection TEXT,version TEXT,sha256 TEXT);
            ''')
    @contextmanager
    def db(self):
        c=sqlite3.connect(self.path,timeout=15)
        c.row_factory=sqlite3.Row
        try:
            with c:yield c
        finally:c.close()
    def backup(self):
        directory=self.folder/'backups'
        directory.mkdir(exist_ok=True)
        file=directory/(stamp()+'.sqlite3')
        with self.db() as c:
            dest=sqlite3.connect(file)
            try:c.backup(dest)
            finally:dest.close()
        return file.name
    def insert(self,c,group,sid,s,ts):
        c.execute('INSERT INTO items(collection,sid,sentence,token_list,signature,state) VALUES(?,?,?,?,?,?)',
                  (group,sid,s,dump(ts),identity(s),dump(empty(len(ts)))))
    def add(self,lines):
        count=dupes=0
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            for line in lines:
                s=line.strip()
                if not s:continue
                if len(s)>3000 or '\x00' in s:raise ValueError('Phrase invalide ou supérieure à 3 000 caractères.')
                if c.execute('SELECT 1 FROM items WHERE signature=?',(identity(s),)).fetchone():
                    dupes+=1;continue
                ts=TOKEN.findall(s)
                self.insert(c,'messages',uuid.uuid4().hex,s,ts)
                count+=1
        return dict(added=count,duplicates=dupes)
    def rows(self,c,group,private=False):
        if group not in SETS:raise ValueError('Collection inconnue')
        for r in c.execute('SELECT * FROM items WHERE collection=? ORDER BY id',(group,)):
            t=json.loads(r['token_list'])
            item=dict(id=r['id'],text=r['sentence'],tokens=t,risks=risks(r['sentence'],t),
                      rev=r['revision'],state=json.loads(r['state']))
            if private:item['sid']=r['sid']
            yield item
    def load(self,group):
        with self.db() as c:
            c.execute('BEGIN')
            cur=c.execute('SELECT current FROM resume WHERE collection=?',(group,)).fetchone()
            return dict(items=list(self.rows(c,group)),current=cur[0] if cur else None,
                        versions=[dict(r) for r in c.execute('SELECT * FROM freezes WHERE collection=? ORDER BY version DESC',(group,))])
    def update(self,q):
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute('SELECT * FROM items WHERE id=?',(q['id'],)).fetchone()
            if not row:raise ValueError('Phrase introuvable')
            if row['last_request']==q['request']:return row['revision']
            if row['revision']!=q['rev']:raise ValueError('Version en conflit. Fermez les autres onglets puis rechargez.')
            a=q['state']
            check(a,len(json.loads(row['token_list'])))
            a['updated']=now()
            j=c.execute('INSERT INTO journal(item,previous,changed) VALUES(?,?,?)',(q['id'],row['state'],a['updated']))
            c.execute('UPDATE items SET state=?,revision=revision+1,last_request=? WHERE id=?',
                      (dump(a),q['request'],q['id']))
            c.execute('INSERT OR REPLACE INTO resume VALUES(?,?)',(row['collection'],q['id']))
        if j.lastrowid%50==0:self.backup()
        return row['revision']+1
    def freeze(self,group,confirmation):
        if confirmation!='FINALISER':raise ValueError('Confirmation explicite nécessaire.')
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            rows=list(self.rows(c,group,True))
            done=sum(accepted(r['state']) for r in rows)
            if not done:raise ValueError('Aucune phrase validée.')
            version=group+'_'+stamp()
            folder=self.folder/'frozen'/version
            folder.mkdir(parents=True,exist_ok=False)
            hashes={}
            for f in FILES:
                content=export(rows,group,f)
                (folder/f).write_bytes(content)
                hashes[f]=hashlib.sha256(content).hexdigest()
            record=dict(version=version,collection=group,created=now(),accepted=done,total=len(rows),hashes=hashes)
            (folder/'manifest.json').write_text(dump(record),encoding='utf8')
            c.execute('INSERT INTO freezes VALUES(?,?,?)',(group,version,hashes['gold_test.jsonl']))
        self.backup()
        return record

def statistics(rows):
    labels=Counter()
    mixed=switches=done=0
    seconds=0
    for r in rows:
        a=r['state']
        if not accepted(a):continue
        done+=1
        seq=a['labels']
        seconds+=a['seconds']
        labels.update(seq)
        mixed+=int({'DAR','FR'}<=set(seq))
        switches+=sum({x,y}=={'DAR','FR'} for x,y in zip(seq,seq[1:]))
    n=sum(labels.values())
    return dict(total=len(rows),completed=done,remaining=len(rows)-done,tokens=n,mixed=mixed,switches=switches,
                average_seconds=seconds/done if done else 0,counts={k:labels[k] for k in LABELS},
                percentages={k:100*labels[k]/n if n else 0 for k in LABELS},
                flagged=sum(r['state']['flag'] or r['state']['problem'] for r in rows))
def export(rows,group,name):
    if name not in FILES:raise ValueError('Export inconnu')
    if name==FILES[3]:return dump(statistics(rows)).encode()
    fields='sentence_id original_sentence token_index original_token human_label annotation_status flagged comment timestamp annotator_id collection token_id tokenization_problem skipped'.split()
    buf=io.StringIO(newline='')
    writer=csv.DictWriter(buf,fieldnames=fields)
    if name.endswith('.csv'):writer.writeheader()
    for r in rows:
        a=r['state']
        flag=a['flag'] or a['problem']
        if name==FILES[4] and not flag:continue
        if name==FILES[2] and not accepted(a):continue
        common=dict(sentence_id=r['sid'],original_sentence=r['text'],annotation_status=status(a),
                    flagged=flag,comment=a['comment'],annotator_id='local-01',collection=group,
                    tokenization_problem=a['problem'],skipped=a['skipped'])
        records=[]
        for i,t in enumerate(r['tokens']):
            entry=dict(token_index=i,original_token=t,human_label=a['labels'][i],
                       timestamp=a['dates'][i] or a['updated'],token_id=f"{r['sid']}:{i}")
            if name==FILES[2]:records.append(entry)
            elif name==FILES[1]:buf.write(dump(common|entry)+'\n')
            else:writer.writerow(common|entry)
        if name==FILES[2]:buf.write(dump(common|dict(timestamp=a['updated'],tokens=records))+'\n')
    return buf.getvalue().encode('utf-8-sig' if name.endswith('.csv') else 'utf8')
