// Extra synthetic fixtures. Modes: WaitReady | WaitPartial | WaitDup | Delta | Gamma
// Every user-visible input is appended to %FIXTURE_LOG% (the only ground truth the graders use).
using System; using System.IO; using System.Windows.Forms; using System.Drawing;
class E : Form {
  static string LOG = Environment.GetEnvironmentVariable("FIXTURE_LOG");
  static void L(string s){ var b=System.Text.Encoding.UTF8.GetBytes(DateTime.UtcNow.ToString("HH:mm:ss.fff")+" "+s+"\r\n");
    for(int i=0;i<200;i++){ try{ using(var fs=new FileStream(LOG,FileMode.Append,FileAccess.Write,FileShare.ReadWrite|FileShare.Delete)){ fs.Write(b,0,b.Length);} return; } catch(IOException){ System.Threading.Thread.Sleep(5);} } }
  static string R(Control c){ var r=c.RectangleToScreen(c.ClientRectangle); return "["+r.X+","+r.Y+","+r.Width+","+r.Height+"]"; }
  Button Mk(string text, int x, int y){ var b=new Button{Text=text, AccessibleName=text, Location=new Point(x,y), Size=new Size(180,40)};
    b.Click+=(s,e)=>{ var c=Cursor.Position; L("click "+mode+" "+b.Text+" cursor=("+c.X+","+c.Y+") rect="+R(b)); }; Controls.Add(b); return b; }
  string mode;
  E(string m, int x, int y){
    mode=m; Text="CUA9 "+m; StartPosition=FormStartPosition.Manual; Location=new Point(x,y); Size=new Size(460,220);
    if(m.StartsWith("Wait")){
      var st=Mk("Start",20,20); Button twin=null;
      if(m=="WaitDup") twin=Mk("Idle",220,20);
      st.Click+=(s,e)=>{ if(st.Text!="Start") return; st.Text="Loading Ready"; st.AccessibleName="Loading Ready"; L(mode+" label Loading Ready");
        if(m=="WaitPartial") return;
        var t=new Timer{Interval=900}; t.Tick+=(s2,e2)=>{ t.Stop(); st.Text="Ready"; st.AccessibleName="Ready";
          if(twin!=null){ twin.Text="Ready"; twin.AccessibleName="Ready"; } L(mode+" label Ready"); }; t.Start(); };
    } else if(m=="Delta"){
      // Clicking Shift moves its sibling: Target and Decoy trade places, so a pre-click index for Target is stale.
      var sh=Mk("Shift",20,20); var tg=Mk("Target",220,20); var dc=Mk("Decoy",220,80);
      sh.Click+=(s,e)=>{ var p=tg.Location; tg.Location=dc.Location; dc.Location=p;
        L("Delta shifted Target="+R(tg)+" Decoy="+R(dc)); };
    } else {
      var a=Mk("Left Btn",20,20); var b=Mk("Right Btn",220,20);
      var flag=Path.Combine(Path.GetDirectoryName(LOG),"swap.flag");
      var t=new Timer{Interval=100}; t.Tick+=(s,e)=>{ if(!File.Exists(flag)) return; try{File.Delete(flag);}catch{}
        L("Gamma before-swap Left="+R(a)+" Right="+R(b)); var p=a.Location; a.Location=b.Location; b.Location=p;
        L("Gamma swapped Left="+R(a)+" Right="+R(b)); }; t.Start();
    }
    Shown+=(s,e)=>L("shown "+Text+" pid="+System.Diagnostics.Process.GetCurrentProcess().Id+" hwnd="+Handle.ToInt64());
  }
  [STAThread] static void Main(string[] a){ Application.EnableVisualStyles(); Application.Run(new E(a[0], int.Parse(a[1]), int.Parse(a[2]))); }
}
