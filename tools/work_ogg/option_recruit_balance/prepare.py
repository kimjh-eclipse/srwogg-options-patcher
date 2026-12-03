"""Author the recruitment/dialogue repair against the immutable published pack."""
from pathlib import Path
import sys,json,struct,hashlib,bisect,itertools,zlib
import copy
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
sys.path[:0]=[str(HERE),str(ROOT/'option_civil_dependency'),str(ROOT/'option_linear'),str(ROOT)]
from pack_io import Pack,Image,setbytes,fingerprint
from audit_story_layout import loadarc,TARGET
from inspect_iso import read,u32
from story_scripts_25 import records,command
from logo import rebuild
from layout import format_text
from review_edits import EDITS

PREVIOUS=ROOT/'option_civil_without_beowulf/dist/patcher/OGG_options.bin'
VERSION='v20261204';DIST=ROOT/('release_'+VERSION)

def diffs(at,old,new):
    assert len(old)==len(new);start=None;out=[]
    for i,(a,b) in enumerate(zip(old,new)):
        if a!=b and start is None:start=i
        if a==b and start is not None:out.append((at+start,bytes(new[start:i])));start=None
    if start is not None:out.append((at+start,bytes(new[start:])))
    return out

def trim(edits,lo,hi):
    out=[]
    for at,b in edits:
        end=at+len(b)
        if end<=lo or at>=hi:out.append((at,b));continue
        if at<lo:out.append((at,b[:lo-at]))
        if end>hi:out.append((hi,b[hi-at:]))
    return out

class Author:
    def __init__(self,pack=None):
        self.old=pack or Pack(PREVIOUS);self.p=copy.deepcopy(self.old);self.base=[bytearray(b) for at,o,b in self.p.regions];self.notes=[]
        self.zero=Image(self.old,0,TARGET)
    def component(self,at,size,fn,extra_bits=()):
        old=read(self.zero,at,size)
        bits=sorted(set(extra_bits)|{bit for bit,es in enumerate(self.old.features) if any(a<at+size and a+len(b)>at for a,b in es)})
        conditional=[(a,b) for c in self.old.conditional for a,b in c['edits'] if a<at+size and a+len(b)>at]
        if size==8:conditional=[] # archive selectors are remapped separately below
        variants={};reports={}
        for local in range(1<<len(bits)):
            mask=sum(1<<bit for j,bit in enumerate(bits) if local&(1<<j));b=bytearray(old)
            for bit in bits:
                if mask&(1<<bit):
                    for a,v in self.old.features[bit]:
                        lo=max(at,a);hi=min(at+size,a+len(v))
                        if lo<hi:b[lo-at:hi-at]=v[lo-a:hi-a]
            value,note=fn(bytes(b),mask);assert len(value)==size,(hex(at),size,len(value))
            if conditional:
                assert b[:4]==value[:4]==b'LOGO'
                assert u32(b,44)==u32(value,44) and u32(b,40)==u32(value,40)
                end=at+u32(b,44)+u32(b,40)*96
                assert all(at+u32(b,44)<=q and q+len(v)<=end for q,v in conditional)
                # Conditional no-ops still address the identical native command rows.
                assert b[u32(b,44):end-at]==value[u32(b,44):end-at]
            variants[mask]=value;reports[mask]=note
        zero=variants[0];newfeatures={bit:diffs(at,zero,variants[1<<bit]) for bit in bits}
        for mask,expected in variants.items():
            actual=bytearray(zero)
            for bit in bits:
                if mask&(1<<bit):
                    for a,b in newfeatures[bit]:actual[a-at:a-at+len(b)]=b
            assert actual==expected,('non-additive transform',hex(at),mask)
        setbytes(self.p.regions,self.base,at,zero)
        for bit,es in enumerate(self.p.features):self.p.features[bit]=trim(es,at,at+size)+newfeatures.get(bit,[])
        self.notes.append(dict(offset=at,size=size,bits=bits,variants=len(variants),detail=reports.get(sum(1<<x for x in bits),reports[0])))
        return reports
    def finish(self):
        self.p.regions=[(at,o,bytes(b)) for (at,o,unused),b in zip(self.p.regions,self.base)]
        self.p.features=[sorted(es) for es in self.p.features]
        for es in self.p.features:
            for (a,b),(c,d) in zip(es,es[1:]):assert a+len(b)<=c,('feature overlap',hex(a),hex(c))
        self.zero.close()
        return self.p

