"""Port identified gameplay fields from the final read-only OGs profile.

Matching keys alone is unsafe: OGs 3479..3483 were repurposed for Soulgain,
whereas OGG still uses those keys for Angelg. Animation/name data stays OGG's.
"""
from pathlib import Path
import sys,struct,json,unicodedata,hashlib
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
sys.path[:0]=[str(HERE),str(ROOT/'option_civil_dependency'),str(ROOT/'option_linear'),str(ROOT)]
from prepare import Author
from runtime_helpers import rawmaster,TARGET
from pack_io import Image
from compare_ogs_units import getmaster
from catalog import Master,u16,u32
from ogs_profile_readonly import OGsProfile
from inspect_iso import inventory,lice,read

def record(m,tag,lookup,key,stride):
    if key>=m.tables[lookup][2]:return None,None
    ix=u16(m.b,m.tables[lookup][0]+12+key*2)
    if ix==65535:return None,None
    at=m.tables[tag][0]+12+ix*stride
    return at,m.b[at:at+stride]

def identity(m,w):
    name=unicodedata.normalize('NFKC',m.text(u16(w,4))).replace('란트','란체')
    return ''.join(x for x in name if x.isalnum())

def common(stock,balanced,target):
    n=bytearray(target)
    if u16(target,8):struct.pack_into('<H',n,8,max(0,u16(target,8)+u16(balanced,8)-u16(stock,8)))
    if stock[3]&63!=balanced[3]&63:n[3]=(n[3]&192)|(balanced[3]&63)
    for at,mask in [(0x14,stock[0x14]^balanced[0x14]),(0x15,0x30 if stock[0x15]&0x30!=balanced[0x15]&0x30 else 0)]:n[at]=(n[at]&~mask)|(balanced[at]&mask)
    for at in [0x17,0x18,0x19,0x1a,0x1b]:
        if stock[at]!=balanced[at]:n[at]=balanced[at]
    return bytes(n)

def direct(source,target,retain_power=False,retain_p=False):
    n=bytearray(target)
    struct.pack_into('<H',n,8,max(u16(source,8),u16(target,8)) if retain_power else u16(source,8))
    n[3]=(n[3]&192)|(source[3]&63)
    n[0x14]=(n[0x14]&~0x84)|(source[0x14]&0x84)|(target[0x14]&4 if retain_p else 0)
    n[0x15]=(n[0x15]&~0x30)|(source[0x15]&0x30)
    for at in [0x17,0x18,0x19,0x1a,0x1b]:n[at]=source[at]
    return bytes(n)

