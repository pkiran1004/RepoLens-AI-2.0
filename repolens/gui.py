"""Optional local Tk desktop launcher. Runs only RepoLens, not target code."""
import sys
import subprocess
from pathlib import Path
from datetime import datetime
import threading
import queue
import webbrowser


def command(project, output, model='', source=False, unknown=False):
    args=[sys.executable,'-m','repolens',project,'--output',output]
    if model.strip():
        args+=['--ollama-model',model.strip()]
        if source: args+=['--ai-source']
    if unknown: args+=['--include-unknown-text']
    return args


def main():
    try:
        import tkinter as tk
        from tkinter import ttk, filedialog, messagebox
        root=tk.Tk()
    except Exception as e:
        print('Desktop interface unavailable; use python -m repolens. '+type(e).__name__,file=sys.stderr); return 1
    root.title('RepoLens AI 2.0 — Local Project Analyzer'); root.geometry('820x520')
    frame=ttk.Frame(root,padding=18); frame.pack(fill='both',expand=True); frame.columnconfigure(1,weight=1); frame.rowconfigure(8,weight=1)
    project=tk.StringVar(); output=tk.StringVar(str(Path.cwd()/('repolens-report-'+datetime.now().strftime('%Y%m%d-%H%M%S')))); model=tk.StringVar(); source=tk.BooleanVar(); unknown=tk.BooleanVar(); events=queue.Queue(); state={'report':None,'process':None,'running':False}
    def choose(var):
        x=filedialog.askdirectory();
        if x: var.set(x)
    for i,(label,var) in enumerate([('Project directory',project),('Report output (new / empty)',output),('Optional local model tag',model)]):
        ttk.Label(frame,text=label).grid(row=i,column=0,sticky='w',pady=8); ttk.Entry(frame,textvariable=var).grid(row=i,column=1,sticky='ew',padx=10)
        if i<2: ttk.Button(frame,text='Browse',command=lambda v=var:choose(v)).grid(row=i,column=2)
    ttk.Checkbutton(frame,text='Allow source excerpts in local AI prompts',variable=source).grid(row=3,column=1,sticky='w')
    ttk.Checkbutton(frame,text='Inventory unknown UTF-8 formats',variable=unknown).grid(row=4,column=1,sticky='w')
    ttk.Label(frame,text='Read-only scan. No project commands executed. Review reports for sensitive metadata.').grid(row=5,column=0,columnspan=3,sticky='w',pady=8)
    log=tk.Text(frame,wrap='word',height=12); log.grid(row=8,column=0,columnspan=3,sticky='nsew',pady=8)
    def worker(args,out):
        try:
            with subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace') as proc:
                state['process']=proc
                for line in proc.stdout: events.put(('log',line))
                rc=proc.wait(); events.put(('done',(rc,out)))
        except Exception as e: events.put(('log',str(e)+'\n')); events.put(('done',(1,out)))
    def run():
        if not project.get().strip() or not output.get().strip(): messagebox.showerror('Required','Select a project and report destination'); return
        if source.get() and not model.get().strip(): messagebox.showerror('Required','Specify a local model tag or disable source excerpts'); return
        start.config(state='disabled'); open_report.config(state='disabled'); log.delete('1.0','end'); state['running']=True
        args=command(project.get(),output.get(),model.get(),source.get(),unknown.get()); threading.Thread(target=worker,args=(args,output.get()),daemon=True).start()
    def poll():
        while not events.empty():
            kind,data=events.get()
            if kind=='log': log.insert('end',data); log.see('end')
            else:
                state['running']=False; state['process']=None; start.config(state='normal'); rc,out=data; path=Path(out).resolve()/'report.html'
                if rc==0 and path.is_file(): state['report']=path; open_report.config(state='normal')
        root.after(150,poll)
    def close():
        if state['running']:
            if not messagebox.askyesno('Analysis running','Stop the analyzer and close? Partial reports may remain.'): return
            if state['process']: state['process'].terminate()
        root.destroy()
    start=ttk.Button(frame,text='Analyze project',command=run); start.grid(row=6,column=1,sticky='w',pady=5)
    open_report=ttk.Button(frame,text='Open report',state='disabled',command=lambda:webbrowser.open(state['report'].as_uri())); open_report.grid(row=6,column=2)
    root.protocol('WM_DELETE_WINDOW',close); root.after(150,poll); root.mainloop(); return 0

if __name__=='__main__': raise SystemExit(main())
