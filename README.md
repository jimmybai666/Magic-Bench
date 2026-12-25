# MagicBench

MagicBench 测试 AI 能否自己查找视频证据、追踪道具变化并解释魔术原理。本仓库提供 [16 道试验题](https://huggingface.co/datasets/baibaidelaobai/MagicBench-toy16) 的 **Protocol B** 评测。模型可以自己写代码抽帧、放大局部、反复看图，再提交答案。

**第一次使用，请先完成第 1 节的免费模拟。** 如需复现实验，请阅读[实验指南](docs/protocol-b.md)，包括输入范围、真实轨迹、评分样例和故障处理。

| 想做什么 | 从哪里开始 | 预期结果 |
|---|---|---|
| 检查本机能否运行 | [第 1 节](#1-跑通两题) | 两题均显示 `completed`，无需密钥 |
| 看模型做了哪些操作 | [第 2 节](#2-查看结果) · [轨迹解读](docs/protocol-b.md#4-怎么读一条真实轨迹) | 对照抽帧命令、读图记录和实际图片 |
| 获得真实成绩 | [第 3 节](#3-真实评测付费) | 先用模型作答，再用独立裁判评分，两步分别收费 |

## 一次评测怎么进行

```mermaid
flowchart LR
    A[题干与单题视频] --> B[Harbor 启动隔离容器]
    B --> C{模型选择操作}
    C -->|继续观察| D[Harness 执行工具]
    D -->|返回图片或文字| C
    C -->|提交| E[answer.json]
    E --> F[独立裁判]
    G[参考答案] --> F
```

| 示例 | 模型要解决的问题 | 评分时看什么 |
|---|---|---|
| [001 · L1](tasks/magic-task-001/instruction.md) | 在第一次打开相册、尚未翻页时，数出左右两页的黑白照片总数 | 数量是否正确 |
| [013 · L3-P](tasks/magic-task-013/instruction.md) | 仅看揭晓前的 43.774 秒片段，根据选牌、分堆和交洗等动作预测扣牌牌面 | 牌面和手法解释必须同时正确 |

真实评测由模型自行选择查看哪些画面。模拟测试使用固定动作和占位答案。两种模式都保存操作轨迹，轨迹本身不计分。

## 项目结构

日常评测只需用到根目录的四个脚本，按 **准备视频 → 运行任务 → 独立评分 → 汇总结果** 的顺序使用。模拟测试会自动调用本地裁判，跳过 `judge.py`。

```text
Magic-Bench/
├── prepare.py                 # 下载、校验视频，按需导出 Harbor 任务
├── run.py                     # 启动模拟或真实作答，支持续跑
├── judge.py                   # 对真实作答调用独立裁判
├── summarize.py               # 汇总成绩、用量和失败记录
├── requirements.txt           # 宿主机 Python 依赖
├── .env.example               # 环境变量示例
├── docs/protocol-b.md         # 实验与复现指南
├── sandbox/
│   ├── Dockerfile             # 全部 16 题共用的镜像
│   └── relay.py               # 容器内的模型请求中继
├── tasks/                     # 001–016，每题目录结构相同
│   ├── magic-task-001/
│   │   ├── instruction.md     # 模型收到的题干和输出要求
│   │   ├── task.toml          # 视频编号、题型、资源与超时配置
│   │   ├── solution/solve.sh  # Oracle 参考作答脚本
│   │   └── tests/             # 这道题的评分材料
│   │       ├── ground_truth.json  # 参考答案与标注
│   │       ├── quality.toml       # 裁判规则，当前使用 [pilot]
│   │       ├── run_judge.py       # 解析答案并计算分数
│   │       └── test.sh            # Harbor 验证入口
│   └── …                      # 其余 15 题
├── scripts/                   # 任务生成、模型网关、预算和轨迹处理
├── smoke_test/                # 模拟模型、模拟裁判和链路检查
└── tests/                     # 整个项目的评分、配置和续跑测试
```

**下载或运行后才会出现的目录**（默认路径，不随 Git 仓库分发）

```text
Magic-Bench/
├── videos/                    # 下载的题目片段，如 001 对应 L1-01.mp4
├── prepared/                  # 仅在指定 --export prepared 时生成
└── runs/
    ├── mock-<编号>/           # 模拟批次
    └── live-<编号>/           # 真实批次
        ├── status.json        # 作答进度和失败题号
        ├── summary.json       # 逐题结果和汇总成绩
        ├── results/001/       # 001 的答案、轨迹、图片和评分
        ├── jobs/              # Harbor 原始运行记录
        └── attempts/          # 续跑时归档的旧尝试
```

## 环境要求

**推荐 Ubuntu 24.04 x86-64 + Python 3.12 + Docker Compose。** 使用远程模型 API 或模拟测试时，本机无需 GPU、CUDA 或模型权重。

| 运行位置 | 所需环境 | 谁来安装 |
|---|---|---|
| 宿主机 | Linux x86-64，或 Windows 上的 WSL2 Ubuntu（x86-64） | 自行准备，在 Bash 中执行下方命令 |
| 宿主机 | Git、Python 3.12 及以上、venv、Docker Engine 和 Compose 插件 | 自行准备，当前用户需能运行 Docker |
| Python 虚拟环境 | Harbor 0.31.0，负责调度任务和收集结果 | 第 1 节通过 [requirements.txt](requirements.txt) 安装 |
| Agent 容器 | Ubuntu 24.04、Node.js 24.24.0、DeepSeek Harness 0.3.0-rc.4 | 构建[共享镜像](sandbox/Dockerfile)时自动安装 |
| Agent 容器 | Bash、FFmpeg、ffprobe、Python 3、OpenCV、NumPy、Pillow | 镜像自带，无需在宿主机重复安装 |

- **资源**　默认逐题运行。每题配置为 2 个 CPU、4 GiB 内存和 10 GiB 存储。宿主机还要为系统、镜像、视频及运行记录留出空间。
- **网络**　首次准备需联网安装依赖、构建镜像和下载视频。作答容器禁用外网。真实评测由宿主机访问模型和裁判 API，模拟测试无需密钥。
- **Windows**　使用 Docker Desktop 时，在 Settings → Resources → WSL Integration 中启用当前 Ubuntu，然后在 Ubuntu 终端操作。

## 1. 跑通两题

### 检查宿主机并获取代码

```bash
uname -m
python3 --version
git --version
docker info
docker compose version
```

确认架构为 `x86_64`、Python 至少为 `3.12`，且 `docker info` 能显示 Server 信息。若系统有多个 Python 版本，下一步请用符合要求的解释器创建虚拟环境，例如 `python3.12 -m venv .venv`。

首次使用请克隆仓库。已有代码可直接进入项目根目录。

```bash
git clone https://github.com/jimmybai666/Magic-Bench.git
cd Magic-Bench
```

### 安装环境，只需一次

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
docker build -t magicbench/agent:dsh-0.3.0-rc.4 sandbox
```

16 题共用一个镜像，每题启动独立容器，只挂载当前视频。以后重新打开终端，进入项目目录并执行 `source .venv/bin/activate` 即可。

<details>
<summary>可选检查 · 确认镜像里的工具能运行</summary>

```bash
harbor --version
docker run --rm --network none --user agent magicbench/agent:dsh-0.3.0-rc.4 \
  bash -ec 'node --version && dsh --version && command -v ffmpeg ffprobe && python3 -c "import cv2, numpy, PIL; print(cv2.__version__)"'
```

命令应显示版本和工具路径，且没有导入错误。此检查不需要视频或密钥。

</details>

### 下载片段并运行模拟测试

```bash
python prepare.py --download --tasks 001 013
python run.py --tasks 001 013
```

001 测直接观察，013 测截断预测。模拟模型按预设步骤抽帧、裁剪、两次读图，再提交占位答案。Harbor 负责调度容器和保存轨迹，DeepSeek Harness 负责执行工具调用。

**成功标志**是终端先后出现以下两行，中间会有其他日志。

```text
001 completed
013 completed
```

模拟答案故意写错，所以单题得 0 分正常。汇总中的 `main.n` 为 0，表示没有真实模型成绩。要测模型能力，请继续到第 3 节。

## 2. 查看结果

运行开始时，终端会打印本批次的完整路径。也可以在项目的 `runs/` 下找到它。模拟目录以 `mock-` 开头，真实目录以 `live-` 开头。

| 想看什么 | 打开本批次目录下的文件 |
|---|---|
| 整批是否成功 | `status.json`，全部完成时 `state` 为 `completed` |
| 成绩、用量和失败题号 | `summary.json`，逐题查看 `tasks` |
| 001 的工具调用及观察结果 | `results/001/trajectory.json`，采用 ATIF 格式 |
| 001 提交的答案 | `results/001/answer.json` |
| 001 的运行错误 | `results/001/harbor.log` |
| 真实评测传给模型的图片 | `results/001/images/` |

**先看完成数，再看分母。** `completed` 表示流程完成的题数，`main.n` 表示已计入主分的题数。裁判失败会让这两个数字不同。[查看两题汇总示例和失败排查表](docs/protocol-b.md#5-看懂汇总和失败状态)。

只需把路径中的 `001` 换成其他题号即可。运行目录包含视频帧、模型输出等实验材料，请勿公开上传。

## 3. 真实评测（付费）

**作答和评分分两次执行，分别计费。** 建议先试 001。模拟通过只能说明流程可运行。新版容器仍需在有 Docker 的机器上做端到端验证。

### 第一步 · 让真实模型作答

先核对 [DeepSeek 价格](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/)。当前网关使用 `deepseek-flash`，每批模型费用估算上限为 3 元，裁判另计。下方命令会提示输入密钥，输入时不回显。

```bash
read -rsp 'DeepSeek API Key ' DEEPSEEK_API_KEY && echo
export DEEPSEEK_API_KEY MB_CONFIRM_PRICING=yes
python run.py --live --tasks 001
unset DEEPSEEK_API_KEY MB_CONFIRM_PRICING
```

保存终端打印的 `runs/live-...` 路径。此时模型已提交的答案可以查看，主分要等裁判运行后才有。

### 第二步 · 用独立裁判评分

准备可信的、兼容 Chat Completions 的 HTTPS 服务。按提示粘贴上一步的运行目录，输入裁判服务的 API 基础地址（不含 `/chat/completions`）、模型名和密钥。裁判会收到题干、参考答案和待评分字段。

```bash
read -rp '本批次 live 目录 ' RUN
read -rp '裁判 API 基础地址 ' MB_JUDGE_BASE
read -rp '裁判模型名 ' MB_JUDGE_MODEL
read -rsp '裁判 API Key ' MB_JUDGE_KEY && echo
export MB_JUDGE_BASE MB_JUDGE_MODEL MB_JUDGE_KEY
python judge.py "$RUN" --confirm-paid
unset MB_JUDGE_KEY
python summarize.py "$RUN"
```

### 怎么看分数

[提交格式与逐项评分示例](docs/protocol-b.md#3-提交与计分) · [四种题型与视频编号](docs/protocol-b.md#2-怎么选题)

`main.mean` 是主分正确率，`main.n` 是已评分题数。查看成绩时先确认分母。裁判调用失败的题暂不计分，正常结束但没有有效答案的题计 0 分。

| 题号 | 题型 | 得 1 分的条件 |
|---|---|---|
| 001–005 | L1 直接观察 | 答案正确 |
| 006–010 | L2 追踪与推理 | 答案正确 |
| 011–014 | L3-P 截断预测 | 揭晓前预测正确，且原理正确 |
| 015–016 | L3-M 完整表演解释 | 表演结果和原理均正确 |

只有 L3 需要评原理，`mechanism_l3` 只统计已评分的 L3。保留 `coarse`、`key_moments`、`reasoning` 和工具轨迹供分析，不计入主分。

## 常用操作

<details>
<summary>跑全部 16 题，或使用已有视频</summary>

```bash
python prepare.py --download
python run.py --all
```

以上是全量模拟。真实评测需在第 3 节第一步将作答命令替换为 `python run.py --live --all`，之后单独评分。

已有视频可在准备前设置 `MB_VIDEOS` 指向含 `L1-01.mp4` 等文件的目录。准备脚本校验固定版本的 SHA-256，不覆盖同名文件。

</details>

<details>
<summary>中断续跑、重试裁判和费用限制</summary>

先在 Bash 中执行 `read -rp '原运行目录 ' RUN`，粘贴之前打印的路径。付费操作需重新设置对应密钥和确认变量。

| 场景 | 命令 |
|---|---|
| 继续模拟 | `python run.py --resume "$RUN"` |
| 继续真实作答 | `python run.py --live --resume "$RUN"` |
| 重试失败的裁判 | `python judge.py "$RUN" --confirm-paid --retry-errors` |

续跑跳过已完成题，保留原请求账本，旧尝试移入 `attempts/`。已评分的题不会重复评分。

每次尝试限 30 分钟，每题累计最多 50 次网关请求。按每百万 token 缓存命中 0.04 元、未命中 2 元、输出 8 元估算。每次请求先预留约 2.16 元，用量返回后结算，未知用量保留预留额。余额不足以预留时会提前停止请求。新建运行目录会重置预算。实际费用以服务商账单为准，价格变化时请先更新 `scripts/gateway.py`。

</details>

<details>
<summary>开发检查、隔离设计和其他 Harness</summary>

真实任务容器禁止外网访问，不包含 GT 和 Oracle 解答。宿主机网关将对话和图片发送给模型服务，评分脚本在宿主机读取 GT。

`tasks/` 保存各题题干、配置、Oracle 解答和评分文件。请通过运行脚本生成环境，直接把模板目录交给 Harbor 会缺少环境配置。

```bash
python tests/scoring.py
python smoke_test/test_gateway.py
python -m unittest discover -s tests
python -m tests.configs
python prepare.py --tasks 001 013 --export prepared
```

前四项无需付费接口，配置检查需要 Compose。最后一条在新目录中生成本机可用的 Harbor 任务，包含绝对路径、Oracle 和本地精确匹配裁判，仅用于流程测试。其他 Harness 需自行适配模型连接及图像回传，导出的断网容器无法直接访问外部 API。勿将仓库根目录挂给 Agent。

</details>

视频权利归原权利人所有，仅供非商业研究。标注反馈及移除申请请在 [Issues](https://github.com/jimmybai666/Magic-Bench/issues) 提供题号。
