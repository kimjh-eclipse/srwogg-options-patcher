"""Build the verified thirteen-option repair; never writes a game image."""
from pathlib import Path
import sys,struct,json,hashlib,zlib,bisect
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
sys.path[:0]=[str(HERE),str(ROOT/'option_civil_dependency'),str(ROOT/'option_linear'),str(ROOT)]
from prepare import prepare,VERSION,DIST
from balance import improve
from pack_io import Pack

def catalog(p):
    byregion=[{} for r in p.regions];conditions=[[] for r in p.regions]
    starts=[r[0] for r in p.regions]
    for bit,es in enumerate(p.features):
        for at,b in es:
            i=bisect.bisect_right(starts,at)-1;assert at+len(b)<=starts[i]+len(p.regions[i][2])
            byregion[i].setdefault(bit,[]).append((at-starts[i],b))
    for c in p.conditional:
        for at,b in c['edits']:
            i=bisect.bisect_right(starts,at)-1
            conditions[i].append((c['require'],c['forbid'],at-starts[i],b))
    tables=[]
    for i,(at,o,base) in enumerate(p.regions):
        bitmask=sum(1<<b for b in byregion[i])
        for req,forbid,rel,b in conditions[i]:bitmask|=req|forbid
        bits=[b for b in range(p.count) if bitmask&(1<<b)];hashes={}
        for local in range(1<<len(bits)):
            mask=sum(1<<bit for j,bit in enumerate(bits) if local&(1<<j));data=bytearray(base)
            for bit,es in byregion[i].items():
                if mask&(1<<bit):
                    for rel,b in es:data[rel:rel+len(b)]=b
            for req,forbid,rel,b in conditions[i]:
                if mask&req==req and not mask&forbid:data[rel:rel+len(b)]=b
            hashes[mask]=hashlib.sha256(data).digest()
        tables.append((struct.pack('<QI',at,len(base)),bitmask,hashes))
    result={}
    for mask in range(1<<p.count):
        h=hashlib.sha256()
        for prefix,bits,hs in tables:h.update(prefix);h.update(hs[mask&bits])
        result[h.digest()]=mask
    assert len(result)==1<<p.count
    return result

def write(p,path):
    def deflate(b):
        c=zlib.compressobj(9,zlib.DEFLATED,-15);return c.compress(b)+c.flush()
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('wb') as f:
        def w(fmt,*v):f.write(struct.pack(fmt,*v))
        def blob(b):w('<I',len(b));f.write(b)
        def edits(es):
            w('<I',len(es))
            for at,b in es:w('<QI',at,len(b));f.write(b)
        f.write(b'OGGOPT01');w('<IQ',2,p.size);f.write(p.source_sha);w('<I',p.count)
        for name,desc in p.options:blob(name.encode());blob(desc.encode())
        w('<I',len(p.regions))
        for at,o,b in p.regions:w('<QI',at,len(o));blob(deflate(o));blob(deflate(b))
        for es in p.features:edits(es)
        w('<I',len(p.conditional))
        for c in p.conditional:w('<II',c['require'],c['forbid']);edits(c['edits'])
        w('<I',len(p.profiles))
        for digest,mask in sorted(p.profiles.items(),key=lambda x:x[1]):w('<I',mask);f.write(digest)
        f.write(p.source_fingerprint);w('<I',len(p.legacy))
        for digest,mask in p.legacy.items():f.write(digest);w('<I',mask)

def main():
    p,dialogue=prepare();print('Dialogue components:',len(dialogue),flush=True)
    p,balance=improve(p);print('Balance policies:',len(balance),flush=True)
    p.legacy.update(p.profiles);p.profiles=catalog(p);assert len(p.legacy)<=65536
    p.options[0]=('追加 아군 25편성·시나리오','전투 후 합류. 린3화·가루인4화. 본편 린 설정과 후속 대사 정비')
    p.options[0]=(p.options[0][0].replace('追加','추가'),p.options[0][1])
    p.options[5]=('OGs 공통 무장·기체 밸런스','최종 OGs 기준. 다이젠가 전 무장·소울게인·워단 포함, 외전 고유 강화 유지')
    path=DIST/'patcher/OGG_options.bin';write(p,path)
    check=Pack(path);assert check.profiles==p.profiles and check.legacy==p.legacy
    meta=dict(version=VERSION,format_version=2,options=[dict(bit=i,name=n,description=d) for i,(n,d) in enumerate(p.options)],
              profile_count=len(p.profiles),legacy_profiles=len(p.legacy),pack_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),pack_size=path.stat().st_size,
              managed_ranges=len(p.regions),managed_bytes=sum(len(b) for at,o,b in p.regions),iso_size=p.size,
              original_iso_sha256=p.source_sha.hex(),extra_full_ISOs_created=0,live_playthrough=False)
    (HERE/'build_metadata.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(meta,ensure_ascii=False,indent=2),flush=True)

if __name__=='__main__':main()
