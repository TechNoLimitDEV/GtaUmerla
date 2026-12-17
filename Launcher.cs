// Windows .NET Framework launcher. The CI embeds the digest of this release's installer.
using System;
using System.IO;
using System.Linq;
using System.Net;
using System.Drawing;
using System.Diagnostics;
using System.Security.Cryptography;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Win32;

class Launcher : Form {
    const string VersionName = "@VERSION@", Digest = "@DIGEST@";
    const string Address = "https://github.com/TechNoLimitDEV/GtaUmerla/releases/download/v" + VersionName + "/GtaUmerla.exe";
    const string Uninstall = @"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Uninstall\GtaUmerla.MiamiStudio_is1";
    TextBox folder = new TextBox();
    Label status = new Label();
    ProgressBar bar = new ProgressBar();
    Button browse, install, launch;
    bool busy;
    bool ru = System.Globalization.CultureInfo.CurrentUICulture.TwoLetterISOLanguageName == "ru";
    string L(string en,string rus) { return ru ? rus : en; }

    Button AddButton(string name,int x,int y,int width,bool primary) {
        Button b = new Button { Text=name, FlatStyle=FlatStyle.Flat, BackColor=primary?Color.LightSalmon:Color.FromArgb(52,48,74),
            ForeColor=primary?Color.Black:Color.White, Cursor=Cursors.Hand };
        b.FlatAppearance.BorderSize=0;
        b.SetBounds(x,y,width,38);
        Controls.Add(b);
        return b;
    }

    public Launcher() {
        Text="GtaUmerla  ·  Launcher";
        Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        AutoScaleDimensions=new SizeF(96,96);
        AutoScaleMode=AutoScaleMode.Dpi;
        Font=new Font("Segoe UI",10);
        ClientSize=new Size(610,298);
        FormBorderStyle=FormBorderStyle.FixedDialog;
        MaximizeBox=false;
        StartPosition=FormStartPosition.CenterScreen;
        BackColor=Color.FromArgb(22,20,38);
        ForeColor=Color.White;
        var title=new Label {Text="GtaUmerla   /   "+VersionName+"  BETA",Font=new Font("Segoe UI",16,FontStyle.Bold),ForeColor=Color.LightSalmon};
        title.SetBounds(22,16,560,40);
        folder.ReadOnly=true;
        folder.BackColor=Color.FromArgb(42,39,62);
        folder.ForeColor=Color.White;
        folder.SetBounds(24,82,408,30);
        status.SetBounds(22,129,565,58);
        bar.SetBounds(24,193,562,6);
        Controls.AddRange(new Control[]{title,folder,status,bar});
        browse=AddButton(L("Select folder","Выбрать папку"),444,75,142,false);
        install=AddButton(L("Install","Установить"),398,231,188,true);
        launch=AddButton(L("Launch","Запустить"),246,231,142,false);
        browse.Click+=delegate {
            using(var pick=new FolderBrowserDialog {Description=L("Choose an installation folder","Выберите папку установки"),ShowNewFolderButton=true,RootFolder=Environment.SpecialFolder.Desktop}) {
                if(pick.ShowDialog(this)==DialogResult.OK) SelectPath(pick.SelectedPath);
            }
        };
        launch.Click+=delegate {
            try {
                Process.Start(new ProcessStartInfo(Path.Combine(folder.Text,"GtaUmerla.exe")) {WorkingDirectory=folder.Text,UseShellExecute=false});
                Close();
            } catch(Exception e) { status.Text=e.Message; }
        };
        install.Click+=async delegate {
            busy=true;
            browse.Enabled=launch.Enabled=install.Enabled=false;
            string result;
            try {
                await InstallAt(folder.Text);
                Registry.SetValue(@"HKEY_CURRENT_USER\Software\GtaUmerla","ChosenFolder",folder.Text);
                result=L("Ready. Click Launch.","Готово. Нажмите «Запустить».");
            } catch(Exception e) {
                result=L("Installation failed. ","Ошибка установки. ")+e.Message;
            }
            busy=false;
            browse.Enabled=true;
            UpdateButtons();
            status.Text=result;
        };
        FormClosing+=(s,e)=>{e.Cancel=busy;};
        UpdateButtons();
        string last=Registry.GetValue(@"HKEY_CURRENT_USER\Software\GtaUmerla","ChosenFolder","") as string;
        if(!String.IsNullOrEmpty(last) && Installed(last)) {
            folder.Text=last;
            UpdateButtons();
            return;
        }
        var old=Registry.GetValue(Uninstall,"InstallLocation","") as string;
        if(!String.IsNullOrEmpty(old) && Directory.Exists(old))
            status.Text=L("Previous installation found. Select its folder to update or choose a new one. ","Найдена установка. Выберите эту папку для обновления или укажите новую. ")+old;
    }

