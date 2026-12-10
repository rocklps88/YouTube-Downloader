# YouTube 视频下载器（Windows）

一个中文 Windows 桌面工具：粘贴 YouTube 视频链接，选择保存目录，下载最高 1080P 的视频，并自动合并音频与画面。

## 功能
- 中文图形界面，无需命令行
- 默认选择不超过 1080P 的清晰度
- MP4 优先，自动合并独立视频流和音频流
- 可选择保存目录，显示进度和速度
- 下载完成后可打开保存目录
- GitHub Actions 自动构建 Windows EXE

> 1080P 是最高选择上限，不代表每个视频都提供 1080P。实际清晰度由视频源决定。

## 下载和运行
1. 打开本项目 GitHub 页面，进入 Releases。
2. 下载最新版本中的 YouTube-Downloader-Windows.zip。
3. 解压后双击 YouTube-Downloader.exe。

## 从源码运行
需要 Windows 10/11 和 Python 3.10 或更高版本。

\`\`\`powershell
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
\`\`\`

## 构建
推送版本标签（例如 v1.0.0）时，GitHub Actions 会构建 Windows EXE 并发布 ZIP 到 GitHub Release。也可在 Actions 页面手动运行工作流。

## 常见问题
- **部分视频下载失败：** 视频可能有地区、年龄、登录或其他访问限制；当前版本不内置账号 Cookie。
- **没有 1080P：** 工具会选择该视频实际提供的最高不超过 1080P 的格式。
- **下载速度慢：** 受网络、YouTube 服务和视频源影响。
- **安全软件提示：** PyInstaller 程序可能被部分安全软件误报。请核验下载来源，不要运行来源不明的文件。

## 合法使用
请确保自己拥有下载和保存相关内容的权利，并遵守 YouTube 服务条款、版权规定及所在地法律。不得将本工具用于侵犯版权或绕过访问控制。

## 第三方组件
- yt-dlp： https://github.com/yt-dlp/yt-dlp
- FFmpeg： https://ffmpeg.org/
- imageio-ffmpeg： https://github.com/imageio/imageio-ffmpeg

请分别遵守各依赖项目的许可证。
