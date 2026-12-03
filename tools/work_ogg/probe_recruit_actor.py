"""Read-only native actor-construction probe using a real battle snapshot."""
from pathlib import Path
import sys,struct,math
ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT/'option_civil_dependency'),str(ROOT/'option_linear'),str(ROOT)]
from pack_io import Pack,Image
from runtime_helpers import machine,rawmaster,TARGET,PartyCPU
from audit_story_layout import loadarc
from inspect_iso import read,u32

class BattleCPU(PartyCPU):
    acc=0.0
    lo1=hi1=0
    def step(self):
        w=self.read(self.pc,4);fn=w&63
        if w>>26==28 and fn in [16,18,24,25]:
            from r5900_scalar_check import signed,MASK64
            s=(w>>21)&31;t=(w>>16)&31;d=(w>>11)&31
            if fn==16:self.put(d,self.hi1)
            elif fn==18:self.put(d,self.lo1)
            else:
                a,b=self.r[s],self.r[t]
                v=signed(a,32)*signed(b,32) if fn==24 else (a&0xffffffff)*(b&0xffffffff)
                self.lo1=signed(v,32)&MASK64;self.hi1=signed(v>>32,32)&MASK64
                self.put(d,self.lo1)
            target=self.pending;self.pending=None;self.pc=target if target is not None else self.pc+4;self.count+=1
        elif w>>26==17 and (w>>21)&31==16 and fn in [4,5,7,24,25,26,28,29,30,31,48,52,54]:
            fs=(w>>11)&31;ft=(w>>16)&31;fd=(w>>6)&31
            f=lambda i:struct.unpack('<f',struct.pack('<I',self.fpr[i]))[0]
            a,b=f(fs),f(ft)
            if fn==48:self.fcc=False
            elif fn==52:self.fcc=a<b
            elif fn==54:self.fcc=a<=b
            elif fn==24:self.acc=a+b
            elif fn==25:self.acc=a-b
            elif fn==26:self.acc=a*b
            elif fn==30:self.acc+=a*b
            elif fn==31:self.acc-=a*b
            else:
                value={4:lambda:math.sqrt(abs(a)),5:lambda:abs(a),7:lambda:-a,28:lambda:self.acc+a*b,29:lambda:self.acc-a*b}[fn]()
                self.fpr[fd]=struct.unpack('<I',struct.pack('<f',value))[0]
            target=self.pending;self.pending=None;self.pc=target if target is not None else self.pc+4;self.count+=1
        else:super().step()

def main():
    p=Pack(ROOT/'release_v20261121.1/patcher/OGG_options.bin')
    with Image(p,8191,TARGET) as f:
        _,m=rawmaster(f,'SHARED.BIN');_,arc=loadarc(f,13);_,at,n=next(e for e in arc if 2050 in e[0]);untd=read(f,at,n)
    b=(ROOT/'analysis/recruit_balance_20261204/SLPS-25836 (AC3C30BA).01.p2s.ram').read_bytes()
    for row in [14,15]:
        v=machine(b,m.b);v.cpu=BattleCPU(bytes(v.cpu.mem));c=v.cpu;c.r[28]=0x31def0
        manager=0x812ef0;src=0x1280000;c.mem[src:src+len(untd)-44]=untd[44:];c.write(manager+0x33e30,u32(untd,40),4);c.write(manager+0x33e34,src,4)
        for i in range(255):c.write(manager+0x19d50+i*0x1a0+0x18,0xffffffff,4)
        try:
            result=c.run(0x2198c0,[manager,row,250,0,0,0,0],limit=1000000)
            print('ROW',row,'RETURN',hex(result),'slot',c.read(result+0x18,4),'key',u32(untd,44+row*336))
        except Exception as e:print('ROW',row,'ERROR',str(e),'pc',hex(c.pc),'args',[hex(x&0xffffffff) for x in c.r[4:12]])

if __name__=='__main__':main()