    static bool Installed(string dir) {
        return File.Exists(Path.Combine(dir,"unins000.exe")) && (Directory.Exists(Path.Combine(dir,"_internal")) || File.Exists(Path.Combine(dir,"GtaUmerla.exe")));
    }
    void SelectPath(string path) {
        try {
            string dir=Path.GetFullPath(path);
            if(!Installed(dir) && (dir==Path.GetPathRoot(dir) || Directory.EnumerateFileSystemEntries(dir).Any()))
                dir=Path.Combine(dir,"GtaUmerla");
            if(Directory.Exists(dir) && !Installed(dir) && Directory.EnumerateFileSystemEntries(dir).Any())
                throw new IOException(L("Choose an empty folder.","Выберите пустую папку."));
            folder.Text=dir;
            UpdateButtons();
        } catch(Exception e) {status.Text=e.Message;}
    }
    void UpdateButtons() {
        bool chosen=folder.Text.Length!=0;
        bool exists=chosen && Installed(folder.Text);
        install.Enabled=chosen;
        install.Text=exists?L("Update / repair","Обновить / починить"):L("Install","Установить");
        launch.Enabled=exists && File.Exists(Path.Combine(folder.Text,"GtaUmerla.exe")) && File.Exists(Path.Combine(folder.Text,@"_internal\PIL\_imaging.cp311-win_amd64.pyd"));
        status.Text=chosen?L("Check the path above and close GtaUmerla before installation.","Проверьте путь выше и закройте GtaUmerla перед установкой."):L("Select a folder first. No default path is used.","Сначала выберите папку. Автоматической установки нет.");
    }
    static bool Valid(string path) {
        using(var file=File.OpenRead(path))
        using(var sha=SHA256.Create())
            return BitConverter.ToString(sha.ComputeHash(file)).Replace("-","").ToLowerInvariant()==Digest;
    }
    async Task InstallAt(string dir) {
        if(String.IsNullOrWhiteSpace(dir)) throw new InvalidOperationException();
        Directory.CreateDirectory(dir);
        string setup=Path.Combine(dir,"setup-"+Guid.NewGuid().ToString("N")+".exe");
        try {
            bar.Value=0;
            status.Text=L("Checking installer…","Проверка установщика…");
            string offline=Path.Combine(Application.StartupPath,"GtaUmerla.exe");
            if(File.Exists(offline) && await Task.Run(()=>Valid(offline))) {
                await Task.Run(()=>File.Copy(offline,setup));
            } else {
                status.Text=L("Downloading from GitHub…","Загрузка с GitHub…");
                using(var client=new WebClient()) {
                    client.Headers[HttpRequestHeader.UserAgent]="GtaUmerla-Launcher/"+VersionName;
                    client.DownloadProgressChanged+=(s,e)=>bar.Value=Math.Max(0,Math.Min(100,e.ProgressPercentage));
                    await client.DownloadFileTaskAsync(new Uri(Address),setup);
                }
            }
            using(var guard=File.Open(setup,FileMode.Open,FileAccess.Read,FileShare.Read)) {
                if(!await Task.Run(()=>Valid(setup)))
                    throw new InvalidDataException(L("SHA-256 mismatch. Retry.","Файл повреждён. Повторите загрузку."));
                bar.Value=100;
                status.Text=L("Installing…","Установка…");
                var args="/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CURRENTUSER /NOCLOSEAPPLICATIONS /DIR=\""+dir+"\"";
                using(var child=Process.Start(new ProcessStartInfo(setup,args){ UseShellExecute=false,WorkingDirectory=dir })) {
                    await Task.Run(()=>child.WaitForExit());
                    if(child.ExitCode!=0) throw new IOException("Setup "+child.ExitCode);
                }
            }
            if(!Installed(dir) || !File.Exists(Path.Combine(dir,"GtaUmerla.exe")) || !File.Exists(Path.Combine(dir,@"_internal\PIL\_imaging.cp311-win_amd64.pyd")))
                throw new IOException(L("Incomplete installation. Retry.","Файлы установлены не полностью. Повторите попытку."));
        } finally { if(File.Exists(setup)) File.Delete(setup); }
    }
    [STAThread]
    static int Main(string[] args) {
        Application.EnableVisualStyles();
        ServicePointManager.SecurityProtocol=SecurityProtocolType.Tls12;
        using(var window=new Launcher()) {
            #if LAUNCHER_TEST
            if(args.Length==2 && args[0]=="--test-install") {
                if(window.install.Enabled || window.folder.Text.Length!=0) return 1;
                window.SelectPath(args[1]);
                if(window.folder.Text!=args[1]) return 2;
                int code=3;
                window.Shown+=async delegate {
                    try {await window.InstallAt(window.folder.Text); window.UpdateButtons(); if(window.launch.Enabled) code=0;}
                    catch(Exception e) {File.WriteAllText("launcher-error.txt",e.ToString());}
                    window.Close();
                };
                Application.Run(window);
                return code;
            }
            #endif
            Application.Run(window);
            return 0;
        }
    }
}
