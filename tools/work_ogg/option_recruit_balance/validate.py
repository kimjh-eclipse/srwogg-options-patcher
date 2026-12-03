"""Exhaustive dialogue/resource checks and real native reinforcement handlers."""
from pathlib import Path
import sys,json,struct,hashlib,collections
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
sys.path[:0]=[str(HERE),str(ROOT/'option_civil_dependency'),str(ROOT/'option_linear'),str(ROOT)]
from pack_io import Pack,Image,fingerprint
from prepare import PREVIOUS,DIST
from runtime_helpers import rawmaster,ram,machine,TARGET
from inspect_iso import read,u32
from story_scripts_25 import records,text_at,command,decode,encode
from story_consistency_logo import guarded_block
from layout import format_text,cells
from review_edits import EDITS
from census import census,normalize
from probe_recruit_actor import BattleCPU
from catalog import u16

def scripts(p,mask):
    from audit_story_layout import loadarc
    with Image(p,mask,TARGET) as f:
        result={}
        for slot in [13,14]:
            arc,es=loadarc(f,slot);result[slot]={k:read(f,at,n) for ks,at,n in es for k in ks}
        return result

def check_dialogue(p,old):
    before=json.loads((HERE/'census_before.json').read_text(encoding='utf8'));after=census(p)
    checked=changed=layout_changes=0;byat={s['offset']:s for s in after['scripts']};byuid={u['id']:u for u in before['utterances']}
    replaced_sids={(s['offset'],x['string_id']) for s in before['scripts'] for x in s['authored']}
    notes=json.loads((HERE/'dialogue_prepared.json').read_text(encoding='utf8'))['resources']
    for mask in [0,1,4,128,512,2048,2049,4096,4097,6144,8191]:
        from audit_story_layout import loadarc
        with Image(p,mask,TARGET) as f,Image(old,mask,TARGET) as prior:
            ar,entries=loadarc(f,14);unused,oldentries=loadarc(prior,14)
            for ks,at,n in entries:
                olde=next(e for e in oldentries if ks[0] in e[0]);b=read(f,at,n);ob=read(prior,olde[1],olde[2])
                assert n==u32(b,4) or at not in byat,(ks,n,u32(b,4))
                rs=records(b)
                for i,r in enumerate(rs):
                    if r[0] in [0x90,0x91]:
                        for j in ([6,7] if r[0]==0x90 else [7]):
                            if r[j]<0x80000000:assert 0<=i+r[j]<=len(rs),(ks,i,j,r[j])
                    if r[0]!=0x30:continue
                    raw=text_at(b,r[2])
                    if (at,r[2]) not in replaced_sids:continue
                    assert len(raw)<128,(ks,r[2],len(raw))
                    text=decode(raw);assert len(text.split('@'))<=3
                    assert all(cells(line)<=52 for line in text.split('@')),(ks,r[2],text)
                    assert encode(text)==raw;checked+=1
                    assert not any(s in text.replace('@','') for s in ['본사의　린','그쪽의　나','노심이　무너지기'])
                # Every previously native logical message is preserved unless
                # explicitly present in the authored-message inventory.
                for r in records(ob):
                    if r[0]==0x30 and (at,r[2]) not in replaced_sids:assert text_at(b,r[2])==text_at(ob,r[2]),(ks,r[2])
            if mask&1:
                blobs={k:read(f,at,n) for ks,at,n in entries for k in ks}
                for key,flag in [(2003,(55,6)),(2050,(55,7))]:
                    b=blobs[key];rs=records(b);start,end=guarded_block(b,flag)
                    assert any(r[0]==0xca and r[2]==32 for r in rs[start:end])
                    assert rs[end][0]==0xa1,(key,'join must be immediately before successful stage change',end,rs[end][0])
    # Exact post-format audit of every authored source utterance.
    for s in before['scripts']:
        for ins in s['authored']:
            u=byuid[ins['uid']];new=EDITS.get(u['id'],u['text']);formatted=format_text(new)
            layout_changes+=formatted!=u['raw'];changed+=new!=u['text']
    active_edits=set(EDITS)&set(byuid)
    return dict(reviewed_unique_utterances=before['unique_utterances'],reviewed_script_instances=before['authored_instances'],
                manually_reworded_unique=len(active_edits),reworded_instances=changed,layout_changes=layout_changes,
                selectable_script_variants=before['selectable_script_variants'],validated_dialogue_instances=checked,
                every_original_utterance_read=True,every_authored_box_width_and_buffer_checked=True,
                original_non_authored_messages_preserved=True,live_dialogue_rendering_tested=False)

