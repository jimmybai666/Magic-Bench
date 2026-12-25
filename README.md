# MagicBench · Toy16

MagicBench 用魔术表演视频评测视觉 agent：模型要自己抽帧、放大、比对，找出关键证据，再给出结果；L3 题还要解释魔术原理。Toy16 是 16 道中文试跑题，以 [Harbor](https://docs.harborframework.com/) 任务的形式运行，每题一个隔离容器，产出分数和完整轨迹。

> Toy16 用于验证流程和分析错误，不用于正式排名。参考答案随任务公开（`tasks/*/tests/`），不要把它们放进被测 agent 的上下文。

## 一次评测怎么进行

```mermaid
flowchart LR
    A["tasks/ 原题"] -->|"prepare.py --export"| B["Harbor 任务"]
    V["videos/ 本地视频"] -->|"只读挂载"| B
    B -->|"harbor run"| C["容器内 agent 抽帧看图"]
    C --> D["answer.json"]
    D --> E["裁判评分"]
    G["参考答案"] --> E
    E --> F["jobs/ 分数与轨迹"]
```

## 题目构成

| 题型 | 数量 | 任务编号 | 视频 | 主分 `main` 通过条件 |
|---|---:|---|---|---|
| L1 直接观察 | 5 | `magic-task-001` – `005` | `L1-01` – `L1-05` | 结果正确 |
| L2 过程追踪 | 5 | `magic-task-006` – `010` | `L2-01` – `L2-05` | 结果正确 |
| L3 原理解释 | 6 | `magic-task-011` – `016` | `L3-01` – `L3-06` | 结果和原理都正确 |

## 仓库结构

```text
Magic-Bench/
├── harbor/
│   ├── Dockerfile          # 16 题共用的镜像 magicbench/base：工具 + DeepSeek Harness
│   └── mock_judge.py       # 本地精确匹配裁判，只用于 oracle 自检
├── prepare.py              # 唯一入口：下载/校验视频，导出 Harbor 任务
├── scripts/
│   ├── tasks.py            # 校验原题与视频，生成标准 Harbor 任务
│   ├── sha256.json         # 原题文件校验值，防止误改
│   └── videos.json         # 视频的固定版本号与 sha256
├── tasks/magic-task-001…016/   # 原题（源文件，不要直接交给 harbor）
│   ├── instruction.md      # agent 看到的题面和输出格式
│   ├── task.toml           # 题号、题型、超时、资源
│   ├── solution/solve.sh   # 参考作答（oracle 用）
│   └── tests/              # ground_truth.json、quality.toml、run_judge.py、test.sh
└── requirements.txt        # harbor==0.31.0
```

以下目录在本地生成，**不进 Git**：`videos/`（视频，已在 `.gitignore`）、导出的任务目录、Harbor 的 `jobs/` 运行记录。

## 环境要求

| 组件 | 要求 |
|---|---|
| 宿主机 | Linux / macOS / Windows（已在 Windows 11 + Docker Desktop 上跑通），x86-64 |
| Python | 3.12 及以上，安装 `requirements.txt`（Harbor 0.31.0） |
| Docker | 引擎可用（`docker info` 能显示 Server 信息），带 Compose 插件 |
| 资源 | 每题容器 2 CPU / 4 GiB 内存；并行 N 题约需 N×4 GiB 加评分容器 |

镜像内预装（运行时无需联网安装）：ffmpeg/ffprobe、Python 3.11 + numpy、scipy、pandas、Pillow、OpenCV、scikit-image、imageio、av、matplotlib、pytesseract，tesseract（英文 + 简体中文），tmux、asciinema、jq，Node 24.24.0 和 DeepSeek Harness `dsh@0.3.0-rc.4`。

## 1. 安装（只需一次）

```bash
git clone https://github.com/jimmybai666/Magic-Bench.git
cd Magic-Bench
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

docker build -t magicbench/base:latest harbor
```

官方源慢或不通时（如中国大陆），构建时换镜像源：

```bash
docker build -t magicbench/base:latest \
  --build-arg APT_MIRROR=mirrors.tuna.tsinghua.edu.cn \
  --build-arg PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple \
  --build-arg NODE_MIRROR=https://npmmirror.com/mirrors/node \
  --build-arg NPM_REGISTRY=https://registry.npmmirror.com \
  harbor
```

**Windows 注意**：每个终端先设 `PYTHONUTF8=1`（PowerShell：`$env:PYTHONUTF8 = "1"`），否则读中文题目会报 gbk 编码错误。

## 2. 准备视频

视频不在仓库里，放在 Hugging Face 数据集 [baibaidelaobai/MagicBench-toy16](https://huggingface.co/datasets/baibaidelaobai/MagicBench-toy16)。两种方式任选：

**A. 自动下载**（需要能访问 huggingface.co，必要时设 `HTTPS_PROXY`）

```bash
python prepare.py --download
```

**B. 使用已有的本地视频**：把 `L1-01.mp4` … `L3-06.mp4` 共 16 个文件直接放进 `videos/`（不要多套一层目录），或者用环境变量指向别处：

```bash
export MB_VIDEOS=/path/to/videos     # PowerShell: $env:MB_VIDEOS = "D:\videos"
python prepare.py                    # 只校验，不下载
```

每题显示 `OK` 即表示视频 sha256 与固定版本一致。校验不通过的视频不会被使用。

## 3. 自检：oracle 跑一遍（免费）

用参考答案和本地裁判验证容器、挂载和评分链路，不需要任何 API key：

```bash
python prepare.py --export ../mb-oracle --judge mock
harbor run -y -p ../mb-oracle -a oracle -n 4 -o ../mb-jobs
```

结果表里每题 `Main` 都应为 `1.000`，L3 题还会多一个 `mechanism`。`--export` 要求目标目录不存在，重新导出请换目录名或先删除旧目录。

## 4. 真实评测：DeepSeek Harness

### 设置密钥

只用环境变量，**不要把 key 写进仓库里的任何文件**：

```bash
read -rsp 'DeepSeek API Key: ' DEEPSEEK_API_KEY && echo && export DEEPSEEK_API_KEY
export MB_JUDGE_BASE=https://your-judge.example.com/v1   # 不含 /chat/completions
export MB_JUDGE_MODEL=your-judge-model
read -rsp 'Judge API Key: ' MB_JUDGE_KEY && echo && export MB_JUDGE_KEY
```

PowerShell 可以把这几行 `$env:XXX = "..."` 写进一个**仓库外**的 `.ps1` 文件，每次用 `. C:\path\keys.ps1` 载入。

裁判是任意兼容 OpenAI Chat Completions 的服务。Harbor 从宿主机的 `DEEPSEEK_API_KEY` 读取 key 并传给容器里的 dsh；`MB_JUDGE_*` 传给评分容器。

### 导出并运行

建议先跑一题确认能出分：

```bash
python prepare.py --tasks 001 --export ../mb-dsh --judge llm --net public
harbor run -y -p ../mb-dsh -a deepseek-harness -m deepseek/deepseek-flash \
  --ak enable_vision=true --ak disable_web_search=true --ak skip_install=true \
  -n 1 -o ../mb-jobs
```

全部 16 题：去掉 `--tasks 001`，换一个导出目录，并行数按内存调整（如 `-n 4`）。

| 参数 | 作用 |
|---|---|
| `--net public` | dsh 在容器内直接请求 DeepSeek API，所以 agent 容器必须能联网 |
| `enable_vision=true` | 必须开启，否则模型看不到抽出的帧 |
| `disable_web_search=true` | 关闭 dsh 自带的网页搜索工具 |
| `skip_install=true` | 使用镜像里预装的 dsh，不在运行时联网安装 |
| `-m deepseek/<模型>` | 需支持图片输入；可用模型以 DeepSeek 控制台 `/models` 为准 |

其他 agent：terminus-2 这类在宿主机上运行的 agent 用默认的 `--net offline` 导出（容器无网络）；claude-code、codex 这类装进容器的 agent 用 `--net public`。

## 5. 查看结果

每次 `harbor run` 在 `-o` 目录下生成一个以时间命名的目录，每题一个子目录：

| 想看什么 | 文件 |
|---|---|
| 得分 | `verifier/reward.json` |
| 裁判评语与状态 | `verifier/details.json` |
| agent 提交的答案 | `artifacts/app/output/answer.json` |
| 完整轨迹（ATIF）：抽帧命令、读图、推理 | `agent/trajectory.json` |
| 运行错误 | `trial.log`、`exception.txt` |

也可以用 `harbor view ../mb-jobs` 在网页里浏览。

## 评分

`tests/run_judge.py` 把题目、参考答案和 agent 的 `answer.json` 交给裁判模型，写出 `reward.json`：

| 键 | 含义 | 取值 |
|---|---|---|
| `answer` | 最终结果是否正确，允许语义等价 | 0 / 1 |
| `mechanism` | 原理是否正确（**仅 L3**） | 0 / 1 |
| `main` | 主分：上面各项全为 1 才为 1 | 0 / 1 |

`details.json` 的 `status`：

- `graded`：正常评分。
- `invalid_submission`：`answer.json` 缺失或不合法，记 0 分。
- `judge_error`：裁判配置缺失或请求失败，**不写分数**，需要重跑评分。这类题不代表模型答错，统计时单独列出。

汇总时请按题型分开看，L1/L2 没有 `mechanism` 键。轨迹不计分。

## 试跑结果

| 运行 | 被测模型 | 裁判 | L1 main | L2 main | L3 main |
|---|---|---|---|---|---|
| [2026-12-26](results/deepseek-flash-2026-12-26/summary.md) | DeepSeek Harness · `deepseek-flash` | `deepseek-v4-pro` | 5/5 | 5/5 | 0/6（结果对 3/6） |

> 同厂商自评，仅用于验证流程，不是正式成绩。每题的答案、分数和裁判评语见 [`results/`](results/)，不含视频、图片和轨迹。

## 已知限制

- `--net public` 下 agent 容器能上网，理论上可能搜到本仓库公开的参考答案。发布成绩时请说明。
- 裁判应与被测模型来自不同厂商并固定版本，否则只能当流程验证。
- Harbor 0.31.0 的 `harbor lint` 需要较新的 Docker Compose（支持 `--no-env-resolution`），旧版会误报 compose 配置错误，不影响 `harbor run`。
- 镜像中的 Node 为 `linux-x64` 版本，只能在 x86-64 上构建。
- 部分标注尚未逐条人工核对，发现错误请反馈题号。

## 不要上传的内容

视频、抽出的帧、运行记录（`jobs/`，其中的轨迹含图片，`config.json`、日志可能含环境变量）都不要提交或公开分享。视频已在 `.gitignore`（`videos/`、`*.mp4`）中排除。

## 来源与使用

16 个片段分别来自哔哩哔哩和 YouTube，来源链接和片段范围见 Hugging Face 数据集中的 `questions.jsonl`。本项目用于非商业研究，视频权利归原权利人所有。如需更正标注或申请移除片段，请在 [GitHub Issues](https://github.com/jimmybai666/Magic-Bench/issues) 提供题号。
