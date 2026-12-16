# UE-Demos 视频日常操作

在仓库根目录执行。视频、章节和 4 MiB 分块设置见 `videos.json`。保留原片、旧版播放列表及其引用的分片。日常改页面无需转码。

## 本地预览

```powershell
python scripts/video.py doctor
python scripts/video.py plan
python scripts/video.py package
python scripts/video.py preview
```

按终端地址打开 Pages 预览。另开终端运行 `python scripts/video.py preview --workers`，用 Node 和 Wrangler 在 8787 端口检查 MP4 分块。Ctrl+C 停止预览。

只有计划出现预期的 BUILD 时才用 FFmpeg 重建对应项，例如 `python scripts/video.py build --film hex --part 720`。REUSE 项不强制重建。新媒体须先验证并登记到版本清单，检查 MP4 路由与播放器引用后再打包。

## 生产发布

1. 本地 dist 用于预览。线上从 Git 已提交的资源独立构建。用干净检出分别运行 `python scripts/host_build.py pages` 和 `python scripts/host_build.py workers`。重复导出前先移走对应的 `.video/host/pages` 或 `.video/host/workers` 目录。
2. 两站分别校验 `host-lock.json`。如有预期改动，在干净目录给上述命令加 `--measure`，核对文件差异、体积和摘要后更新锁文件，重新执行普通校验。意外差异先排查。
3. 配置、资源和锁文件一起合入 main。检查 GitHub Actions 和 Workers Builds。Pages 使用 `.video/host/pages/pages` 的完整 MP4，Workers 使用 `.video/host/workers/workers` 的分块及同级目录外的 `range.js`。两站均优先播放 v3 HLS，保留 v2 兼容资源。
4. 检查两站四条视频的首帧高度、章节跳转、MP4 跨块 206 响应、阻断 HLS 后的回退和页脚署名。

## 回退

本地从 `.video/releases/` 选择已验证的版本目录名，执行 `python scripts/video.py rollback <版本号>`（替换整个占位符）。这只切换本地 dist。线上故障时，先核对两个平台上次成功的提交和部署记录，恢复对应版本的代码、资源与锁文件，作为新提交经过双站校验后合入 main，再检查两站。保留失败日志与旧归档。
