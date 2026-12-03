"""Wrap Korean dialogue by displayed glyph width and phrase boundaries.

The official OGG scripts use at most 27 full-width cells per line. These
additional lines use a 26-cell margin, three lines, and the 128-byte buffer.
ASCII glyphs occupy half a cell; Korean glyphs and full-width spaces one.
"""
import re
from functools import lru_cache
from story_scripts_25 import encode,decode

PROTECTED=['마오 인더스트리','R-GUN 리바레','G 임팩트 스테이크','휴케바인 Mk-3 R',
           '빌트팔켄 L','고성능 전자두뇌','강철의 혼','용자의 인','메가 부스터',
           '메가 제네레이터','히류 개','화이트 스타','소디안 중심부']

def cells(s):return sum(1 if ord(c)<128 else 2 for c in s)

def format_text(text):
    text=' '.join(text.replace('　',' ').replace('@',' ').split())
    text=re.sub(r'(?<=[.!?])(?=[가-힣A-Za-z])',' ',text)
    text=text.replace('정치 세력 연락관：','위원회 연락관：')
    for phrase in PROTECTED:text=text.replace(phrase,phrase.replace(' ','\u0001'))
    words=text.split(' ');words=[w.replace('\u0001','　') for w in words]
    @lru_cache(None)
    def solve(i,left):
        if i==len(words):return (0,0,[])
        if left==0:return None
        best=None
        for j in range(i+1,len(words)+1):
            line='　'.join(words[i:j]);width=cells(line)
            if width>52:break
            tail=solve(j,left-1)
            if tail is None:continue
            # Prefer completed clauses; avoid a dangling word in the last line.
            end=words[j-1][-1:];cost=(52-width)**2
            if j<len(words) and end not in '.!?。！？…,' :cost+=180
            if width<14 and i>0:cost+=600
            candidate=(1+tail[0],cost+tail[1],[line]+tail[2])
            if best is None or candidate[:2]<best[:2]:best=candidate
        return best
    result=solve(0,3);assert result is not None,('dialogue exceeds three lines',text)
    out='@'.join(result[2]);raw=encode(out)
    assert len(raw)<128,('dialogue exceeds buffer',len(raw),out)
    assert decode(raw)==out
    assert not any('\u3040'<=c<='\u30ff' or '\u4e00'<=c<='\u9fff' for c in out)
    return out
