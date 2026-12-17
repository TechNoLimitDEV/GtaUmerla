using System;
using System.IO;
using System.Text;
using System.Reflection;
using System.Threading;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Markup;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Web.Script.Serialization;
using System.Collections.Generic;
using System.Globalization;
using System.Windows.Threading;

class Studio {
    Window window;
    T Get<T>(string name) where T:class { return (T)window.FindName(name); }
    ComboBox Box(string name){return Get<ComboBox>(name);}
    bool Checked(string name){return Get<CheckBox>(name).IsChecked==true;}
    string Value(string name){return Convert.ToString(Box(name).SelectedValue);}
    void Click(string name,Action action){Get<Button>(name).Click+=delegate{action();};}
    readonly JavaScriptSerializer json=new JavaScriptSerializer();
    readonly StreamWriter output=new StreamWriter(Console.OpenStandardOutput(),new UTF8Encoding(false)){AutoFlush=true};
    bool updating,full,testing;
    WindowState oldState;
    DateTime last;
    WriteableBitmap image;
    string latest="";
    void Send(object command){
        if(testing)return;
        try{output.WriteLine(json.Serialize(command));}catch(IOException){Message("Потеряна связь с движком");}
    }
    void Fill(string name,params string[] values){
        var box=Box(name);
        box.Items.Clear();
        box.SelectedValuePath="Tag";
        foreach(string value in values){
            string[] pair=value.Split(new[]{'|'},2);
            box.Items.Add(new ComboBoxItem{Content=pair[0],Tag=pair[pair.Length-1]});
        }
        box.SelectedIndex=0;
    }
    void Items(string name,object data,string first){
        var values=new List<string>();
        if(first!=null)values.Add(first);
        foreach(System.Collections.IList item in (System.Collections.IEnumerable)data){
            string label=(string)item[0],id=(string)item[1];
            if(name=="Rates"){
                long ticks=long.Parse(id);
                if(ticks<=0)continue;
                label=(10000000.0/ticks).ToString("0.###",CultureInfo.InvariantCulture);
                id=label;
            }
            if(name=="Pixels" && id=="0")continue;
            values.Add(label+"|"+id);
        }
        Fill(name,values.ToArray());
    }
    void Request(string action){
        if(updating || Value("Devices")=="")return;
        string size=Box("Sizes").Text.Trim();
        if(size.StartsWith("Авто"))size="";
        string fps=Box("Rates").Text.Trim().Replace(',','.');
        double hz;
        if(!double.TryParse(fps,NumberStyles.Float,CultureInfo.InvariantCulture,out hz) || hz<0 || hz>240){
            Message("Укажите FPS от 0 до 240");return;
        }
        if(action=="connect"){
            Clear();
            Message("Подключение…");
        }
        Send(new {action=action,device=Value("Devices"),resolution=size,fps=hz,
            pixel=Value("Pixels"),space=Value("Space"),range=Value("Range"),
            buffer=Value("Buffer"),audio=Value("Audio"),flip=Checked("Flip"),
            decode=Checked("Decode"),monitor=Checked("Monitor")});
    }
    void Effect(){
        int mix=(int)Get<Slider>("Mix").Value;
        Get<TextBlock>("Percent").Text=mix+"%";
        Send(new {action="look",look=Value("Look"),mix=mix,compare=Checked("Compare")});
    }
    void Message(string text){
        latest=text;
        Get<TextBlock>("Status").Text=text;
        Get<TextBlock>("Hint").Text=text;
    }
    void Clear(){
        Get<Image>("Video").Source=null;
        Get<Grid>("Waiting").Visibility=Visibility.Visible;
        image=null;
    }
    void Update(string line){
        var obj=json.Deserialize<Dictionary<string,object>>(line);
        updating=true;
        try{
            if(obj.ContainsKey("status"))Message((string)obj["status"]);
            if(obj.ContainsKey("looks"))Items("Look",obj["looks"],null);
            if(obj.ContainsKey("devices")){
                Items("Devices",obj["devices"],null);
                Items("Audio",obj["audio"],"Звук карты|");
                Fill("Sizes","Авто · драйвер|");
                Fill("Rates","0");Fill("Pixels","Авто|0");
                Message(Value("Devices")==""?"Нет устройств. Проверьте USB и нажмите «Обновить».":"Выберите карту и нажмите «Начать захват».");
            }
            if(obj.ContainsKey("sizes")){
                var size=Box("Sizes").Text;
                var rate=Box("Rates").Text;
                var pixel=Value("Pixels");
                Items("Sizes",obj["sizes"],"Авто · драйвер|");
                if(size!="")Box("Sizes").Text=size;
                Items("Rates",obj["rates"],"0");
                if(rate!="")Box("Rates").Text=rate;
                Items("Pixels",obj["pixels"],"Авто|0");
                Box("Pixels").SelectedValue=pixel;
                if(Box("Pixels").SelectedIndex<0)Box("Pixels").SelectedIndex=0;
            }
        }finally{updating=false;}
        if(obj.ContainsKey("devices"))Request("query");
    }
    void Present(byte[] data){
        if(image==null){
            image=new WriteableBitmap(1920,1080,96,96,PixelFormats.Bgr32,null);
            Get<Grid>("Waiting").Visibility=Visibility.Collapsed;
            Get<Image>("Video").Source=image;
        }
        image.WritePixels(new Int32Rect(0,0,1920,1080),data,7680,0);
        last=DateTime.UtcNow;
    }
    void Read(){
        try{
            var reader=new BinaryReader(Console.OpenStandardInput());
            byte[] pixels=new byte[1920*1080*4];
            for(;;){
                int count=reader.ReadInt32();
                if(count<0 || count>2000000)throw new InvalidDataException();
                if(count==0){
                    for(int i=0;i<pixels.Length;){
                        int n=reader.Read(pixels,i,pixels.Length-i);
                        if(n==0)throw new EndOfStreamException();
                        i+=n;
                    }
                    window.Dispatcher.Invoke(new Action(delegate{Present(pixels);}));
                }else{
                    var line=Encoding.UTF8.GetString(reader.ReadBytes(count));
                    window.Dispatcher.Invoke(new Action(delegate{Update(line);}));
                }
            }
        }catch(Exception e){
            if(!window.Dispatcher.HasShutdownStarted)
                window.Dispatcher.BeginInvoke(new Action(delegate{Clear();Message("Канал закрыт · "+e.Message);}));
        }
    }
    void Toggle(){
        full=!full;
        foreach(string name in new[]{"Panel","Header","Footer"})
            Get<FrameworkElement>(name).Visibility=full?Visibility.Collapsed:Visibility.Visible;
        Get<Grid>("Root").Margin=new Thickness(full?0:16);
        if(full)oldState=window.WindowState;
        window.WindowState=WindowState.Normal;
        window.WindowStyle=full?WindowStyle.None:WindowStyle.SingleBorderWindow;
        window.WindowState=full?WindowState.Maximized:oldState;
    }
    void Save(){
        if(image==null)return;
        var dialog=new Microsoft.Win32.SaveFileDialog{Filter="PNG|*.png",FileName="Miami-"+DateTime.Now.ToString("yyyyMMdd-HHmmss")};
        if(dialog.ShowDialog()==true){
            try{
                var encoder=new PngBitmapEncoder();
                encoder.Frames.Add(BitmapFrame.Create(image));
                using(var file=File.Create(dialog.FileName))encoder.Save(file);
            }catch(Exception e){Message(e.Message);}
        }
    }
    void Run(bool test){
        testing=test;
        using(var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("ui.xaml"))
            window=(Window)XamlReader.Load(stream);
        Fill("Space","Авто|default","SDR 709|709","SDR 601|601","HDR PQ|2100PQ","HDR HLG|2100HLG");
        Fill("Range","Авто|default","Limited|partial","Full|full");
        Fill("Buffer","Авто|0","Минимальная|2","Включена|1");
        Fill("Look","Neutral");Fill("Rates","0");Fill("Pixels","Авто|0");
        Click("Full",Toggle);Click("Snap",Save);
        Click("Start",delegate{Request("connect");});
        Click("Stop",delegate{Clear();Send(new {action="stop"});});
        Click("Scan",delegate{Clear();Send(new {action="scan"});});
        Click("Driver",delegate{Send(new {action="video_config"});});
        Click("Input",delegate{Send(new {action="xbar_config"});});
        Click("Adapt",delegate{
            var sizes=Box("Sizes");
            foreach(var option in new[]{"1920x1080","1280x720"}){
                sizes.SelectedValue=option;
                if(sizes.SelectedIndex>=0){Box("Rates").Text="60";Box("Pixels").SelectedIndex=0;Request("query");return;}
            }
            sizes.SelectedIndex=0;Box("Rates").Text="0";Request("query");
        });
        Box("Devices").SelectionChanged+=delegate{
            if(updating)return;
            Box("Sizes").SelectedIndex=0;Box("Rates").Text="0";Box("Pixels").SelectedIndex=0;Request("query");
        };
        foreach(var key in new[]{"Sizes","Rates"}){
            Box(key).DropDownClosed+=delegate{Request("query");};
            Box(key).LostKeyboardFocus+=delegate{if(!updating)Request("query");};
        }
        Box("Look").SelectionChanged+=delegate{if(!updating)Effect();};
        Get<Slider>("Mix").ValueChanged+=delegate{Effect();};
        Get<CheckBox>("Compare").Click+=delegate{Effect();};
        window.PreviewKeyDown+=(sender,e)=>{
            if(e.Key==Key.F11 || (full && e.Key==Key.Escape)){Toggle();e.Handled=true;}
        };
        var timer=new DispatcherTimer{Interval=TimeSpan.FromSeconds(1)};
        timer.Tick+=delegate{
            if(image!=null && (DateTime.UtcNow-last).TotalSeconds>3){Clear();Message("Поток остановлен. Повторите подключение.");}
        };
        if(test){
            Update("{\"devices\":[[\"Device\",\"test\"]],\"audio\":[]}");
            Update("{\"sizes\":[[\"1920x1080\",\"1920x1080\"]],\"rates\":[],\"pixels\":[]}");
            Present(new byte[1920*1080*4]);Clear();window.Close();return;
        }
        Effect();timer.Start();
        Message("Подготовка libobs  ·  при первом запуске загружается 176 МБ");
        new Thread(Read){IsBackground=true}.Start();
        window.ShowDialog();
    }
    [STAThread] static int Main(string[] args){
        try{new Studio().Run(args.Length>0 && args[0]=="--test");return 0;}
        catch(Exception e){Console.Error.WriteLine(e);return 1;}
    }
}
