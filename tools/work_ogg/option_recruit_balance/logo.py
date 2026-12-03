"""Rebuild LOGO rows and strings while preserving native event references."""
import struct
from story_scripts_25 import records,text_at,wrap,encode,decode,command
from story_consistency_logo import guarded_block,normalized
from inspect_iso import u32

def rebuild(blob,moves=(),replace=(),insert_before=None,string_overrides=None,victory_row=None):
    rs=records(blob);count=len(rs);co=u32(blob,44);prefix=u32(blob,32)
    replacements=dict(string_overrides or {})
    for who,needle,text,key in replace:
        hits=[r for r in rs if r[0]==0x30 and r[4]==key and needle in normalized(decode(text_at(blob,r[2])))]
        assert len(hits)==1,(who,needle,len(hits))
        from layout import format_text
        replacements[hits[0][2]]=encode(format_text(who+'：'+text))
    spans=[guarded_block(blob,flag) for flag in moves]
    wins=[i for i,r in enumerate(rs) if r[0]==0xa1 and r[2]<0x80000000]
    assert not spans or wins or victory_row is not None, wins
    dest=(victory_row if victory_row is not None else wins[0]) if spans else None
    removed={i for a,b in spans for i in range(a,b)}
    order=[i for i in range(count) if i not in removed]
    if spans:
        k=order.index(dest);order[k:k]=[i for a,b in spans for i in range(a,b)]
    insert_before=insert_before or {}
    positions={};out=[];insertions={}
    for i in order:
        if i in insert_before:
            insertions[i]=len(out);out.extend(insert_before[i])
        positions[i]=len(out);out.append(rs[i].copy())
    positions[count]=len(out)
    def target(origin,index):
        for a,b in spans:
            if a<=origin<b and index==b:return positions[b-1]+1
            if not a<=origin<b and a<=index<b:
                assert index==a,('jump into moved scene',origin,index)
                continuation=b
                while continuation in removed:
                    continuation=next(y for x,y in spans if x<=continuation<y)
                return positions[continuation]
        if spans and index==dest:return positions[spans[0][0]]
        return insertions.get(index,positions[index])
    for i in order:
        r=out[positions[i]]
        if r[0] in [0x90,0x91]:
            for j in ([6,7] if r[0]==0x90 else [7]):
                if r[j]<0x80000000:
                    assert i+r[j]<=count
                    r[j]=(target(i,i+r[j])-positions[i])&0xffffffff
    # Rebuild the referenced tables; old builders left unreachable copies behind.
    b=bytearray(blob[:co]);b.extend(b''.join(struct.pack('<24I',*r) for r in out))
    descriptors=[list(struct.unpack_from('<4I',blob,u32(blob,52)+i*16)) for i in range(u32(blob,48))]
    kinds={descriptors[r[2]][0] for r in rs if r[0]==0x2f and r[2]<len(descriptors)}-{0}
    if not spans and not insert_before:kinds=set()
    else:assert len(kinds)==1, kinds
    for d in descriptors:
        if d[0] in kinds:d[2]=target(-1,d[2])
    ds=len(b);b.extend(b''.join(struct.pack('<4I',*d) for d in descriptors))
    history=[u32(blob,u32(blob,60)+i*4) for i in range(u32(blob,56))]
    history=[prefix+positions[x-prefix] if x>=prefix else x for x in history]
    hs=len(b);b.extend(struct.pack('<%dI'%len(history),*history))
    nc,kc=u32(blob,64),u32(blob,80);strings=[replacements.get(i,text_at(blob,i)) for i in range(nc+kc)]
    ps=len(b);b.extend(bytes(4*(nc+kc)));pool=len(b);pointers=[]
    seen={}
    for i,s in enumerate(strings):
        # Name and dialogue pools retain separate starts for native consumers.
        if i==nc:seen={}
        if s not in seen:seen[s]=len(b)-pool;b.extend(s+b'\0')
        pointers.append(seen[s])
    b.extend(bytes((-len(b))%4));struct.pack_into('<%dI'%len(pointers),b,ps,*pointers)
    for field,value in [(4,len(b)),(40,len(out)),(52,ds),(60,hs),(68,ps),(76,pool),(84,ps+nc*4),(92,pool+pointers[nc]),(108,len(b))]:struct.pack_into('<I',b,field,value)
    for i,s in enumerate(strings):assert text_at(b,i)==s
    for i,r in enumerate(rs):
        n=out[positions[i]];branch=[6,7] if r[0]==0x90 else [7] if r[0]==0x91 else []
        assert all(r[j]==n[j] for j in range(24) if j not in branch)
    return bytes(b),dict(positions=positions,moved=[list(x) for x in spans],victory_row=dest,replacements={str(i):decode(s) for i,s in replacements.items()})
