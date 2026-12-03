"""Native animation, routes and preservation checks for the complete repair."""
from pathlib import Path
import sys,struct,json,hashlib
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
sys.path[:0]=[str(HERE),str(ROOT/'option_civil_dependency'),str(ROOT/'option_linear'),str(ROOT)]
from pack_io import Pack,Image
from prepare import PREVIOUS,DIST
from runtime_helpers import rawmaster,ram,machine,TARGET
from inspect_iso import inventory,lice,read,u32
from catalog import u16
from story_scripts_25 import records,decode
from inspect_ingram_text import texts
from audit_story_layout import loadarc

def child(f,slot):
    e=next(e for e in inventory(f) if e['name']=='BATTLE.BIN;1');a=lice(f,e['offset'],e['size']);v=a['entries'][slot]
    return lice(f,v['offset'],v['size'])

def row(m,t,l,k,n):
    i=u16(m.b,m.tables[l][0]+12+k*2);assert i!=65535
    return m.b[m.tables[t][0]+12+i*n:m.tables[t][0]+12+(i+1)*n]

def animations(p,old):
    with Image(old,0,TARGET) as f:
        a=child(f,7)['entries'][0];original=read(f,a['offset'],a['size'])
    with Image(p,8191,TARGET) as f:
        a=child(f,7)['entries'][0];actual=read(f,a['offset'],a['size']);unused,m=rawmaster(f,'SHARED.BIN')
        keys={k for e in child(f,2)['entries'] for k in e['keys']}
    v=machine(ram(p,8191),m.b);obj=0x1780000;table=0x17a0000;c=v.cpu
    c.write(obj+0x20,1,4);c.write(obj+0x24,table,4)
    def resolve(b,bank,motion):
        c.mem[table:table+len(b)]=b
        return c.run(0x18fb80,[obj,bank,motion])
    builtins=[resolve(original,179,i) for i in range(3)]
    swords=[resolve(original,108,i) for i in range(5)]
    assert all(x in keys for x in builtins+swords)
    assert [resolve(original,108,i) for i in range(3)]!=builtins
    checks=[]
    for key in [1177,1178,1347]:
        unit=row(m,'Unit','UTbl',key,100);bank=u16(unit,0x44);assert bank==108
        for weapon in struct.unpack_from('<16H',unit,0x24):
            if weapon==65535:continue
            w=row(m,'Weap','WTbl',weapon,36);motion=w[0x21]
            asset=resolve(actual,bank,motion)
            expected=builtins[weapon-2666] if weapon in [2666,2667,2668] else swords[(weapon-3280) if key==1347 else weapon-2661]
            assert asset==expected,(key,weapon,motion,asset,expected)
            checks.append(dict(unit=key,weapon=weapon,motion=motion,asset=asset))
    for i in range(3):assert resolve(actual,179,i)==resolve(actual,179,5+i)==builtins[i]
    allowed={bank*144+4+slot*2+i for bank in [108,179] for slot in [5,6,7] for i in [0,1]}
    assert {i for i,(x,y) in enumerate(zip(original,actual)) if x!=y}<=allowed
    with Image(p,0,TARGET) as f:
        a=child(f,7)['entries'][0];assert read(f,a['offset'],a['size'])==original
    return dict(native_resolver='0x18FB80',verified_weapon_routes=len(checks),builtin_assets=builtins,sword_assets=swords,
                original_wrong_routes_reproduced=True,unrelated_banks_preserved=True,option_off_original=True,cases=checks)

def routes(p):
    expected_order=json.loads((ROOT/'linear_route_prepared.json').read_text(encoding='utf8'))['order'];out=[]
    for mask in [a|b|c for a in [0,1] for b in [0,2048] for c in [0,4096]]:
        with Image(p,mask,TARGET) as f:
            es=loadarc(f,14)[1];blobs={k:read(f,at,n) for ks,at,n in es for k in ks if 2001<=k<=2070}
            assert 2040 not in blobs
            edges={}
            for key,b in blobs.items():
                targets={r[2]+2000 for r in records(b) if r[0]==0xa1 and r[2]<0x80000000}
                if len(targets)==1:edges[key]=targets.pop()
            regional=bool(mask&2048);civil=bool(mask&1 and regional)
            late=[2032]+([2035,2036,2037,2038,2039] if regional else [])+[2033]+([2041,2042,2043,2046,2047,2044,2045] if civil else [])+[2034]
            for a,b in zip(late,late[1:]):assert edges[a]==b,(mask,a,edges.get(a),b)
            unused,m=rawmaster(f,'SHARED.BIN');v=machine(ram(p,mask),m.b)
            total=36+5*regional+7*civil+5*bool(mask&4096)
            assert v.cpu.run(0x2705c0,[v.master,2,34])==total
            for a,b in zip(late,late[1:]):
                r=next(r for r in records(blobs[a]) if r[0]==0xa1 and r[2]==b-2000)
                v.cpu.write(v.diff+0xffc,a-2000,4);assert v.op(r)==14 and v.cpu.read(v.diff+0xffc,4)==b-2000
            if mask&4096:
                edges[2008]=2009;journey=[2001]
                while journey[-1] in edges:
                    dest=edges[journey[-1]];assert dest not in journey;journey.append(dest)
                assert len(journey)==total and journey[-1]==2034,(mask,journey,total)
                start=journey.index(2009);assert journey[start:start+10]==expected_order
            out.append(dict(mask=mask,final_number=total,civil=civil,regional=regional))
    return out

