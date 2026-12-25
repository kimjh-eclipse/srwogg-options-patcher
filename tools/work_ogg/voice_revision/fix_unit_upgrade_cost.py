"""Use flat stage prices for all four body upgrades under option 7."""
from bisect import bisect_left
import hashlib
import shutil
import struct

from discount_weapon_cost import ROOT, TARGET, Pack, Image, Author, catalog, write, save_json
from discount_weapon_cost import inventory, read, ram, CPU
from pack_io import fingerprint

PRIOR = ROOT / 'release_v20261205.3'
VERSION = 'v20261205.4'
DIST = ROOT / ('release_' + VERSION)
FIXED = (0,) + (2000,) * 10 + (5000,) * 5
BODY_VIRTUAL = 0x2f25d0


def main():
    pack = Pack(PRIOR / 'patcher/OGG_options.bin')
    legacy_profiles = pack.profiles.copy()
    with Image(pack, 0, TARGET) as image:
        elf = next(item for item in inventory(image) if item['name'].startswith('SLPS_'))
        offset = elf['offset'] + BODY_VIRTUAL - 0x100000 + 0x180
        before = read(image, offset, 256)
    index = bisect_left(pack.starts, offset)
    boundary = pack.regions[index][0]
    assert offset == 0x28ff50 and boundary == 0x290000
    assert pack.regions[index-1][0] + len(pack.regions[index-1][1]) <= offset
    split = boundary - offset
    stock = before[:split]
    pack.regions.insert(index, (offset, stock, stock))
    pack.starts.insert(index, offset)
    pack.legacy.update(legacy_profiles)
    pack.legacy[pack.source_fingerprint] = 0xffffffff
    pack.source_fingerprint = fingerprint(pack.regions,[original for _,original,_ in pack.regions])
    author = Author(pack)
    desired = struct.pack('<64I', *(FIXED * 4))
    for start, length in ((0,split),(split,256-split)):
        def repair(data, mask):
            assert data == before[start:start+length]
            return (desired[start:start+length] if mask&64 else data), {}
        author.component(offset+start,length,repair,[6])
    final = author.finish()
    final.options[6] = ('무장·기체 개조비 할인', '기체 HP·EN·장갑·운동성은 1~10단계 2,000 / 11~15단계 5,000. 무장 비용 할인 포함')
    final.profiles = catalog(final)
    target = DIST / 'patcher/OGG_options.bin'
    write(final,target)
    rebuilt = Pack(target)
    checks = 0
    for mask in (0,64,8191):
        memory = ram(rebuilt,mask)
        actual = memory[BODY_VIRTUAL:BODY_VIRTUAL+256]
        assert actual == (desired if mask&64 else before)
        cpu = CPU(memory)
        for row,(start,stop) in enumerate(((0x268c18,0x268c50),(0x268d78,0x268db0),
                                           (0x268ec8,0x268f00),(0x269028,0x269060))):
            costs = struct.unpack_from('<16I',actual,row*64)
            for level in range(1,16):
                cpu.r[2],cpu.r[21] = level,0
                cpu.run(start,stop=stop)
                assert cpu.r[21] == sum(costs[1:level+1]), (hex(start),level,cpu.r[21])
                checks += 1
    source = DIST / 'local_source'
    (source / 'src').mkdir(parents=True,exist_ok=True)
    shutil.copyfile(PRIOR/'local_source/build.ps1',source/'build.ps1')
    code = (PRIOR/'local_source/src/OggOptionsPatcher.cs').read_text(encoding='utf-8-sig')
    code = code.replace('"v20261205.3"',f'"{VERSION}"').replace('legacy>131072','legacy>262144')
    code = code.replace('Fingerprint(Pack p,byte[][] data) {','Fingerprint(Pack p,byte[][] data, int skip = -1) {')
    code = code.replace('{ w.Write(p.Regions[i].Offset); w.Write(data[i].Length); w.Write(Sha(data[i])); }',
                        '{ if(i==skip) continue; w.Write(p.Regions[i].Offset); w.Write(data[i].Length); w.Write(Sha(data[i])); }')
    old = 'string signature=Fingerprint(p,data); int mask; if(!p.Known.TryGetValue(signature,out mask)) {'
    assert code.count(old)==1
    code = code.replace(old, f'''string signature=Fingerprint(p,data);
            int legacyRegion=Find(p,0x{offset:x},{split});
            int mask;
            bool recognized=p.Known.TryGetValue(signature,out mask);
            if(!recognized && Equal(data[legacyRegion],p.Regions[legacyRegion].Original))
                recognized=p.Known.TryGetValue(Fingerprint(p,data,legacyRegion),out mask);
            if(!recognized) {{''')
    (source/'src/OggOptionsPatcher.cs').write_text(code,encoding='utf-8')
    metadata=dict(version=VERSION,sha256=hashlib.sha256(target.read_bytes()).hexdigest(),options=13,profiles=len(final.profiles))
    save_json(source/'patch-data.json',metadata)
    save_json(DIST/'validation.json',dict(passed=True,body_cost_accessor_checks=checks,
              stages_1_to_15=list(FIXED[1:]),total_10=sum(FIXED[:11]),total_15=sum(FIXED),**metadata))


if __name__ == '__main__':
    main()
