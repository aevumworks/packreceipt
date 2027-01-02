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

## 先体验，不用你的文件（当前开发源码）

先[下载当前开发源码 ZIP](https://github.com/aevumworks/packreceipt/archive/refs/heads/main.zip)，解压到干净目录，在解压后的项目根目录打开终端并执行 `python -S -B -m packreceipt demo`。真实命令会核验三种虚构
交付：完整（0）、同字节长度的错误版本（1）、错误版本且缺少素材（1）。
查看 `"demo_ok": true`；发送方保持原样，只使用并清理自建的临时文件。
新构建的开发版便携包也可运行 `demo`，已发布的 v0.1.0 不含此命令。

## 使用已验证的开发源码

需要 **Python 3.10 或更新版本**，无需第三方 Python 包、账号或服务。在解压后的可信源码目录中运行；下面的路径是示例，请替换为实际文件夹和文件名，含空格路径要加引号。命令里的 `python` 也可以换成系统提供的 `py` 或 `python3`。`-S -B` 避免 site 初始化与生成字节码缓存，但不是沙箱。

发送方先生成清单，输出必须放在被扫描文件夹以外：

```sh
python -S -B -m packreceipt scan ./交付文件夹 --out ./交付清单.json
```

把原清单和交付包通过可信渠道交给接收方。接收方重新读取收到的文件：

```sh
python -S -B -m packreceipt verify ./交付清单.json ./收到的文件夹 --html ./接收核验.html --lang zh
```

双击打开 `接收核验.html`。完整的本机核验需要 Python；阅读已生成的报告只需浏览器。开发版另有[免安装本地浏览器核验预览](examples/BROWSER-FOLDER-REVIEW.md)，仅验证浏览器文件夹选择器实际交付的路径与字节，不代表完整文件系统核验。

## CI 已经校验摘要，为什么还需要交付清单？

2026 年 12 月 25 日，[真实 GitHub Actions 实验](https://github.com/aevumworks/packreceipt/actions/runs/51695842193)使用三个虚构交付文件：`report.html`、`assets/theme.css` 和 `.report-index`。三个传输方案全部通过原生 SHA-256 校验，但只有一个完整符合原定交付：

| 上传选择 | 实际上传文件数 | PackReceipt 验收 |
| --- | ---: | --- |
| 默认排除隐藏文件 | 2 | 退出码 1：缺失一个 |
| 完整的测试目录 | 3 | 退出码 0：完全一致 |
| 从上一级目录上传完整文件 | 3 | 退出码 1：三个相对路径改变 |

原生摘要验证的是实际上传的数据；交付清单还验证原定的相对路径和字节。先独立确认必须交付的文件，再扫描专用交付目录，把清单单独传输，最后用它验证接收目录。[可复现实验](https://github.com/aevumworks/packreceipt/blob/e47a7700206426cd035556b0852348aa8823cbe0/.github/workflows/artifact-handoff.yml)只上传虚构文件，不要对整个工作区启用隐藏文件上传。这是预期的文件筛选行为，不是 GitHub 摘要校验漏洞。

## 两次交付之间改了什么

```sh
python -S -B -m packreceipt scan ./交付-v1 --out ./v1.json
python -S -B -m packreceipt scan ./交付-v2 --out ./v2.json --label "展览视觉 第二版"
python -S -B -m packreceipt compare ./v1.json ./v2.json --html ./版本变化.html --json ./版本变化.json --lang zh
```

报告默认显示有变化的文件，可以按状态筛选、搜索前后路径并展开完整哈希。报告自带所需脚本和样式，无外部字体、图片或网络请求。

| 结果 | 含义 |
| --- | --- |
| 内容修改 | 同一相对路径的 SHA-256 或字节数改变 |
| 同内容移位 | 未匹配路径中，唯一一对 SHA-256 与大小一致的旧/新文件；属于配对候选，不能证明实际发生了改名 |
| 新增、移除 | 没有匹配到的路径；重复内容有多种配对时，不猜测对应关系 |
| 相同 | 相对路径、大小与 SHA-256 均相同 |

优先按原路径匹配。接收核验中，即使内容相同，路径变化也会判为不一致。

命令返回码：`0` 表示扫描完成或比较一致；`1` 表示比较完成并发现变化（报告已生成）；`2` 表示输入或读写出错。版本迭代时返回 `1` 可以是正常结果。脚本接入时不要把 `2` 当作通过。

默认拒绝覆盖已有输出。**已发布的 v0.1.0 请使用新输出文件名，不要使用 `--force`。** 当前修复后的开发源码在确认已有输出为单链接普通文件时才允许强制覆盖；这不是对恶意并发修改的安全保证。输出的父目录应先存在，HTML 与 JSON 路径必须不同，也不能替换输入清单。

## 从源码运行与体验示例

上述源码命令无需全局安装。此前实际下载的[固定源码 ZIP](https://github.com/aevumworks/packreceipt/archive/bdf1161c17e9ffe0c4a6d83415733111b631c351.zip)（提交 `bdf1161`，351,183 字节）SHA-256 为 `84fd2105ca4f002f9dfb3dece2696bda6bab1db6dee370e1337708edd95a9efc`。本地重跑了体验命令与 28 项核心测试（含硬链接输出和重复 JSON 键的拒绝测试），全部通过；以含空格的中文目录名进行虚构交付，完整件返回 0、同字节大小错误版本返回 1，均生成中文 HTML 报告。该源码的[三组 CI](https://github.com/aevumworks/packreceipt/actions/runs/52083113545)已通过；并未发布新的便携二进制。

当前源码新增 `compare` / `verify` 的 `--changes-only` 参数，适合文件数量
很多但修改较少的交付。它只省略 HTML 中相同的文件，并明确显示省略数量；
汇总统计、退出码、核验逻辑和可选 JSON 的完整明细保持不变。
实际合成 20,000 文件清单的对照中，完整 HTML 为 16,952,173 字节，
仅变化版为 13,875 字节，仍保留三个变化条目。已发布的 v0.1.0 不变。

```sh
python examples/create_demo.py examples/demo
```

输出目录不能事先存在。示例由本项目原创的 SVG 海报、符号、文案和说明组成，属于人工设定问题的测试对象。打开 `examples/demo/` 中的报告：

- `comparison.html`：两版之间，2 项修改、1 项同内容移位、1 项新增、1 项移除、3 项相同。
- `verification-failed.html`：模拟收到旧海报、缺说明、夹带临时文件，分别被识别为修改、移除和新增。
- `verification-passed.html`：示例包修正后，7 个文件全部一致。

Release 的 `.zip` 同时含可直接打开的示例、源代码、测试和 `.pyz`。
建议将可信的发行包解压到新目录：

```sh
python -m zipfile -e packreceipt-0.1.0.zip packreceipt-extracted
```

在 Linux x86_64 / CPython 3.12.16 上实际下载 v0.1.0，Python 解压完整保留
53 个文件路径。同一归档用本机 Debian Info-ZIP UnZip 6.00（`C.UTF-8`）解压时，
28 个非 ASCII 路径全部发生名称变化。原 ZIP 已设置 UTF-8 文件名标志，
这只是特定解压工具版本的实测结果，并非所有 `unzip` 都会如此。
Python 解压后，修正示例的 7 个文件全部通过发行版清单核验；未修正示例仍准确报告
1 项修改、1 项缺失、1 项新增。发行包自带 20 项测试均在 Linux 通过，
三个下载文件的哈希也与 GitHub 发行元数据一致。原发行包未修改。

当前源码也会在写入清单前拒绝无法无损编码为 UTF-8 的路径或标签，
并在打开任何报告输出文件前完成所有请求输出的编码。对实际解压异常的示例，
scan 和 verify 均返回 2，不创建空结果；即使指定 `--force` 也保留已有结果。
不改名、不修复源文件，也不承诺发生 I/O 错误时的原子写入。

## 可选：交付前检查跨平台文件名歧义

当前源码支持清单只读检查，已发布的 v0.1.0 zipapp 不包含此命令：

```sh
python -m packreceipt portability ./delivery-receipt.json
```

按 Unicode 规范等价及大小写折叠规则逐级比较路径。例如
`Art/cover.svg` 与 `art/logo.svg` 完整路径不同，但父目录可能发生合并。
还能发现文件名与目录名的潜在冲突。0 表示该规则下未发现歧义，
1 表示至少一组需人工复核，2 表示输入无效。JSON 包含原始相对路径，
分享前注意隐私。

独立 Linux 合成九文件测试中，原有字节验收通过，而新检查发现四组
潜在歧义；只检查完整文件路径会漏掉两组父路径冲突。这不是 Windows
或 macOS 文件系统的精确模拟，也不是实际数据丢失证明。没有改名、
写入目标系统或改变原来严格区分大小写的验收逻辑。

## 归档前核对首次移交和补充移交（源码实验）

不要只看文件数：补充包同为六份，也可能把该提交的图纸换成了另一张。
这个只读工具把三个来源分开核对：可信渠道保留的首次交付清单、
独立确定的补充清单（文档编号、版本、批准文件的 SHA-256）、
以及实际目录和人工确认的文件对应表。它不会从文件名猜测版次。

```sh
python -m examples.supplement_receipt first-receipt.json first-folder approved.json observed.json supplement-folder
```

[输入 JSON 格式及使用说明](examples/SUPPLEMENT-RECEIPT.md)。
在[公开工程变更单实测](examples/SUPPLEMENT-RECEIPT.md#public-document-replay-same-six-files-different-membership)中，
从 17 页真实 PDF 选出六张要求更换的图纸，另行构造交付副本；五种同数量试验
正确区分替错图、错误标记下的字节差异、首包被更改、正确和恢复两种状态。
Linux 和 Windows 的合成回归亦已通过。源码实验不包含真实客户文件或审批信息。

这是设计、施工等单位内部文档控制的辅助步骤，不代替城建档案机构验收、
电子签章验证或专业审图，不能自动证明清单获批或完整。相关北京文件
[京规自发〔2026〕409号](https://ghzrzyw.beijing.gov.cn/zhengwuxinxi/zcwj/gfxwj/202612/t20261224_5014975.html)
将于 2027 年 4 月 1 日实施；本工具不是其指定平台。
已有 v0.1.0 发行包不含此源码示例，需从当前源码根目录运行。

## 适用边界

清单核对的是字节和路径，不评价作品质量，不检查专业格式能否正确打开，也不判断版权。它不自动同步、修复或删除文件。

清单和报告包含文件名、相对路径、大小、哈希与文件夹标签。**文件名也可能敏感**，分享前请检查；可用 `--label` 替换默认的根文件夹名。源文件内容与本地绝对路径不嵌入报告。

清单未经数字签名，不能证明发送者身份；请保留可信渠道收到的原清单。扫描时停止写文件；检测到普通并发变化会报错，但扫描不是原子快照，也不应面对恶意并发修改。

第一版遇到符号链接、Windows junction/reparse point、特殊文件或带链接的输入根路径/祖先会明确拒绝，不静默跳过。隐藏文件全部计入，没有默认忽略规则。空目录、权限、时间戳、扩展属性、NTFS 备用数据流不在范围内；压缩包按一个文件哈希，不展开。路径严格区分大小写。

文件逐个完整读取，每次 1 MiB；报告一次渲染全部条目，尚未评估超大目录的性能。JSON 是 PackReceipt 自有版本格式。需要标准化档案打包，可使用成熟的 [bagit-python](https://github.com/LibraryOfCongress/bagit-python)。

## 验证与构建

```sh
python -m unittest discover -s tests -v
python scripts/build_release.py
```

构建发布文件时必须使用**全新**输出目录，默认 `dist` 不得已存在。
再次构建可用 `python scripts/build_release.py --out-dir dist-next`，不会覆盖
已有成果。若构建失败，保留未完成的目录，另选新目录重试。

同一 Git 提交可能因 checkout 换行设置得到不同便携包。实际 Git 2.56.1
实验中，启用 CRLF 转换导致 56/57 个 pyz 成员和 577/615 个源码包成员
不同，虽然两个应用仍报告相同版本。现已通过仓库属性固定普通文本 LF，
保留已固定字节的夹具及 PNG；三种真实 Git checkout 设置下逐个核对
声明的源文件，再构建和运行便携版演示。ZIP 压缩实现不同仍可能造成二进制
差异。具体复现命令见[英文参考](REFERENCE.md#reproducible-source-builds)。



本版实际验收环境：Windows 11 10.0.26200、CPython 3.14、Ego Lite / Chromium 156。20 项标准库测试通过；浏览器验收包含搜索、筛选、空状态、键盘展开、完整哈希、打印动作以及桌面/窄屏布局。已看过截图，窄屏是浏览器模拟，未冒充手机实机验收；macOS 尚未实测。后续在 Linux x86_64 / CPython 3.12.16 上独立下载公开 v0.1.0 的 .pyz、验证交付，并通过全部 20 项测试（未做 Linux 浏览器验收）。[验证记录](docs/VALIDATION.md)

## 来源与许可

源码、示例图形与文本由 Aevum 为本项目独立创建，采用 [MIT](LICENSE) 许可证。无第三方运行库、字体或图片；BagIt 作为问题定义的参考，没有复制其实现。[版本说明](CHANGELOG.md)


## 从源码安装命令行（开发版）

在 Python 虚拟环境内运行：

```sh
python -m pip install .
packreceipt scan ./delivery --out ./delivery-receipt.json
packreceipt verify ./delivery-receipt.json ./received --html ./received.html --lang zh
```

当前源码开发版为 0.1.1.dev0；已经发布的 v0.1.0 及其 zipapp 不变，
未发布到 PyPI。安装后运行不需要第三方包，HTML 的 CSS 和 JS 均随 wheel 打包。
本地已验证中文路径、实际安装的命令入口、正确与错误交付；也独立核对
wheel 中的两份必需资源与原始源码哈希。

- [验收计划、输出字节与传输三层校验](examples/CONTRACT-PIN-HANDOFF.md)：原生复现过期计划、错误产物和接收端变化；传输一致不代表交付正确。


### 用独立确认的清单摘要核验接收版本（开发版）

```sh
python -m packreceipt verify ./delivery-receipt.json ./received --html ./received.html --json ./received.json --require-manifest-sha256 <已确认的64位小写十六进制摘要>
```

摘要应来自独立可信的审批记录，而不是直接从收到的清单重新计算。
参数检查实际读取的清单字节，再解析同一份字节；摘要不符返回 2，
不输出或覆盖报告。摘要正确但文件不符仍返回 1。HTML 和 JSON
记录已核验的摘要。添加 BOM 等字节变化，即使 JSON 语义一致也会拒绝。
未使用该参数时保持原行为。此功能属于当前开发源码，不是数字签名、
身份认证或原子快照，尚未包含在 v0.1.0。

## 安装前检查 Python wheel（当前开发源码）

```sh
python -S -B -m packreceipt wheel-review path/to/package.whl
```

只读检查 RECORD 文件覆盖、受支持的 SHA-2、长度与兼容标签；可选 `--require-universal` 和 `--console-contract approved.json`。不安装、导入或执行待验收包；0 匹配、1 差异、2 无法验收。新构建的开发版 zipapp 和 wheel 可用；旧发布版没有此命令。

SQLite 交付验收：当前开发源码、便携包与安装版支持 `packreceipt sqlite-fk-review received.db approved.json`，独立核查数据库完整性、实际外键违规和事先确认的外键声明；详见[范围及复现](examples/SQLITE-FK-REVIEW.md)。仅适用于已停止写入、无 WAL 或日志边车的小型可信数据库。

### 验收 GLB 的默认变形姿态（当前开发源码）

```sh
python -S -B -m packreceipt gltf-triangle-review approved.glb received.glb --default-morph-pose
```

两个模型即使基础顶点、三角面、二进制数据和姿态包围盒都相同，也可能因
默认形态权重或节点覆盖而抬起不同顶点。[实际 Three.js 复现](examples/GLTF-TRIANGLE-REVIEW.md#default-morph-pose-is-a-separate-acceptance-boundary)
七个控制场景与 49 种原生权重到静态烘焙姿态的比较均和验收工具一致。
仅比对单个恒等变换网格的默认局部顶点位置（float32 投影），不保证动画、
材质、法线、渲染或整个 GLB 的等价性。0 匹配、1 差异、2 无法验收。

本地目录 pylock 需要独立的源文件审批：[原生离线实验与本地验收命令](examples/LOCAL-LOCK-SOURCE-REVIEW.md)。同一锁文件下，两次实际安装的模块内容可能不同。

[wheel 安装路径碰撞预检](examples/WHEEL-SPREAD-REVIEW.md)：当 purelib 和 platlib 共用目录时，可用
`packreceipt wheel-review received.whl --require-coinstalled-libs`。
实际离线 pip 试验中五份 RECORD/兼容声明正确的测试包均安装成功，
其中四份把两个归档成员合并为一个安装路径。仅检查精确库文件路径，
不安装、不执行候选代码，不推断大小写、脚本及其他安装位置。

多包共同安装预检：`packreceipt wheel-set-review first.whl second.whl`。
五组实际离线共同安装全部成功；四组两个包的 RECORD 声明共占一个文件，
三组安装后其中一个声明的摘要错误。相同内容仍有归属冲突，目录共享但文件不重叠可通过。
仅检查显式选择的 wheel 集合，不替代依赖求解或安装。

真实公开包实测：固定 PyPI 摘要的两份 OpenCV 5.1.0.95 Windows ARM64 wheel 单包检查均通过，
合并预检发现 41 个共享路径，其中 3 个实际字节不同（含 cv2.pyd）。
显式 `--max-member-mib 64` 放宽单成员限制，总计 128 MiB 上限不变；未安装、未导入候选包。

可将文件归属预检直接接入已批准的 pip 计划：`pip-plan-review ... --require-contract-sha256 HEX --wheelhouse downloaded --require-coinstalled-libs`。
先核准计划和真实下载文件，再对投影用的同一字节快照重核 SHA-256。
真实 OpenCV 双包计划通过、下载通过，但库路径冲突拒绝，单包对照通过。

### 一键试用安装路径归属验收

从当前开发源码 ZIP 解压进入目录，用 Python 3.10+ 运行：

```sh
python -S -B -m examples.try_wheel_ownership
```

应有 `"trial_ok": true` 和 18 项验收。试验只使用虚构 wheel / 计划，不调用 pip、联网或安装。与[真实 pip 及 OpenCV 复现](examples/WHEEL-SPREAD-REVIEW.md)分开。

### 文件名转换验收（开发版）

`python -m packreceipt literal-name-review original delivered --rule 'prefix=a=b'`
按明确的字面前缀、后缀及 SHA-256 校验两个平面文件夹，不修改源文件。
[原生复现实验](examples/LITERAL-NAME-DELIVERY.md)。
