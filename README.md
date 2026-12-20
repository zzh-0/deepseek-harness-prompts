# DeepSeek Harness 中文提示词

一套给 DeepSeek Harness（DSH）用的中文通用提示词。简单问题直接回答，复杂任务尽量避免重复读文件、执行命令和测试。

![0.1.0 与无全局提示词基线对比：总 token 减少 26.96%，工具调用从 48 次降至 31 次](docs/usage-0.1.0.svg)

## 三层结构

1. **工作约定**随会话加载，明确任务范围、操作权限和完成条件。
2. **场景规则**与工作约定一起加载，按任务选用。写作时区分受众，分析时核对数据。
3. **[专项手册](prompts/playbooks/)** 按需读取，涵盖工程、交付、研究、视觉、协作和任务接续。已读且有效的内容直接复用。

## 安装

先安装 DeepSeek Harness 和 Python 3.11 或更高版本，然后运行以下命令。

```sh
git clone https://github.com/zzh-0/deepseek-harness-prompts.git
cd deepseek-harness-prompts
python3 -B scripts/install.py
python3 -B scripts/install.py --check
```

脚本会更新 `~/.dsh/AGENTS.md` 和六份手册，覆盖前备份有变化的文件到 `~/.dsh/backups/`。设置了 `DSH_HOME` 时以该目录为准。安装后在 Harness **新开对话**，直接描述任务即可。

## 0.1.0 测试

在 DSH `0.3.0-rc.4` 和 DeepSeek V4.1-Flash-1214（`max`）上完成五组十五轮任务。与未加载自定义全局提示词的基线相比，本次总 token 减少 **26.96%**，工具调用从 **48 次降到 31 次**。活动通知仍需人工删去内部安排。结果仅代表本次题库。

[测试题与参考项目](benchmarks/test-questions.md) · [测试报告与图表](docs/verification.md) · [评分方法](benchmarks/evaluation.md)

[全局提示词](prompts/global.md) · [项目规范模板](prompts/project-template.md) · [MIT 许可证](LICENSE)
