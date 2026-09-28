# 05-工具脚本 · 校验 / 合并 / 导出

纯 Python 标准库实现，无需安装第三方依赖。

> 本目录是 Skill `allinpay-question-bank`（`C:\Users\63261\.codebuddy\skills\allinpay-question-bank\scripts\`）内脚本的**工作区副本**。
> 修改脚本时请同步两处，以 Skill 内为源。

## check_case_lib.py

校验案例库并输出结构与分布统计。

```bash
python 05-工具脚本/check_case_lib.py <案例库.json> [--stats] [--json] [--strict]
```

| 参数 | 说明 |
|---|---|
| `--stats` | 额外输出分布统计（分级/类型/难度/维度/基准集） |
| `--json` | 以 JSON 输出结果（便于流水线消费） |
| `--strict` | 告警也视为失败（退出码 1） |

覆盖的机审规则：

| 规则 | 内容 |
|---|---|
| M1 | 回链完整性（`source` / `answer_source` 字段齐全） |
| M3 | 题面自包含（检出「根据资料/如上/上述/上文」等依赖词） |
| M4 | 题面相似查重（字符 3-gram 相似度 > 0.85 告警） |
| M6 | 覆盖检查（core 知识 100% 出题、advanced 占比 15–25%） |
| M9 | 采分点合规（rubric 合计 = 100、2–5 条、须有必答点） |
| M10 | 维度归属完备（v2：`dimension_l1/l2` 在体系内） |

退出码：`0` 通过；`1` 存在错误（或 `--strict` 下有告警）。

## merge_case_lib.py

把「基线案例库 + 若干知识/题目分片」合并为新版本案例库，并在写出前强校验「老条目零改动」。

```bash
python 05-工具脚本/merge_case_lib.py --base <基线.json> --out <输出.json> --version 2.1.0 \
    [--knowledge-shard <分片.json> ...] [--question-shard <分片.json> ...] \
    [--note-append <追加到 meta.note 的文本>]
```

| 参数 | 说明 |
|---|---|
| `--base` | 基线案例库 JSON（其 `knowledge[]` / `questions[]` 将被深拷贝进输出） |
| `--out` | 输出案例库 JSON 路径 |
| `--version` | 新版本号，写入 `meta.version`，并作为新增题 `version_introduced` 的期望值 |
| `--knowledge-shard` | 知识分片（可多次），取其中的 `knowledge[]` |
| `--question-shard` | 题目分片（可多次），取其中的 `questions[]` |
| `--note-append` | 追加到 `meta.note` 末尾的说明文本 |

合并后自动执行三类强校验，任一失败即以退出码 1 中止且**不产出半成品文件**：

| 校验 | 内容 |
|---|---|
| ID 唯一 | 全库 `knowledge_id` / `question_id` 不得重复 |
| 编号连续 | `K-001` 起、`Q-001` 起均无缺号、无越界 |
| 老条目零改动 | 基线条目与输出中同 ID 条目**逐字段深比较**必须完全一致；老题 `version_introduced` 保持 `2.0.0`、新增题等于 `--version` |

> 设计意图：把「老题不删不改」从人工约定变成机器可验证的约束，避免手工拼接 187 题时误伤基线数据。

## export_eval_pack.py

导出评测包，**题面与答案物理分离**（防答案泄漏）。

```bash
python 05-工具脚本/export_eval_pack.py <案例库.json> --out <输出目录> [--with-meta] [--by-set]
```

| 参数 | 说明 |
|---|---|
| `--out` | 输出目录，默认 `./eval-pack` |
| `--with-meta` | 题面文件额外带 `dimension_l1/l2`、`difficulty`（不含答案） |
| `--by-set` | 按 `set_membership` 再拆分 frozen / holdout / dev |

产出：

| 文件 | 字段 |
|---|---|
| `eval_questions.jsonl` | `question_id / question / context`（+ 可选维度难度） |
| `eval_answer_key.jsonl` | `question_id / standard_answer / rubric / answer_source` |
