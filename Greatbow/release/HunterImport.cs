// SPDX-License-Identifier: GPL-3.0-or-later
// Copy the entire MHGU save set without editing character data. See MIGRATION.md.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Windows.Forms;

class HunterImport {
    const int Size=5159100, First=0x18cc9c, Stride=0x11f8c4;
    const string Play="Play Imported Hunters.exe";
    static readonly string Self=Application.ExecutablePath;
    static readonly string[] Names={"system","system_backup","system_premigration",
        "mhgu_de_1.bin","mhgu_de_2.bin","mhgu_de_3.bin"};
    static void Check(bool ok,string message) {
        if(!ok) throw new InvalidDataException(message);
    }
    static void Closed() {
        foreach(var p in Process.GetProcessesByName("mhgurecomp"))
            using(p) if(!p.HasExited) throw new IOException("Close MHGURecomp before importing or launching another profile.");
    }
    static void Plain(string path) {
        Check((File.GetAttributes(path)&FileAttributes.ReparsePoint)==0,
            "Choose the actual file or folder instead of a link: "+path);
    }
    static string VerifyInstall(string profile) {
        Check(String.Equals(Path.GetFileName(profile),Greatbow.Version,StringComparison.OrdinalIgnoreCase)
            && File.Exists(Path.Combine(profile,"Play Greatbow.exe")), "Select Play Greatbow.exe in "+Greatbow.Version+".");
        Plain(profile);
        string root=Directory.GetParent(profile).FullName;
        Greatbow.Verify(root);
        Greatbow.Require(Path.Combine(profile,@"engine_modules\GreatbowFeedback\GreatbowFeedback.dll"),Greatbow.FeedbackHash);
        Greatbow.Require(Path.Combine(profile,@"mods\MHGU Definitive Edition\exefs\subsdk3"),
            "08740a8fc803454c0e41d748f5e4bc13dd5656bcdd36461c6189e01856f1a04d");
        return root;
    }
    static uint Word(byte[] b,int pos) { return BitConverter.ToUInt32(b,pos); }
    static bool Magic(byte[] b,int pos,string id) { return Encoding.ASCII.GetString(b,pos,4)==id; }

