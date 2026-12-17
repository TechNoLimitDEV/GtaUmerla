// Windows .NET Framework launcher. The CI embeds the digest of this release's installer.
using System;
using System.IO;
using System.Linq;
using System.Net;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media.Imaging;
using System.Reflection;
using System.IO.Compression;
using System.Diagnostics;
using System.Security.Cryptography;
using System.Threading.Tasks;
using FolderBrowserDialog=System.Windows.Forms.FolderBrowserDialog;
using Microsoft.Win32;

class Launcher : Window {
    const string VersionName = "@VERSION@", Digest = "@DIGEST@";
    const string Address = "https://github.com/TechNoLimitDEV/GtaUmerla/releases/download/v" + VersionName + "/GtaUmerla-Portable.zip";
    const string Uninstall = @"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Uninstall\GtaUmerla.MiamiStudio_is1";
    TextBlock folder,status,percent,hint;
    Border fill;
    void Progress(double n) {
        fill.Width=692*n/100;
        percent.Text=n.ToString("0")+"%";
    }
    Button browse, install, launch;
    bool busy;
    bool ru = System.Globalization.CultureInfo.CurrentUICulture.TwoLetterISOLanguageName == "ru";
    string L(string en,string rus) { return ru ? rus : en; }

    public Launcher() {
        Title="GtaUmerla · Miami Studio";
        Width=760; Height=510;
        WindowStyle=WindowStyle.None;
        ResizeMode=ResizeMode.NoResize;
        WindowStartupLocation=WindowStartupLocation.CenterScreen;
        var assembly=Assembly.GetExecutingAssembly();
        Grid root;
        using(var xml=assembly.GetManifestResourceStream("ui.xaml"))
            root=(Grid)System.Windows.Markup.XamlReader.Load(xml);
        Content=root;
        var img=new BitmapImage();
        img.BeginInit();
        img.StreamSource=assembly.GetManifestResourceStream("coast.png");
        img.CacheOption=BitmapCacheOption.OnLoad;
        img.EndInit();
        ((Image)root.FindName("art")).Source=img;
        ((Grid)root.FindName("hero")).MouseLeftButtonDown+=delegate {DragMove();};
        ((Button)root.FindName("exit")).Click+=delegate {Close();};
        ((Button)root.FindName("mini")).Click+=delegate {WindowState=WindowState.Minimized;};
        ((TextBlock)root.FindName("version")).Text="v"+VersionName+"   /   Windows x64";
        ((TextBlock)root.FindName("heading")).Text=L("Installation folder","Папка установки");
        folder=(TextBlock)root.FindName("folder");
        hint=(TextBlock)root.FindName("hint");
        hint.Text=L("Select a drive and folder","Выберите диск и папку");
        status=(TextBlock)root.FindName("status");
        percent=(TextBlock)root.FindName("percent");
        fill=(Border)root.FindName("fill");
        browse=(Button)root.FindName("browse");
        launch=(Button)root.FindName("launch");
        install=(Button)root.FindName("install");
        browse.Content=L("Browse","Выбрать папку");
        launch.Content=L("Launch","Запустить");
        browse.Click+=delegate {
            using(var pick=new FolderBrowserDialog {Description=L("Choose an installation folder","Выберите папку установки"),ShowNewFolderButton=true,RootFolder=Environment.SpecialFolder.Desktop}) {
                if(pick.ShowDialog()==System.Windows.Forms.DialogResult.OK) SelectPath(pick.SelectedPath);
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
            browse.IsEnabled=launch.IsEnabled=install.IsEnabled=false;
            string result;
            try {
                await InstallAt(folder.Text);
                Registry.SetValue(@"HKEY_CURRENT_USER\Software\GtaUmerla","ChosenFolder",folder.Text);
                result=L("Ready. Click Launch.","Готово. Нажмите «Запустить».");
            } catch(Exception e) {
                result=L("Installation failed. ","Ошибка установки. ")+e.Message;
            }
            busy=false;
            browse.IsEnabled=true;
            UpdateButtons();
            status.Text=result;
        };
        Closing+=(s,e)=>{e.Cancel=busy;};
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
        return File.Exists(Path.Combine(dir,"portable.txt")) && File.Exists(Path.Combine(dir,"GtaUmerla.exe"));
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
        hint.Visibility=chosen?Visibility.Collapsed:Visibility.Visible;
        bool exists=chosen && Installed(folder.Text);
        install.IsEnabled=chosen;
        install.Content=exists?L("Update / repair","Обновить / починить"):L("Install","Установить");
        launch.IsEnabled=exists && File.Exists(Path.Combine(folder.Text,"GtaUmerla.exe")) && File.Exists(Path.Combine(folder.Text,@"_internal\PIL\_imaging.cp311-win_amd64.pyd"));
        status.Text=chosen?L("Check the path above and close GtaUmerla before installation.","Проверьте путь выше и закройте GtaUmerla перед установкой."):L("Select a folder first. No default path is used.","Сначала выберите папку. Автоматической установки нет.");
    }
    static bool Valid(string path) {
        using(var file=File.OpenRead(path))
        using(var sha=SHA256.Create())
            return BitConverter.ToString(sha.ComputeHash(file)).Replace("-","").ToLowerInvariant()==Digest;
    }
    static void MovePath(string a,string b) { if(Directory.Exists(a)) Directory.Move(a,b); else File.Move(a,b); }
    async Task InstallAt(string dir) {
        if(String.IsNullOrWhiteSpace(dir)) throw new InvalidOperationException();
        Directory.CreateDirectory(dir);
        string work=Path.Combine(dir,".install-"+Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(work);
        string setup=Path.Combine(work,"app.zip");
        try {
            Progress(0);
            status.Text=L("Checking files…","Проверка файлов…");
            string offline=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"GtaUmerla-Portable.zip");
            if(File.Exists(offline) && await Task.Run(()=>Valid(offline))) {
                await Task.Run(()=>File.Copy(offline,setup));
            } else {
                status.Text=L("Downloading…","Загрузка с GitHub…");
                using(var client=new WebClient()) {
                    client.Headers[HttpRequestHeader.UserAgent]="GtaUmerla-Launcher/"+VersionName;
                    client.DownloadProgressChanged+=(s,e)=>{
                        Progress(Math.Max(0,Math.Min(100,e.ProgressPercentage))*.8);
                        status.Text=L("Download","Загрузка")+"   ·   "+(e.BytesReceived/1048576)+" / "+(e.TotalBytesToReceive/1048576)+" MB";
                    };
                    await client.DownloadFileTaskAsync(new Uri(Address),setup);
                }
            }
            Progress(82);
            status.Text=L("Verifying SHA-256…","Проверка SHA-256…");
            if(!await Task.Run(()=>Valid(setup))) throw new InvalidDataException("SHA-256");
            Progress(88);
            status.Text=L("Unpacking to ","Распаковка в ")+dir;
            await Task.Run(()=>{
                string next=Path.Combine(work,"new");
                ZipFile.ExtractToDirectory(setup,next);
                if(!Installed(next) || !File.Exists(Path.Combine(next,@"_internal\PIL\_imaging.cp311-win_amd64.pyd")))
                    throw new IOException("Incomplete archive");
                string[] names={"GtaUmerla.exe","_internal","portable.txt"};
                var undo=new System.Collections.Generic.Stack<Action>();
                try {
                    foreach(string name in names) {
                        string dest=Path.Combine(dir,name),src=Path.Combine(next,name),old=Path.Combine(work,name);
                        if(Directory.Exists(dest)||File.Exists(dest)) {
                            MovePath(dest,old);
                            undo.Push(()=>MovePath(old,dest));
                        }
                        MovePath(src,dest);
                        undo.Push(()=>MovePath(dest,src));
                    }
                } catch {
                    while(undo.Count>0) undo.Pop()();
                    throw;
                }
            });
            Progress(100);
        } finally {
            try {Directory.Delete(work,true);} catch(IOException) {}
        }
    }
    [STAThread]
    static int Main(string[] args) {
        var app=new Application();
        ServicePointManager.SecurityProtocol=SecurityProtocolType.Tls12;
        Launcher window; try {window=new Launcher();} catch(Exception e) {File.WriteAllText("launcher-error.txt",e.ToString()); return 4;} {
            #if LAUNCHER_TEST
            if(args.Length==2 && args[0]=="--test-install") {
                if(window.install.IsEnabled || window.folder.Text.Length!=0) return 1;
                window.SelectPath(args[1]);
                if(window.folder.Text!=args[1]) return 2;
                int code=3;
                window.Loaded+=async delegate {
                    try {await window.InstallAt(window.folder.Text); window.UpdateButtons(); if(window.launch.IsEnabled) code=0;}
                    catch(Exception e) {File.WriteAllText("launcher-error.txt",e.ToString());}
                    window.Close();
                };
                app.Run(window);
                return code;
            }
            #endif
            app.Run(window);
            return 0;
        }
    }
}
