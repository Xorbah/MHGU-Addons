// SPDX-License-Identifier: GPL-3.0-or-later
// Windows x64, .NET Framework 4.8. See build.ps1 for the release build.
using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Diagnostics;
using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Windows.Forms;

class Greatbow {
    internal const string Version = "Greatbow-1.0.0-rc.1";
    internal const string FeedbackHash = "9807f226f438903165d7aafa92b5235166afa5a067271efb17a26ee593e51c2f";
    const string DE = "MHGU Definitive Edition";
    const string Core = "core-3.1.1.zip";
    const string Spike = "Magnet-Spike-v0.1.0-beta.7.5.zip";
    static readonly string here = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\');
    static readonly string self = System.Reflection.Assembly.GetExecutingAssembly().Location;
    static readonly UTF8Encoding utf8 = new UTF8Encoding(false);
    static void Check(bool ok, string message) { if (!ok) throw new InvalidDataException(message); }
    static byte[] Read(BinaryReader r, int n) {
        Check(n>=0 && n<=128*1024*1024,"Invalid patch size.");
        byte[] v=r.ReadBytes(n);
        Check(v.Length==n,"Incomplete patch.");
        return v;
    }
    static string Text(BinaryReader r) { return Encoding.ASCII.GetString(Read(r,r.ReadInt32())); }
    static string Hex(byte[] b) { return BitConverter.ToString(b).Replace("-","").ToLowerInvariant(); }
    static string Sum(byte[] data) { using(var hash=SHA256.Create()) return Hex(hash.ComputeHash(data)); }
    internal static byte[] Require(string file, string hash) {
        Check(File.Exists(file),"Missing file: "+file);
        byte[] data=File.ReadAllBytes(file);
        Check(Sum(data)==hash,"Unsupported or damaged file: "+file);
        return data;
    }
    internal static void Verify(string root) {
        Console.WriteLine("Checking MHGURecomp 0.20.5 and English MHGU 1.4.0...");
        Require(Path.Combine(root,"mhgurecomp.exe"),"4870d49c44e13779618207fd67993d04ce104b30b813cea3758a57a1f6e00941");
        Require(Path.Combine(root,"mhgugame.dll"),"44ccf0dfea931f9e24eb76b77e6c44a88593ea157b84e2202488812c70b9bfef");
        Require(Path.Combine(root,@"data\exefs\main"),"b3935415499549adaf4c0e89822831daa175cfd456a7990791c79be3997645ef");
    }
    static void Save(string name,byte[] b) {
        Directory.CreateDirectory(Path.GetDirectoryName(name));
        File.WriteAllBytes(name,b);
    }
    static byte[] Fetch(string filename,string url,string hash) {
        string local=Path.Combine(here,filename);
        if(File.Exists(local)) return Require(local,hash);
        Console.WriteLine("Downloading "+filename+" from GitHub...");
        using(var web=new WebClient()) {
            web.Headers.Add("User-Agent","GreatbowInstaller/1.0.0-rc.1");
            byte[] bytes=web.DownloadData(url);
            Check(Sum(bytes)==hash,"Download checksum mismatch: "+filename);
            return bytes;
        }
    }
    static byte[] Unzip(ZipArchiveEntry entry) {
        using(var f=entry.Open()) using(var m=new MemoryStream()) {
            f.CopyTo(m);
            return m.ToArray();
        }
    }
    static byte[] Delta(BinaryReader r,byte[] old) {
        int n=r.ReadInt32();
        if(n==0) return old;
        byte[] b=Read(r,n);
        for(int i=0;i<Math.Min(n,old.Length);i++) b[i]^=old[i];
        Check(Sum(b)==Hex(Read(r,32)),"Resource verification failed.");
        return b;
    }
    class Entry {
        public uint type;
        public int size;
        public byte[] packed;
        public byte[] Inflate() {
            if(packed.Length==size && packed[0]!=120) return packed;
            using(var m=new MemoryStream(packed,2,packed.Length-6))
            using(var z=new DeflateStream(m,CompressionMode.Decompress))
            using(var raw=new MemoryStream()) {
                z.CopyTo(raw);
                Check(raw.Length==size,"Invalid donor entry.");
                return raw.ToArray();
            }
        }
    }
    static byte[] Pack(byte[] raw) {
        using(var m=new MemoryStream()) {
            m.WriteByte(120); m.WriteByte(156);
            using(var z=new DeflateStream(m,CompressionLevel.Optimal,true)) z.Write(raw,0,raw.Length);
            uint a=1,b=0;
            foreach(byte v in raw) { a=(a+v)%65521; b=(b+a)%65521; }
            m.WriteByte((byte)(b>>8)); m.WriteByte((byte)b);
            m.WriteByte((byte)(a>>8)); m.WriteByte((byte)a);
            return m.ToArray();
        }
    }
    static void Archive(BinaryReader r,string rom,string dest) {
        string name=Text(r);
        var inputs=new List<Entry>();
        for(int j=0;j<2;j++) {
            string donor=Text(r);
            if(donor=="") continue;
            byte[] a=Require(Path.Combine(rom,donor),Hex(Read(r,32)));
            for(int i=0;i<BitConverter.ToUInt16(a,6);i++) {
                int at=12+80*i+64;
                var e=new Entry();
                e.type=BitConverter.ToUInt32(a,at);
                e.size=BitConverter.ToInt32(a,at+8)&0x1fffffff;
                e.packed=new byte[BitConverter.ToInt32(a,at+4)];
                Buffer.BlockCopy(a,BitConverter.ToInt32(a,at+12),e.packed,0,e.packed.Length);
                inputs.Add(e);
            }
        }
        int count=r.ReadInt32();
        int off=(12+80*count+32767)&~32767;
        using(var m=new MemoryStream()) using(var w=new BinaryWriter(m)) {
            w.Write(0x00435241); w.Write((ushort)17); w.Write((ushort)count); w.Write(0);
            for(int i=0;i<count;i++) {
                byte[] key=Encoding.ASCII.GetBytes(Text(r));
                Entry e=inputs[r.ReadInt32()];
                byte[] raw=e.Inflate(), result=Delta(r,raw);
                byte[] packed=raw==result ? e.packed : Pack(result);
                m.Position=12+80*i;
                w.Write(key); w.Write(new byte[64-key.Length]);
                w.Write(e.type); w.Write(packed.Length); w.Write(result.Length|0x40000000); w.Write(off);
                m.Position=off; w.Write(packed);
                off+=packed.Length;
            }
            Save(Path.Combine(dest,name),m.ToArray());
        }
    }
    static void Install(string root,string stage) {
        string rom=Path.Combine(root,@"data\romfs\nativeNX");
        string mod=Path.Combine(stage,"mods",DE);
        string dest=Path.Combine(mod,@"romfs\nativeNX");
        string ex=Path.Combine(mod,"exefs");
        var patch=Require(Path.Combine(here,"Greatbow.patch.gz"),"a1087d224f570035e4cfdcee76109b5b69a60c6eb3707747129c010b05a2986a");
        ServicePointManager.SecurityProtocol=SecurityProtocolType.Tls12;
        var core=Fetch(Core,"https://github.com/Scrimas/MHGU-Definitive-Edition-Packages/releases/download/v3.1.1/"+Core,
            "1648a33613bf60ef744669560ffbecde42f332ea554581493b69006c0729164a");
        var ms=Fetch(Spike,"https://github.com/403JT/MHGURecomp-Magnet-Spike/releases/download/Magnet-Spike-v0.2.3-beta.7/"+Spike,
            "acbc3ea8ff0a217d09ce62faefebccc310b3e5155706420c0a99933d51b2f071");
        using(var r=new BinaryReader(new GZipStream(new MemoryStream(patch),CompressionMode.Decompress)))
        using(var d=new ZipArchive(new MemoryStream(core)))
        using(var s=new ZipArchive(new MemoryStream(ms))) {
            Check(Encoding.ASCII.GetString(Read(r,4))=="GB01","Wrong package.");
            foreach(var e in d.Entries) if(e.FullName.StartsWith(DE+"/romfs/nativeNX/mhgu_de/"))
                Save(Path.Combine(dest,"mhgu_de",e.Name), Unzip(e));
            Save(Path.Combine(ex,"subsdk1"),Delta(r,Unzip(d.GetEntry(DE+"/exefs/subsdk1"))));
            Save(Path.Combine(ex,"subsdk2"),Delta(r,Unzip(s.GetEntry("Magnet-Spike/exefs/subsdk1"))));
            Save(Path.Combine(ex,"FB08F1D20FD1204FE7070672777F869B.ips"),Read(r,r.ReadInt32()));
            Save(Path.Combine(ex,"subsdk3"),Read(r,r.ReadInt32()));
            Console.WriteLine("Building the smithy, Hunter Arts, animations and 55 Greatbow models...");
            int count=0;
            while(r.ReadInt32()==1) {
                Archive(r,rom,dest);
                if(++count%10==0) Console.WriteLine("  {0}/58 archives",count);
            }
            Check(count==58,"Incomplete resource set.");
            string tex=Text(r);
            Save(Path.Combine(dest,tex),Delta(r,Require(Path.Combine(rom,tex),Hex(Read(r,32)))));
            Check(r.BaseStream.ReadByte()==-1,"Unexpected extra data.");
        }
        string folder=Path.Combine(stage,"engine_modules");
        var files=new Dictionary<string,string> {
            {"feedback.frag","b1663da59c5e798e6ef541247e339d509ff6dd711de76c86822f6f5425574b2f"},
            {"feedback.vert","1bde6e8db5687537f3e092449d060a598bd20cca3dbacd4a1773db5dbe091d46"},
            {"GreatbowFeedback.dll",FeedbackHash}
        };
        foreach(var f in files) Save(Path.Combine(folder,"GreatbowFeedback",f.Key),
            Require(Path.Combine(here,"GreatbowFeedback",f.Key),f.Value));
        File.WriteAllText(Path.Combine(folder,"enabled.txt"),"GreatbowFeedback\r\n",utf8);
        WriteProfile(stage,Path.Combine(root,Version));
        File.Copy(self,Path.Combine(stage,"Play Greatbow.exe"));
    }
    internal static void WriteProfile(string stage, string final) {
        Directory.CreateDirectory(Path.Combine(stage,"save"));
        File.WriteAllText(Path.Combine(stage,"mhgurecomp.ini"),
            "[Display]\r\nMode = Windowed\r\nResolution = 1280x720\r\n[Application]\r\nLanguage = English\r\nSaveLocation = "+
            Path.Combine(final,"save")+"\r\n",utf8);
    }
    internal static void Launch(string root, string home, string content) {
        var info=new ProcessStartInfo(Path.Combine(root,"mhgurecomp.exe"));
        info.WorkingDirectory=home;
        info.UseShellExecute=false;
        var env=info.EnvironmentVariables;
        foreach(string key in Environment.GetEnvironmentVariables().Keys)
            if(key.StartsWith("MHGU_",StringComparison.OrdinalIgnoreCase)) env.Remove(key);
        env["MHGU_HOME"]=home;
        env["MHGU_CONFIG"]=Path.Combine(home,"mhgurecomp.ini");
        env["MHGU_SAVE_DIR"]=Path.Combine(home,"save");
        env["MHGU_DATA_DIR"]=Path.Combine(root,"data");
        env["MHGU_MODS_DIR"]=Path.Combine(content,"mods");
        env["MHGU_ENGINE_MODULES_DIR"]=Path.Combine(content,"engine_modules");
        Process.Start(info);
    }
    [STAThread]
    static int Main(string[] args) {
        bool play=Path.GetFileName(self).Equals("Play Greatbow.exe",StringComparison.OrdinalIgnoreCase);
        try {
            string root=here;
            if(play) {
                root=Directory.GetParent(here).FullName;
                Verify(root);
                Launch(root,here,here);
                return 0;
            }
            Console.WriteLine("Greatbow 1.0.0-rc.1  |  Windows x64  |  Separate hunter profile");
            if(args.Length>0) root=Path.GetFullPath(args[0]);
            else if(!File.Exists(Path.Combine(root,"mhgurecomp.exe"))) {
                using(var dia=new OpenFileDialog()) {
                    dia.Title="Choose mhgurecomp.exe in the 0.20.5 installation";
                    dia.Filter="MHGURecomp|mhgurecomp.exe";
                    if(dia.ShowDialog()!=DialogResult.OK) return 1;
                    root=Path.GetDirectoryName(dia.FileName);
                }
            }
            Verify(root);
            string final=Path.Combine(root,Version);
            Check(!Directory.Exists(final) && !File.Exists(final),"Existing profile left intact: "+final);
            string stage=final+".install-"+Guid.NewGuid().ToString("N");
            if(args.Length==0 && MessageBox.Show("Create "+final+" with a separate save folder?\n\nSetup will fetch the verified Definitive Edition core and Magnet Spike dependencies from GitHub unless their ZIPs are beside Setup.","Install Greatbow",MessageBoxButtons.OKCancel)!=DialogResult.OK) return 1;
            Directory.CreateDirectory(stage);
            try {
                Install(root,stage);
                Directory.Move(stage,final);
            } catch {
                Console.Error.WriteLine("Unfinished installation left in "+stage);
                throw;
            }
            string message="Installed. Launch "+Path.Combine(final,"Play Greatbow.exe");
            Console.WriteLine(message);
            if(args.Length==0) MessageBox.Show(message,"Greatbow");
            return 0;
        } catch(Exception e) {
            Console.Error.WriteLine(e.Message);
            if(args.Length==0) MessageBox.Show(e.Message,"Greatbow",MessageBoxButtons.OK,MessageBoxIcon.Error);
            return 1;
        }
    }
}
