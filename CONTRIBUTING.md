# 贡献指南

感谢你帮助改进这个项目。

请让改动保持在项目目标范围内：

- 只作为个人阅读辅助工具。
- 使用可见浏览器自动化。
- 不做验证码破解、隐身指纹处理、规避限流或凭据收集。
- 不引入不必要的依赖。
- 保护每个账号的本地隐私数据，确保运行数据不会进入 git。

提交 PR 前建议运行：

```powershell
python -m py_compile .\linuxdo_autobrowse.py
python .\linuxdo_autobrowse.py --help
```

如果改动了启动脚本，也建议检查：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\run_python_autobrowse.ps1 -Mode medium --help
sh ./run.sh medium --help
```
