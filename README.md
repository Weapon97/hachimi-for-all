# 人人哈吉米 · Hachimi for All

选一首歌，让「哈基米」「曼波」「大狗」「叮咚鸡」接着唱。工作台会分离伴奏、识别主唱旋律，再用你提供的录音拼出一版。点一个字就能拉长、换原声或调高低，也能让低声的「大狗」接唱整句。

自动改唱适合主唱清晰的中文或英文歌，见两段约 33 秒的[自动试唱与修改记录](试听/自动初稿/试听记录.md)。纯音乐的[《太空漫步》实验](试听/太空漫步/试听记录.md)用过人工校对，工作台暂不支持自动提取纯音乐主奏。

**有一首歌和一段自己的录音就能开始。** 也可以导入配套的 `ha ji mi` 音源包，让经典角色轮唱。工作台可以下载模型，原始录音、歌曲、试听成品和模型不随仓库分发。想先看看一个字能改什么，可以对照[逐字表](试听/自动初稿/火力全开/逐字表.csv)和[九个字的修改示例](试听/自动初稿/火力全开-微调示范/本次修改.json)。

## 打开工作台

### 安装桌面版

登录 GitHub，打开 [Desktop installers](https://github.com/Weapon97/hachimi-for-all/actions/workflows/desktop.yml)，选择最近一次成功的构建，在页面下方的 **Artifacts** 下载对应的测试包。解压外层 ZIP 后：

- **Windows x64**：选择 `hachimi-x86_64-pc-windows-msvc`，运行其中的 `.exe` 安装程序。
- **Apple 芯片 Mac（macOS 13 及以上）**：选择 `hachimi-aarch64-apple-darwin`，打开 `.dmg`，把 Hachimi for All 拖进「应用程序」。

测试包保留 7 天，未做开发者签名或公证。桌面版内置 Python 和 FFmpeg，首次使用仍须准备模型和音源。**已有旧版浏览器工程？** 先在原仓库更新代码，关闭客户端，再按下方方法启动一次浏览器版，让它复制旧工程和音源。

### 在浏览器里运行

在 Apple 芯片 Mac 上双击 [启动工作台.command](启动工作台.command)，或在 macOS / Linux 终端运行：

```sh
git clone https://github.com/Weapon97/hachimi-for-all.git
cd hachimi-for-all
sh 启动工作台.command
```

已有仓库只需运行最后一行。启动器会在项目内创建 Python 3.12 环境、安装依赖，缺少 FFmpeg 时自动补齐。电脑上既没有 Python 3.12 也没有 [uv](https://docs.astral.sh/uv/getting-started/installation/) 时，输入 `y` 确认下载项目专用的 uv。如编译 PyWORLD 失败，macOS 可先运行 `xcode-select --install`，Linux 需安装 C++ 编译工具。

浏览器会自动打开本机工作台。默认端口 8766 被占用时会自动换到空闲端口，以终端显示的地址为准。桌面版和浏览器版同时打开时共用一个音频引擎。请保留先启动的客户端或终端窗口，结束时关闭客户端或在终端按 Control + C。

### 第一次打开

点击「下载模型」。工作台从 [OpenVPI](https://github.com/openvpi/GAME/releases/tag/v1.0.3) 和 [PyTorch](https://docs.pytorch.org/audio/2.7.0/generated/torchaudio.pipelines.HDEMUCS_HIGH_MUSDB_PLUS.html) 下载缺少的模型，安装后合计约 506 MiB。若下载中断，重试会跳过已安装的模型。

再选一种音源。两种可以混用，也可以只用自己的录音。

- **用经典角色轮唱**：打开[夸克网盘分享页](https://pan.quark.cn/s/bfe49669480e)，或在工作台的「准备改唱」或「音源库」里点「获取经典音源包」。登录夸克，下载 `ha ji mi.zip`，再把 ZIP 拖进工作台或点「导入 ZIP」，无需解压。导入完成后，打开「音源库」搜「曼」试听。
- **用自己的录音**：点「用自己的录音」，或在「音源库」点「添加声音」。选择 WAV、MP3、M4A 或 FLAC（最长 3 分钟，最大 30 MB）。不需要制作 `oto.ini` 或 FRQ。

如果已经解压，点「选择文件夹」，选择含 `oto.ini`、WAV 和配套 `_wav.frq` 文件的目录。包大小上限 100 MB，加密包请先解密。工作台会检查改唱所需的录音和音高数据。音源库中标记「仅试听」的原声还没有对应的可唱字。

### 让自己的声音唱起来

1. 在波形上拖动两端，截取一个字或一次叫声，长度 0.1 至 3 秒。长录音可以先点到想听的位置，再点「放大选区」细调。
2. 点「听原声」检查开头和尾音，再点「试唱三音」。有稳定音高的声音会跟随旋律，敲击声等没有稳定音高的片段会按节奏播放。尽量选没有伴奏和旁人说话的录音。
3. 例如给角色「小柴」保存一个「汪」字。再添加一个「呜」字时沿用「小柴」这个名字。每条录音对应一个字，同一个字可以保存多条原声。
4. 导入歌曲时选「小柴」，它会按已添加的字循环演唱。也可以点现有工程里的一个字，在调音台点「添加声音」并选择「保存并替换」，或从「角色声线」切换到已保存的角色。

个人音源只保留截取的录音和标注，位置见下方「备份与迁移」。

### 改唱一首歌

1. **导入歌曲**：拖入 MP3、WAV、M4A 或 FLAC（最大 150 MB），选择中文或英文原唱，点「生成整首改唱」。工作台会自动分段处理，生成一个连续的逐字工程。处理期间请保持页面打开。只想试副歌时，选「截取片段」，填入起止秒数，至少选 3 秒。
2. **改「曼波」**：点击波形定位，在同一位置切换原唱、改唱、干声和伴奏。点「曼」拖动「字长」。空隙不够时会借用同句下一字的时长，不移动下一句。点「波」切换「原声」中的录音，按喇叭听原样，再用「试听本句」和「听初稿」对比。
3. **换整句**：点歌词左边的头像换声线，或在「整句编辑」里组合已有的字，点勾应用。增减字数时会在原句时长内重新分配旋律。满意的句子可以锁住。
4. **保存与导出**：修改自动保存，可以撤销、重做或还原本句。右上角能导出 MP3、混音 WAV、干声、伴奏或逐字工程 JSON。桌面版导出到用户目录下的 `Downloads/人人哈吉米/`，同名文件自动编号；浏览器版使用浏览器的下载位置。

本地有完整的《火力全开》或《Poker Face》试听分轨时，侧栏会显示对应工程。工作台另存修改，保留原始试听文件。只克隆代码时请从导入自己的歌曲开始。

### 备份与迁移

两种入口共用同一份数据。换电脑前，关闭工作台，备份下面的整个目录。工程在 `本地制作/工作台/`，录音在 `本地制作/个人音源/` 和 `音源库/`。只导出工程 JSON 不包含录音。

- Windows：`%LOCALAPPDATA%\Hachimi for All`
- macOS：`~/Library/Application Support/Hachimi for All`
- Linux：`~/.local/share/Hachimi for All`（若已设置 `XDG_DATA_HOME`，则在它下面）

用源码启动服务时，工作台会从当前仓库复制缺少的旧工程、分轨、音源和模型，保留原文件，跳过已存在的目录。单独运行下方试唱脚本仍默认使用仓库中的素材。若要自定数据目录，可设置环境变量 `HACHIMI_DATA_DIR`，此时不自动复制旧数据。

## 手动安装（可选）

使用启动器时可以跳过本节。如果希望自行管理依赖，在项目根目录下使用 Python 3.12 和 macOS / Linux 的 shell：

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
mkdir -p "音源库/原始音源/ha ji mi"
```

如果只在工作台使用自己的录音，可以跳过经典音源包及索引这一步。使用经典角色时，把有权使用的配套音源包内容放在 `音源库/原始音源/ha ji mi/` 下，确保 `oto.ini`、`haG4.wav`、`haG4_wav.frq` 等文件直接位于这一层。采样名和发音区间由[合成脚本](试听/生日快乐/制作底稿/vocal.py)指定，不能直接换成任意 OpenUtau 歌手包。

```sh
python 音源库/生成索引.py
```

导入歌曲还需要：

- 安装 [FFmpeg](https://ffmpeg.org/download.html)，确保终端能运行 `ffmpeg`。
- 从 [GAME 1.0.3](https://github.com/openvpi/GAME/releases/tag/v1.0.3) 下载 `GAME-1.0.3-medium-onnx.zip`，解压到 `试听/自动初稿/.cache/GAME-1.0.3-medium-onnx/`，使该目录直接包含 `config.json` 和 ONNX 文件。首次分离原唱时 TorchAudio 会下载 Hybrid Demucs 权重。

执行 `python 工作台/server.py --open` 打开工作台。也可以在「准备改唱」里补齐尚未下载的模型。

## 命令行：用《生日快乐》试音

如果只想确认音源能唱，完成音源准备后即可运行下面的命令，不需要歌曲、FFmpeg 或识别模型。

```sh
mkdir -p 本地制作/生日快乐
(
  cd 本地制作/生日快乐
  python ../../试听/生日快乐/制作底稿/band.py
  python ../../试听/生日快乐/制作底稿/song.py
)
```

在 `本地制作/生日快乐/` 打开 `A.wav` 听独唱，`B.wav` 听高低声接唱，`C.wav` 听三角色轮唱。生成索引时只读原始文件，结果在 `音源库/音源索引/ha ji mi.csv`。其中的字和声线取自现有工程，空白表示还没有使用记录。

## 命令行：用自己的歌自动生成初稿

下面的命令行示例使用经典音源包。把歌曲准备为 44.1 kHz 双声道 WAV，放到 `本地制作/原曲.wav`。下面取原曲第 15 至 45 秒；换成英文歌时把 `zh` 换成 `en`。如需指定其他 GAME 目录，在命令末尾加 `--model 模型目录`。

```sh
python 试听/自动初稿/制作底稿/trial.py make 本地制作/原曲.wav zh 15 45 本地制作/初稿
```

打开 `本地制作/初稿/自动初稿.mp3` 试听。请保留整个输出目录，尤其是 `工程.json` 和 `伴奏.wav`。以后改字直接读这两份文件，不需要重新识别。每次生成或修改都要指定一个还不存在的输出目录。

## 命令行：只改一个字

打开初稿中的 `逐字表.csv` 查字序。假设第一个字是「曼」，长 0.2436 秒，和下一字之间还有 0.0464 秒空隙。想把它延长 30 毫秒，就把以下内容保存成 `本地制作/改字.json`：

```json
[{"index": 1, "was": "曼", "set": {"length": 0.2736}}]
```

```sh
python 试听/自动初稿/制作底稿/trial.py edit 本地制作/初稿 本地制作/改字.json 本地制作/第二版
```

打开 `本地制作/第二版/修改版.mp3` 对照。字序从 1 开始；`was` 必须和原字相符。新时长如果挤到下一个字，程序会指出是哪两个字。换词用 `word`，换声线用 `role`，音高用 `pitch`，音色明暗用 `tone`。起点 `start` 和时长 `length` 都以秒为单位。

## 构建桌面版

在目标系统上准备 Python 3.12 虚拟环境、Node.js 22、Rust stable 和 [Tauri 的系统依赖](https://v2.tauri.app/start/prerequisites/)。从仓库根目录运行：

```sh
npm ci
python -m pip install -r desktop/requirements.txt
python desktop/build_engine.py
npm run tauri -- build --ci --bundles app,dmg
```

Windows x64 的最后一行改为 `npm run tauri -- build --ci --bundles nsis`。安装包位于 `src-tauri/target/release/bundle/`。推送到 `main` 或手动运行[构建流程](.github/workflows/desktop.yml)会在两个系统上测试打包后的音频引擎，再生成安装包。只有推送 `v*` 标签才会创建待审核的 Release 草稿。

## 资料与许可

- [可行性研究](可行性研究.md) · [中英文手调对照](试听/中英文双曲/试听记录.md) · [自动初稿与逐字微调](试听/自动初稿/试听记录.md)
- [MIT License](LICENSE) 适用于本项目的原创代码和文档。第三方模型、音源和歌曲的使用与分发请遵循各自许可。
