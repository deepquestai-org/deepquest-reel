# Reproducible reports / 反馈方式

Start with `python3 -B verify.py`. Include OS, Python version, redacted command, expected vs actual result and the smallest synthetic example. A useful editing report includes frame timestamps. Do not share customer assets. For security issues see SECURITY.md.

建议优先反馈：分镜时间不准、素材顺序变化、授权说明不清、重复扣分风险。请附可复现步骤、匿名时间点和期望行为。不要贴账号、订单、设备码或原片。候选阶段先通过 Issues 讨论改动范围。

For code changes, use a fresh checkout. Run `python3 -B verify.py --refresh` after reviewing the changes to tracked source files, then `python3 -B verify.py`. New files require a manifest entry reviewed by maintainers. Do not include generated projects or credentials. Contributions are under the repository's Apache-2.0 license.
