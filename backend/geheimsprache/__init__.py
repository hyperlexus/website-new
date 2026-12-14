from fractions import Fraction
import hashlib
import json
from pathlib import Path
from functools import lru_cache

ALPHABET = 'abcdefghijklmnopqrstuvwxyz .\0'
MODEL = json.loads(Path(__file__).with_name('model.json').read_text(encoding='utf-8'))

@lru_cache(maxsize=1024)
def weights(context):
    counts = MODEL['1']
    total = sum(counts.values()) + len(ALPHABET)
    probs = {c: Fraction(counts.get(c,0)+1,total) for c in ALPHABET}
    for level in (2,3):
        counts = MODEL[str(level)].get(context[-(level-1):], {})
        total = sum(counts.values())
        probs = {c:(counts.get(c,0)+20*probs[c])/(total+20) for c in ALPHABET}
    return {c:max(1,int(probs[c]*100000)) for c in ALPHABET}

def intervals(prefix,key):
    w = weights(('^^'+prefix)[-2:])
    alphabet = ALPHABET
    if key:
        alphabet = sorted(alphabet,key=lambda c:hashlib.sha256((key+'\0'+prefix+'\0'+c).encode()).digest())
    total = sum(w.values())
    start = 0
    for c in alphabet:
        yield c,Fraction(start,total),Fraction(start+w[c],total)
        start += w[c]

def shortest_percentage(low,high):
    low,high = low*100,high*100
    scale,digits = 1,0
    while True:
        x=low*scale
        n=-(-x.numerator//x.denominator)
        if Fraction(n,scale)<high:
            s=str(n).zfill(digits+1)
            return (s[:-digits]+'.'+s[-digits:] if digits else s)+'%'
        scale*=10
        digits+=1

def encode(message,key=''):
    message=message.lower()
    if any(c not in ALPHABET[:-1] for c in message):
        raise ValueError('Use only a-z, spaces and periods.')
    low,high=Fraction(0),Fraction(1)
    prefix=''
    for char in message+'\0':
        for c,a,b in intervals(prefix,key):
            if c==char:
                width=high-low
                low,high=low+width*a,low+width*b
                break
        prefix+=char
    return shortest_percentage(low,high)

def decode(percentage,key='',max_chars=1000):
    x=Fraction(percentage.strip().removesuffix('%'))/100
    if not 0<=x<1: raise ValueError('Invalid percentage.')
    prefix=''
    for _ in range(max_chars+1):
        for c,a,b in intervals(prefix,key):
            if a<=x<b:
                if c=='\0': return prefix
                x=(x-a)/(b-a)
                prefix+=c
                break
    raise ValueError('No terminator found.')
