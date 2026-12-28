# 制作流程与命令

在 Windows 使用 Python 3.10+，NumPy、Pillow、可编码 H.264 和 AAC 的 FFmpeg。优先试 Codex 自带 Python。FFmpeg 可在 PATH 或 C:/Program Files/ffmpeg/bin。中文字体默认微软雅黑粗体，也可设置 MULIGHT_FONT 指向本机的中文字体。可选环境变量 MULIGHT_DRAFT_DIR 指向真实的剪映草稿根目录，默认使用当前 Windows 用户的 JianyingPro 本地草稿目录。普通 --link 导入不需要 MCP、登录或付费剪辑任务。

以下示例以 PowerShell 在任务工作区执行。把 $skill 改成本技能实际安装位置。使用短、唯一的工程目录，保留工作副本，避免 Windows 路径过长。所有中间文件由 Codex 准备。

~~~powershell
$skill = Join-Path $env:USERPROFILE '.codex/skills/muguang-sound'
$py = Join-Path $env:USERPROFILE '.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
if (!(Test-Path -LiteralPath $py)) { $py = 'python' }
$P = Join-Path $skill 'scripts/produce.py'
$ML = Join-Path $skill 'scripts/muguang.py'
& $py -B -X utf8 -c "import numpy,PIL"
~~~

## 文案入口

先用 Sound 做出独立旁白和配乐。按意群分行，保留数字的正确读法。分句音频写在 takes.json 同级，文件内容如 ["01.wav","02.wav","03.wav"]。三行稿件要有三个文件，三行画面重点。单行稿件会按句号、问号、感叹号拆分。动效模板以旁白定时，短句可用简洁重点字卡。涉及操作步骤、商品或数据时优先按内容定制画面，再用视频入口。字幕独立输出，模板文字已合成在画面里。

~~~powershell
& $py -B -X utf8 $P outputs/新片 --title 新片 --script work/口播.txt --takes work/takes.json --headlines work/字卡.txt --bgm work/配乐.wav --prepare --link
~~~

整轨旁白可用 --voice work/旁白.wav 替换 --takes，再加 --starts work/起点.json，示例 [0,3.2,6.45]。每行一个起始秒数，从 0 开始，末句结束自动取片尾。省略时会估测，见分镜.json 的 estimated。不能截掉尾音。配乐短于画面时检查提示，按需补足或保留有意的尾静音。长片按段处理再组合。用户指定无配乐或原声已有配乐时省略 --bgm。

## 视频入口

~~~powershell
& $py -B -X utf8 $P outputs/教程 --title 教程 --video work/原片.mp4 --cuts work/选段.json --voice work/旁白.wav --script work/口播.txt --starts work/起点.json --bgm work/配乐.wav --prepare --link
~~~

- 选段.json 如 [[2.1,6.8],[9,13.5]]，单位为源片秒，可按叙事调整顺序。省略 --cuts 时保留整片。--shots 指定最终画面切点秒数数组，如 [1.8,4.3]，不含首尾。默认依据选段、检测的切镜或文案分镜建 V1 片段。画面片段共享渲染后的无声视频，可移动与修剪，原始动画图层不在剪映里。
- 新旁白配带声素材时，原声独立保存为现场声，默认 -18 dB，可指定 --natural-db -12。旧人声或配乐冲突时用 --mute-source 保留静音轨。现有口播清晰则用 --original-dialogue 替换 --voice，保留整条原声作为 A1。此模式也能用经核对的逐行转写和 --starts 分句。
- 用户仅需配音效或全片无需旁白时，用 ML new 工程目录 --video 画面 --prepare --link，可选 --bgm，之后同样执行 ML plan。该旧入口指定 --voice 会替换原声。新作优先用 P 以保留现场声。
- --style quiet、normal、impact 控制候选声音密度。--prepare 暂停在画面分析，供 Codex 自行复核，不要求用户操作。已有人审定的完整方案时可以直接 --cues work/声音.json 并去掉 --prepare。

## 声音表与交付

复核后执行以下命令。此处只执行与当前工程对应的一组。示例使用教程工程。

~~~powershell
& $py -B -X utf8 $ML plan outputs/教程 work/声音.json
& $py -B -X utf8 $ML status outputs/教程
~~~

声音.json 是完整列表，例如

~~~json
[
  {"at":1.1,"sfx":51,"db":-18,"pan":0.12,"why":"第二下鼠标按键"},
  {"at":2.8,"sfx":11,"db":-20,"speed":1.08,"why":"窗口横向切换"},
  {"at":3.2,"sfx":62,"db":-21,"why":"保存完成"}
]
~~~

at 是动作落点秒，不是音频开头。sfx 为 1–62，db 为让位前目标峰值，通常 -24 至 -10。pan 为 -1 至 1，speed 为 0.35 至 3。anchor 为素材内动作秒，默认库锚点。before、after 为起势和尾音的最大保留秒数，默认 0.45 和 0.82。环境声按场景延长，重叠音效自动分轨。重要动作逐帧看，检查听感，不能机械填满空白。

临时拟音在准备后存入工程的 补充音效/101.wav 到 999.wav，统一立体声 48 kHz PCM16。事件中写 sfx、name 和实测 anchor。它只影响本工程。补充音效也会作为独立 WAV 导出。计划重跑时保留原声、人声和配乐。

--link 首次发布只创建一个独立命名草稿，保留项目目录内的工程、试听及历史。--local 用于纯本地试做和隔离验证。工作区草稿使用绝对素材路径，不能只搬走 JSON。正式发布首选 --link。完成后检查校验.json 的 shots、tracks、clips、effects、peakDB、rebuildMaxPCM，及联动状态和实际导入文件。剪映兼容性以目标客户端打开结果为准。
