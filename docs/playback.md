# 作品集视频验收 · 2026-12-16

基线 `758989a`，媒体提交 `0d1d7ae`，最终播放器 `d065561`。分支 `codex/player-hd` 尚未发布。Windows 桌面播放与媒体结构已验证，线上新版、Safari 和 Android 仍待验。线上旧版 Workers 的 MP4 Range 验收失败。

## 本机对照

正常网络 8 次首帧都达到 720p，耗时 661–1276 ms。7 次跳转在 1 秒内恢复，Edge 精华版一次 1185 ms，未全数达标。首次达到高清提前约 3.92 秒，代价是首帧中位数增加 72 ms、正常网络跳转变慢和播放流量增加。首页约从 542 KB 增至 552 KB。

限速时旧版全部因加载超时转 MP4，新版全部继续 HLS，首帧中位数增加约 351 ms，缓冲和跳转等待减少。波动下新版未记录额外缓冲，但跳转仍需 1285–1569 ms。下表每行 8 次，首次 720p 仅统计观察到的样本，括号为次数。缓冲与切档是合计值。

|网络和版本|首帧中位 ms|首帧档位|首次 720p 中位 ms|跳转中位 ms|缓冲次数 / 合计 ms|切档次数|总量中位 MB|
|---|---:|---|---:|---:|---:|---:|---:|
|正常旧版|928.5|540p×8|4917.0 (8/8)|270.5|0 / 0|8|13.59|
|正常新版|1000.0|720p×8|1000.0 (8/8)|741.5|0 / 0|2|15.89|
|限速旧版|4402.5|480p×2、720p×6|4238.0 (6/8)|2527.0|6 / 18937|0|3.96|
|限速新版|4753.0|480p×6、540p×2|未观察到|1026.5|3 / 1301|2|3.22|
|波动旧版|945.5|540p×8|4886.0 (4/8)|1552.5|4 / 6125|8|7.29|
|波动新版|992.0|720p×8|992.0 (8/8)|1558.5|0 / 0|8|7.14|

[逐条数据](playback.jsonl) 中 old 为基线，after 为首次实现，final 为修复片段跳转后的候选。视频 0–3 依次为 HexKingdom、Windborne、RingCraft 精华和完整对局。初版出现过冷启动点 01:45 却从零播放的情况，因而将非零起点的 VHS 播放请求移到元数据就绪、设置进度之后。修复后两款浏览器各用新页面重复 3 轮，每轮检查 6 个时间点，共 36 次成功。

- Windows 本地 HTTP 服务支持 Range，不使用 gzip。Playwright 1.66 驱动 Chrome 159.0.8154.59 和 Edge 159.0.4402.55，无头模式，1440×900。每个浏览器、视频和网络组合每版测一次，两个浏览器并行。样本用于定位风险，不能推断公网分位数。
- normal 为 20 Mbps、25 ms，slow 为 2 Mbps、90 ms。wave 从 normal 开始，首帧后降至 1 Mbps、90 ms，跳转 1.5 秒后恢复 normal。首帧后 4 秒跳到时长的 72%，目标帧后再观察 3 秒。观察窗口未到 720p 就记为未观察到。
- frames 记录点击至首次显示及每次分辨率变化的毫秒数与高度，使用 requestVideoFrameCallback。seek 为设置进度至目标前后 1 秒内首个显示帧的毫秒数，不代表鼠标拖动全程。stalls 记录首帧后 waiting 到 playing 的区间，排除正在 seeking 和等待目标帧的时间，仍可能包含跳转后的等待。home 与 total 是 CDP dataReceived 累加的正文实收字节，含预取及未完成请求已收部分，排除协议头。总量包含首页，受观察时长影响。
- 主页加载未请求视频。悬停、触摸或键盘聚焦时并行加载播放器、样式和中文包，等库就绪再执行语言包。未做无条件空闲预取，减少移动端无播放意图时的流量。脚本等待上限 12 秒，播放等待超时 15 秒。应用层最多重试一次 HLS，再转 MP4，底层播放器仍有自身的网络恢复行为。

## 操作与兼容性

自动模式读取实际视频高度。手动选择直接打开目标媒体清单，切回自动重新打开主清单。用同一播放器恢复时间、播放或暂停状态和倍速，切换有短暂重新缓冲。按站点保存画质和每条视频的进度，指定片段优先。切换线路用 film、t、paused 和项目锚点传递进度。浏览器拦截自动播放时需要点击继续。K 播放或暂停，左右键跳 5 秒，M 静音，F 全屏，Esc 关闭。预览图按需加载。

