# BUILD NOTES — Astral Age Sprint: One Minute of Star Magic

- 竞赛：`u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c`
- 奖金：$2（USDC）
- 截止时间：2026-12-11 10:00（北京时间，2026-12-11T02:00:00Z）
- 账号：make.fun @rapid-condor-55-6261；收款钱包 `BbQbnXA5kRimXdJEmwVPLQzE6fkuajitMrQDbMnd6sL2`
- 构建时间：2026-12-08 09:35–09:45（北京时间）
- 状态：ready_for_confirmation（已做好待确认，未提交、未建仓库、未推送）

## 构建内容

60 秒竖屏试播集，8 个镜头各 7.5 秒、0.5 秒交叉淡入淡出：

1. 开场：兜帽旅人背影立于铬质圆盘，脚下发光符文环，星云天空
2. 合成波落日 + 透视网格地平线 + 旋转铬质八面体
3. 旋转符文环环绕发光宝珠，旅人伸手触天
4. 铬质水晶巨碑 + 漂浮碎片 + 上升符文
5. 旅人穿过金色符文传送门（侧面行走姿态）
6. 特写：兜帽旅人正面、面部阴影中两点青色眼光、星座与符文环绕
7. 远景：旅人立于悬崖边，头顶巨大环带行星与流星
8. 结尾：旅人正面回归、光晕在后、符文环绕——与开场呼应

全部原创：角色、画面、音频均为程序生成。画面用 `generate_video.py`（PIL/numpy 程序化绘制：星云渐变、闪烁星空、铬质几何、发光符文、兜帽旅人剪影）；音频用同一程序以 numpy 合成（Am9–Fmaj7–Cmaj7–Gadd9 慢速和弦垫音 + 五声音阶闪烁琶音，无采样、无现成音乐）。无真人、无现有角色/logo/品牌、无文字。

## 仓库文件

- `video.mp4` — 成片（根目录）
- `generate_video.py` — 生成视频的程序源码（PIL/numpy + ffmpeg，可在本机重跑）
- `keyframes.jpg` — 用 RULES.txt 的精确命令从 video.mp4 生成的 8 张静帧拼图
- `main.py` — 唯一入口（Python 3.13 标准库 only），把 keyframes.jpg 复制到 /output/entry.png 并打印路径
- `LICENSE` — MIT，Copyright (c) 2026 rapid-condor-55-6261
- `README.md` — 含 3 个 make.fun 徽章（owner/repo 按 rapid-condor-55-6261/astral-age-sprint 占位，无推荐链接）
- `.makefun/owner.json` — `{"wallet":"BbQbnXA5kRimXdJEmwVPLQzE6fkuajitMrQDbMnd6sL2"}`

## 本地验证（全部通过）

- `ffprobe video.mp4`：H.264，720×1280 竖屏，时长 60.000 秒，AAC 音轨 60.000 秒，大小 8,978,824 字节（8.6 MiB，≤100 MiB）
- `keyframes.jpg`：用 RULES.txt 精确命令生成，1004×886 像素，138,619 字节（≤1 MiB、≤1024×1024），-q:v 3 一次通过
- `MAKEFUN_OUTPUT_DIR=out python3 main.py`：成功写出 `out/entry.png`，与 keyframes.jpg 字节一致，1004×886
- 肉眼检查 keyframes.jpg：8 张均为真实播放镜头的帧（无单帧闪图），每张都有 80 年代 New Age 太空魔法氛围；旅人第一镜出现、最后一镜回归；无真人、无 logo、无品牌、无文字
- 构建中修过 1 个 bug：星空层 uint8 乘法溢出导致星星不可见（已修复并重验）；另把法杖贴近袍边、背面姿态去掉眼光、流星缩短移出画
- 临时文件（still-*.png、_silent.mp4、_audio.wav、out/、__pycache__）已清理，不在仓库内

## 还缺什么（需老大确认后才能做）

1. 老大确认是否提交本作品
2. 新建 GitHub 公开仓库 `astral-age-sprint`（归属 rapid-condor-55-6261 账号体系，实际 GitHub owner 按提交时账号定）并推送本目录全部文件；README 徽章中的 owner/repo 占位需按实际仓库核对
3. 设置仓库 GitHub About（website 指向 make.fun、topic `makefun`）
4. 打包 transcripts（bundle，需主代理在顶层会话执行并附 usage 行）
5. `makefun check` 预检通过后正式提交（submit）
