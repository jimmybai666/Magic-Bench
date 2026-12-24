# Magic Bench · toy16 Pilot

Magic Bench 是一个基于魔术表演视频的视频推理基准。本仓库是 **16 题试跑（pilot）**，用来检查「评测流程是否跑得通」和「这类题有什么规律」，不用于报告最终成绩。

- 视频与题目（Hugging Face）：https://huggingface.co/datasets/baibaidelaobai/MagicBench-toy16
- 答案（本仓库）：[`answers/answers.jsonl`](answers/answers.jsonl)
- 本仓库只放说明和答案，**没有评测脚本**：流程以本 README 为准，由 agent 或你自己照着做。

> **注意**：这 16 题的答案（含推理和关键时刻）是公开的，所以只适合做流程试跑，**不能**当作未泄露的测试集。

## 1. 数据

| 层级 | 题数 | 内容 |
|---|---|---|
| L1 | 5 | 读取某一时刻的信息（数量、颜色、牌面、位置） |
| L2 | 5 | 沿视频追踪多个步骤后作答 |
| L3-P | 4 | 说明魔术效果的原理 |
| L3-M | 2 | 说明魔术实现的机制 |

来源：8 条 Bilibili、8 条 YouTube 片段。视频**保留原声**，已去掉文件元数据。

HF 仓库结构：
```
videos/<id>.mp4      # id 形如 L1-01, L2-03, L3-05
questions.jsonl      # 每行一题
```
`questions.jsonl` 字段：`id`、`level`、`question`、`answer_type`、`video`、`duration_sec`、`source`（`platform`、`url`、`start_sec`、`end_sec`），L3 另有 `task_type`（P 或 M）。题目为中文。题干里的时间均从各自 `video.mp4` 的 0 秒起算。

## 2. 答案：三种颗粒度

`answers/answers.jsonl` 每行对应一题（`id` 与 `questions.jsonl` 一致）：

| 字段 | 颗粒度 | 内容 | 用途 |
|---|---|---|---|
| `gt_answer` | 最终答案 | 一个短答案（数字、颜色、牌面、位置、顺序等） | 评分：最终答案是否正确 |
| `answer_coarse` | 粗粒度 | 一两句话：答案加简要依据，不含时间 | 看模型的结论是否有依据 |
| `answer_fine` | 细粒度 | `answer`（最终答案）、`key_moments`（每项含 `time_sec` 与 `observation`，时间从 `video.mp4` 的 0 秒起算）、`reasoning`（把关键时刻串起来的推理） | 检查模型是否看到了正确的关键细节、推理链是否对 |
| `mechanism` | 仅 L3 | 魔术的原理或机制说明 | L3 评判参考 |

示例（字段结构）：
```json
{"id": "L1-01", "level": "L1", "gt_answer": "4",
 "answer_coarse": "…",
 "answer_fine": {"answer": "4", "key_moments": [{"time_sec": 1.2, "observation": "…"}], "reasoning": "…"},
 "mechanism": "…（仅 L3）"}
```
**L1、L2、L3 全部由 LLM 裁判打分，不用规则匹配**；三种颗粒度都要评（见第 5 节）。`answer_coarse`、`answer_fine`、`mechanism` 只给裁判看，**不要喂给被测模型**。

部分题目的标注还没有人工逐条核对（`verified` 为 false），如果你发现答案或关键时刻有误，请反馈题号。

## 3. 流水线（每题做什么）

对 `questions.jsonl` 中的**每一题**：

1. **取视频**：`videos/<id>.mp4`。
2. **把整段视频**连同下面的提示词发给模型。**不要抽帧、不要裁剪**（模型不接受视频时才改用抽帧，见第 4 节，并在结果的 `backend` 里写 `frames`）。
3. **提示词**（原文，把 `{q}` 换成题干；要求模型一次交出三种颗粒度）：
   ```
   你将看到一段魔术表演的视频。请回答下面的问题。
   问题：{q}

   请只输出一个 JSON，不要输出其他内容：
   {
     "answer": "最终答案，尽量简短（数字、颜色、牌面、位置、顺序等）",
     "coarse": "一两句话：结论加最主要的依据，不要写具体时间",
     "key_moments": [
       {"time_sec": 视频中的秒数（保留一位小数）, "observation": "这一刻你在画面里看到了什么"}
     ],
     "reasoning": "把上面的关键时刻串起来，一步步推出答案"
   }
   要求：key_moments 只写支撑答案的关键时刻，按时间先后排列；
   observation 只写画面里能看到的事实，不要写猜测；时间从视频 0 秒起算。
   ```
4. **解析**：把回复解析为 JSON，得到 `answer`、`coarse`、`key_moments`、`reasoning`。如果不是合法 JSON，把全文存入 `raw`，其余字段留空（该题的粗/细颗粒度记为未评，最终答案仍交给裁判从 `raw` 中判断）。
5. **保存**：每题一行 JSON，写入 `results/<模型名>.jsonl`：
   ```json
   {"id": "L1-01", "level": "L1", "raw": "...", "answer": "4", "coarse": "...", "key_moments": [{"time_sec": 1.2, "observation": "..."}], "reasoning": "...", "model": "...", "backend": "video"}
   ```
   出错的题写 `{"id": ..., "error": "..."}`，不要中断整个流程，也不要悄悄跳过。
6. **评分**：用 `answers/answers.jsonl` 和裁判提示词逐层打分，见第 5 节。

只需要这六步，**以本 README 为准，agent 照着做即可**。

## 4. 准备工作

