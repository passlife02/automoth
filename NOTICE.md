# NOTICE · 来源、启发与原创声明

automoth 的代码、界面、文案、示意图与文档均为原创实现，以 MIT License 发布。下列开源项目为本项目的选题与交互设计提供了启发；**本项目没有复制、改编或内联它们的源代码、素材或文档文本**，也不依赖它们运行。

## 设计启发来源

| 项目 | 仓库 | 许可 | 对 automoth 的具体启发 |
| --- | --- | --- | --- |
| automathon | <https://github.com/rohaquinlop/automathon> | MIT | 用 Python 把有限自动机做成可读、可演示的教学对象：从模式出发展示状态与转移。automoth 保留这一教学路径，但改用零依赖的纯 Python 构造器与内联 SVG/JS 渲染，并把 ε-NFA、DFA、最小 DFA 三台机器并列保留。 |
| regex-vis | <https://github.com/Bowen7/regex-vis> | MIT | “所见即所得的正则可视化 + 实时测试”的浏览器交互范式。automoth 不复刻它的 AST 编辑器，而是把这套交互品味用于三台自动机的同带对照、逐步高亮与离线单文件分发。 |
| regex-tui | <https://github.com/vitor-mariano/regex-tui> | MIT | 键盘优先的正则实验体验、即时接受/拒绝反馈、空白字符的可视化（`␣`、`↵`）。automoth 将其扩展为 SVG 状态图 + 账本 + 可跳转的逐字记录，并在 CLI 中提供 `--verbose` 与 `--json`。 |
| greenery | <https://github.com/qntm/greenery> | 以该仓库为准（本项目未使用其代码） | 把正则与有限自动机当成可运算、可化简的数学对象；按字符集划分字母表、独立复核自动机语言的思路。automoth 以 Unicode 码位区间集合、原子切分、子集构造、Moore 最小化和对拍测试重新实现相关功能，不包含其解析器、FSM 类或任何衍生代码。 |

## 依赖与素材

- **运行与测试依赖**：Python 3.10+ 标准库；无第三方 Python 包、无 Node 包、无 CDN。
- **工作台样式与脚本**：内联于 [`automoth/templates/workbench.html`](automoth/templates/workbench.html)，为本项目原创；使用系统字体回退栈，不内嵌或分发第三方字体文件。
- **工作台中的蛾形示意图与图标**：由本项目手写 SVG 与 CSS 绘制，不来自上游项目。
- **示例与截图**：`docs/automoth.html` 与 `docs/screenshots/` 由本项目代码与本机 Chrome 渲染生成。
- **随机差分测试**：以 Python 标准库 `re.fullmatch(..., re.DOTALL | re.ASCII)` 作为受支持语法子集的行为参照，仅用于测试，不参与运行时匹配。

## 商标与名称

“automoth”为本项目使用的名称；文中提及的上游项目名称与链接仅用于说明设计来源与致谢，不表示任何上游作者对本项目进行背书或参与开发。
