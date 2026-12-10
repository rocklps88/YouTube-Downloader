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

def get_windows_system_proxy():
    """读取当前 Windows 用户的系统代理；不读取或保存任何账号凭证。"""
    if sys.platform != "win32":
        return None
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion\Internet Settings")
        enabled, _ = winreg.QueryValueEx(key, "ProxyEnable")
        server, _ = winreg.QueryValueEx(key, "ProxyServer")
        winreg.CloseKey(key)
        if not enabled or not server:
            return None
        # Clash 常见格式是 127.0.0.1:端口；也兼容 http=host:port;https=host:port
        parts = [p.strip() for p in str(server).split(";") if p.strip()]
        selected = None
        for part in parts:
            if part.lower().startswith("http="):
                selected = part.split("=", 1)[1]
                break
        if not selected:
            selected = parts[0].split("=", 1)[-1]
        selected = selected.strip()
        if not selected:
            return None
        if "://" not in selected:
            selected = "http://" + selected
        return selected
    except Exception:
        return None

class DownloaderApp:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_NAME)
        self.root.geometry("740x590")
        self.root.minsize(660, 540)
        self.messages = queue.Queue()
        self.busy = False
        self.save_dir = tk.StringVar(value=str(Path.home() / "Downloads"))
        self.url = tk.StringVar()
        self.proxy_mode = tk.StringVar(value="TUN 模式（不单独设置代理）")
        self.manual_proxy = tk.StringVar()
        self.browser = tk.StringVar(value="不使用浏览器登录")
        self.status = tk.StringVar(value="就绪。粘贴视频链接后，点击“开始下载”。")
        self.progress_value = tk.DoubleVar(value=0)
        self._build_ui()
        self.root.after(120, self._poll_messages)

    def _build_ui(self):
        outer = ttk.Frame(self.root, padding=18)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text=APP_NAME, font=("Microsoft YaHei UI", 17, "bold")).pack(anchor="w")
        ttk.Label(outer, text="最高 1080P · 自动合并音视频 · MP4 优先", foreground="#555").pack(anchor="w", pady=(3, 14))

        ttk.Label(outer, text="YouTube 视频链接").pack(anchor="w")
        url_row = ttk.Frame(outer); url_row.pack(fill="x", pady=(5, 12))
        ttk.Entry(url_row, textvariable=self.url).pack(side="left", fill="x", expand=True)
        ttk.Button(url_row, text="粘贴", command=self.paste_url).pack(side="left", padx=(8, 0))

        ttk.Label(outer, text="保存到").pack(anchor="w")
        path_row = ttk.Frame(outer); path_row.pack(fill="x", pady=(5, 12))
        ttk.Entry(path_row, textvariable=self.save_dir).pack(side="left", fill="x", expand=True)
        ttk.Button(path_row, text="选择目录", command=self.choose_dir).pack(side="left", padx=(8, 0))

        settings = ttk.LabelFrame(outer, text="网络与登录设置", padding=10)
        settings.pack(fill="x", pady=(0, 12))
        row1 = ttk.Frame(settings); row1.pack(fill="x", pady=3)
        ttk.Label(row1, text="网络方式", width=13).pack(side="left")
        proxy_box = ttk.Combobox(row1, textvariable=self.proxy_mode, state="readonly",
                                 values=("跟随系统代理", "TUN 模式（不单独设置代理）", "手动填写代理"))
        proxy_box.pack(side="left", fill="x", expand=True)
        proxy_box.bind("<<ComboboxSelected>>", self._proxy_mode_changed)
        row2 = ttk.Frame(settings); row2.pack(fill="x", pady=3)
        ttk.Label(row2, text="手动代理地址", width=13).pack(side="left")
        self.proxy_entry = ttk.Entry(row2, textvariable=self.manual_proxy)
        self.proxy_entry.pack(side="left", fill="x", expand=True)
        ttk.Label(row2, text="例：http://127.0.0.1:7897", foreground="#666").pack(side="left", padx=(8, 0))
        self.proxy_entry.configure(state="disabled")
        row3 = ttk.Frame(settings); row3.pack(fill="x", pady=3)
        ttk.Label(row3, text="浏览器登录", width=13).pack(side="left")
        ttk.Combobox(row3, textvariable=self.browser, state="readonly",
                     values=("不使用浏览器登录", "Edge", "Chrome", "Firefox")).pack(side="left", fill="x", expand=True)
        ttk.Label(settings, text="提示：浏览器 Cookie 只在本机临时读取，不会上传或写入 GitHub。若读取失败，可先完全退出对应浏览器再试。",
                  foreground="#666", wraplength=660).pack(anchor="w", pady=(5, 0))

        self.download_btn = ttk.Button(outer, text="开始下载（最高 1080P）", command=self.start_download)
        self.download_btn.pack(fill="x", ipady=7)
        ttk.Progressbar(outer, variable=self.progress_value, maximum=100).pack(fill="x", pady=(14, 7))
        ttk.Label(outer, textvariable=self.status, wraplength=680).pack(anchor="w")
        ttk.Separator(outer).pack(fill="x", pady=12)
        ttk.Label(outer, text="请仅下载你有权保存的视频，并遵守 YouTube 条款及当地法律。Cookie 属于登录凭证，请勿分享给他人。",
                  wraplength=680, foreground="#666").pack(anchor="w")
        self.root.bind("<Return>", lambda _e: self.start_download())

    def _proxy_mode_changed(self, _event=None):
        if self.proxy_mode.get() == "手动填写代理":
            self.proxy_entry.configure(state="normal")
        else:
            self.proxy_entry.configure(state="disabled")

    def paste_url(self):
        try:
            self.url.set(self.root.clipboard_get().strip())
        except tk.TclError:
            messagebox.showinfo("提示", "剪贴板中没有可用文本。")

    def choose_dir(self):
        chosen = filedialog.askdirectory(initialdir=self.save_dir.get() or str(Path.home()))
        if chosen:
            self.save_dir.set(chosen)

    def start_download(self):
        if self.busy:
            return
        url, folder = self.url.get().strip(), self.save_dir.get().strip()
        if not url.startswith(("https://www.youtube.com/", "https://youtube.com/", "https://m.youtube.com/", "https://youtu.be/")):
            messagebox.showwarning("链接有误", "请输入有效的 YouTube 视频链接。")
            return
        if not folder:
            messagebox.showwarning("缺少目录", "请选择保存目录。")
            return
        if self.proxy_mode.get() == "手动填写代理" and not self.manual_proxy.get().strip():
            messagebox.showwarning("缺少代理地址", "请填写代理地址，例如 http://127.0.0.1:7897。")
            return
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError as exc:
            messagebox.showerror("目录错误", str(exc))
            return
        self.busy = True
        self.download_btn.configure(state="disabled")
        self.progress_value.set(0)
        self.status.set("正在连接 YouTube，请稍候……")
        settings = (self.proxy_mode.get(), self.manual_proxy.get().strip(), self.browser.get())
        threading.Thread(target=self._download_worker, args=(url, folder, settings), daemon=True).start()

    def _download_worker(self, url, folder, settings):
        ffmpeg = get_ffmpeg_location()
        if not ffmpeg:
            self.messages.put(("error", "没有找到 FFmpeg。请重新安装程序，或在运行源码时安装 imageio-ffmpeg。"))
            return

        proxy_mode, manual_proxy, browser_choice = settings
        proxy = None
        if proxy_mode == "跟随系统代理":
            proxy = get_windows_system_proxy()
            if not proxy:
                self.messages.put(("error", "没有检测到已启用的 Windows 系统代理。请确认 Clash Verge 已开启“系统代理”，或改用“手动填写代理”。如果你正在使用 TUN 模式，请选择“TUN 模式（不单独设置代理）”。"))
                return
        elif proxy_mode == "手动填写代理":
            proxy = manual_proxy
            if "://" not in proxy:
                proxy = "http://" + proxy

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
            "socket_timeout": 30,
        }
        if proxy:
            options["proxy"] = proxy

        # Deno 随程序一起打包；yt-dlp 使用它执行 YouTube 所需的 JS challenge。
        deno = resource_path("deno.exe")
        if os.path.isfile(deno):
            os.environ["PATH"] = os.path.dirname(deno) + os.pathsep + os.environ.get("PATH", "")

        browser_map = {"Edge": "edge", "Chrome": "chrome", "Firefox": "firefox"}
        if browser_choice in browser_map:
            options["cookiesfrombrowser"] = (browser_map[browser_choice], None, None, None)

        try:
            with YoutubeDL(options) as ydl:
                ydl.download([url])
            self.messages.put(("done", folder))
        except Exception as exc:
            error = str(exc)
            low = error.lower()
            if "sign in to confirm" in low or "not a bot" in low:
                error += "\n\n这是 YouTube 对下载程序发出的反机器人验证，不代表你电脑上的 YouTube 网页打不开。若视频在浏览器中能正常播放，可在“浏览器登录”中选择该浏览器，并确认已登录 YouTube；如果仍失败，可能是当前代理节点/IP 被 YouTube 限制，可稍后重试或更换节点。"
            elif "cookies" in low or "cookie" in low:
                error += "\n\n这是浏览器登录 Cookie 读取错误，与网络代理设置不同。请确认选择了正确的浏览器，并完全退出该浏览器后重试。不要把 Cookie 文件发给别人。"
            elif "403" in low or "forbidden" in low:
                error += "\n\n这可能是视频 CDN 拒绝当前网络出口。可尝试切换 Clash Verge 节点，或在系统代理与 TUN 模式之间切换。"
            elif "proxy" in low or "tunnel" in low:
                error += "\n\n代理连接失败。请检查 Clash Verge 是否运行、系统代理是否开启，以及代理端口是否正确。"
            self.messages.put(("error", error))

    def _poll_messages(self):
        try:
            while True:
                kind, value = self.messages.get_nowait()
                if kind == "progress":
                    self.progress_value.set(value[0])
                    self.status.set(value[1])
                elif kind == "done":
                    self.progress_value.set(100)
                    self.status.set("下载完成！文件已保存到所选目录。")
                    self.busy = False
                    self.download_btn.configure(state="normal")
                    if messagebox.askyesno("下载完成", "视频已下载完成。现在打开保存目录吗？"):
                        os.startfile(value)
                elif kind == "error":
                    self.busy = False
                    self.download_btn.configure(state="normal")
                    self.status.set("下载失败。")
                    messagebox.showerror("下载失败", value[:4000])
        except queue.Empty:
            pass
        self.root.after(120, self._poll_messages)

def main():
    root = tk.Tk()
    try:
        ttk.Style().theme_use("vista")
    except tk.TclError:
        pass
    DownloaderApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
