"""Local V3.1 detector. Preserve original surface forms in results."""
import re
import v3

# Narrow variant families. Never split arbitrary words starting with a.
def chat_form(word):
    if re.fullmatch(r'(?:gha|ha|a|gh)[ty]k(?:ou|o|u)ne?',word):
        return 'Darija future form of koun'
    if re.fullmatch(r'w(?:a|e)?l{1,2}ah(?:i|e)l{1,2}a',word):
        return 'Darija expression wlah ila'
    if re.fullmatch(r'a+s(?:a|e)(?:h|7)b[iy]',word):
        return 'Darija address a sahbi'
    return None

# These French contractions stay as one surface token. Do not treat every
# apostrophe as French, since a Darija prefix can attach to a French verb.
CLITICS = {'c':{'est','était','etait','étaient'},
           'j':{'ai','avais','aime','adore','arrive','espère','espere','étais'},
           'qu':{'il','elle','on','ils','elles','est'},
           'd':{'accord','ailleurs','abord'},'s':{'il','ils','est'}}

def merge(rows):
    i=0
    while i<len(rows):
        if i+2<len(rows) and rows[i+1][0] in {"'",'’'}:
            a,b,c=(r[0] for r in rows[i:i+3])
            if c.lower() in CLITICS.get(a.lower(),set()):
                yield a+b+c,'FR','French contraction'
                i+=3
                continue
        yield rows[i]
        i+=1

def lookup(text,raw=False,v2=False,guess=False,old=False):
    if raw or v2 or old:
        yield from v3.lookup(text,raw,v2,guess)
        return
    rows=list(v3.lookup(text,guess=guess))
    words=[row[0].lower() for row in rows]
    for i,(t,label,why) in enumerate(rows):
        w=words[i]
        form=chat_form(w)
        if form and w not in v3.WORDS:
            rows[i]=(t,'DAR',form)
        elif w in {'cava','çava'}:
            if t.isupper() and (not i or words[i-1] not in ('nta','nti','wach')):
                rows[i]=(t,'REVIEW','possible acronym or ca va')
            elif i and words[i-1] in {'le','du','un','el'}:
                rows[i]=(t,'REVIEW','possible noun, check context')
            else:
                rows[i]=(t,'FR','informal ca va')
        elif why.startswith('possible typo') and label in {'DAR','FR'}:
            evidence=v3.hint(w)
            if not evidence.startswith(label+' '):
                rows[i]=(t,'REVIEW',why+'; weak or conflicting trigram evidence: '+evidence)
    # Withdraw decisions made from a tentative typo when its reading changes.
    for i,(t,label,why) in enumerate(rows[:-1]):
        if why=='likely article before inferred French word' and rows[i+1][1]!='FR':
            rows[i]=(t,'REVIEW','uncertain following word')
    yield from merge(rows)

def analyze(text):
    for token,label,_ in lookup(text):
        yield token,label

