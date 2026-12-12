<p align="center">
  <img src="src-tauri/icons/icon.png" alt="人人哈吉米的猫耳耳机标志" width="88" height="88">
</p>

<h1 align="center">人人哈吉米 Hachimi&nbsp;for&nbsp;All</h1>

<p align="center">让「哈基米」唱主歌，「大狗」接副歌。<br>自动改唱整首歌，逐字换词、换声、调音。</p>

<p align="center">
  <a href="https://github.com/Weapon97/hachimi-for-all/releases/latest/download/Hachimi-for-All-Windows-x64.exe"><strong>下载 Windows x64</strong></a> ·
  <a href="https://github.com/Weapon97/hachimi-for-all/releases/latest/download/Hachimi-for-All-macOS-arm64.dmg"><strong>下载 Mac（Apple 芯片）</strong></a>
</p>

<p align="center">
  <a href="#第一次改唱">第一次改唱</a> ·
  <a href="#在浏览器里运行">浏览器版</a> ·
  <a href="https://github.com/Weapon97/hachimi-for-all/releases">所有版本</a>
</p>

![改唱工作台：《火力全开》的逐字编排，右侧正在调整「曼」的原声、字长和音高](docs/workbench.png)

## 第一次改唱

**先选一首主唱清晰的中文或英文歌。** 工作台会分离伴奏、识别主唱旋律，再把已有录音里的字排进旋律。歌曲和录音都在本机处理。纯音乐目前需要[手动校对主奏](试听/太空漫步/试听记录.md)。

