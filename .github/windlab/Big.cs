
using System; using System.IO; using System.Windows.Forms; using System.Drawing;
class B : Form {
  static string LOG = Environment.GetEnvironmentVariable("FIXTURE_LOG");
  static void L(string s){ var b=System.Text.Encoding.UTF8.GetBytes(DateTime.UtcNow.ToString("HH:mm:ss.fff")+" "+s+"\r\n");
    for(int i=0;i<200;i++){ try{ using(var fs=new FileStream(LOG,FileMode.Append,FileAccess.Write,FileShare.ReadWrite|FileShare.Delete)){ fs.Write(b,0,b.Length);} return; } catch(IOException){ System.Threading.Thread.Sleep(5);} } }
  public static string LONG = "LongLabel-" + Rep();
  static string Rep(){ var s=new System.Text.StringBuilder(); for(int i=0;i<590;i++) s.Append("abcdefghij"[i%10]); return s.ToString(); }
  Panel p; int y=0;
  void Add(string acc, string tag){ var b=new Button{Text=tag, AccessibleName=acc, Location=new Point(5,y), Size=new Size(200,22)}; y+=24;
    b.Click+=(s,e)=>L("click "+Text+" "+tag); p.Controls.Add(b); }
  B(string mode){
    Text="CUA9 "+mode; StartPosition=FormStartPosition.Manual; Location=new Point(mode=="Long"?40:560, 400); Size=new Size(460,300);
    p=new Panel{Dock=DockStyle.Fill, AutoScroll=true}; Controls.Add(p);
    if(mode=="Long"){ Add(LONG,"LongUnique"); Add("Short Neighbor","Neighbor"); }
    else { Add("Dup Short","DupShort#A"); Add(LONG,"DupLong#A"); for(int i=0;i<300;i++) Add("Filler "+i,"Filler"+i); Add("Dup Short","DupShort#B"); Add(LONG,"DupLong#B"); Add("Tail Only","TailOnly"); }
    Shown+=(s,e)=>L("shown "+Text+" pid="+System.Diagnostics.Process.GetCurrentProcess().Id+" hwnd="+Handle.ToInt64()+" controls="+p.Controls.Count);
  }
  [STAThread] static void Main(string[] a){ Application.EnableVisualStyles(); Application.Run(new B(a[0])); }
}
