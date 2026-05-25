#!/usr/bin/env python3
"""
GUI launcher pequeno que pede a URL (popup) e invoca o script de automação.
Ele usa o mesmo interpretador Python (`sys.executable`).
"""
import tkinter as tk
from tkinter import messagebox
import subprocess
import sys
import os
import shutil
import threading

# import the automation function when available
try:
    from scripts.update_bulk_url import run_with_url
except Exception:
    run_with_url = None

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
SCRIPT_PATH = os.path.join(BASE_DIR, "scripts", "update_bulk_url.py")

def find_python():
    # prefer the py launcher, then python
    for candidate in ("py", "python", "python3"):
        path = shutil.which(candidate)
        if path:
            return path
    return None

def run_update(url):
    if not url:
        messagebox.showwarning("Aviso", "Informe uma URL válida.")
        return
    python_exec = find_python()
    if not python_exec:
        messagebox.showerror("Erro", "Não foi encontrado 'python' nem 'py' no PATH. Execute usando o atalho .bat fornecido.")
        return
    # If we have direct import available, run in background thread to avoid relaunch loops
    if run_with_url is not None:
        def target():
            try:
                started = run_with_url(url)
                # notify user
                if started:
                    messagebox.showinfo("Executando", "A URL foi inserida e salva (verifique o navegador).")
                else:
                    messagebox.showinfo("Executando", "A ação foi executada; verifique o navegador.")
            except Exception as e:
                messagebox.showerror("Erro", f"Falha na execução: {e}")

        th = threading.Thread(target=target, daemon=True)
        th.start()
        root.destroy()
        return

    try:
        logdir = os.path.join(BASE_DIR, "logs")
        os.makedirs(logdir, exist_ok=True)
        logfile = os.path.join(logdir, "update_bulk_url.log")
        # Use -3w with 'py' to run without console if available
        cmd = [python_exec, SCRIPT_PATH, "--url", url]
        subprocess.Popen(cmd, stdout=open(logfile, "a", encoding="utf-8"), stderr=subprocess.STDOUT)
        messagebox.showinfo("Executando", "O processo foi iniciado. Verifique o navegador.")
        root.destroy()
    except Exception as e:
        messagebox.showerror("Erro", f"Falha ao iniciar: {e}")

root = tk.Tk()
root.title("Atualizar Nova URL")
root.geometry("420x120")
root.resizable(False, False)

label = tk.Label(root, text="Cole a URL e clique em Atualizar:")
label.pack(pady=(12,4))

entry_var = tk.StringVar()
entry = tk.Entry(root, textvariable=entry_var, width=60)
entry.pack(padx=10)
entry.focus()

frame = tk.Frame(root)
frame.pack(pady=10)

btn_ok = tk.Button(frame, text="Atualizar", width=12, command=lambda: run_update(entry_var.get().strip()))
btn_ok.pack(side=tk.LEFT, padx=6)
btn_cancel = tk.Button(frame, text="Cancelar", width=12, command=root.destroy)
btn_cancel.pack(side=tk.LEFT, padx=6)

root.mainloop()
