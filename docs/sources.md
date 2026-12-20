# 为什么这样写

技术资料核对日期为 2026-12-18。模型按 1214 发布说明，加载和重复提醒按 DSH `0.3.0-rc.4` 版本。下列规则由本项目归纳，适用范围以项目自身约定为准。

## 三层提示词如何工作

[全局入口](../prompts/global.md)包含日常工作约定、按场景选择的规则和[六份手册](../prompts/playbooks/)的索引。前两层随会话加载。模型根据具体任务读取需要的手册，后续能沿用时不再读取。

手册是普通 Markdown 文件。安装脚本将模板中的 `~/.dsh/` 替换为实际安装目录，方便 Harness 直接打开。安装路径可能包含用户名，分享提示词时建议使用仓库模板。[测试报告](verification.md)记录了手册的实际读取情况。

## DeepSeek 与 Harness

| 依据 | 能确认的行为 | 对提示词的影响 |
| --- | --- | --- |
| [1214 发布说明](https://api-docs.deepseek.com/zh-cn/news/news261214/)和[更新日志](https://api-docs.deepseek.com/zh-cn/updates/) | 1214 是 V4.1 Flash 的模型更新。官方 API 沿用 `deepseek-flash`。并行工具调用缩短等待，官方比较中总输出长度相近 | 只合并独立、必要的查询。串行执行有前后依赖的步骤。不同模型或框架的榜单成绩无法预测一个仓库的开销 |
| [指令插件](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.3.0-rc.3/packages/context/agent-instructions/README.zh.md) | 默认先读 `$DSH_HOME/AGENTS.md` 与 `$DSH_AGENTS_HOME/AGENTS.md`，再从项目根读到工作目录。两条指令链各有 65,536 字节预算。仅在 shell 切目录不会触发嵌套规则发现 | 保持全局规则稳定。项目内只写特有事实。进入子模块时确认局部规则，已有规则不重读。普通模板保存在其他文件名下 |
| [重复调用提醒](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.3.0-rc.3/packages/guard/repeat-tool-reminder/README.zh.md)和[默认配置](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.3.0-rc.3/packages/bundle/base/cordis.patch.yml) | 同一代理连续使用同一工具且规范化参数相同，默认在第 3、5、8 次提醒。提醒不会强制停止 | 在发起下一次调用前，按目标、相关输入和已有结果判断能否复用。超时先查看原任务，避免重复启动 |
| [社区案例 #12913](https://github.com/deepseek-ai/deepseek-harness/discussions/12913) | 有用户报告通过检查后更换参数重复测试、重复发结论 | 明确完成后只交付一次。个案用于设计检查场景，不能代表 1214 的发生频率 |
| [上下文缓存](https://api-docs.deepseek.com/zh-cn/guides/kv_cache/)和[上下文压缩](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.3.0-rc.3/packages/compaction/compaction-basic/README.zh.md) | 缓存依赖完整前缀单元匹配，命中没有保证。生成压缩摘要可能需要额外模型请求 | 不把进度、日志和易变信息写入常驻规则。长任务保留简短证据，在压缩后接续。无需定时手动压缩 |

## 借鉴的开源实践

- [demouo 的 Harness 模式对照](https://github.com/demouo/deepseek-harness-prompts)展示了 Simple 的精简指令和 PTC 的批量操作。[Rbeyrolles 的提示词清单](https://github.com/Rbeyrolles/DeepSeek-Harness-Prompt/blob/main/Prompt_CN.md)梳理了工作区规则、工具说明和技能的来源。结合 [0.3.0-rc.3 系统提示词组装](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.3.0-rc.3/packages/core/system-prompt/README.zh.md)和[工具机制](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.3.0-rc.3/packages/core/tools/README.zh.md)，本项目沿用原生工具协议。必要且独立的读取在同一轮发出，依赖修改结果的测试在编辑成功后执行。不切换模式或重复粘贴工具定义。

- [Harness 自身的项目约定](https://github.com/deepseek-ai/deepseek-harness/blob/master/AGENTS.md)给出了按目录和职责查找资料的示例。项目模板沿用这种组织方式，具体路径、包管理器和门禁从目标仓库提取。
- [Codex 基础提示词](https://github.com/openai/codex/blob/main/codex-rs/protocol/src/prompts/base_instructions/default.md)从改动附近开始验证。[续做说明](https://github.com/openai/codex/blob/main/codex-rs/ext/goal/templates/goals/continuation.md)区分有效进展、等待和停滞。这里将两者合并，原进程仍在运行时，沿用其标识等待结果。
- [Gemini CLI 的编码提示词](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/prompts/snippets.ts)强调遵守现有架构和编码风格。这里保留具体输入、调用链和可观察行为，已有可靠复现证据时可以直接使用。

Harness 采用 [MIT](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.3.0-rc.3/LICENSE)，[Codex](https://github.com/openai/codex/blob/main/LICENSE) 和 [Gemini CLI](https://github.com/google-gemini/gemini-cli/blob/main/LICENSE) 采用 Apache-2.0。借鉴工作方法并用中文自行编写，无需添加插件、复制实现或跟随上游命令变化。指向主分支的参考文件可能随上游更新。
