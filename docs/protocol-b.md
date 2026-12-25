# Protocol B 实验与复现指南

[返回 README](../README.md) · [Toy16 固定版本](https://huggingface.co/datasets/baibaidelaobai/MagicBench-toy16/tree/236f05558ddfc6ca8dcceeac543ff62531806f3a)

## 1. 一道题是怎样跑完的

以 [013 的完整题干](../tasks/magic-task-013/instruction.md) 为例。模型需要预测最早单独扣下的牌，并说明如何从落牌、分堆交洗和摊牌动作确定牌面。提供的 43.774 秒片段在揭晓前结束。提前裁切是数据集的一部分，运行脚本不会额外寻找原片。

| 阶段 | 实际发生的事 | 可以核对的文件 |
|---|---|---|
| 准备 | 从题目配置读取 `L3-03`，核验视频和任务文件的 SHA-256 | [视频清单](../scripts/videos.json)、[任务清单](../scripts/sha256.json) |
| 启动 | Harbor 为本题建立独立容器，提供题干和只读视频 | `results/013/input.json`、`instruction.md` |
| 观察 | 模型可调用 Bash 编写和执行脚本，使用 `read_image` 查看生成的图片 | `trajectory.json`、`image-evidence.json` |
| 作答 | 模型将 JSON 写入容器内的 `/app/output/answer.json` | `results/013/answer.json` |
| 评分 | 运行者另行启动裁判，裁判分别判断结果与原理 | `results/013/judge/details.json`、`reward.json` |

真实模式下一条可能的路径是先检查帧率，再粗略抽帧找到交洗的位置，接着放大手和牌堆的交界处，最后对照摊牌顺序。模型自行决定是否进行这些操作。只有模拟模式规定了动作顺序。

### 模型看到了什么

- 模型收到题干。视频文件位于容器的 `/app/data/video.mp4`，时间从这个片段的 0 秒起算。网关不会自动把整段 MP4 上传到模型服务。
- 视频保留的音轨可通过 FFmpeg 在容器内分析。当前网关传输文字和图片，未实现直接向模型发送音频。
- 当前作答流程未提供专用的魔术识别函数。模型可用 Python、OpenCV、NumPy、Pillow、FFmpeg 和 ffprobe 自行处理视频。
- 真实任务的临时目录中没有参考答案（GT）和 Oracle 解答。GT 保存在宿主机的仓库内，独立裁判按需读取。仓库公开时，运行时隔离无法排除模型以前见过公开题目的可能。

### 谁负责什么

| 组件 | 职责 |
|---|---|
| [prepare.py](../prepare.py) | 下载和校验固定版本的视频，可导出本机 Harbor 测试目录 |
| [run.py](../run.py) 与 Harbor | 顺序调度任务，管理超时、容器、运行目录和续跑 |
| [共享镜像](../sandbox/Dockerfile) 与 DeepSeek Harness | 提供工具环境，执行模型发出的调用并回传观察结果 |
| [容器中继](../sandbox/relay.py) 与 [宿主机桥接](../scripts/bridge.py) | 容器仅监听回环地址，宿主机通过 Docker 交换请求和回复 |
| [宿主机网关](../scripts/gateway.py) | 访问模型服务、核对工具、记录图片和用量、限制请求 |
| [judge.py](../judge.py) 与 [summarize.py](../summarize.py) | 分开执行裁判与统计，可在部分任务完成时评分 |

容器配置为 `network_mode: none`。真实模型密钥留在宿主机网关，Harbor 使用占位密钥。裁判密钥单独设置。不要把项目根目录、凭据、Docker socket 或完整数据集挂入作答容器。模型服务会收到题干、对话、工具输出和选取的图片，裁判服务会收到题干、参考答案及被评分的提交字段。

## 2. 怎么选题

命令行用左侧三位题号。HF 视频文件名使用第二列的编号。

| 运行题号 | 视频编号 | 要验证的能力 |
|---|---|---|
| 001–005 | L1-01 至 L1-05 | 直接读取可见信息，即使需要慢放或放大 |
| 006–010 | L2-01 至 L2-05 | 关联多个时刻，追踪同一对象或推断状态变化 |
| 011–014 | L3-01 至 L3-04 | P 型，在揭晓前预测结果并解释机制 |
| 015–016 | L3-05 至 L3-06 | M 型，观看完整表演后解释结果及机制 |

若只想了解四种题型各自的表现，可先选 001、006、013、015。以下命令仍是免费模拟。真实作答请按 [README](../README.md) 配置密钥，在作答命令中加 `--live`，再单独运行裁判。

```bash
python prepare.py --download --tasks 001 006 013 015
python run.py --tasks 001 006 013 015
```

每类一题适合排查流程和观察案例。16 题也只适合试跑，比较模型时应同时报告每类题数、未完成题和裁判失败数。

## 3. 提交与计分

下例仅示意 L3 的 JSON 结构，时间、观察和答案均为虚构。L1、L2 可省略 `mechanism`。计数也要写成字符串，如 `"3"`。

```json
{
  "answer": "蓝球",
  "coarse": "预计出现蓝球，因为可见的红球没有进入杯内。",
  "key_moments": [
    {"time_sec": 1.2, "observation": "透明杯底可见蓝球。"},
    {"time_sec": 3.4, "observation": "右手离开杯口时，指缝间仍露出红球。"}
  ],
  "reasoning": "两个时刻的画面支持蓝球仍在杯内、红球随手离开。",
  "mechanism": "右手以投放动作掩饰留球，红球仍夹在指间，杯内保留原先的蓝球。"
}
```

`key_moments` 按时间排序，观察只记直接看到或听到的事实。把对动作意图的推断放在解释中。L3 要在 `mechanism` 里写清关键操作和效果的因果关系。只写在 `reasoning` 里，当前裁判看不到。

| 提交情况 | answer | mechanism | main |
|---|---:|---:|---:|
| L1 或 L2 结果正确 | 1 | 不适用 | 1 |
| L3 结果正确，原理错误、缺失或只描述现象 | 1 | 0 | 0 |
| L3 结果错误，原理被判正确 | 0 | 1 | 0 |
| L3 两项均正确 | 1 | 1 | 1 |

真实裁判使用 [quality.toml 的 pilot 段](../tasks/magic-task-013/tests/quality.toml)，允许同义表达，保留数量、顺序和视角要求。裁判不看视频、关键时刻、完整轨迹或其他解释字段。模拟裁判采用字符串精确匹配，只验证流程。

## 4. 怎么读一条真实轨迹

按以下顺序查看同一次运行中的 `results/013/`。失败的任务可能只有部分文件。

1. 在 `trajectory.json` 中找到工具调用及其对应的观察结果。ATIF 是 Harbor 保存交互步骤的格式，记录可以观察到的操作和返回内容。
2. 打开 `image-evidence.json`，核对读图调用 ID、完成状态、对应观察和后续请求中的图片文件。多次工具调用出现在同一轮时，关联可能不唯一。
3. 对照 `request-*.json` 和 `images/`。图片按内容摘要去重。同一帧若被重新编码，字节不同就可能计为两张。网关不会自动还原精确的帧时间或裁剪坐标，需结合抽帧命令检查。
4. 最后看 `answer.json` 和 `judge/details.json`。将模型找到的画面与它提交的答案对照，区分漏看关键帧、看到了但判断错误、解释没有写进评分字段等情况。

| 汇总字段 | 解释 |
|---|---|
| `requests` | 真实网关已记账的请求次数，包含续跑前的尝试 |
| `tools` / `read_calls` | 本次完成轨迹中的工具调用数和读图调用数 |
| `images` | 本次完成尝试中传给模型的去重图片数 |
| `no_read_image` / `unverified_reads` | 未调用读图，或读图证据无法完整核对，适合抽查 |
| `valid_submission` | 必需评分字段是否均为非空字符串，不代表答对 |
| `model_upper_cny` | 运行目录中模型请求的估算金额，包含未结算预留，不含裁判 |

工具次数和轨迹长度只用于分析。即使提交得分为 1，也不能仅凭分数断定模型确实查看了关键画面。

## 5. 看懂汇总和失败状态

例如同批选择 001 和 013，001 答对，013 猜对结果但原理错误。若两题均评分成功，`summary.json` 的关键字段应如下。

```json
{
  "selected": 2,
  "completed": 2,
  "main": {"n": 2, "mean": 0.5},
  "mechanism_l3": {"n": 1, "mean": 0}
}
```

如果 013 的裁判请求失败，主分暂为 1/1，原理分母为 0、均值为 `null`。报告结果时写明还有一题未评分。

| 现象 | 如何处理 |
|---|---|
| `status.json` 显示 completed，但没有主分 | 检查是否为模拟批次，真实批次还要执行独立裁判 |
| `partial` 或 `stopped` | 检查失败题的 `harbor.log` 和 `failure.json`，排除原因后用原目录续跑 |
| `invalid_submission` | 核对文件是否为合法 JSON、必需字段是否为非空字符串。缺失字段计零分 |
| `judge_error` | 检查裁判地址、凭据、模型和返回格式，再运行裁判并加 `--retry-errors` |
| `request or budget limit reached` | 查看累计请求和预留。续跑保留账本，先核对供应商账单 |
| `Pilot video mismatch` | 检查 `MB_VIDEOS` 和视频版本。将有疑问的文件移到别处后重新下载 |
| `Pilot mismatch` | 检查任务文件是否被修改或发生换行转换。先保存本地修改，再核对固定版本 |

## 6. 复现实验时记录什么

当前试跑固定 `deepseek-flash`，视觉开启，网关关闭模型的 thinking 选项，单次输出上限 8192 tokens，Harness 禁用网页搜索，Harbor 并发为 1、自动重试为 0。每题每次尝试限 1800 秒。网关的 50 次请求限制按题跨尝试累计。详见 [运行参数](../run.py) 和 [费用计算](../scripts/gateway.py)。

建议保留 Git 提交号、镜像 ID、视频版本、模型实际返回名称、裁判模型、题号列表、请求预算和异常记录。镜像中的系统软件包及部分传递依赖没有逐个锁版本，重新构建可能产生不同的镜像。

```bash
git rev-parse HEAD
python --version
harbor --version
docker compose version
docker image inspect magicbench/agent:dsh-0.3.0-rc.4 --format '{{.Id}}'
```

分享结果时优先提供脱敏后的汇总、失败题号和必要日志。不要上传密钥、整个运行目录或未经检查的请求记录。