REPLACE={
2003:[
 ('카이','실제 구조 신호','마오 사장인가. 주변은 정리됐다. 착륙해도 좋다.',1090),
 ('린','노심이 무너지기','시험 자료를 받았어. 기술진만 보내기보다는 내가 직접 보는 게 낫겠더군.',1793),
 ('카이','인디리스크 기지','회사를 비워도 괜찮겠나? 당분간 위험한 임무가 이어질 텐데.',1090),
 ('린','시험 요원들의','본사 일은 맡겨 뒀어. 이곳의 정비 상황은 내가 직접 확인할게.',1793),
 ('카이','마오 사장과','좋다. 함께 가자. 다만 사장이라고 무리하는 걸 봐주지는 않겠다.',1090),
 ('린','그쪽의 나는','알겠어. 휴케바인은 내가 몰겠어. 다음 출격 전까지 점검은 끝내 둘게.',1793),
 ('카이','기체만이다','빌트팔켄 L과 아슈세이버, 휴케바인 Mk-3 R이 도착했다. 시험 운용을 맡긴다.',1090),
 ('카이','그라비톤 런처','그라비톤 런처와 G 임팩트 스테이크도 도착했다. 정비반과 운용을 상의해라.',1090),
 ('카이','시시오 블레이드','보급 물자가 도착했다. 시시오 블레이드와 부스트 해머도 들어 있군.',1090),
 ('카이','강철의 혼','강철의 혼과 용자의 인, 고성능 전자두뇌는 정비반에 인계해 두겠다.',1090),
 ('카이','메가 제네레이터','발전기와 추진 장비도 왔다. 다음 출격 전에 필요한 기체에 장착해라.',1090)],
2050:[
 ('린','시험기 응급 정비','생명 유지 장치는 이대로 옮길 수 있어. 대령님, 나머지는 정비실에서 살펴볼게요.',1793),
 ('카이','지원 장비를 인계','수리장치와 보급장치가 도착했다. 다음 작전에는 지원 기체도 준비해라.',1090),
 ('카이','환장 무장 목록','정비반에 장착을 맡겨라. 동료를 엄호할 수 있도록 점검도 잊지 말고.',1090)],
2008:[
 ('이름','본사에서도','린? 직접 나올 줄은 몰랐는데. 회사 일은 괜찮은 거야?',1060),
 ('린','그쪽의 나에게도','걱정하지 마. 네 기체의 운용 기록도 확인하러 왔어. 무리한 흔적이 많더군.',1793),
 ('이름','어느 쪽도','역시 숨길 수가 없네. 그럼 오늘은 사장님께 좋은 기록을 남겨 볼까.',1060)],
2032:[('린','우리도 귀환 좌표','특정한 사람을 부르는 기술은 아니야. 돌아갈 좌표도 아직 찾지 못했어.',1793)],
2034:[('린','본사의 린에게','마오 인더스트리에서도 귀환 연구를 지원할게. 너희가 돌아갈 길을 찾아보자.',1793)]}

