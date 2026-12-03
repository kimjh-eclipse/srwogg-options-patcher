"""Enumerate every authored LOGO utterance in every selectable script variant."""
from pathlib import Path
import sys,json,hashlib
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
sys.path[:0]=[str(ROOT/'option_civil_dependency'),str(ROOT/'option_linear'),str(ROOT),str(ROOT/'upstream_base')]
from pack_io import Pack,Image
from source_image import source_image
from audit_story_layout import loadarc,TARGET
from story_scripts_25 import records,text_at,decode
from inspect_iso import read,u32
PREVIOUS=ROOT/'option_civil_without_beowulf/dist/patcher/OGG_options.bin'

def normalize(s):return s.replace('　',' ').replace('@',' ').strip()

def census(pack=None):
    p=pack or Pack(PREVIOUS);native={}
    with source_image() as f:
        _,es=loadarc(f,14)
        for keys,at,n in es:
            b=read(f,at,n)
            if b[:4]!=b'LOGO':continue
            strings={}
            for r in records(b):
                if r[0]==0x30:
                    try:strings[r[2]]=text_at(b,r[2])
                    except (AssertionError,IndexError):pass
            for k in keys:native[k]=strings
    scripts={}
    for mask in [0,1,2048,2049,4096,4097,6144,8191]:
        with Image(p,mask,TARGET) as f:
            _,es=loadarc(f,14)
            for keys,at,n in es:
                if at in scripts:
                    scripts[at]['masks'].append(mask);continue
                b=read(f,at,n);assert b[:4]==b'LOGO'
                scripts[at]=dict(keys=keys,offset=at,size=n,masks=[mask],blob=b)
    unique={};instances=[];scriptinfo=[]
    for at,s in sorted(scripts.items()):
        b=s.pop('blob');s['authored']=[];key=s['keys'][0];stock=native.get(key,{})
        for i,r in enumerate(records(b)):
            if r[0]!=0x30:continue
            sid=r[2];raw=text_at(b,sid)
            if sid in stock and raw==stock[sid]:continue
            value=decode(raw);norm=normalize(value)
            uid=hashlib.sha256((str(r[4])+':'+norm).encode()).hexdigest()[:16]
            unique.setdefault(uid,dict(id=uid,speaker_key=r[4],text=norm,raw=value,instances=[],reviewed=False))
            instance=dict(script_key=key,script_offset=at,row=i,string_id=sid,uid=uid)
            unique[uid]['instances'].append(instance);s['authored'].append(instance);instances.append(instance)
        scriptinfo.append(s)
    subs=ROOT/'subtitles_27_ko.tsv'
    return dict(pack_sha256=hashlib.sha256(PREVIOUS.read_bytes()).hexdigest(),
                selectable_script_variants=len(scriptinfo),authored_instances=len(instances),unique_utterances=len(unique),
                scripts=scriptinfo,utterances=list(unique.values()),battle_subtitles_source=str(subs))

if __name__=='__main__':
    out=census();(HERE/'census_before.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf8')
    lines=['# Additional dialogue census',f"{out['unique_utterances']} unique utterances / {out['authored_instances']} script instances"]
    for item in out['utterances']:
        where=', '.join(f"{x['script_key']}:{x['string_id']}" for x in item['instances'])
        lines.append(f"{item['id']} [{where}] {item['text']}")
    (HERE/'dialogue_review.txt').write_text('\n'.join(lines),encoding='utf8')
    print({k:out[k] for k in ['selectable_script_variants','authored_instances','unique_utterances']})