def preservation(p,old):
    from explanation_tables import explanation_records,text_records
    cases=[]
    allowed_weapons=set();balance=json.loads((HERE/'balance_prepared.json').read_text(encoding='utf8'))
    allowed_weapons={d['key'] for d in balance['weapons_and_units'] if 'key' in d}
    allowed_units={d['unit'] for d in balance['weapons_and_units'] if 'unit' in d}
    for mask in [0,1,32,33,64,65,256,257,289,8191]:
        with Image(p,mask,TARGET) as f,Image(old,mask,TARGET) as previous:
            for name in ['SHARED.BIN','IM.BIN']:
                unused,m=rawmaster(f,name);unused,b=rawmaster(previous,name)
                assert m.tables==b.tables
                for tag in m.tables:
                    if tag in ['Unit','Weap']:continue
                    at,size,n=m.tables[tag];end=min([v[0] for v in m.tables.values() if v[0]>at]+[len(m.b)])
                    assert m.b[at:end]==b.b[at:end],(mask,name,tag)
                for tag,lookup,stride,allowed in [('Unit','UTbl',100,allowed_units),('Weap','WTbl',36,allowed_weapons)]:
                    lookupat,unused,n=m.tables[lookup];affected={u16(m.b,lookupat+12+k*2) for k in allowed}
                    for i in range(m.tables[tag][2]):
                        at=m.tables[tag][0]+12+i*stride;x=m.b[at:at+stride];y=b.b[at:at+stride]
                        if not mask&32 or i not in affected:assert x==y,(mask,name,tag,i)
                        if tag=='Weap':assert x[:3]==y[:3] and x[4:8]==y[4:8]
                cases.append((mask,name))
    # Every added pilot's voice IDs and subtitle bytes remain exactly as in
    # the published translation; no unsupported new audio is fabricated.
    keys={d['key'] for ch in json.loads((ROOT/'story_25_prepared.json').read_text(encoding='utf8'))['chapters'] for d in ch['recruits']}
    subtitle_count=unique=0
    with Image(p,8191,TARGET) as f,Image(old,8191,TARGET) as previous:
        ca=child(f,5);cb=child(previous,5);assert not any(1930 in e['keys'] for e in ca['entries'])
        for key in sorted(keys):
            a=next(e for e in ca['entries'] if key in e['keys']);b=next(e for e in cb['entries'] if key in e['keys'])
            raw=read(f,a['offset'],a['size']);assert raw==read(previous,b['offset'],b['size'])
            ts=texts(raw);subtitle_count+=len(ts);unique+=len({x['raw'] for x in ts})
            assert all(not any('\u3040'<=c<='\u30ff' or '\u4e00'<=c<='\u9fff' for c in x['kr']) for x in ts)
    return dict(master_cases=len(cases),unrelated_master_tables_exact=True,SP_skills_explanations_names_preserved=True,
                voice_resource_count=len(keys),voice_rows=subtitle_count,unique_voice_subtitles=unique,existing_audio_and_subtitle_bytes_preserved=True)

def main():
    p=Pack(DIST/'patcher/OGG_options.bin');old=Pack(PREVIOUS)
    out=dict(passed=True,pack_sha256=hashlib.sha256((DIST/'patcher/OGG_options.bin').read_bytes()).hexdigest(),
             animations=animations(p,old),routes=routes(p),preservation=preservation(p,old),live_playthrough=False)
    (HERE/'regression_validation.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf8')
    print({k:v for k,v in out.items() if k not in ['animations','routes']},flush=True)
    print('Native animation routes:',out['animations']['verified_weapon_routes'],'campaign profiles:',len(out['routes']),flush=True)

if __name__=='__main__':main()
