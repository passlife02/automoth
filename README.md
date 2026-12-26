# automoth · 正则夜航工作台

> 把一条正则，养成一台会走的机器。

**一条正则 → ε-NFA → DFA → 最小 DFA → 单文件离线交互工作台。** 纯 Python 标准库实现，运行时零依赖；生成的工作台不加载任何外部字体、脚本、图片或网络请求。

**在线体验**：<https://passlife02.github.io/automoth/> （GitHub Pages，同一份单文件工作台）。

[![CI](https://github.com/passlife02/automoth/actions/workflows/ci.yml/badge.svg)](https://github.com/passlife02/automoth/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Dependencies](https://img.shields.io/badge/dependencies-0-2f6f5e)
![License](https://img.shields.io/badge/license-MIT-d99a43)

[![automoth 界面预览](docs/screenshots/hero.png)](docs/automoth.html)

## 这是什么

输入一条正则，automoth 会把它拆成语法树，用 Thompson 构造法搭出 ε-NFA，以子集构造法确定化为 DFA，再用 Moore 划分细化压成最小 DFA。三台机器被塞进**同一张离线 HTML 工作台**：输入一条测试串，逐字走带，亮起当前活跃状态、走过的转移、转移账本和逐字夜航记录。

它同时是一件**交叉融合**的作品：把四个 GitHub 开源项目的长处取过来，落在同一个零依赖的 Python 包里，而不是把三四个工具拼成一条要装一堆环境的流水线。

![工作台：NFA 视图](docs/screenshots/workbench-nfa.png)

同一输入 `aabb`、同一条正则 `(a|b)*abb` 的三种视角：

| DFA：子集构造后的确定性路线 | 最小 DFA：合并等价状态之后 |
| --- | --- |
| ![DFA 视图](docs/screenshots/workbench-dfa.png) | ![最小 DFA 视图](docs/screenshots/workbench-min.png) |

移动端（390 px 宽）也已适配：没有页面级横向溢出，舞台可横向滑动，账本与夜航记录上下堆叠。

<img src="docs/screenshots/mobile.png" width="300" alt="automoth 移动端工作台">

## 四种开源思路的交叉融合

| 上游项目 | 它擅长什么 | automoth 吸收了什么 | automoth 的再实现与改进 |
| --- | --- | --- | --- |
| [rohaquinlop/automathon](https://github.com/rohaquinlop/automathon)（MIT） | 用 Python 做有限自动机模拟与可视化，面向教学 | “从正则/模式出发，把状态和转移画出来”的教学路径 | 不再依赖 Graphviz 运行时：图布局、弧形边、自环与标签避让都在单页内完成；把 ε-NFA、DFA、最小 DFA 三台机器并排保留，并加逐字回放 |
| [Bowen7/regex-vis](https://github.com/Bowen7/regex-vis)（MIT） | 浏览器里的正则可视化编辑器，实时测试与高亮 | 视觉优先、边看图边验证的交互品味 | 不重复造 AST 编辑器，而是把预算花在“三种自动机如何走同一条输入”上；用 Python 直接生成可离线分发的单文件 HTML，无需 Node、构建或联网 |
| [vitor-mariano/regex-tui](https://github.com/vitor-mariano/regex-tui)（MIT） | 终端正则 TUI：实时反馈、键盘操作、空白字符可视化 | 键盘优先的走带控制（空格播放/暂停、方向键步进、Home 复位）；空格显示为 `␣`、换行显示为 `↵` | 将终端式即时反馈扩展为 SVG 状态图 + 逐字账本 + 可跳转的夜航记录；CLI 则保留管道友好的文本、`--json` 与 `--verbose` |
| [qntm/greenery](https://github.com/qntm/greenery)（设计参考，未复制代码；许可见上游） | 把正则当作可运算的 FSM 对象，做代数变换与化简 | 按字符集切分有限字母表、把自动机当成可独立复核的数学对象 | 用 Unicode 码位区间集合表示字符类并自动求等价类；子集构造 + Moore 划分细化 + 显式陷阱态；再用随机差分测试与 Python `re.fullmatch` 对拍 |

**所有 Python、JavaScript、CSS 与图示代码均为本项目原创实现**，上游只提供设计启发，未复制其源码。详见 [NOTICE.md](NOTICE.md)。遇到通用正则语义问题仍以 Python `re` 为准；automoth 的目标是**看得见、可审计、可复现的自动机教学与原型工具**，不是通用正则引擎。

## 亮点

- **一条命令，三台机器**：`compile_pattern()` 返回 `Bundle(pattern, ast, nfa, dfa, minimal)`；CLI 一次打印三台机器的规模、接受结果与完整状态路线，并检查三者结论是否一致。
- **真正做对字符类**：字符集是 Unicode 码位区间上的集合代数（并、交、补、判空、判满），重叠/相邻区间自动合并；`. `、`\d`、否定类与任意组合都会先切成**等价原子**，保证 DFA 转移表对每个输入字符都有定义。
- **完整的 DFA**：对缺失转移统一落入一个显式的陷阱态 `∅`；最小化保留接受/拒绝区分，合并等价状态后再做可达性清理。示例 `(a|b)*abb`：14 状态 ε-NFA → 6 状态 DFA（5 活状态 + 陷阱）→ 5 状态最小 DFA（4 + 陷阱，减少 17%）。
- **离线交互工作台**：单 HTML 文件，内嵌样式、脚本与数据，不引用 CDN。NFA / DFA / 最小 DFA 三层共用一个输入带；播放/暂停、单步、跳步、1×/2×、键盘、点选夜航记录跳转；当前活跃状态带光晕，活跃转移加亮，同时高亮账本行。
- **有边界，也有护栏**：解析器给出中文报错及列号；量词上限 12、嵌套上限 80、ε-NFA 上限 600 状态、DFA 上限 512 状态，超限时抛出 `AutomatonError` / `RegexError`，CLI 以退出码 2 结束而不是卡死浏览器。
- **可移植**：`pyproject.toml` 将模板文件一并打包；`pip install -e .` 后得到 `automoth` 可执行命令；测试只用 `unittest`，浏览器校验脚本只用 Node 无关的系统 Chrome/Chromium。
- **无障碍与响应式**：语义化按钮、焦点样式、`aria-selected` / `aria-current` / `aria-pressed` / `aria-live`、`prefers-reduced-motion` 降级，以及 390 px 宽移动端布局。

## 快速开始

要求 Python ≥ 3.10。仓库自带生成好的演示页 [docs/automoth.html](docs/automoth.html)，直接用浏览器打开即可离线体验。

```bash
git clone https://github.com/passlife02/automoth.git
cd automoth

# 1) 直接以模块运行，无需安装
python -m automoth "(a|b)*abb" abb aabb ab babb

# 2) 生成自己的离线工作台（第一个测试串会作为初始输入带）
python -m automoth "(a|b)*abb" aabb --html workbench.html

# 3) 可选：安装带入口命令的版本
python -m pip install -e .
automoth "([a-z]+|[0-9]{2,4})" hello 42 12345
```

工作台快捷键：`空格` 播放/暂停，`←` / `→` 单步，`Home` 复位。点击输入框可换测试串；点击逐字夜航里的任意一行可跳到那一步。

### CLI 示例

```text
$ python -m automoth "(a|b)*abb" abb aabb ab babb
模式     /(a|b)*abb/
字母表   3 个等价类：[^ab] · a · b
ε-NFA    14 状态 · 16 条边（字符 5 / ε 11）
DFA      6 状态（5 个活状态 + 陷阱态 ∅）
最小 DFA 5 状态（4 个活状态 + 陷阱态 ∅）· 相对 DFA 减少 17%（6 → 5）

✓ 输入 “abb” → 接受（3 个字符）
  ε-NFA    终点活跃集 {1, 2, 3, 4, 6, 7, 8, 13}
  DFA      D0 → D2 → D4 → D5  [接受]
  最小 DFA M0 → M2 → M3 → M4  [接受]

✓ 输入 “aabb” → 接受（4 个字符）
  ε-NFA    终点活跃集 {1, 2, 3, 4, 6, 7, 8, 13}
  DFA      D0 → D2 → D2 → D4 → D5  [接受]
  最小 DFA M0 → M2 → M2 → M3 → M4  [接受]

× 输入 “ab” → 拒绝（2 个字符）
  ε-NFA    终点活跃集 {1, 2, 3, 4, 6, 7, 8, 11, 12}
  DFA      D0 → D2 → D4  [拒绝]
  最小 DFA M0 → M2 → M3  [拒绝]
```

更多开关：

```bash
python -m automoth "(a|b)*abb" aabb --json            # 机器可读报告（结果、等价类、规模）
python -m automoth "a?" a "" -v                       # 额外打印 ε-NFA 每步活跃集
python -m automoth "[^a-c]{2,4}" "xyz" --html out.html
NO_COLOR=1 python -m automoth "x+" xxx                # 关闭 TTY 颜色
python -m automoth --version                          # automoth 0.1.0
```

- 默认输出纯文本，适合重定向；TTY 下自动上色，`NO_COLOR` 或 `TERM=dumb` 自动关闭。
- `--json` 的结构固定为 `pattern / alphabet_atoms / automata / shrink_percent / results / consistent`；与 `--html` 同用时，写文件提示走 stderr，stdout 保持纯 JSON。
- 输入串中的不可见控制字符会转义显示（`\n`、`\t`、`\xNN`）；空串显式写作 `ε（空串）`；超长状态路径在文本输出中自动省略中段。
- 三台自动机只要有一台对不上，CLI 返回退出码 1 并在文本里直接指出；这属于实现缺陷。

## 支持的语法

匹配语义始终是**整串匹配**：等价于 Python 的 `re.fullmatch(pattern, text, re.DOTALL | re.ASCII)`（限下列语法子集）。量词后的懒惰后缀 `?` 会被接受并忽略——对整串是否接受没有影响。

| 类别 | 写法 | 说明 |
| --- | --- | --- |
| 字面量 | `abc`、`\.`、`\*` 等 | 非元字符按自身匹配；用反斜杠转义元字符 |
| 任意字符 | `.` | 任意一个 Unicode 码位（含换行；等价于 `DOTALL` 下的点号） |
| 字符类 | `[abc]`、`[a-z0-9]`、`[^abc]` | 支持区间与取反；区间端点必须是单个字符且升序；类内可混用转义与 ASCII 简写 |
| 预定义类 | `\d \D \w \W \s \S` | ASCII 语义：`\d=[0-9]`，`\w=[0-9A-Za-z_]`，`\s=[ \t\n\r\f\v]`；大写形式为在全部 Unicode 码位上的补集 |
| 控制/编码转义 | `\n \t \r \f \v`，`\xHH`，`\uHHHH`，`\UHHHHHHHH` | 在字符类内外均可使用 |
| 分组 | `(...)`、`(?:...)` | 两种括号均只表达分组（不发生捕获）；空组 `()` 等价于空串 ε |
| 选择 | `a|b|c` | 优先级最低；空分支（如 `a|`）等价于允许空串，不报错 |
| 连接 | `ab`、`(ab)c` | 隐式拼接 |
| 量词 | `*`、`+`、`?`、`{m}`、`{m,}`、`{m,n}` | `0 ≤ m ≤ n ≤ 12`；`{0}` 只接受空串、`{0,}` 等价 `*`；量词后的懒惰后缀 `?` 会被接受并忽略；连续叠加量词（如 `a**`）报错，请显式加括号 |

**明确不支持**（会在解析阶段给出带列号的中文错误，而不是悄悄忽略）：`^`、`$` 锚点，环视、反向引用、命名捕获、内联标志、Unicode 属性类、词边界 `\b`、条件分支、原子组、占有量词等。`^` 仅允许作为字符类开头的取反符号。这样做是为了保证画出来的机器只接受一条整串语言，不存在“零宽断言/捕获副作用”这类图上无法表达的东西。

### 规模上限

| 限制 | 值 | 触发后的行为 |
| --- | --- | --- |
| 量词上界 `n` | 12 | `RegexError`（带列号） |
| 括号/分组嵌套深度 | 80 | `RegexError`（带列号） |
| ε-NFA 状态数 | 600 | `AutomatonError` |
| 确定化后的 DFA 状态数（含陷阱态） | 512 | `AutomatonError` |

这些限制让最坏索引路径保持受控，CLI 返回 2，面向人的信息以“正则错误：…”或“规模超限：…”写到 stderr。

## 工作原理

```text
正则字符串
  │  parser.py：递归下降（选择 → 连接 → 量词 → 原子）
  ▼
AST（Empty / Chars / Concat / Alt / Star / Plus / Opt）
  │  nfa.py：Thompson 片段拼装
  ▼
ε-NFA（0 为入口；单接受态；边带 CharSet 或 ε）
  │  dfa.py：alphabet_atoms() 切分等价类 → 子集构造（BFS）
  ▼
完整 DFA（按等价类原子转移；缺失转移统一进 ∅ 陷阱态）
  │  dfa.py：Moore 划分细化（接受/非接受初始二分，按转移签名细分）
  ▼
最小 DFA（同构意义下状态数最少；再做可达性清理）
  │  html.py：内嵌 JSON + 分层 DAG 布局 + 弧线/自环几何
  ▼
单文件离线 HTML（templates/workbench.html 内联 CSS/JS）
```

- **字符集代数**：所有字符集先在 Unicode 区间上规范化；把模式中出现的所有字符集端点和补集端点切成原子区间，再按“属于哪些字符集”的布尔签名合并等价区间。这样 `[^ab]`、`.`、`\d`、`a` 的任意交并补都会形成互不相交、覆盖全字母表的等价类，DFA 的状态转移只需按原子建表。
- **NFA / DFA 状态编号**：ε-NFA 的编号在构造时稳定生成，方便逐步追踪时看图；DFA 状态名为 `D0, D2, …`，最小 DFA 为 `M0, M2, …`，陷阱态统一叫 `∅`。子集构造按发现顺序 BFS 生成活状态，陷阱态最后由缺失转移补齐。
- **工作台渲染**：服务端把三台机器的状态、边上标签、布局坐标、字母表、每步读写轨迹一次性写入 HTML；浏览器只做解码、重绘 SVG 与高亮，不实现第二套正则引擎，因此页面里看到的就是 Python 实际算出的机器。
- **离线**：工作台没有任何 `<script src>`、`<link href>` 或运行时请求；字体走系统字体栈（CJK 衬线/等宽回退），断网可用。

### 模块地图

| 路径 | 职责 |
| --- | --- |
| `automoth/charset.py` | `CharSet`：Unicode 区间集合、并/交/补、ASCII 简写、紧凑标签 |
| `automoth/parser.py` | 递归下降解析器、AST 节点、`RegexError`、量词/嵌套护栏 |
| `automoth/nfa.py` | `Edge` / `NFA`、Thompson 构造、ε-闭包、单步与整串模拟、追踪 |
| `automoth/dfa.py` | `DFA`、`alphabet_atoms`、子集构造 `build_dfa`、Moore 最小化 `minimize` |
| `automoth/core.py` | `Bundle` 与 `compile_pattern` 总入口 |
| `automoth/html.py` | 工作台数据打包、三台机器的分层布局与 SVG 几何、`render_html` / `write_html` |
| `automoth/cli.py` | 文本 / JSON / HTML 输出、`--verbose`、TTY 颜色与退出码 |
| `automoth/templates/workbench.html` | 全内联的离线工作台（HTML/CSS/JS 一体） |
| `tests/` | 44 个标准库单元测试（见下） |
| `scripts/browser_check.py` | 无第三方依赖的浏览器交互断言（注入 JS 到临时副本，headless 浏览器回收 DOM） |
| `docs/automoth.html` | 由 `python -m automoth "(a|b)*abb" aabb --html docs/automoth.html` 生成的演示页 |
| `docs/screenshots/` | 桌面/移动端实机截图 |

## 验证

```bash
# 1) 单元测试（无需安装任何测试依赖）
python -m unittest discover -s tests
# Ran 44 tests in 2.239s
# OK

# 2) 浏览器交互回归（需本机 Chrome / Chromium；可用 CHROME=/path/to/chrome 指定）
python scripts/browser_check.py
# checks passed: 78, failed: 0
```

测试覆盖：

- **charset**：区间合并、边界裁剪、成员查询、并/交/补、ASCII 简写、标签选择（如 `[^a]` 优于长正类、emoji 的 `\U…` 转义）。
- **parser**：优先级、拼接/选择、所有量词形式与惰性后缀、类内区间/转义/简写、转义与十六进制码位、错误列号、嵌套深度与量词上界。
- **engine**：手工小样例与示例模式的指标；NFA 每步集合；DFA/最小 DFA 的接受一致性；最小化幂等性；对 `[a-z]+`、`\d{2,4}`、`[^ab]*` 等模式的规模护栏；**种子固定的随机差分测试**：随机模式 × 随机输入同时喂给 NFA、DFA、最小 DFA 与 Python `re.fullmatch(..., re.DOTALL | re.ASCII)`，四方对拍。
- **workbench / CLI**：内嵌数据形状、布局坐标范围、输出自包含性、HTML/JS 转义安全、Unicode 与特殊字符输入、JSON 模式、`--verbose`、文件写入、错误与超限退出码、`--version`。
- **浏览器端**：首屏 14 个 NFA 节点与初始 ε-闭包；逐步点 `下一步` 后活跃集合/亮边/账本/夜航记录/胶带进度同步；切换 DFA、最小 DFA 后的状态与转移高亮；拒绝与陷阱态路径；键盘空格自动播放到接受并复原按钮；输入框换串后重新编译到对应机器；复位与边界按钮禁用状态。共 78 条断言全部通过。
- **布局**：用 Chrome DevTools Protocol 在 1440×1000 与 390×844 两个视口核验 `scrollWidth == innerWidth`（无页面级横向溢出），并人工检查桌面/移动端截图。

## 设计取舍

- **为什么不做正则编辑器的完整前端**：目标是把三种自动机放在同一输入带上对照，而不是复刻 regex-vis；模式由 CLI 传入，页面专注验证与解释。想试验新正则，只需重新生成 HTML。
- **为什么是摩尔最小化而不是 Hopcroft**：DFA 上限 512，Moore 的 O(n²·|Σ|) 在这个规模下毫秒级且实现易于逐步验证；接口为 `minimize(dfa)`，未来换算法不影响上层。
- **为什么不引入 Graphviz / 前端框架**：运行环境的确定性比依赖少更优先；布局算法针对 DFA/最小 DFA 的“分层主干 + 回到前层/陷阱弧”调过，自环与多标签合并后可读性足够好，单文件离线分发零门槛。
- **为什么保留陷阱态**：全转移 DFA 让“卡死”也能在图上被看见；`∅` 在所有字符上自环且永不为接受态，最小化后仍保留（若语言不是全集），便于教学解释拒绝路径。

## 致谢与许可

设计与选题受到以下开源项目启发：**[automathon](https://github.com/rohaquinlop/automathon)**、**[regex-vis](https://github.com/Bowen7/regex-vis)**、**[regex-tui](https://github.com/vitor-mariano/regex-tui)** 与 **[greenery](https://github.com/qntm/greenery)**。它们各自在自动机可视化、浏览器正则交互、终端键盘体验与正则代数方面做了出色的工作；automoth 只吸收设计思路并重新实现，未包含其源代码。完整声明见 [NOTICE.md](NOTICE.md)。

本项目以 [MIT License](LICENSE) 发布，© 2026 passlife02。
