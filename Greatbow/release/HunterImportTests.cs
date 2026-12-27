// SPDX-License-Identifier: GPL-3.0-or-later
// Synthetic fixtures only. Run with build-migration.ps1 -Test while the game is closed.
using System;
using System.IO;
using System.Linq;
using System.Text;

class HunterImportTests {
    static void Assert(bool ok,string test) {
        if(!ok) throw new Exception(test);
        Console.WriteLine("PASS "+test);
    }
    static void Reject(Action action,string test) {
        try { action(); }
        catch(InvalidDataException) { Assert(true,test); return; }
        catch(IOException) { Assert(true,test); return; }
        throw new Exception("Unexpected success: "+test);
    }
    static void Put(byte[] data,int pos,uint value) {
        BitConverter.GetBytes(value).CopyTo(data,pos);
    }
    static byte[] Sidecar(uint link,uint gen) {
        byte[] b=new byte[32768];
        Encoding.ASCII.GetBytes("MHDE").CopyTo(b,0);
        Put(b,4,1); Put(b,8,32); Put(b,16,link); Put(b,20,gen);
        uint h=2166136261;
        foreach(byte x in b.Take(12).Concat(b.Skip(16).Take(16))) h=unchecked((h^x)*16777619);
        Put(b,12,h);
        return b;
    }
    static void Run(string temp) {
        string source=Path.Combine(temp,"source");
        Directory.CreateDirectory(source);
        string main=Path.Combine(source,"system"), backup=main+"_backup";
        string extra=Path.Combine(source,"mhgu_de_3.bin");
        string target=Path.Combine(temp,"Hunters-test");
        byte[] b=new byte[5159100];
        Put(b,28,(uint)b.Length-36);
        for(int i=0;i<3;i++) {
            int start=0x18cc9c+i*0x11f8c4;
            Put(b,52+i*4,(uint)start-36);
            Encoding.UTF8.GetBytes("Test "+i).CopyTo(b,start);
        }
        Func<string> check=()=>HunterImport.Validate(HunterImport.ReadSet(source));
        File.WriteAllBytes(main,b);
        Reject(()=>check(),"missing backup");
        File.WriteAllBytes(backup,b);
        Reject(()=>check(),"empty roster");
        b[40]=1;
        File.WriteAllBytes(main,b);
        File.WriteAllBytes(backup,b);
        Assert(check().Contains("Test 0"),"regular save");
        File.WriteAllBytes(extra,Sidecar(42,7));
        Reject(()=>check(),"orphaned sidecar");
        b[41]=b[42]=1;
        b[43]=2;
        int link=0x18cc9c+2*0x11f8c4+0x50be;
        Encoding.ASCII.GetBytes("MHDL").CopyTo(b,link);
        Put(b,link+4,42); Put(b,link+8,7); b[link+12]=1;
        File.WriteAllBytes(main,b);
        File.WriteAllBytes(backup,b);
        Assert(check().Split('\n').Length==3,"all three slots including linked slot 3");
        File.Delete(extra);
        Reject(()=>check(),"missing linked gear");
        File.WriteAllBytes(extra,Sidecar(43,7));
        Reject(()=>check(),"different hunter");
        File.WriteAllBytes(extra,Sidecar(42,6));
        Reject(()=>check(),"wrong generation");
        var bad=Sidecar(42,7); bad[12]^=1;
        File.WriteAllBytes(extra,bad);
        Reject(()=>check(),"damaged sidecar");
        File.WriteAllBytes(extra,Sidecar(42,7));
        File.WriteAllBytes(backup,new byte[32]);
        Reject(()=>check(),"truncated backup");
        File.WriteAllBytes(backup,b);
        b[52]^=1; File.WriteAllBytes(main,b);
        Reject(()=>check(),"bad slot pointer");
        b[52]^=1; File.WriteAllBytes(main,b);
        File.WriteAllText(Path.Combine(source,"friends-id.bin"),"do not copy");
        var data=HunterImport.ReadSet(source);
        HunterImport.Validate(data);
        string play=HunterImport.CopySet(data,source,target);
        Assert(File.Exists(play) && File.ReadAllText(Path.Combine(target,"mhgurecomp.ini"))
            .Contains(Path.Combine(target,"save")),"isolated launcher and config");
        foreach(string dir in new[]{"Original","save"}) {
            string path=Path.Combine(target,dir,"save_0");
            Assert(Directory.GetFiles(path).Length==3 && data.All(f=>
                File.ReadAllBytes(Path.Combine(path,f.Key)).SequenceEqual(f.Value)),dir+" exact copy without network identity");
        }
        string active=Path.Combine(target,@"save\save_0\system");
        File.WriteAllText(active,"new progress");
        Reject(()=>HunterImport.CopySet(data,source,target),"occupied destination");
        Assert(File.ReadAllText(active)=="new progress" && File.ReadAllBytes(main).SequenceEqual(b)
            && File.ReadAllBytes(Path.Combine(target,@"Original\save_0\system")).SequenceEqual(b),"source and previous progress preserved");
        File.WriteAllText(main,"changed");
        string changed=Path.Combine(temp,"Hunters-changed");
        Reject(()=>HunterImport.CopySet(data,source,changed),"source changed during copy");
        Assert(!Directory.Exists(changed),"no incomplete profile published");
    }
    static void Main() {
        string temp=Path.Combine(Path.GetTempPath(),"GreatbowTests-"+Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(temp);
        try { Run(temp); } finally { Directory.Delete(temp,true); }
    }
}