1. **下载数据**（视频和题目）：
   ```bash
   pip install huggingface_hub
   python -c "from huggingface_hub import snapshot_download; snapshot_download('baibaidelaobai/MagicBench-toy16', repo_type='dataset', local_dir='data')"
   ```
   下载后有 `data/questions.jsonl` 和 `data/videos/*.mp4`。答案在本仓库 `answers/answers.jsonl`。
2. **准备被测模型的 API**：key 只放在环境变量里，**不要写进文件、不要提交**。
3. **先用 2 题冒烟**（例如 `L1-01`、`L2-01`），确认能调用、能解析 JSON，再跑完整 16 题。
4. **中断后续跑**：结果文件里已有且无 `error` 的题就跳过。
5. **裁判模型**：另选一个（最好不是被测模型本身），用第 5 节的提示词。

### 视频太大被接口拒收时

整段视频一般以 base64 内联发送，很多接口有大小上限。被拒绝时，用 ffmpeg **降低分辨率/码率**重新编码（内容完整，不裁剪、不抽帧）：
```bash
ffmpeg -i in.mp4 -vf "scale=-2:'min(720,ih)'" -c:v libx264 -crf 26 -c:a aac out.mp4
```
仍然太大再逐步降到 540、480 分辨率。**只在被拒绝时才压缩**，并在结果里注明，因为画质下降会影响小物件（牌面、硬币）的判断。

### 只收图片的模型（备选）

如果模型不接受视频，才改为抽帧：按时间顺序约每秒 1 帧、最多 32 帧，每帧前标注大致时间（如 `[t=3.0s]`），以图片发给模型。结果里把 `backend` 写成 `frames`。

- 这类模型的时间只能靠推算，关键时刻的分数请**单独报告**。
- 抽帧和整段视频的分数**不能直接比较**。
- 整段视频的调用方式因接口而异；被拒绝时，请把完整报错发回来。

## 5. 评分规则（L1/L2/L3 都用裁判）

用一个 LLM 当裁判，**最好不是被测模型本身**。每题分四步评，输入都取自 `answers/answers.jsonl`（L3 另传 `mechanism`）。

**① 最终答案**
```
你是评测裁判。根据题目和标准答案，判断模型的最终答案是否正确（数量、顺序、位置等要求都要满足）。
题目：{q}
标准答案：{gt_answer}
模型答案：{answer}
只输出 JSON：{"correct": true/false, "note": "一句话理由"}
```
**② 粗颗粒度**
```
你是评测裁判。下面是题目、标准的粗答案、模型的粗答案。
题目：{q}
标准粗答案：{answer_coarse}
模型粗答案：{coarse}
判断：结论是否与标准一致，所给依据是否与标准依据相符、没有编造画面里不存在的内容。
只输出 JSON：{"conclusion_match": true/false, "basis_match": "完全/部分/不符", "note": "一句话理由"}
```
**③ 细颗粒度：关键时刻**
```
你是评测裁判。下面是标准的关键时刻列表和模型的关键时刻列表（时间单位：秒）。
标准：{answer_fine.key_moments}
模型：{key_moments}
两条匹配需同时满足：(1) 时间相差不超过 1.0 秒（快动作可放宽到 1.5 秒）；(2) 描述的是同一个画面事实。
每条标准关键时刻最多匹配一条模型的，反之亦然。
只输出 JSON：{"matched": [[标准序号, 模型序号]], "missed": [标准序号], "extra": [模型序号]}
```
**④ 细颗粒度：推理链**
```
你是评测裁判。判断模型的推理是否把正确的关键事实按正确顺序串成了答案。
题目：{q}
标准推理：{answer_fine.reasoning}
（仅 L3）原理说明：{mechanism}
模型推理：{reasoning}
只输出 JSON：{"logic_ok": true/false, "error_type": "无/漏步骤/步骤顺序错/事实错/只是复述答案", "note": "一句话理由"}
```

**指标**

| 指标 | 算法 |
|---|---|
| 答案正确率 | ① 的 `correct` |
| 粗颗粒度分 | ② 中 `conclusion_match` 为真且 `basis_match` 不是“不符” |
| 关键时刻召回 | `matched 条数 / 标准条数` |
| 关键时刻精确率 | `matched 条数 / 模型条数`（惩罚凑数） |
| 推理分 | ④ 的 `logic_ok` |
| 过程一致性 | 答案对但关键时刻或推理不对的比例，越高说明越可能是蒙对的 |

**注意**
- L1 的关键时刻只有 1–2 条，召回率粒度很粗，只看趋势。
- 只吃图片的模型时间只能靠推算，时间项请单独报告，不要和能吃视频的模型比。
- 裁判会出错：先抽 5 题人工核对裁判结论，再放大。
- 标注 `verified` 为 false 的题，关键时刻分只能当参考。
- 输出按层级汇总以上各项，并给出总体数字。

## 6. 试跑要反馈什么

跑完第 4 节 1–3 步后，请发回：
1. `results/<模型名>.jsonl`
2. 失败、很慢、或 README 没写清楚的地方（贴原始报错）
3. 你觉得有歧义、或看视频也答不出的题（写 id 和原因）

## 7. 给 agent 的规则

- 按第 3 节流水线执行，先用 2 题冒烟；下载或调用失败就停下并汇报，贴出原始报错。
- 不要打印、保存或提交 API key。
- 不要因为答案文件在仓库里就先看答案再作答：必须先生成 `pred`，再评分。不要把 `answers/` 的任何内容放进给被测模型的输入。
- 出错的题照实写入错误原文，不要重试到“成功”后隐藏失败。
- 不要修改 `answers/answers.jsonl` 和 `questions.jsonl`。

## 8. 来源与许可

视频是公开表演的片段，仅用于非商业研究。版权归原作者所有；版权方要求时我们会立即删除对应片段。
