"""Offline dictionary baseline. Run with Python 3.9+."""
import csv
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def load():
    labels = {}
    for filename, label in [('darija', 'DAR'), ('french', 'FR'), ('shared', 'REVIEW')]:
        with (ROOT / (filename + '.csv')).open(encoding='utf-8-sig') as f:
            for row in csv.DictReader(f):
                word = row['word']
                if word in labels:
                    raise ValueError(f'Duplicate entry: {word}. Move overlaps to shared.csv.')
                labels[word] = label
    return labels

LEXICON = load()

def read_extra():
    extra = {}
    with (ROOT / 'extra.csv').open(encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            word = row['word'].strip().lower()
            label = row['label'].strip()
            if not word or word in extra or label not in {'DAR','FR','OTHER','REVIEW'}:
                raise ValueError(f'Check extra.csv entry {word!r}')
            extra[word] = label
    return extra

EXTRA = read_extra()
STUDY = set('examen examens exam controle contrôle cours module fac prof ds tp td proba revision révision maths algo stats rattrapage 3ndna 3andna'.split())
GAMES = set('squad squade duo solo trio ranked game match lobby'.split())

def lookup(text, raw=False):
    tokens = re.findall(r"[^\W_]+|[^\w\s]", unicodedata.normalize("NFC", text))
    words = [t.lower() for t in tokens]
    for i, token in enumerate(tokens):
        w = words[i]
        left = words[i-1] if i else ''
        right = words[i+1] if i+1 < len(words) else ''
        near = set(words[max(0,i-3):i]+words[i+1:i+4])
        label, reason = LEXICON.get(w, 'UNKNOWN'), 'base'
        if not any(c.isalpha() for c in w):
            label, reason = 'OTHER', 'number or symbol'
        elif not raw:
            if w in EXTRA:
                label, reason = EXTRA[w], 'extra.csv'
            if w == 'la':
                if right in {'ma','mabghitch','ma3rftch','bghitch','wakha','safi'}:
                    label, reason = 'DAR', 'possible Darija negation'
                elif LEXICON.get(right) == 'FR' and len(right)>2 and right not in EXTRA:
                    label, reason = 'FR', 'possible article before French word'
            if w in {'ds','td','tp','proba'} and near & STUDY:
                label, reason = 'FR', 'likely French study shorthand'
            if w == 'solo' and ({left,right} & (GAMES-{'solo'})):
                label, reason = 'REVIEW', 'gaming context, language unclear'
        yield token, label, reason

def analyze(text):
    for token, label, _ in lookup(text):
        yield token, label

