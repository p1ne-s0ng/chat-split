import tkinter as tk,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'plugins/reverse-branch'))
import branch
old=tk.Tk.mainloop
def run(self):
 self.attributes('-alpha',0.0)
 def go():
  from tkinter.font import Font
  title,caption=[w for w in self.winfo_children() if isinstance(w,tk.Label)]
  assert title.cget('fg')=='#000000'
  for widget in (title,caption):
   font=Font(root=self,font=widget.cget('font'))
   print(font.actual('family'),font.actual('size'),widget.cget('fg'))
   assert font.actual('family').casefold() in ('microsoft yahei ui','微软雅黑 ui')
   assert widget.winfo_reqheight()<=widget.winfo_height()
  view=next(i for f in self.winfo_children() for i in f.winfo_children() if isinstance(i,tk.Listbox))
  print(view.bbox(0));view.event_generate('<ButtonRelease-1>',x=5,y=4)
  self.after(450,lambda:view.event_generate('<ButtonRelease-1>',x=5,y=4))
 self.after(120,go)
 self.after(1600,self.destroy)
 old(self)
tk.Tk.mainloop=run
answer=(branch.choose([('r',0,[('user','例子',None)])],[('b','实验项目',str(Path.cwd()))]))
assert answer[0]==0 and answer[1][0]=='b'
print('UI PASS')

