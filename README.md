# 《山雀》动态音乐解析

一个面向万能青年旅店《山雀》的完整视频工程：以原曲为唯一音轨，用中文文字、音高轮廓、实测起音和动态构图解释音乐的发展。

工程规格为 **1920 × 1080、60 FPS、198.032875 秒**。这是单曲作品的实现，分析数据与画面组件分开维护。

![节奏交错画面](docs/rhythm.png)

## 仓库包含什么

- `render.py`：逐帧确定性渲染，画面中没有调试界面或时码。
- `data/audio.json`：提取的起音、可信音高、能量与局部脉搏数据。
- `data/storyboard.json`：可编辑的科普文字、分镜、段落边界和证据说明。
- `data/events.json`：按原录音时间排序的事件。
- `research/`：Librosa / Demucs 分析、和弦候选与数据整理脚本。
- `preview.py`：只在本地运行的逐帧检查工具。
- `finish.py` / `verify.py`：音画复用、精确终点处理与技术验收。
- [音乐分析报告](docs/analysis-report.txt)：结果、资料来源与不确定性。

**仓库不包含原曲录音、专辑封面、完整歌词、分离音轨、模型权重或含原曲的成片。** 这些素材不在本项目的 MIT 许可证范围内，需自行合法取得。

## 安装与素材

需要 Python、FFmpeg，以及中文字体。本地原制作环境为 macOS，渲染依赖见 `requirements.txt`。

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

自行取得素材后，将文件放在以下位置（不要提交到 Git）：

```text
assets/original.wav       原制作录音：48 kHz，双声道，198.032875 秒
assets/cover.jpg          自行取得使用权限的封面，可选
research/supplied.lrc     歌词时间线，仅复做分析时可选
```

内置数据只对应报告中分析的录音版本。不同版本的静音长度、剪辑或速度变化会导致同步偏移，需要重新分析。

没有封面时仍能检查画面，开场仅显示文字。没有原录音时不能合成带音乐的视频。

默认使用 macOS 系统宋体和黑体，字体没有随仓库分发。在其他系统可通过环境变量指定自己有权使用的中文字体：

```sh
export SHANQUE_SERIF=/absolute/path/to/chinese-serif.ttf
export SHANQUE_SANS=/absolute/path/to/chinese-sans.ttf
```

## 逐帧预览

无需音频和封面即可使用内置分析数据生成检查帧：

```sh
python render.py --frame 7200 --out frame_7200.png
python render.py --time 120 --out at_120s.png
```

帧号从 0 开始，共 11,882 帧。也可启动本地检查页：

```sh
python preview.py
```

访问 `http://127.0.0.1:8765`，输入帧号或使用左右键逐帧检查。试听功能需要本地录音；这个检查界面不会进入成片。

![音区比较画面](docs/register.png)

## 渲染与合音

```sh
python render.py --out picture.mp4
python finish.py picture.mp4 publication.mp4 --audio aac
python finish.py picture.mp4 lossless-master.mp4 --audio alac
```

默认画面使用 x264 / CRF 18；macOS 可选择硬件编码：

```sh
python render.py --encoder h264_videotoolbox --out picture.mp4
```

AAC 版用于通常的播放流程；ALAC 版用于无损归档。音频不变速、不重排、不添加声音。最后一帧缩短约 0.458 ms，使容器、视频轨和音频轨均结束于原录音采样终点。

验证自己的输出：

```sh
python verify.py publication.mp4 lossless-master.mp4 validation.json
```

[原本地制作的验收记录](docs/validation-original-local-build.json)记录了分辨率、帧数、精确时长、完整解码和无损 PCM 比对结果；它不代表后续修改版本已被验证。

## 修改与复做分析

修改文字和分镜可直接编辑 `data/storyboard.json`。屏幕只使用 `caption`，证据和内部标识不应写进字幕。构图与动画在 `render.py` 中修改，改文案不需要重新分离音轨。

复做分析需要另外安装研究依赖，并准备对应录音：

```sh
pip install -r research/requirements.txt
python research/analyze.py
python research/harmony.py
python -m demucs -n htdemucs --shifts 0 -d cpu -j 1 -o research/stems assets/original.wav
python research/analyze_stems.py
python research/derive.py
```

Demucs 首次运行会下载其模型。模型和依赖分别遵守其上游许可证。研究中间文件默认被 Git 忽略。

## 分析边界

自动分离分量不等于录音工程分轨。高低频击打的提取不等于完整鼓谱；能量印痕也不是音高转写。不确定的基频保留空缺，不补成虚构音符。

后段稳定局部的脉搏拟合约为 122 BPM；全曲自动拍点并不都可靠。画面没有声称确认每个小节首拍。调性、整曲和弦走向及部分器乐归属仍有歧义，候选分析不能当作权威乐谱。

## 许可证与素材权利

本仓库原创代码、说明和分析数据按 [MIT](LICENSE) 开源。歌曲名称和艺人名称仅用于作品识别；本项目与乐队及发行方没有关联或背书关系。

录音、词曲、完整歌词、专辑封面和第三方字体不由本项目授权。公开发布含音乐的视频前，应自行确认相应使用权限。请勿通过 Issue、PR 或 Release 上传这些素材。
