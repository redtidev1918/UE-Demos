# 静态视频工具选型 · 2026-12-16

已有 Python、FFmpeg 9.0.2、ffprobe、Playwright 及 Video.js。保留 TS、AAC、H.264 和 2 秒分片。只补资源清单、增量状态、发布目录和范围响应。下列为本次读取 README、依赖清单和实现时的源码快照，日期为 GitHub 推送月份，不代表支持承诺。

|上游与源码|维护与依赖|结论|
|---|---|---|
|[hls-r2](https://github.com/keefetang/hls-r2/tree/d886b519d9/src/hls_r2) 的 encoder、uploader、preview、embed|2026-04，小型项目，Python、boto3。pyproject 标注 MIT，未见独立 LICENSE|借鉴分目录输出与本地预览，不复制源码，不增加 R2 SDK 或嵌入播放器|
|[videoencoder](https://github.com/scottlaird/videoencoder/tree/9b4f1dc89a/internal) 的 plan、pack、state|2026-12，小型项目，Apache-2.0，Go 1.27.4|借鉴逐目标计划和共享分片时钟。四条视频不需要集群、数据库或另一个构建环境|
|[Shaka Packager](https://github.com/shaka-project/shaka-packager/blob/323ac9edf1/packager/app/packager_main.cc)|2026-11，BSD 三条款及第三方声明，C++|支持 HLS、DASH、分片 MP4，可评估 CMAF 兼容输出。当前没有跨协议共用片段需求，不迁移或新增二进制|
|[rclone](https://github.com/rclone/rclone/blob/ef60470c51/cmd/copy/copy.go)|2026-12，MIT，Go 单独 CLI|可选 copy、immutable、check --download，避免 sync 误删历史版本。远端复核会产生读取流量|
|[wrangler-action](https://github.com/cloudflare/wrangler-action/blob/a17640ae5e/src/index.ts)|2026-12，package.json 为 MIT OR Apache-2.0，Node 24，支持固定 Wrangler|优先本地 Wrangler 4.173.1 和手动触发的官方 Pages Actions。暂不安装自动上线工作流，避免现有双站重复发布|
|[VHS](https://github.com/videojs/http-streaming/blob/29b0295673/src/videojs-http-streaming.js)|2026-11，Apache-2.0，已嵌入 Video.js 8.24.2|沿用内置 3.17.5，显式初始带宽优先于历史值，保留 DPR 和尺寸限制|
|[quality-menu](https://github.com/videojs/videojs-contrib-quality-menu/blob/4d608eedf2/src/plugin.js) 与 [levels](https://github.com/videojs/videojs-contrib-quality-levels/blob/0452c163bc/src/quality-level-list.js)|2025-04 和 2024-03，Apache-2.0，Video.js 8|前次已验证插件枚举。限制 enabled 无法可靠替换已缓存帧，沿用原生选择框和直接切子清单，避免新依赖|

[Workers 限制](https://developers.cloudflare.com/workers/platform/limits/) 按免费档 20,000 件、单件 25 MiB 检查，付费档文件数 100,000。依据 [Range 说明](https://developers.cloudflare.com/workers/static-assets/billing-and-limitations/) 仅对 MP4 运行 Worker，使用同一发布包内的固定大小块，避免读入整片。Pages 沿用原生 206。采用 [发布目录](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages) 需显式切换 Pages 来源，不能靠创建 dist 改变现有 main 根发布。
