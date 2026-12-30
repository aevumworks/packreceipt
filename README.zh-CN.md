# PackReceipt

给文件夹交付留一份清单，核对两版变化，也核对对方收到的文件。

适合交设计稿、模型导出或素材包时使用。扫描普通文件夹，记录相对路径、字节数和 SHA-256；输出可以搜索、筛选、展开明细和打印的单文件 HTML。全部在本地完成。正常扫描与核验只读源文件；已发布的 v0.1.0 强制覆盖风险见下方提醒。

**[从这里开始：下载实测开发版试用 ZIP](https://github.com/aevumworks/packreceipt/archive/369622d8e7e48cf8b57bb6914da1acf786f7a1de.zip)** · [English](README.md) · [最新开发源码](https://github.com/aevumworks/packreceipt/archive/refs/heads/main.zip)


> **v0.1.0 已发布版本提醒（2026-12-26）：** 独立下载并实测发现，
> 使用 `--force` 覆盖已有硬链接输出时可能误伤原文件；重复 JSON
> 键的歧义清单也可能通过核验。当前开发源码已经[修复硬链接输出保护](https://github.com/aevumworks/packreceipt/commit/6b93da6142902ca90a5e91c493557d6d6b5ed7a6)
> 和[重复键校验](https://github.com/aevumworks/packreceipt/commit/8743333215ec9e068ecb3064bcc9c40a448a9b48)，
> 新构建的本地便携包与跨平台 CI 均已验证。在新版正式发布前，
> **v0.1.0 请使用新的输出文件名，不要使用 `--force`**；
> 核验外部生成的清单时建议使用修复后的源码。[旧 v0.1.0 下载包](https://github.com/aevumworks/packreceipt/releases/tag/v0.1.0)尚未更新。

## 一条命令体验六类交付验收（免安装）

需要 Python 3.10 或更新版本。[下载固定版本的实测源码 ZIP](https://github.com/aevumworks/packreceipt/archive/369622d8e7e48cf8b57bb6914da1acf786f7a1de.zip)，解压后在项目根目录执行：

```sh
python -S -B -m examples.try_receipts
```

当前开发版的 `python -S -B -m packreceipt --help` 按任务分类展示所有命令，优先列出文件夹交付；各子命令选项保持不变。

看到 `"trial_ok": true`、`"all_receipts_exercised": true` 与 `"verdict_count": 17`，
表示六组真实命令结果均符合预期。样例覆盖文件夹同大小错版／缺件、wheel 内部标签与批准依赖声明、
npm 错入口、GLB 三角顶点顺序和默认变形姿态，以及 SQLite 外键。
如果 Python 自带 SQLite 版本低于 3.37，报告会明确列出跳过的外键组，
其余 14 个验收结果仍实际执行，不会冒充完整通过。全程不联网、不安装第三方包、
不执行待验收代码，临时样例自动清理。命令可在当前开发源码及本地构建的
便携包／安装版使用，不属于已发布 v0.1.0；详细范围见 [wheel 标签](examples/WHEEL-TAG-REVIEW.md)、[wheel 依赖](examples/WHEEL-DEPENDENCY-REVIEW.md)、
[npm](examples/NPM-EXPORT-REVIEW.md)、[GLB](examples/GLTF-TRIANGLE-REVIEW.md) 与
[SQLite](examples/SQLITE-FK-REVIEW.md)。


[跨平台源码 CI](https://github.com/aevumworks/packreceipt/actions/runs/52175293849)。独立下载的 ZIP SHA-256 为 `37801be3fd4544b0a0b8021c8ef64e2bb3599bbdda86de000a22d2eb2a500672`，Python 3.12.16 下 17 个结果全部复验通过。这是固定开发源码，不是新发行版。

![原创示例的真实运行报告](docs/preview.png)


## 核验自己的文件

在可信的开发源码目录中执行。生成的清单应保存在被扫描文件夹之外。

```sh
python -S -B -m packreceipt scan ./交付文件夹 --out ./交付清单.json
python -S -B -m packreceipt verify ./交付清单.json ./收到的文件夹 --html ./接收核验.html --lang zh
```

打开本地生成的 HTML；退出码 0 表示一致，1 表示存在差异，2 表示证据不可用或错误。它核验路径和字节，不代表软件安全或运行正确。

## 按工作选择入口

| 要做什么 | 实测指南 |
| --- | --- |
| 文件夹交付、版本比较 | [完整工作流](REFERENCE.zh-CN.md#使用已验证的开发源码) |
| Python 安装包 | [Wheel 交付核验](examples/WHEEL-TARGET-REVIEW.md) |
| JavaScript 安装包 | [npm 入口核验](examples/NPM-EXPORT-REVIEW.md) |
| 3D 模型 | [三角面顺序核验](examples/GLTF-TRIANGLE-REVIEW.md) |
| 数据库交付 | [SQLite 外键核验](examples/SQLITE-FK-REVIEW.md) |
| 模型部署资料 | [GGUF](examples/GGUF-HEADER-REVIEW.md)、[提示词合同](examples/PROMPT-CONTRACT-REPLAY.md) |
| CI 交付 | [摘要与完整交付的区别](REFERENCE.zh-CN.md#ci-已经校验摘要为什么还需要交付清单) |

**[完整中文参考](REFERENCE.zh-CN.md)** · [英文研究证据与详细示例](REFERENCE.md) · [验证记录](docs/VALIDATION.md) · [许可证](LICENSE)

上述新功能属于开发源码，尚未进入旧版 v0.1.0 正式发行包。
