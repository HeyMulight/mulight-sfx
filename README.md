<img src="branding/readme.png" width="230" alt="沐光音效库">

# 沐光音效库 · MuLight SFX

**[打开 600 条试听页](https://heymulight.com/mulight-sfx/sfx600/)　·　[打包下载全部 WAV](https://github.com/HeyMulight/mulight-sfx/archive/refs/heads/sfx-600-v3.zip)　·　[查看音效总表](sfx600/音效总表.csv)　·　[安装剪辑 Skill](https://github.com/HeyMulight/mulight-editor#安装)**

**600 条 WAV · 22 个场景**　[试听 11 号「贴耳掠风」](https://heymulight.com/mulight-sfx/sfx600/#11) 已换成 B 版。时长 1.6 秒，建议对齐点 0.455 秒，编号和调用路径不变。

做产品片，搜「玻璃 落台」。做财报，搜「数字递增」。点名称能看到声音在第几秒应该碰上画面，点场景卡片可以复制整组落点。下载 ZIP 后完整解压，双击文件夹里的 `index.html` 即可离线试听。

[30 秒纯音效示范](https://heymulight.com/mulight-sfx/sfx600/Showreel.mp3) 用了 37 条音效，44 个落点。每段 5 秒，从产品开箱、软件操作、数据发布到工业装配、雨夜入室和发布会片头。[看六组落点表](sfx600/场景配方.json)

| 剪辑场景 | 包含分类 | 条数 |
| --- | --- | ---: |
| 镜头与动效 | 运镜转场、蓄力下坠、冲击低频、图形弹跳 | 127 |
| 数字界面 | 点击、状态通知、数据交易、科技故障 | 103 |
| 产品与办公 | 产品包装、键鼠办公、纸笔书写 | 89 |
| 装配与空间 | 机械工具、工业交通、门锁家居 | 103 |
| 材质与人物 | 金属五金、木石碎裂、玻璃陶瓷、脚步服饰 | 107 |
| 环境与生活 | 天气环境、水流气泡、餐厨饮品、庆典计时 | 71 |

600 个 PCM 内容不同的文件，涵盖 358 个声音家族和 128 个 UCS 子类。不同力度、时长和取次分别计入文件总数。导出格式统一为 48 kHz、16 bit、双声道 WAV。原始格式、来源、SHA-256、同步点标注方式见[使用指南](sfx600/使用指南.txt)和[完整机器索引](sfx600/pro/index.json)。

**授权按编号区分**　01–62 沿用[沐光原库说明](sfx600/来源与使用说明.txt)。1001–1538 从 [Wyzowl SFX Kit](https://github.com/wyzowl/sfx-kit) 和 [Lavender 汇编](https://github.com/lavenderdotpet/CC0-Public-Domain-Sounds) 选入 538 条，上游标注为 [CC0 1.0](sfx600/pro/CC0-1.0.txt)。这部分没有对应的生成提示词。101–999 预留给旧项目私有音效。

## 基础版 · 50 组提示词

[在线试听和打包下载](https://heymulight.com/mulight-sfx/)　·　[50 组提示词](prompts.md)　·　[73 个声音落点](cues.csv)　·　[音效授权声明](license.txt)

## 找剪映自动剪辑工具？

**[沐光剪辑台已迁至独立仓库 → HeyMulight/mulight-editor](https://github.com/HeyMulight/mulight-editor)**

需要让 Codex 自动剪辑、复核拟音、混音并分轨导入剪映专业版，请到新仓库查看[安装方法](https://github.com/HeyMulight/mulight-editor#安装)和[使用说明](https://github.com/HeyMulight/mulight-editor/blob/main/skills/muguang-sound/SKILL.md)。已安装的调用名仍为 $muguang-sound。

本仓库维护音效素材和试听网站。原版试听页仍可下载 50 条和对应提示词。剪辑台调用的 [62 条 WAV 和索引](skills/muguang-sound/assets/sounds) 保留旧路径，01–50 编号不变，51–62 包括双击、滚轮、回车、快门、硬币落桌等。[查看扩展库使用说明](skills/muguang-sound/assets/sounds/来源与使用说明.txt)

## 基础版试听示范

[![音效示范短片里的黑洞光环](media/cover.jpg)](https://heymulight.com/mulight-sfx/)

想听听一层气泡能把画面变成什么样？打开试听页，依次点 **A · 减一层** 和 **B · 完整版**。两段各 7.5 秒，盯住最后那滴水。

A 版先听水滴落下的那一下。B 版加回了 34 号「深海下潜」里的低频气泡。画面一帧没改，听起来却像跟着水滴沉了下去。

## 原版怎么用

- **直接剪片**　到[素材库](https://heymulight.com/mulight-sfx/#sounds)搜编号或动作。试听后下载 WAV，48 kHz、16 位、立体声。MP3 适合快速挑选。
- **想要整套**　点网页右上角「下载全部」。解压后打开「打开试听.html」，可离线使用。请保留文件夹结构。
- **想知道怎么配**　网站中点「用法」看声音提示词和剪辑建议。正片用到的 37 条音效还可以跳回画面，查看它在哪一帧响起。
- **让 Codex 配音效**　把剪好的视频、解压后的音效库和音效索引放在同一个项目里。先试下面这段指令。

> 只使用项目音效库里的 WAV。先看视频，标出值得加声音的动作，给出时间码、素材编号和选择理由。让声音真正响起的那一下对准动作，保留必要的安静。不要盖住旁白，保留原片，另导出试听版和声音落点表。

## 50 条声音怎么挑

| 编号 | 类别 | 先听这条 | 适合的镜头 |
| --- | --- | --- | --- |
| 01–10 | 商业广告 | [07 玻璃落台](mp3/07.mp3) | 产品落位 |
| 11–20 | 短视频转场 | [13 真空倒吸](mp3/13.mp3) | 揭晓前蓄力 |
| 21–30 | 科技 UI | [23 目标锁定](mp3/23.mp3) | 准星收拢 |
| 31–40 | 影视环境 | [34 深海下潜](mp3/34.mp3) | 水下空间 |
| 41–50 | 解压 ASMR | [41 单颗水滴](mp3/41.mp3) | 水珠特写 |

两种格式对应同一套声音。另有[完整索引](index.csv)，最后两列对应网页下载包里的分类路径。本仓库可按编号直接访问 [WAV](wav/) 和 [MP3](mp3/)。

## 用最近三条视频给自己建库

打开[建库工具](https://heymulight.com/mulight-sfx/#make)，展开「生成我的建库指令」。给每条视频写一行动作。

1. 撕膜、开盖、耳机入仓、切价格
2. 开箱、拧旋钮、亮屏、切参数
3. 开盖、耳机入仓、亮屏、切价格

先做跨视频重复出现的动作，每个动作做两个版本。比如把耳机盒从薄塑料换成铝合金，保持力度、距离和时长不变。放在同一段画面上对比，再决定哪一条值得留下。

**对齐时记住一个公式**　素材起点 = 画面动作时间 − 原声响点 ÷ 变速倍率。比如画面在 4 秒处切换，原声在 0.6 秒响，速度调到 75%，就从 3.2 秒开始放。先听实际响点，提示词里的预期时间可能有偏差。

## 原版 50 条的来源与授权

这 50 条音效以 OpenAI Sound 生成的声音为基础，经筛选与后期处理。11 号「贴耳掠风」为 B 版混音，在原版 OpenAI Sound 音效的基础上叠加了两层 CC0 素材，分别为 Ben Burnes 的 Gentle Swish（1004）和 Wyzowl 的 whoosh-medium-soft（1022）。适用范围以[音效授权声明](license.txt)为准。在本库拥有的权利范围内，可免费修改并用于个人或商业创作，无需署名，禁止将原始音效重新打包售卖。AI 生成内容可能存在相似性，本库不提供绝对无侵权保证。

授权仅适用于这 50 条音效的 WAV 和 MP3。演示视频及其中的第三方画面不在音效授权范围内。短片含快速闪光与旋转镜头。查看[镜头出处和剪辑说明](about.txt)。

---

**相关作品**　[六境全景](https://github.com/HeyMulight/liujing-360) · [视频切片](https://github.com/HeyMulight/clip-workbench)
