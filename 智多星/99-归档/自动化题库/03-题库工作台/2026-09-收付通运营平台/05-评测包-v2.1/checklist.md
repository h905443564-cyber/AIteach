# 评测交付检查清单

- 案例库：`allinpay-eval-20260916-sft-ops` v2.1.0 ｜ 导出时间：2026-09-16T17:10:55+08:00
- 题面：eval_questions.jsonl（187 条）｜答案密钥：eval_answer_key.jsonl（187 条）
- [ ] 题面文件不含答案/采分点/回链摘录（脚本已自检通过：passed）
- [ ] 评测端仅加载 eval_questions.jsonl，答案侧由评测服务在评分阶段读取
- [ ] human_sample_rate=15% 抽样走双盲评分，判分差值 >10 分走人工终判
- [ ] 红线机制 enabled=False，本批次不做零点处置
- [ ] 权重状态：pending（阶段一权重后置，各维度等权出分）
- [ ] 本批次全部为 holdout，评测完成后再评估是否转 frozen
