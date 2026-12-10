import os, sys, threading, queue, tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from yt_dlp import YoutubeDL

APP_NAME = "YouTube 视频下载器"

def resource_path(name):
    return os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), name)

def get_ffmpeg_location():
    bundled = resource_path("ffmpeg.exe")
    if os.path.isfile(bundled):
        return bundled
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None

class DownloaderApp:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_NAME)
        self.root.geometry("680x430")
        self.root.minsize(600, 390)
        self.messages = queue.Queue()
        self.busy = False
        self.save_dir = tk.StringVar(value=str(Path.home() / "Downloads"))
        self.url = tk.StringVar()
        self.status = tk.StringVar(value="就绪。粘贴视频链接后，点击“开始下载”。")
        self.progress_value = tk.DoubleVar(value=0)
        self._build_ui()
        self.root.after(120, self._poll_messages)

    def _build_ui(self):
        outer = ttk.Frame(self.root, padding=18)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text=APP_NAME, font=("Microsoft YaHei UI", 17, "bold")).pack(anchor="w")
        ttk.Label(outer, text="最高 1080P · 自动合并音视频 · MP4 优先", foreground="#555").pack(anchor="w", pady=(3, 18))
        ttk.Label(outer, text="YouTube 视频链接").pack(anchor="w")
        url_row = ttk.Frame(outer); url_row.pack(fill="x", pady=(5, 14))
        ttk.Entry(url_row, textvariable=self.url).pack(side="left", fill="x", expand=True)
        ttk.Button(url_row, text="粘贴", command=self.paste_url).pack(side="left", padx=(8, 0))
        ttk.Label(outer, text="保存到").pack(anchor="w")
        path_row = ttk.Frame(outer); path_row.pack(fill="x", pady=(5, 14))
        ttk.Entry(path_row, textvariable=self.save_dir).pack(side="left", fill="x", expand=True)
        ttk.Button(path_row, text="选择目录", command=self.choose_dir).pack(side="left", padx=(8, 0))
        self.download_btn = ttk.Button(outer, text="开始下载（最高 1080P）", command=self.start_download)
        self.download_btn.pack(fill="x", ipady=7)
        ttk.Progressbar(outer, variable=self.progress_value, maximum=100).pack(fill="x", pady=(18, 7))
        ttk.Label(outer, textvariable=self.status, wraplength=630).pack(anchor="w")
        ttk.Separator(outer).pack(fill="x", pady=16)
        ttk.Label(outer, text="请仅下载你有权保存的视频，并遵守 YouTube 条款及当地法律。部分视频可能受地区、登录或版权限制，无法下载。", wraplength=630, foreground="#666").pack(anchor="w")
        self.root.bind("<Return>", lambda _e: self.start_download())

    def paste_url(self):
        try: self.url.set(self.root.clipboard_get().strip())
        except tk.TclError: messagebox.showinfo("提示", "剪贴板中没有可用文本。")

    def choose_dir(self):
        chosen = filedialog.askdirectory(initialdir=self.save_dir.get() or str(Path.home()))
        if chosen: self.save_dir.set(chosen)

    def start_download(self):
        if self.busy: return
        url, folder = self.url.get().strip(), self.save_dir.get().strip()
        if not url.startswith(("https://www.youtube.com/", "https://youtube.com/", "https://m.youtube.com/", "https://youtu.be/")):
            messagebox.showwarning("链接有误", "请输入有效的 YouTube 视频链接。"); return
        if not folder:
            messagebox.showwarning("缺少目录", "请选择保存目录。"); return
        try: os.makedirs(folder, exist_ok=True)
        except OSError as exc:
            messagebox.showerror("目录错误", str(exc)); return
        self.busy = True
        self.download_btn.configure(state="disabled")
        self.progress_value.set(0)
        self.status.set("正在连接 YouTube，请稍候……")
        threading.Thread(target=self._download_worker, args=(url, folder), daemon=True).start()

    def _download_worker(self, url, folder):
        ffmpeg = get_ffmpeg_location()
        if not ffmpeg:
            self.messages.put(("error", "没有找到 FFmpeg。请重新安装程序，或在运行源码时安装 imageio-ffmpeg。")); return
        def hook(data):
            state = data.get("status")
            if state == "downloading":
                total = data.get("total_bytes") or data.get("total_bytes_estimate") or 0
                done = data.get("downloaded_bytes", 0)
                pct = done * 100 / total if total else 0
                speed = data.get("speed")
                speed_text = f"{speed / 1024 / 1024:.2f} MB/s" if speed else "计算中"
                self.messages.put(("progress", (pct, f"下载中：{pct:.1f}% · {speed_text}")))
            elif state == "finished":
                self.messages.put(("progress", (100, "视频流下载完成，正在合并音频和视频……")))
        options = {
            "format": "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[height<=1080][ext=mp4]/b[height<=1080]",
            "merge_output_format": "mp4",
            "outtmpl": os.path.join(folder, "%(title).180B [%(id)s].%(ext)s"),
            "noplaylist": True, "ffmpeg_location": ffmpeg, "progress_hooks": [hook],
            "quiet": True, "no_warnings": True, "windowsfilenames": True,
            "continuedl": True, "retries": 3, "fragment_retries": 3,
        }
        try:
            with YoutubeDL(options) as ydl: ydl.download([url])
            self.messages.put(("done", folder))
        except Exception as exc:
            self.messages.put(("error", str(exc)))

    def _poll_messages(self):
        try:
            while True:
                kind, value = self.messages.get_nowait()
                if kind == "progress":
                    self.progress_value.set(value[0]); self.status.set(value[1])
                elif kind == "done":
                    self.progress_value.set(100); self.status.set("下载完成！文件已保存到所选目录。")
                    self.busy = False; self.download_btn.configure(state="normal")
                    if messagebox.askyesno("下载完成", "视频已下载完成。现在打开保存目录吗？"):
                        os.startfile(value)
                elif kind == "error":
                    self.busy = False; self.download_btn.configure(state="normal")
                    self.status.set("下载失败。"); messagebox.showerror("下载失败", value[:3000])
        except queue.Empty: pass
        self.root.after(120, self._poll_messages)

def main():
    root = tk.Tk()
    try: ttk.Style().theme_use("vista")
    except tk.TclError: pass
    DownloaderApp(root); root.mainloop()

if __name__ == "__main__":
    main()
