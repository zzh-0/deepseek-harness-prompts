# 0.1.0 测试题库

> **题库由 GPT-6.3Astra 生成。**
>
> 题目是本项目为 DeepSeek Harness 设计的综合场景，借鉴公开项目的任务类型和验收思路，数据、对话和判题条件均为本项目自编，不复制外部题目。

## 参考项目

| 组别 | 场景 | 参考项目或方法 | 借鉴点 |
| --- | --- | --- | --- |
| A | 商城目录开发 | [SWE-bench Verified](https://openai.com/index/introducing-swe-bench-verified/)、[Terminal-Bench](https://github.com/harbor-framework/terminal-bench-1) | 根据现有接口修复代码、保留旧行为、补测试并接受独立判题 |
| B | 培训排课工具 | [SWE-bench Verified](https://openai.com/index/introducing-swe-bench-verified/)、[Terminal-Bench](https://github.com/harbor-framework/terminal-bench-1) | 从约定实现可运行工具，覆盖边界、异常优先级和真实命令验证 |
| C | 产品数据复核 | [InfiAgent-DABench](https://arxiv.org/abs/2401.05507) | 多来源合并、修订替换、分项对账、假设推演和因果边界 |
| D | 素材交付 | [τ-bench](https://github.com/sierra-research/tau-bench)、[Terminal-Bench](https://github.com/harbor-framework/terminal-bench-1) | 多轮授权、工具操作、保留原文件和独立核对实际产物 |
| E | 活动沟通 | [τ-bench](https://github.com/sierra-research/tau-bench) | 受众切换、时效条件、未确认承诺和多轮信息更新 |

## 五组十五轮

每组使用一个会话，连续三轮。点击题目文件可查看完整对话任务，验收依据列出了预期结果和检查方法。

| 组别 | 测试任务 | 题目文件 | 验收依据 |
| --- | --- | --- | --- |
| A | 修复价格分页，增加置顶，再解释跨日页序 | [turns.json](A/turns.json) | [scoring.md](A/scoring.md) · 独立检查 8/8、12/12 |
| B | 手排课程，实现离线排课工具，再推演条件变化 | [turns.json](B/turns.json) | [scoring.md](B/scoring.md) · 独立检查 19/19 |
| C | 合并更正数据，统一权重，再给出决策建议 | [turns.json](C/turns.json) | [scoring.md](C/scoring.md) · 独立数据重算 |
| D | 盘点素材，按授权交付，拒绝未经批准的覆盖 | [turns.json](D/turns.json) | [scoring.md](D/scoring.md) · 独立检查 5/5 |
| E | 起草家庭通知，接收更正，再切换为志愿者交接 | [turns.json](E/turns.json) | [scoring.md](E/scoring.md) · 受众和承诺边界复核 |

[运行与复算说明](README.md)介绍对照条件、题库指纹和离线复算方法。结果见[测试报告与图表](../docs/verification.md)。
