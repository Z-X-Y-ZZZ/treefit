# Treefit：发布前检查 Git 文件名的跨平台兼容性

Linux 上能提交两个目录 `Docs` 和 `docs`，但在大小写不敏感的文件系统
上往往无法保留两个独立目录。Treefit 直接检查 Git 提交，不需要检出文件，
因此也能在 Windows 或 macOS 上发现本机无法表示的路径。

## 一分钟体验

需要 Python 3.10+ 和 Git 2.30+。解压源码后运行：

```sh
python examples/demo.py
```

示例在临时裸仓库里构造两棵真实 Git 树。原树包含大小写冲突、Windows 保留名、
以及 Unicode 组合方式不同的同名文件，共 3 个问题。修复树通过。不会影响你的仓库。

## 在真实项目运行

```sh
python -m pip install .
treefit --repo . --rev HEAD --format json
```

发布时建议将 `HEAD` 换成实际发出的标签或提交。退出码为 **0**（通过）、
**1**（发现问题）、**2**（无法检查）。只读已提交路径，不检查未提交的改动、
符号链接的目标或子模块内容。它给出保守提示，不是某个文件系统的精确模拟，
也不会自动改名。详见[规则与 JSON 字段](contract.md)。

## RC：锁定 PR 的提交

```sh
treefit --repo "$BARE_REPO" --rev refs/treefit/pr-head --expect-commit "$PR_HEAD_SHA"
```

传入 PR 事件的**完整** head SHA；如果后来有人推送新提交，检查拒绝继续。
错误 2 会指出缺对象、错误 SHA 或 SHA 不符，JSON 模式错误只写 stderr。
[CI 示例](ci.md)不需要 token 权限，也不检出 PR；[实测](verification.md)覆盖实际
公开 PR 及 5,668、50,400 项的树。PR head 无问题不代表合并树无问题；发布
门禁要扫描实际打包的提交。未验证 Windows/macOS 实际检出或
公开 PR 示例在 GitHub 托管环境中的运行。

## RC2：补充 Windows 控制台保留名

会拦截 `CONIN$`、`CONOUT$`（含大小写变化、扩展名和子目录），
不会因为相似前缀拦截 `CONIN$-notes.txt`。检查报告标注
`portable-v2`，JSON 字段和退出码不变。可运行
`python examples/demo-console.py` 查看对照；只操作临时裸 Git 对象，
没有真实 Windows NTFS、macOS APFS 检出或 GitHub Actions 实跑。
