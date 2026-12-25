# Magic Bench · Toy16

Magic Bench 用魔术表演视频评测视觉 agent：模型要自己观察视频、定位关键证据、推理出结果和原理。Toy16 是 16 道中文题的试跑版，以 [Harbor](https://docs.harborframework.com/) 任务的形式发布。你可以用 Harbor 在容器里运行任何已接入的 agent（如 Codex、Claude Code），得到每题的分数和完整的 ATIF 轨迹。

- 任务（本仓库）：[`tasks/`](tasks/)，共 16 个，一题一个文件夹，视频不在仓库里，镜像构建时从下面的 Hugging Face 数据集下载
- 视频（Hugging Face，Dockerfile 构建时下载）：https://huggingface.co/datasets/baibaidelaobai/MagicBench-toy16

> Toy16 用于验证流程和分析错误，不用于正式模型排名。参考答案随任务公开（在 `tests/ground_truth.json` 中），请不要把它们放进被测 agent 的上下文。

## 1. 和普通视频问答有什么不同

| | 视频问答 | Magic Bench（Harbor 任务） |
|---|---|---|
| 给模型的 | 视频加一个问题 | 视频、一个任务目标和一个可操作的容器环境 |
| 模型做的 | 直接回答 | 自己抽帧、放大、比对、听音轨，再写出结果 |
| 产出 | 一个答案 | 结果文件、多维分数和完整轨迹 |
| 评分 | 答案对不对 | 结果、简析、推理、原理和证据定位，全部由 LLM 裁判判定 |

## 2. 题目构成

| 题型 | 数量 | 任务编号 | 任务 | 主分通过条件 |
|---|---:|---|---|---|
| L1 直接观察 | 5 | `magic-task-001` 到 `005` | 读取某一时刻的数量、颜色或牌面 | 结果正确 |
| L2 追踪与推理 | 5 | `006` 到 `010` | 跨时刻追踪物体、状态或顺序 | 结果正确 |
| L3-P 截断预测 | 4 | `011` 到 `014` | 视频在揭晓前结束，预测结果并解释原因 | 结果和原理均正确 |
| L3-M 完整表演解释 | 2 | `015`、`016` | 看完整表演，说明结果和实现方式 | 结果和原理均正确 |

每个任务的 `task.toml` 里的 `task_id`（如 `L2-03`）是题目的原始编号。16 个片段来自哔哩哔哩和 YouTube，各 8 个，保留原声。来源说明见第 8 节。

## 3. 任务文件夹长什么样

```
magic-task-001/
├── instruction.md          给 agent 的任务说明和输出格式（agent 只看得到这个）
├── task.toml               超时、资源、产物、评分环境
├── environment/
│   └── Dockerfile          ubuntu + ffmpeg + python + OpenCV；构建镜像时从 Hugging Face 下载视频到 /app/data/video.mp4
├── solution/
│   └── solve.sh            参考解：直接写出标准答案，用来自检评分是否正常
└── tests/
    ├── test.sh             评分入口
    ├── run_judge.py        读取下面两个文件，调用裁判模型，写出 reward.json
    ├── ground_truth.json   参考答案（三种颗粒度，L3 另有 mechanism）
    └── quality.toml        LLM 裁判的评分规则（各维度的取值和判定标准）
```

`tests/` 在 agent 运行结束后才上传进评分容器，agent 运行时看不到。任务文件夹本身只有几百 KB；视频在构建镜像时下载，所以首次运行需要能访问 Hugging Face。

## 4. agent 要做什么

1. 视频在容器的 `/app/data/video.mp4`。可用 ffmpeg、python3、OpenCV 和 Pillow，agent 自己决定怎么看。
2. 把结果写入 `/app/output/answer.json`：
   ```json
   {
     "answer": "最终结果",
     "coarse": "一两句话：结论加主要依据，不写时间",
     "key_moments": [{"time_sec": 3.2, "observation": "直接看到或听到的事实"}],
     "reasoning": "证据如何支持结论"
   }
   ```
3. 只有 L3 题的输出多一个 `mechanism` 字段（原理说明）；L1、L2 的输出没有这个字段。上面的示例是 L1、L2 的格式。
4. 轨迹由 Harbor 自动记录并转成 ATIF 格式，不需要 agent 额外保存。

## 5. 评分（全部由 LLM 裁判判定）

评分规则写在每题的 `tests/quality.toml`，`run_judge.py` 把参考答案、agent 的 `answer.json` 和规则一起交给裁判模型，写出多维的 `/logs/verifier/reward.json`：

| 键 | 含义 | 取值 |
|---|---|---|
| `main` | 主分：L1、L2 为结果正确；L3 为结果和原理都正确 | 0 或 1 |
| `answer` | 最终结果是否正确，允许语义等价 | 0 或 1 |
| `coarse` | 简析：结论错为 0；结论对时依据完全 1、部分 0.5、不符 0 | 0、0.5、1 |
| `logic` | 推理是否由相关证据支持，无关键事实、顺序或因果错误 | 0 或 1 |
| `mechanism` | 原理是否正确（**仅 L3 题有此键**） | 0 或 1 |
| `evidence_recall` | 参考关键时刻中，被裁判判为匹配的比例 | 0 到 1 |
| `evidence_precision` | agent 给出的关键时刻中，被裁判判为匹配的比例 | 0 到 1 |

- **证据匹配**：裁判拿到参考关键时刻和 agent 关键时刻（各自从 0 编号），返回匹配的配对。一对匹配要同时满足：时间落在参考的 `valid_time_ranges` 内（没有就用 ±0.5 秒，试跑建议值，需要校准），并且描述的是同一个画面或声音事实。一个参考时刻最多匹配一个 agent 时刻，反之亦然。召回率和精确率只是匹配对数除以对应总数，没有其他程序判断。
- **L1、L2 没有 `mechanism` 键**：Harbor 汇总时缺失的维度会记为 0，所以这个键只在 L3 题里出现。汇总时请按题型分别看，不要把所有题混在一起平均。
- **失败处理**：`answer.json` 缺失或不合法、裁判调用或解析失败时，该题各项记 0，原因写入 `details.json` 的 `error` 并标记 `needs_review`。这样的 0 分不代表模型答错，统计时要单独列出。
- 裁判的完整输出（含各维度的 `note`）在 `/logs/verifier/details.json`。
- 轨迹不进分数。要分析 agent 有没有真的去看关键时间段，请读 `trajectory.json`。

## 6. 运行

需要 Docker 和 Python。

```bash
git clone https://github.com/jimmybai666/Magic-Bench.git
cd Magic-Bench

# 安装 Harbor（建议放在单独的虚拟环境）
python -m pip install harbor

# 被测 agent 与模型的 API，按你使用的 agent 设置
export OPENAI_API_KEY=...

# 裁判模型：需要 OpenAI 兼容的 /chat/completions 接口。key 只放环境变量
export MB_JUDGE_BASE=https://your-judge-host/v1
export MB_JUDGE_KEY=...
export MB_JUDGE_MODEL=your-judge-model

# 运行全部 16 题。-p 任务目录，-a agent，-m 模型，-o 结果目录
harbor run -p tasks -a codex -m <模型名> -o jobs
```

常用参数（来自 Harbor 0.31.0 的 `harbor run --help`）：`-p` 本地任务或数据集目录，`-a` agent（如 `codex`、`claude-code`、`oracle`），`-m` 模型，`--ae KEY=VALUE` 传 agent 环境变量，`-o` 结果目录，`-n` 并发数（默认 4），`-i` 按任务名筛选（支持通配符，如 `-i 'magic-task-00*'`）。换成别的 agent 时，所需的 API 环境变量以该 agent 的说明为准。

**先检查格式**：`harbor lint tasks/magic-task-*`。Windows 下如果报 `UnicodeDecodeError`，先设 `PYTHONUTF8=1`。

**先自检**：用 Harbor 内置的参考解 agent（oracle）跑一遍，答案、简析、推理、原理（L3）和证据分都应该满分，`main` 为 1。不满分就说明环境或评分有问题，先别跑真实 agent。
```bash
harbor run -p tasks -a oracle -o jobs
```

**先小规模**：先跑 `magic-task-001` 和 `magic-task-013` 两题（`-i magic-task-001 -i magic-task-013`），确认 agent 能写出 `answer.json`、裁判能连通，再跑全部。

## 7. 已知限制

- **尚未在容器里完整跑通过**：任务目录已通过 `harbor lint`，参数也对照了 `harbor run --help`，但参考解自检和真实 agent 的运行还没有在本仓库发布前做完，评分脚本可能还有问题。
- **依赖 Hugging Face 在线**：视频下载地址写在各任务的 Dockerfile 里，数据集改名或下线会导致构建失败。
- **参考答案是公开的**。agent 如果能联网，理论上可以在仓库里找到答案。运行时请限制 agent 的网络，只放行模型 API；这一项需要你按所用沙箱配置，本仓库没有替你限制。
- **裁判会出错，且换裁判分数会变**。请固定裁判模型并写进运行记录，先人工抽查几题的裁判结论。时间匹配也由裁判判定，可能不如程序严格。
- **音频**：视频保留原声，能否利用取决于所用 agent 和模型。若 agent 听不到声音，依赖声音的题（如评委口述）可能答不出，请在结果里注明。
- **证据时间窗口、裁判规则都是首版**，试跑后会调整。
- 部分标注还没有人工逐条核对，发现答案或关键时刻有误请反馈题号。
- 视频不足 7 秒的 L3 题（`magic-task-011`、`012`）很短，抽帧稀疏的 agent 可能漏掉关键动作。

## 8. 来源与使用

16 个片段分别来自哔哩哔哩和 YouTube，各 8 个，来源链接和片段范围见 Hugging Face 数据集中的 `questions.jsonl`。本项目用于非商业研究，视频权利归原权利人所有。如需更正标注或申请移除片段，请通过 [GitHub Issues](https://github.com/jimmybai666/Magic-Bench/issues) 联系，并提供题号。