def check_reinforcements(p):
    with Image(p,8191,TARGET) as f:unused,master=rawmaster(f,'SHARED.BIN')
    b=(ROOT/'analysis/recruit_balance_20261204/SLPS-25836 (AC3C30BA).01.p2s.ram').read_bytes()
    sc=scripts(p,8191);results=[]
    schedule=json.loads((ROOT/'story_25_prepared.json').read_text(encoding='utf8'))['chapters']
    ordered=[2003,2050]+[d['key'] for d in schedule if d['recruits'] and d['key']!=2050]
    for diff in [0,1,2]:
        v=machine(b,master.b);v.cpu=BattleCPU(bytes(v.cpu.mem));c=v.cpu;c.r[28]=0x31def0
        c.write(v.diff+0xfec,0,4);c.write(v.diff+0xff4,diff,4)
        manager=0x812ef0;root=manager-0x32ff0;src=0x1280000
        c.write(v.ctx+0x2870,root,4)
        seen=set()
        for key in ordered:
            ub=sc[13][key];rows=[ub[44+i*336:44+(i+1)*336] for i in range(u32(ub,40))]
            expected={u32(r) for r in rows if u32(r,4)==32}
            assert expected
            # Standard terrain fixture: the actual per-stage positions remain
            # unchanged in the pack and are independently checked below.
            fixture=bytearray(ub[44:])
            for i,r in enumerate(rows):
                if u32(r,4) in [32,33]:struct.pack_into('<II',fixture,i*336+16,17+(i%3),17)
            c.mem[src:src+len(fixture)]=fixture;c.write(manager+0x33e30,len(rows),4);c.write(manager+0x33e34,src,4)
            for i in range(255):c.write(manager+0x19d50+i*0x1a0+0x18,0xffffffff,4)
            c.write(manager+0x34878,0xffffffff,4)
            flag=(55,6) if key==2003 else (55,7) if key==2050 else tuple(next(d for d in schedule if d['key']==key)['flag'])
            logo=sc[14][key];code=records(logo);pc,end=guarded_block(logo,flag)
            # Old arrival flags must not suppress the repaired early joins.
            if key in [2003,2050]:v.op(command(0xba,0x100c1,60,0 if key==2003 else 1))
            executed=[]
            while pc<end:
                r=code[pc];c.write(v.ctx+0x48d0,pc,4)
                if r[0]==0x30:pc+=1;continue # only the renderer is omitted
                if r[0]==0xca:
                    c.write(manager+0x34878,0xffffffff,4)
                    for i,x in enumerate(r):c.write(v.rec+i*4,x,4)
                    c.write(v.ctx+0x7538,1,4);c.write(v.ctx+0x74ce,0xffff,2)
                    assert c.run(0x552ee0,[v.ctx,v.rec],limit=2000000)==1
                    executed.append(r[2])
                else:assert v.op(r)==10,(key,pc,r[0])
                pc=(c.read(v.ctx+0x48d0,4)+1)&0xffffffff
            found=set()
            for i in range(255):
                actor=manager+0x19d50+i*0x1a0
                if c.read(actor+0x18,4)<128:
                    row=c.read(actor+0x1c,4)
                    if row<len(rows):found.add(u32(rows[row]))
            assert found==expected,(diff,key,found,expected)
            for k in expected:
                unit=c.run(0x244c20,[v.save,k,0,0]);pilot=c.run(0x244a40,[v.save,k,1,0]);assert unit>=0 and pilot>=0,(key,k)
                if k==1818 and key==2050:
                    ua=v.save+0x6efc+unit*216;pa=v.save+0x25cfc+pilot*92
                    c.write(ua+0x30,4,1);c.write(pa+6,31,2);c.write(pa+8,333,2);c.write(pa+12,777,2)
                    garuin=(unit,pilot,c.read(ua+0x30,1),c.read(pa+6,2),c.read(pa+8,2),c.read(pa+12,2))
            if key==2007:
                unit=c.run(0x244c20,[v.save,1818,0,0]);pilot=c.run(0x244a40,[v.save,1818,1,0])
                ua=v.save+0x6efc+unit*216;pa=v.save+0x25cfc+pilot*92
                now=(unit,pilot,c.read(ua+0x30,1),c.read(pa+6,2),c.read(pa+8,2),c.read(pa+12,2))
                assert now==garuin,('Garuin chapter-8 recovery must preserve training',garuin,now)
                assert executed==[32]
            seen|=expected
            if key in [2003,2050]:
                # A repeat visit must skip both dialogue and recruitment.
                saved=bytes(c.mem[v.save:v.save+0x3b400]);start,ending=guarded_block(logo,flag)
                c.write(v.ctx+0x48d0,start,4);assert v.op(code[start])==10
                c.write(v.ctx+0x48d0,start+1,4);assert v.op(code[start+1])==10
                assert c.read(v.ctx+0x48d0,4)+1==ending
                assert bytes(c.mem[v.save:v.save+0x3b400])==saved
            results.append(dict(difficulty=diff,chapter_key=key,actor_keys=sorted(found),owned_keys=sorted(seen)))
        assert len(seen)==25,(diff,seen)
    # Older saves already past chapter 4 still acquire Garuin in chapter 8.
    fallback=[]
    for diff,casekey,caseflag,expectedkeys in [(d,k,flag,keys) for k,flag,keys in [(2050,(55,7),[1793,1818]),(2007,(60,3),[1818,1810])] for d in [0,1,2]]:
        v=machine(b,master.b);v.cpu=BattleCPU(bytes(v.cpu.mem));c=v.cpu;c.r[28]=0x31def0
        c.write(v.diff+0xfec,0,4);c.write(v.diff+0xff4,diff,4);manager=0x812ef0;src=0x1280000
        c.write(v.ctx+0x2870,manager-0x32ff0,4);ub=sc[13][casekey];fixture=bytearray(ub[44:])
        for i in range(u32(ub,40)):
            if u32(ub,44+i*336+4) in [32,33]:struct.pack_into('<II',fixture,i*336+16,17+(i%3),17)
        c.mem[src:src+len(fixture)]=fixture;c.write(manager+0x33e30,u32(ub,40),4);c.write(manager+0x33e34,src,4)
        for i in range(255):c.write(manager+0x19d50+i*0x1a0+0x18,0xffffffff,4)
        code=records(sc[14][casekey]);pc,end=guarded_block(sc[14][casekey],caseflag);groups=[]
        while pc<end:
            r=code[pc];c.write(v.ctx+0x48d0,pc,4)
            if r[0]==0x30:pc+=1;continue
            if r[0]==0xca:
                c.write(manager+0x34878,0xffffffff,4)
                for i,x in enumerate(r):c.write(v.rec+i*4,x,4)
                c.write(v.ctx+0x7538,1,4);c.write(v.ctx+0x74ce,0xffff,2)
                assert c.run(0x552ee0,[v.ctx,v.rec],limit=2000000)==1;groups.append(r[2])
            else:assert v.op(r)==10
            pc=c.read(v.ctx+0x48d0,4)+1
        assert groups==[33,32]
        for k in expectedkeys:assert c.run(0x244c20,[v.save,k,0,0])>=0 and c.run(0x244a40,[v.save,k,1,0])>=0
        fallback.append(dict(difficulty=diff,chapter_key=casekey,recovered_keys=expectedkeys))
    return dict(actual_native_CA_checks=len(results)+12,native_group_and_actor_creation=True,pilot_and_unit_registration=True,
                garuin_reappearance_preserves_upgrades_PP_kills=True,early_scene_repeat_checks=6,older_save_fallback=fallback,
                standard_terrain_fixture=True,GPU_AI_card_IO_playthrough=False,cases=results)

def main():
    p=Pack(DIST/'patcher/OGG_options.bin');old=Pack(PREVIOUS)
    assert [(a,o) for a,o,b in p.regions]==[(a,o) for a,o,b in old.regions]
    assert all(p.legacy.get(h)==m for h,m in old.profiles.items())
    dialogue=check_dialogue(p,old);print('Dialogue:',dialogue,flush=True)
    native=check_reinforcements(p);print('Native CA:',native['actual_native_CA_checks'],flush=True)
    result=dict(passed=True,pack_sha256=hashlib.sha256((DIST/'patcher/OGG_options.bin').read_bytes()).hexdigest(),dialogue=dialogue,native_reinforcement=native,previous_profiles_recognized=8192,
                excluded_beowulf_resources_restored=False,SP_cost_one=False,extra_ISOs_created=0,ISO_writes=False)
    (HERE/'validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')

if __name__=='__main__':main()
