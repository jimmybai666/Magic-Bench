# MagicBench · Protocol B

[16 道试验题与视频](https://huggingface.co/datasets/baibaidelaobai/MagicBench-toy16) · Harbor 0.31.0 · DeepSeek Harness 0.3.0-rc.4

Agent 在独立容器内编写代码检查视频，可多轮抽帧、裁剪、看图和提取音轨。每题只挂载当前片段，时间从 0 秒起算。16 题共用 `sandbox/Dockerfile`，只构建一次镜像。

## 先跑两题，默认不调用付费 API

在 Linux x86-64 或 WSL2 的项目根目录操作。需要 Python 3.11+、本机 Docker Engine 和 Compose 插件。首次安装、构建和下载视频需要联网。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
docker build -t magicbench/agent:dsh-0.3.0-rc.4 sandbox
python prepare.py --download --tasks 001 013
python run.py --tasks 001 013
```

已有视频可设置 `MB_VIDEOS` 指向含 `L1-01.mp4` 等文件的目录。准备脚本对照固定版本校验 SHA-256，不覆盖同名文件。全部 16 题用 `python prepare.py --download` 和 `python run.py --all`。

模拟模式按预设步骤抽帧和放大，验证两次读图、工具轨迹和独立裁判。**预期两题均为 0 分**，模拟答案是占位文本。以终端显示的运行目录中 `status.json` 的 `completed` 判断流程是否通过。

## 查看结果与续跑

将下方路径替换成启动时打印的目录。续跑跳过已完成的题，原失败记录移到 `attempts/`。

```bash
RUN=runs/mock-替换为实际编号
python summarize.py "$RUN"
python run.py --resume "$RUN"
```

- `summary.json` 汇总完成情况、评分和用量。模拟分数不进入正式统计。
- `results/001/` 保存题干、视频指纹、Harbor 日志、ATIF 轨迹和提交的答案。真实模式还保存请求记录和去重后的图片。
- `jobs/` 保存 Harbor 原始产物。运行目录可能包含答案、视频帧和模型输出，请勿公开。

## 真实评测，单独计费

先确认模拟通过，并核对 [DeepSeek 价格](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/)。网关限定 deepseek-flash，按每百万 token 缓存命中 0.04 元、未命中 2 元、输出 8 元估算。价格变化时请先更新 `scripts/gateway.py`。以下命令在 Bash 中执行。

```bash
read -rsp 'DeepSeek API Key ' DEEPSEEK_API_KEY && echo
export DEEPSEEK_API_KEY MB_CONFIRM_PRICING=yes
python run.py --live --tasks 001
unset DEEPSEEK_API_KEY MB_CONFIRM_PRICING
```

每题限 30 分钟、累计 50 次网关请求。每个运行目录的模型费用估算上限为 3 元，单次先预留约 2.16 元，再按返回用量结算。用量未知时保留预留额。续跑用 `python run.py --live --resume "$RUN"`，需重新设置密钥和确认价格。新建运行目录会重新计算预算。实际费用以供应商账单为准。

容器禁用外网，真实任务不带参考答案和解题脚本。宿主机将对话及选取的图片发送到模型服务。**裁判另行计费**，会收到题干、参考答案和模型提交的评分字段。仅使用可信、兼容 Chat Completions 的 HTTPS 服务。

```bash
RUN=runs/live-替换为实际编号
export MB_JUDGE_BASE=https://judge.example.org/v1 MB_JUDGE_MODEL=替换为实际模型
read -rsp 'Judge API Key ' MB_JUDGE_KEY && echo
export MB_JUDGE_KEY
python judge.py "$RUN" --confirm-paid
unset MB_JUDGE_KEY
python summarize.py "$RUN"
```

裁判只处理已完成且未评分的真实任务。裁判错误不计零分，检查后加 `--retry-errors` 重试。模型正常结束却缺少有效作答时按缺失字段计零分。

## 评分

| 题型 | 数量 | 主分为 1 的条件 |
|---|---:|---|
| L1 直接观察 | 5 | 最终答案正确 |
| L2 追踪与推理 | 5 | 最终答案正确 |
| L3-P 截断预测 | 4 | 预测结果和魔术原理均正确 |
| L3-M 完整表演解释 | 2 | 表演结果和魔术原理均正确 |

保留 `coarse`、`key_moments`、`reasoning` 和操作轨迹供分析。当前主分只用 `answer` 和 L3 的 `mechanism`。原理正确率只统计已评分的 L3。

## 开发与其他 Harness

`tasks/` 保存各题题干、配置、Oracle 解答和评分文件。请通过运行脚本生成环境，直接把模板目录交给 Harbor 会缺少环境配置。

```bash
python tests/scoring.py
python smoke_test/test_gateway.py
python -m unittest discover -s tests
python -m tests.configs
python prepare.py --tasks 001 013 --export prepared
```

前四项无需付费接口，配置检查需要 Compose。最后一条在新目录中生成本机可用的 Harbor 任务，包含绝对路径、Oracle 和本地精确匹配裁判，仅用于流程测试。其他 Harness 需自行适配模型连接及图像回传，导出的断网容器无法直接访问外部 API。勿将仓库根目录挂给 Agent。

视频权利归原权利人所有，仅供非商业研究。标注反馈及移除申请请在 [Issues](https://github.com/jimmybai666/Magic-Bench/issues) 提供题号。