    // Definitive Edition v1 sidecar format. The check word excludes itself.
    static void CheckFile(byte[] b,string name) {
        uint used=Word(b,8);
        Check(Magic(b,0,"MHDE") && Word(b,4)==1 && used>=32 && used<=b.Length,
            "Unsupported mod save header in "+name);
        uint hash=0x811c9dc5;
        for(int i=0;i<used;i++)
            if(i<12 || i>=16) hash=unchecked((hash^b[i])*0x01000193u);
        Check(hash==Word(b,12),"Damaged mod save: "+name);
        for(int i=32;i<used;) {
            Check(i+4<=used,"Incomplete record in "+name);
            i+=4+BitConverter.ToUInt16(b,i+2);
            Check(i<=used,"Incomplete record in "+name);
        }
    }
    internal static string Validate(Dictionary<string,byte[]> files) {
        Check(files.ContainsKey("system") && files.ContainsKey("system_backup"),
            "Choose a complete save_0 folder containing system and system_backup.");
        foreach(var f in files) {
            if(f.Key.StartsWith("mhgu_de_")) { CheckFile(f.Value,f.Key); continue; }
            var b=f.Value;
            Check(Word(b,28)==Size-36 && b[43]<3,"Unsupported MHGU save header in "+f.Key);
            for(int i=0;i<3;i++)
                Check(b[40+i]<=1 && Word(b,52+4*i)==First-36+i*Stride,
                    "Invalid hunter slot table in "+f.Key);
        }
        var hunters=new List<string>();
        var system=files["system"];
        for(int i=0;i<3;i++) {
            int offset=First+Stride*i, link=offset+0x50be;
            string name="mhgu_de_"+(i+1)+".bin";
            byte[] mod;
            bool present=files.TryGetValue(name,out mod);
            bool used=system[40+i]!=0;
            bool linked=used && Magic(system,link,"MHDL");
            Check(!present || linked,"Unmatched "+name+". Choose a complete, matching save set.");
            if(!used) continue;
            if(linked) {
                byte state=system[link+12];
                Check(state==1 || state==2,"Unsupported mod save state for slot "+(i+1));
                Check(state!=1 || present,"Missing "+name+" for hunter "+(i+1));
                if(present) Check(Word(system,link+4)==Word(mod,16) && Word(system,link+8)==Word(mod,20),
                    "Hunter or save generation mismatch in "+name);
            }
            int n=Array.IndexOf<byte>(system,0,offset,32);
            Check(n>offset,"Invalid hunter name in slot "+(i+1));
            string hunter=Encoding.UTF8.GetString(system,offset,n-offset);
            hunters.Add("Slot "+(i+1)+"   "+hunter);
        }
        Check(hunters.Count!=0,"No hunters found in this save.");
        return String.Join(Environment.NewLine,hunters);
    }
    internal static Dictionary<string,byte[]> ReadSet(string folder) {
        Plain(folder);
        var files=new Dictionary<string,byte[]>();
        foreach(string path in Directory.GetFileSystemEntries(folder)) {
            string name=Path.GetFileName(path);
            if(!Names.Contains(name)) {
                Check(!name.StartsWith("mhgu_de_",StringComparison.OrdinalIgnoreCase)
                    && !name.StartsWith("system",StringComparison.OrdinalIgnoreCase),
                    "Unrecognized save component: "+name);
                continue;
            }
            Plain(path);
            int size=name.StartsWith("system") ? Size : 0x8000;
            using(var stream=File.Open(path,FileMode.Open,FileAccess.Read,FileShare.Read))
            using(var reader=new BinaryReader(stream)) {
                Check(stream.Length==size,"Unexpected file size for "+name);
                byte[] bytes=reader.ReadBytes(size);
                Check(bytes.Length==size,"Short read from "+name);
                files.Add(name,bytes);
            }
        }
        return files;
    }
    static void Compare(Dictionary<string,byte[]> expected,string path) {
        var got=ReadSet(path);
        Check(expected.Count==got.Count && expected.All(kv=>got.ContainsKey(kv.Key)
            && kv.Value.SequenceEqual(got[kv.Key])), "Save changed or copy failed verification: "+path);
    }
    static string Import(string source,string profile,bool interactive) {
        Closed();
        VerifyInstall(profile);
        string folder=Path.GetDirectoryName(source);
        Check(Path.GetFileName(source)=="system","Select the file named system.");
        Check(!(profile+"\\").StartsWith(folder+"\\",StringComparison.OrdinalIgnoreCase),
            "The destination cannot be inside the source save.");
        var files=ReadSet(folder);
        string hunters=Validate(files);
        string final=Path.Combine(profile,"Hunters-"+DateTime.Now.ToString("yyyyMMdd-HHmmss")+"-"+Guid.NewGuid().ToString("N").Substring(0,6));
        string message=hunters+"\n\nFrom\n"+folder+"\n\nNew profile\n"+final+
            "\n\nCopy all hunter slots? Existing saves will stay in place. Future progress stays separate.";
        if(interactive && MessageBox.Show(message,"Import hunters into Greatbow v1.0.0-rc.1",
            MessageBoxButtons.OKCancel,MessageBoxIcon.Question,MessageBoxDefaultButton.Button2)!=DialogResult.OK) return null;
        Closed();
        return CopySet(files,folder,final);
    }
    internal static string CopySet(Dictionary<string,byte[]> files,string folder,string final) {
        string stage=Path.Combine(Path.GetDirectoryName(final),".import-"+Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(stage);
        try {
            Greatbow.WriteProfile(stage,final);
            foreach(string dir in new[]{"save","Original"}) {
                string dest=Path.Combine(stage,dir,"save_0");
                Directory.CreateDirectory(dest);
                foreach(var f in files) File.WriteAllBytes(Path.Combine(dest,f.Key),f.Value);
                Compare(files,dest);
            }
            File.Copy(Self,Path.Combine(stage,Play));
            Compare(files,folder);
            Closed();
            Directory.Move(stage,final);
        } catch(Exception e) {
            throw new IOException(e.Message+"\nNo profile was activated. Incomplete private copy: "+stage,e);
        }
        return Path.Combine(final,Play);
    }
    static string Pick(string title,string filename,string dir,string alt) {
        using(var dialog=new OpenFileDialog()) {
            dialog.Title=title;
            dialog.Filter=filename+"|"+filename;
            dialog.FileName=filename;
            dialog.AddExtension=false;
            dialog.InitialDirectory=dir;
            if(alt!=null && Directory.Exists(alt)) dialog.CustomPlaces.Add(alt);
            return dialog.ShowDialog()==DialogResult.OK ? dialog.FileName : null;
        }
    }
    [STAThread]
    static int Main(string[] args) {
        bool gui=args.Length==0;
        try {
            if(Path.GetFileName(Self).Equals(Play,StringComparison.OrdinalIgnoreCase)) {
                string home=Path.GetDirectoryName(Self);
                string assets=Directory.GetParent(home).FullName;
                Check(Path.GetFileName(home).StartsWith("Hunters-"),"Keep this launcher inside its imported profile.");
                Closed();
                string root=VerifyInstall(assets);
                Check(File.Exists(Path.Combine(home,@"save\save_0\system")),"Imported save missing. Check the Original folder.");
                Greatbow.Launch(root,home,assets);
                return 0;
            }
            Check(gui || (args.Length==3 && args[0]=="--import"),
                "Usage: Import Hunters.exe --import <path to system> <Greatbow-1.0.0-rc.1 folder>");
            string profile,source;
            if(gui) {
                Closed();
                string target=Pick("Choose Play Greatbow.exe inside Greatbow-1.0.0-rc.1","Play Greatbow.exe",Path.GetDirectoryName(Self),null);
                if(target==null) return 0;
                profile=Path.GetDirectoryName(target);
                string old=Path.Combine(Directory.GetParent(profile).FullName,@"Greatbow-0.1.1\save\save_0");
                string normal=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData),@"MHGURecomp\save\save_0");
                source=Pick("Choose system in your regular or previous Greatbow save_0 folder","system",
                    Directory.Exists(normal) ? normal : old,old);
                if(source==null) return 0;
            } else {
                profile=Path.GetFullPath(args[2]).TrimEnd('\\','/');
                source=Path.GetFullPath(args[1]);
            }
            string launcher=Import(source,profile,gui);
            if(launcher==null) return 0;
            Console.WriteLine(launcher);
            if(gui) {
                MessageBox.Show("Import verified. Use "+Play+" in the new folder to continue playing.\n\n"+launcher+
                    "\n\nKeep the parent Greatbow installation. Original contains your untouched import snapshot.","Greatbow");
                Process.Start("explorer.exe","/select,\""+launcher+"\"");
            }
            return 0;
        } catch(Exception e) {
            Console.Error.WriteLine(e.Message);
            if(gui) MessageBox.Show(e.Message,"Greatbow hunter import",MessageBoxButtons.OK,MessageBoxIcon.Error);
            return 1;
        }
    }
}