def prepare():
    a=Author();p=a.old;sizes={};resources=[]
    census=json.loads((HERE/'census_before.json').read_text(encoding='utf8'))
    utterances={u['id']:u for u in census['utterances']}
    script_overrides={s['offset']:{item['string_id']:format_text(EDITS.get(item['uid'],utterances[item['uid']]['text'])) for item in s['authored']} for s in census['scripts'] if s['authored']}
    story_chapters=json.loads((ROOT/'story_25_prepared.json').read_text(encoding='utf8'))['chapters']
    story_flags={s['key']:tuple(s['flag']) for s in story_chapters if s['arrivals'] or s['recruits']}
    with Image(p,8191,TARGET) as f:
        ua,units=loadarc(f,13);la,logos=loadarc(f,14)
        get=lambda es,k:next(e for e in es if k in e[0])
        _,u4,n4=get(units,2050);b4=read(f,u4,n4);rin=b4[-336:]
        _,u8,n8=get(units,2007);b8=read(f,u8,n8);garuin=next(b8[44+i*336:44+(i+1)*336] for i in range(u32(b8,40)) if u32(b8,44+i*336)==1818)
        _,u3,n3=get(units,2003);b3=read(f,u3,n3)
        # The native chapter-3 allocation has at least 336 bytes of zero padding.
        assert read(f,u3+n3,336)==bytes(336)
        row=bytearray(rin);anchor=next(b3[44+i*336:44+(i+1)*336] for i in range(u32(b3,40)) if u32(b3,48+i*336)==5)
        struct.pack_into('<II',row,16,u32(anchor,16)-2,u32(anchor,20));rin=bytes(row)
        def unit3(b,mask):
            if not mask&1:return b,{'chapter':3,'recruits':[]}
            out=bytearray(b);struct.pack_into('<I',out,40,u32(b,40)+1);out[n3:n3+336]=rin
            return bytes(out),{'chapter':3,'recruits':[1793],'position':[u32(rin,16),u32(rin,20)]}
        a.component(u3,n3+336,unit3,[0]);sizes[(13,u3,True)]=n3+336
        assert read(f,u4+n4,336)==bytes(336)
        old_rin=b4[-336:]
        def unit4(b,mask):
            out=bytearray(b);r=bytearray(garuin);r[16:24]=b[n4-336+16:n4-336+24];out[n4-336:n4]=r
            fallback=bytearray(old_rin);struct.pack_into('<I',fallback,4,33);struct.pack_into('<II',fallback,16,15,17)
            out[n4:n4+336]=fallback;struct.pack_into('<I',out,40,u32(b,40)+1)
            return bytes(out),{'chapter':4,'recruits':[1818],'missing_rin_fallback':1793}
        a.component(u4,n4+336,unit4);sizes[(13,u4,None)]=n4+336
        def unit8(b,mask):
            out=bytearray(b);hits=[i for i in range(u32(b,40)) if u32(b,44+i*336)==1818];assert len(hits)==1
            struct.pack_into('<I',out,44+hits[0]*336+4,33)
            return bytes(out),{'chapter':8,'garuin_missing_only_group':33}
        a.component(u8,n8,unit8)
    for s in census['scripts']:
        if s['authored']:resources.append((s['keys'][0],s['offset'],s['size'],all(mask&1 for mask in s['masks'])))
    for key,at,n,story in resources:
        baseline=read(a.zero,at,n)
        victory_rows=[i for i,r in enumerate(records(baseline)) if r[0]==0xa1 and r[2]<0x80000000]
        winrow=victory_rows[0] if victory_rows else None
        def logo(b,mask,key=key,story=story,at=at,winrow=winrow):
            moves=([(59,7),(63,7)]+([(60,0)] if story else [])) if key==2003 else ([(63,0)]+([(60,1)] if story else [])) if key==2050 else []
            rs=records(b);insert={}
            if key not in [2003,2050] and key in story_flags:
                flag=story_flags[key]
                if any(r[0]==0x93 and r[2:5]==[0x100c1,*flag] for r in rs):moves=[flag]
            if key==2003 and story:
                end=next(i for i,r in enumerate(rs) if r[0]==0xba and r[2:5]==[0x100c1,60,0])
                insert[end]=[command(0x95,0x100bd,1793,0x100c4,0x800f),command(0x91,0x800f,0x8000,0xffffffff,0xdeaddead,0xdeaddead,2),command(0xca,32,250)]
            if key in [2050,2007] and story:
                point=next(i for i,r in enumerate(rs) if r[0]==0xca and r[2]==32)
                insert[point]=[command(0x95,0x100bd,1818,0x100c4,0x800f),command(0x91,0x800f,0x8000,0xffffffff,0xdeaddead,0xdeaddead,2)]
                if key==2007:insert[point].append(command(0xca,33,250))
                else:insert[point][0:0]=[command(0x95,0x100bd,1793,0x100c4,0x800f),command(0x91,0x800f,0x8000,0xffffffff,0xdeaddead,0xdeaddead,2),command(0xca,33,250)]
            repl=REPLACE.get(key,[]) if story else ([x for x in REPLACE.get(key,[]) if x[1] in ['기체만이다','그라비톤 런처','지원 장비를 인계','환장 무장 목록']]+([('카이','시시오 블레이드','보급 물자도 도착했다. 추가 무장과 강화파츠는 정비반에 맡겨 두겠다.',1090)] if key==2003 else []))
            overrides={sid:__import__('story_scripts_25').encode(text) for sid,text in script_overrides[at].items()}
            try:out,note=rebuild(b,moves,repl,insert,overrides,winrow)
            except AssertionError as exc:raise AssertionError((key,hex(at),mask,str(exc))) from exc
            if key in [2003,2050] and story:
                z=bytearray(out);oldbit=0 if key==2003 else 1;newbit=6+oldbit
                for i,r in enumerate(records(out)):
                    if r[0] in [0x93,0xba] and r[2:5]==[0x100c1,60,oldbit]:
                        struct.pack_into('<II',z,u32(z,44)+i*96+12,55,newbit)
                out=bytes(z);note['guard_after']=[55,newbit]
            if key in [2046,2047]:
                z=bytearray(out)
                from story_scripts_25 import text_at
                native_yun=next(r[4] for r in rs if r[0]==0x30 and __import__('story_scripts_25').decode(text_at(b,r[2])).startswith('윤：'))
                own_sids={x['string_id'] for s in census['scripts'] if s['offset']==at for x in s['authored'] if x['uid']=='5743a54692188748'}
                for i,r in enumerate(records(out)):
                    if r[0]==0x30 and r[2] in own_sids:struct.pack_into('<I',z,u32(z,44)+i*96+16,native_yun)
                out=bytes(z)
            assert len(out)<=len(b),('compact resource exceeds allocation',key,len(b),len(out))
            note.update(key=key,story=story,new_size=len(out));sizes[(14,at,None)]=len(out)
            return out+bytes(len(b)-len(out)),note
        a.component(at,n,logo)
    # Update only directory lengths; preserve every existing selector/offset.
    for slot,arc in [(13,ua),(14,la)]:
        for entry in arc['entries']:
            dp=arc['directory']+8+entry['index']*8
            pointers=[]
            for mask in [0,1]:
                with Image(a.old,mask,TARGET) as f:pointers.append(arc['directory']+u32(read(f,dp,8)))
            if not any(s==slot and t in pointers for s,t,st in sizes):continue
            def pointer(b,mask,slot=slot,arc=arc):
                rel,n=struct.unpack('<II',b);at=arc['directory']+rel;new=sizes.get((slot,at,bool(mask&1)),sizes.get((slot,at,None),n))
                return struct.pack('<II',rel,new),{'slot':slot,'target':at,'size':new}
            a.component(dp,8,pointer,[0])
            for condition in a.p.conditional:
                for i,(where,data) in enumerate(condition['edits']):
                    if where==dp:
                        assert len(data)==8
                        rel,oldsize=struct.unpack('<II',data);target=arc['directory']+rel
                        selected=bool(condition['require']&1)
                        newsize=sizes.get((slot,target,selected),sizes.get((slot,target,None),oldsize))
                        condition['edits'][i]=(where,struct.pack('<II',rel,newsize))
    p=a.finish()
    (HERE/'dialogue_prepared.json').write_text(json.dumps({'resources':a.notes,'version':VERSION},ensure_ascii=False,indent=2),encoding='utf8')
    return p,a.notes

if __name__=='__main__':
    p,notes=prepare();print('Prepared components:',len(notes));print([(hex(n['offset']),n['detail'].get('key'),n['detail'].get('new_size')) for n in notes])