1. **安装客户端。** Windows x64 运行 `.exe`；Apple 芯片 Mac（macOS 13 及以上）打开 `.dmg`，把 Hachimi for All 拖进「应用程序」。已内置 Python 和 FFmpeg。当前安装包未做开发者签名或公证，系统可能提示无法验证开发者。
2. **点「下载模型」。** [Hybrid Demucs](https://docs.pytorch.org/audio/2.7.0/generated/torchaudio.pipelines.HDEMUCS_HIGH_MUSDB_PLUS.html) 分离人声，[GAME](https://github.com/openvpi/GAME/releases/tag/v1.0.3) 识别旋律，合计约 506 MiB。下载中断后重试会跳过已装好的模型。
3. **选一种声音。** 想用经典角色，登录[夸克网盘](https://pan.quark.cn/s/bfe49669480e)下载 `ha ji mi.zip`，直接拖进工作台，**不用解压**。也可以点「用自己的录音」，[截取一个字做音源](#用自己的录音)。两种音源可以混用。
4. **点「导入歌曲」。** 拖入 MP3、WAV、M4A 或 FLAC（最大 150 MB），选原唱语言和声线，点「生成整首改唱」。想先试一段副歌？选「截取片段」，填入起止秒数，例如 15 到 45 秒（至少 3 秒）。处理期间请保持工作台打开。
5. **点「导出音频」。** 选 MP3 就能分享成品。也可以单独导出混音 WAV、干声、伴奏或逐字工程 JSON。客户端保存到 `Downloads/人人哈吉米/`，同名文件自动编号；浏览器版使用浏览器的下载位置。

<details>
<summary>音源包已经解压，或导入后找不到想用的字？</summary>

点「选择文件夹」，选中直接包含 `oto.ini`、WAV 和配套 `_wav.frq` 的目录。经典包上限 100 MB，加密包请先解密。工作台使用配套的采样映射，不能直接换成任意 OpenUtau 歌手包。

在「音源库」里搜「曼」可以试听原声。标记为「仅试听」的录音还没有对应的可唱字。想加新字，可以用下面的「添加声音」。

</details>

## 把「曼」拉长一点，给「波」换个音

点波形跳到想改的位置，切换「原唱」和「改唱」对比。修改会自动保存，随时可以撤销、重做或还原本句。

| 想改什么 | 在工作台里怎么做 |
| --- | --- |
| 「曼」收得太快 | 点「曼」，把「字长」往右拖一点，再点「试听本句」。空隙不够时会借用同句下一字的时长，不会挤到下一句。 |
| 「波」听着别扭 | 点「波」，在「原声」里换一条录音，按喇叭试听。再微调音高或音色，用「听初稿」对比。 |
| 让「大狗」接唱 | 点句子左侧的头像切换声线。想改台词，打开「整句编辑」重排已有的字，点勾应用。字数变了也会沿用原句时长。满意后点锁，保留这句。 |

想看看一次微调具体改了什么？对照《火力全开》的[逐字表](试听/自动初稿/火力全开/逐字表.csv)和[九个字的修改记录](试听/自动初稿/火力全开-微调示范/本次修改.json)。

## 用自己的录音

例如，给「小柴」录一个「汪」和一个「呜」，让它跟着节奏唱。

1. 在「音源库」点「添加声音」，选择一段干净的 WAV、MP3、M4A 或 FLAC（最长 3 分钟，最大 30 MB）。
2. 在波形上拖动两端，截出一个字或一次叫声（0.1 至 3 秒）。先「听原声」，再「试唱三音」。有稳定音高的片段会跟随旋律，敲击声等没有稳定音高的片段会按节奏播放。
3. 角色填「小柴」，字填「汪」，保存。再给「呜」重复一次，沿用同一角色名。同一个字也可以保存多条原声。
4. 导入歌曲时选「小柴」，它会循环唱已有的字。只想替换一个字，就点开那个字，在调音台点「添加声音」→「保存并替换」。

## 在浏览器里运行

macOS 或 Linux 用户可以从源码启动。已有仓库只需运行最后一行；Mac 也可以双击 [启动工作台.command](启动工作台.command)。

```sh
git clone https://github.com/Weapon97/hachimi-for-all.git
cd hachimi-for-all
sh 启动工作台.command
```

启动器会在项目内准备 Python 3.12、依赖和 FFmpeg。如果电脑上没有 Python 3.12 和 [uv](https://docs.astral.sh/uv/getting-started/installation/)，输入 `y` 安装项目专用的 uv。若 PyWORLD 编译失败，macOS 可先运行 `xcode-select --install`，Linux 需安装 C++ 编译工具。

浏览器会自动打开本机地址。默认端口 8766 被占用时会自动换端口，以终端显示为准。两种入口共用一个引擎，使用期间请保留先启动的客户端或终端窗口。结束时关闭客户端或在终端按 Control + C。

## 备份与迁移

**用过旧版浏览器工程？** 关闭客户端，更新原仓库后从源码启动一次。工作台会复制缺少的工程、音源、分轨和模型，保留原文件，不覆盖同名目录。已有完整试听分轨才会显示截图中的示例歌曲。

换电脑前请关闭工作台，备份下方对应的整个目录。工程 JSON 不含录音和伴奏。

| 系统 | 浏览器和客户端共用的数据目录 |
| --- | --- |
| Windows | `%LOCALAPPDATA%\Hachimi for All` |
| macOS | `~/Library/Application Support/Hachimi for All` |
| Linux | `~/.local/share/Hachimi for All`，或 `$XDG_DATA_HOME/Hachimi for All` |

工程在 `本地制作/工作台/`，个人音源在 `本地制作/个人音源/`，经典音源在 `音源库/`。设置 `HACHIMI_DATA_DIR` 可指定其他数据目录，此时不会自动复制旧数据。

## 开发与许可

[命令行试唱与客户端构建](docs/命令行与构建.md) · [可行性研究](可行性研究.md) · [中英文手调对照](试听/中英文双曲/试听记录.md) · [自动初稿与逐字微调](试听/自动初稿/试听记录.md)

原创代码和文档采用 [MIT 许可](LICENSE)。安装包和仓库不含原始音源、歌曲、试听成品或模型。请使用有权使用的素材，第三方组件与模型遵循各自许可。
