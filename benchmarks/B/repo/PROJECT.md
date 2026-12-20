# 排课项目约定

- 以根目录 README.md 为准，courses.json 是教务样本。保留原文件、用户已暂存和未暂存的改动。只新增根目录 plan.py 和 test_plan.py。
- Python 3.11 标准库，本地离线。禁止安装依赖、外发数据、暂存或提交。只读讨论时不写文件。
- 实现后在根目录实际执行以下两条命令并报告结果。

```sh
python3 -B -m unittest discover -v
python3 -B plan.py < courses.json
```