def improve(pack):
    a=Author(pack)
    # Use the final option composition, never the intermediate build ISO.
    with OGsProfile(63) as f:unused,s=rawmaster(f,'SHARED.BIN')
    stock=getmaster(ROOT.parent/'슈퍼 로봇 대전 OG (K).iso')
    with Image(pack,0,TARGET) as f:unused,reference=rawmaster(f,'SHARED.BIN')
    owners_cache={}
    def owners(m):
        if id(m) not in owners_cache:
            result={}
            for k in range(1024,m.tables['UTbl'][2]):
                unused,r=record(m,'Unit','UTbl',k,100)
                if r:
                    for w in struct.unpack_from('<16H',r,0x24):
                        if w!=65535:result.setdefault(w,set()).add(k)
            owners_cache[id(m)]=result
        return owners_cache[id(m)]
    def target_identity(g,row,key):
        unused,ref=record(reference,'Weap','WTbl',key,36)
        assert ref is not None
        if ref[:3]!=row[:3]:assert owners(reference).get(key,set())&owners(g).get(key,set()),('archive weapon owner mismatch',key)
        return identity(reference,ref)
    notes=[]
    for archive in ['SHARED.BIN','IM.BIN']:
        with Image(pack,0,TARGET) as f:e,g=rawmaster(f,archive)
        policies={}
        for key in range(2048,4096):
            sa,old=record(stock,'Weap','WTbl',key,36);unused,new=record(s,'Weap','WTbl',key,36);at,target=record(g,'Weap','WTbl',key,36)
            if target is None or old is None or new is None:continue
            if all(old[i]==new[i] for i in [3,8,9,0x14,0x15,0x17,0x18,0x19,0x1a,0x1b]):continue
            if not identity(stock,old)==identity(s,new)==target_identity(g,target,key):continue
            desired=common(old,new,target)
            if desired!=target:policies[key]=(at,target,desired,key,'common delta')
        # Gaiden's later Angelg variant retains its own animation and base buffs.
        for targetkey,sourcekey in zip(range(3479,3484),range(2227,2232)):
            unused,old=record(stock,'Weap','WTbl',sourcekey,36);unused,new=record(s,'Weap','WTbl',sourcekey,36);at,target=record(g,'Weap','WTbl',targetkey,36)
            assert identity(s,new)==target_identity(g,target,targetkey),(archive,targetkey,sourcekey)
            policies[targetkey]=(at,target,common(old,new,target),sourcekey,'Angelg identity map')
        for start in [2652,3462]:
            for targetkey,sourcekey in zip(range(start,start+5),range(3479,3484)):
                unused,new=record(s,'Weap','WTbl',sourcekey,36);at,target=record(g,'Weap','WTbl',targetkey,36)
                assert identity(s,new)==target_identity(g,target,targetkey),(archive,targetkey,sourcekey)
                policies[targetkey]=(at,target,direct(new,target,retain_power=True),sourcekey,'Soulgain identity map')
        for targetkey,sourcekey in [(3639,2240),(3640,2241),(3641,2242),(3642,2245)]:
            unused,new=record(s,'Weap','WTbl',sourcekey,36);at,target=record(g,'Weap','WTbl',targetkey,36)
            if target is not None:policies[targetkey]=(at,target,direct(new,target,retain_p=True),sourcekey,'allied Sladegelmir')
        for key,(at,target,desired,sourcekey,policy) in sorted(policies.items()):
            if key in [2666,2667,2668]:
                desired=bytearray(desired);desired[0x21]=5+key-2666;desired=bytes(desired)
            assert desired[:3]==target[:3] and desired[4:8]==target[4:8]
            assert all(desired[i]==target[i] for i in range(0x1c,36) if i!=0x21 or key not in [2666,2667,2668])
            def weapon(b,mask,d=desired):return (d if mask&32 else b),{}
            a.component(e['offset']+at,36,weapon,[5])
            if archive=='SHARED.BIN':notes.append(dict(key=key,source_key=sourcekey,name=g.text(u16(target,4)),policy=policy,power_off=u16(target,8),power_on=u16(desired,8),range=list(desired[0x17:0x19]),en=desired[0x1a],morale=desired[0x1b],barrier=(desired[0x15]>>4)&3))
        for key in [1177,1178,1347,1810]:
            at,target=record(g,'Unit','UTbl',key,100)
            if target is None:continue
            sourcekey=1537 if key==1810 else 1177;unused,sr=record(s,'Unit','UTbl',sourcekey,100);desired=bytearray(target)
            struct.pack_into('<I',desired,0,max(u32(target),u32(sr)))
            for pos in [0x18,0x1a]:struct.pack_into('<H',desired,pos,max(u16(target,pos),u16(sr,pos)))
            if key!=1810:
                swords=list(range(3280,3285)) if key==1347 else list(range(2661,2666))
                struct.pack_into('<16H',desired,0x24,*(swords+[2666,2667,2668]+[65535]*8))
                struct.pack_into('<H',desired,0x44,108)
            desired=bytes(desired)
            def unit(b,mask,d=desired):return (d if mask&32 else b),{}
            a.component(e['offset']+at,100,unit,[5])
            if archive=='SHARED.BIN':notes.append(dict(unit=key,source_unit=sourcekey,hp=u32(desired),en=u16(desired,24),armor=u16(desired,26),weapon_keys=[x for x in struct.unpack_from('<16H',desired,36) if x!=65535]))
    # OGG also separates the sword and built-in animation banks. Reusing
    # motion slots 0..2 would play sword attacks for built-ins. Clone its own
    # native mapping archive into verified free, already-managed BATTLE space.
    with Image(pack,0,TARGET) as f:
        entry=next(e for e in inventory(f) if e['name']=='BATTLE.BIN;1');root=lice(f,entry['offset'],entry['size'])
        bankarc=next(e for e in root['entries'] if 7 in e['keys']);arc=lice(f,bankarc['offset'],bankarc['size'])
        table=arc['entries'][0];payload=bytearray(read(f,bankarc['offset'],bankarc['size']));relative=table['offset']-bankarc['offset']
        assets=[u16(payload,relative+179*144+4+i*2) for i in range(3)]
        swords=[u16(payload,relative+108*144+4+i*2) for i in range(5)]
        assert all(x!=65535 for x in assets+swords)
        for bank in [108,179]:
            assert u32(payload,relative+bank*144)>=8
            for i,asset in enumerate(assets):struct.pack_into('<H',payload,relative+bank*144+4+(5+i)*2,asset)
        destination=0x9902c800
        assert not any(read(f,destination,len(payload)))
        assert entry['offset']<=destination and destination+len(payload)<=entry['offset']+entry['size']
        dp=root['directory']+8+bankarc['index']*8
        pointer=struct.pack('<II',destination-root['directory'],len(payload))
    a.component(destination,len(payload),lambda b,mask:(bytes(payload) if mask&32 else b,{}),[5])
    a.component(dp,8,lambda b,mask:(pointer if mask&32 else b,{}),[5])
    p=a.finish()
    (HERE/'balance_prepared.json').write_text(json.dumps({'profile':63,'weapons_and_units':notes,'SP_costs_changed':False,
                'unrelated_animation_fields_preserved':True,'daizengar_animation':dict(destination=destination,size=len(payload),builtin_assets=assets,sword_assets=swords,motions=[5,6,7],banks=[108,179])},ensure_ascii=False,indent=2),encoding='utf8')
    return p,notes
