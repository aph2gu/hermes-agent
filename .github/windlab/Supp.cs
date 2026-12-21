// Supplemental fixture (separate from the frozen 71): "CUA9 Omega".
// Refresh renames its sibling "Status ..." button; Name Field + Apply for edit -> click -> write;
// an unnamed Note Field (label = its value) + Save for the changed-label write; a scrolling panel holds Far Btn / Far Field scrolled out of view (genuinely offscreen, reported as onscreen=0).
// Every received input is appended to %FIXTURE_LOG% with the receiving control: the graders' only ground truth.
using System; using System.IO; using System.Windows.Forms; using System.Drawing;
class O : Form {
  static string LOG = Environment.GetEnvironmentVariable("FIXTURE_LOG");
  static void L(string s){ var b=System.Text.Encoding.UTF8.GetBytes(DateTime.UtcNow.ToString("HH:mm:ss.fff")+" "+s+"\r\n");
    for(int i=0;i<200;i++){ try{ using(var fs=new FileStream(LOG,FileMode.Append,FileAccess.Write,FileShare.ReadWrite|FileShare.Delete)){ fs.Write(b,0,b.Length);} return; } catch(IOException){ System.Threading.Thread.Sleep(5);} } }
  static Rectangle S(Control c){ return c.RectangleToScreen(c.ClientRectangle); }
  static string R(Control c){ var r=S(c); return "["+r.X+","+r.Y+","+r.Width+","+r.Height+"]"; }
  Panel pane;
  string On(Control c){ if(c.Parent!=pane) return "1"; var v=Rectangle.Intersect(S(c), pane.RectangleToScreen(pane.ClientRectangle)); return v.Width>0&&v.Height>0?"1":"0"; }
  Button Mk(Control parent, string text, int x, int y){ var b=new Button{Text=text, AccessibleName=text, Location=new Point(x,y), Size=new Size(180,40)};
    b.Click+=(s,e)=>{ var c=Cursor.Position; L("click Omega "+b.Text+" cursor=("+c.X+","+c.Y+") rect="+R(b)+" onscreen="+On(b)); }; parent.Controls.Add(b); return b; }
  TextBox Field(Control parent, string name, int x, int y){ var t=new TextBox{Location=new Point(x,y), Size=new Size(180,24)};
    if(!name.StartsWith("Note")) t.AccessibleName=name;  // Note Field stays unnamed: its accessible label is its value
    t.TextChanged+=(s,e)=>L("value Omega "+name+"="+t.Text+" rect="+R(t)+" onscreen="+On(t));
    t.MouseDown+=(s,e)=>{ var c=Cursor.Position; L("click Omega "+name+" cursor=("+c.X+","+c.Y+") rect="+R(t)+" onscreen="+On(t)); };
    parent.Controls.Add(t); return t; }
  O(){
    Text="CUA9 Omega"; StartPosition=FormStartPosition.Manual; Location=new Point(20,20); Size=new Size(520,380);
    int n=0; var refresh=Mk(this,"Refresh",20,20); var status=Mk(this,"Status idle",220,20);
    refresh.Click+=(s,e)=>{ n++; status.Text="Status "+n; status.AccessibleName=status.Text; L("Omega sibling refreshed "+status.Text); };
    var name=Field(this,"Name Field",20,86); var apply=Mk(this,"Apply",220,80);
    apply.Click+=(s,e)=>L("Omega apply Name Field="+name.Text);
    pane=new Panel{Location=new Point(20,140), Size=new Size(460,120), AutoScroll=true, BorderStyle=BorderStyle.FixedSingle};
    var note=Field(this,"Note Field",20,276); note.Text="draft"; var save=Mk(this,"Save",220,270);
    save.Click+=(s,e)=>L("Omega save Note Field="+note.Text);
    Controls.Add(pane); Mk(pane,"Near Btn",10,10); var far=Mk(pane,"Far Btn",10,420); var ff=Field(pane,"Far Field",10,480);
    Shown+=(s,e)=>L("shown "+Text+" pid="+System.Diagnostics.Process.GetCurrentProcess().Id+" hwnd="+Handle.ToInt64()
      +" Far Btn rect="+R(far)+" onscreen="+On(far)+" Far Field rect="+R(ff)+" onscreen="+On(ff));
  }
  [STAThread] static void Main(){ Application.EnableVisualStyles(); Application.Run(new O()); }
}