- Chrome 和 Edge 均跑通四条视频的手动切档、暂停换档、连续跳转、关闭重开、清单 404、播放器库不可用时的原生播放。已用本地两个主机名验证暂停进度传递。另测 RingCraft 两个时间线、320 和 1366 像素布局、播放中注入网络错误并让后续清单返回 503 后通过 MP4 继续播放。两款浏览器实测 2 倍速和进入画中画。窄屏收起音量和画中画按钮。
- 保留 [Video.js](https://github.com/videojs/video.js) 8.24.2 内置的 [VHS](https://github.com/videojs/http-streaming) 3.17.5 与 [quality-levels](https://github.com/videojs/videojs-contrib-quality-levels) 4.1.0。VHS 优先按本次脚本下载速度估算，缓存命中时允许使用其历史记录，无可用记录时以 8 Mbps 起步。结合播放器尺寸和设备像素比，保留自适应。Safari 自动模式交给原生 HLS，主清单首项为 720p，不能保证原生选档。
- 在隔离目录试装 [quality-menu](https://github.com/videojs/videojs-contrib-quality-menu) 1.0.4，要求 Video.js ^8.5.3。Chrome 实测能列出三档和 Auto。只调整 quality-levels 时曾遇到旧缓冲画面和进度跳跃，因此中文菜单在两种 HLS 路径统一切清单。另测 [hls.js](https://github.com/video-dev/hls.js) 1.7.5 在 Chrome 支持 MSE 并播出 720p，未重复引入第二套播放器。以上 JS 包为 Apache-2.0。npm 查询时 quality-menu 和 levels 元数据在 2026-09 更新，VHS、Video.js 和 hls.js 在 12 月有更新。未做跨主版本升级。
- 未连接 Android 设备，本机没有 Safari。需在真机检查触摸预览、系统全屏、自动播放限制、暂停切档和重新打开。线上两站都切到新版后再验跨域续播。自动化没有覆盖长时间全片连续观看。

## 编码与成本

每档从对应 1280×720 输入直接生成，未上采样到 1080p。FFmpeg 9.0.2 使用 libx264 与 AAC 立体声，未随站点分发编码器，参见 [FFmpeg 许可说明](https://ffmpeg.org/legal.html)。[媒体检查](media-check.txt) 列为影片、档位、关键帧数、视频帧数、音频首尾相对视频的秒差和分片字节数。12 个清单共 1125 个 TS，关键帧按 2 秒对齐，音频开头早约 21 ms，结尾偏差最大 60 ms。四个备用 MP4 的 moov 均在 mdat 前。

|素材|输入和 SHA-256 前 12 位|帧率|480 / 540 / 720 平均 Mbps|抽样时间|
|---|---|---:|---|---|
|六角王国|2026-12-11_21-00-20.mp4 · 451d1d6ba3a7|30|0.55 / 0.87 / 1.92|104 秒|
|御风之旅|Windborne-Host.mp4 · 833041a37f96|30|0.84 / 1.34 / 2.79|88 秒|
|一拳之距精华|RingCraft-highlight.mp4 · dd9c1943dbc3|60|1.09 / 1.81 / 4.30|10 秒|
|一拳之距完整|RingCraft.mp4 · f1bfed100655|60|0.83 / 1.34 / 2.70|94 秒|

完整版来源是本机高码率同名录像，站点根目录同名 MP4 仅作回退。精华使用已剪辑成片。对照同一分片的中心画面，720p 的水花、拳套纹理和道路边缘更清晰。每条抽 2 秒做 [VMAF](vmaf.txt)，列为影片、起点、资源版本、档位、帧数、均分。六角王国 720p 从 88.14 到 94.40，精华从 91.10 到 94.35。旧飞行和部分拳击片段同时间戳画面存在错位，快速运动对逐帧偏差敏感，不用这些分数推算画质增幅或全片得分。

第一轮编码加旧文件约 998 MB。为保留旧资源并留出发布空间，御风之旅 720p 峰值视频预算从 3350 降至 2650 kbps，88 秒片段 VMAF 从 88.74 降到 83.28。最终 v3 新增约 412 MB，全仓跟踪文件约 965 MB，接近 [GitHub Pages 的 1 GB 上限](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)。实际发布体积需按部署结果核对，下一版完整编码前需要规划存储。

## 线上基线与回退

GitHub Pages API 确认从 main 根目录发布，最新成功候选为 758989a。两站首页按 LF 归一后与基线 SHA-256 一致，前缀 0c5da8fc2234。仓库无 Workers 部署脚本，无法据此确认其触发方式。[HTTP 实测摘录](http-check.txt) 用 GET 和 Accept-Encoding gzip，MP4 请求 bytes=1000-2023。

- [主站](https://redtidev1918.github.io/UE-Demos/) HTML、JS 使用 gzip，静态资源 max-age=600，四个 MP4 均返回 206、正确的 Content-Range 和 1024 字节。
- [备用站](https://ue-demos.redtidev1918.workers.dev/) HTML、JS 和抽查的清单使用 gzip，v2 资源一年 immutable。四个 MP4 首轮均返回 200，部分请求因整文件传输在 18 秒超时，复查设置大小上限主动终止整包下载。仅靠 _headers 不能验证 Range 恢复。需在 Workers 部署端核查 Range 处理，复测四条 206 后再判通过。未更改线上配置。
- 两站抽查 v2 六角王国清单与首段分别返回 application/vnd.apple.mpegurl 和 video/mp2t，分片均观察到 HIT 和 MISS。v3 沿用版本化目录。两站均需部署同一版本，先确认清单和分片可访问再切页面。回退可恢复 758989a 的 index.html 及 media/portfolio.css，保留所有版本资源和缓存头，避免正在播放的会话断流。仅回退页面不会释放存储。

## 复跑

安装 Python Playwright、RangeHTTPServer 1.4.0、Chrome、Edge 和带 libvmaf 的 FFmpeg。仓库根目录分别运行以下服务与测试，服务仅监听本机。对照端口 8766 读取原提交页面和样式，复用未修改的媒体与 vendor。将 chrome 换成 msedge，normal 换成 slow 或 wave。重编码使用新的空闲路径，四个输入按上表顺序传给 encode_v3.py 和 quality.py。

```text
python scripts/serve.py
python scripts/serve.py --baseline
python scripts/check_media.py
python scripts/check_playback.py chrome
python scripts/check_match.py chrome
python scripts/check_chapters.py chrome
python scripts/bench.py http://127.0.0.1:8766/ chrome normal
python scripts/bench.py http://127.0.0.1:8765/ chrome normal
```
