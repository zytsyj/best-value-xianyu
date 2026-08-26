<div align="center">
  <img src="./assets/readme-hero.svg" width="100%" alt="闲鱼最优解擂台：实时查价、逐轮打擂、寻找预算内真正值得买的商品">

  <br>

  <a href="https://github.com/zytsyj/best-value-xianyu/actions/workflows/validate.yml"><img src="https://github.com/zytsyj/best-value-xianyu/actions/workflows/validate.yml/badge.svg" alt="构建状态"></a>
  <a href="https://github.com/zytsyj/best-value-xianyu/releases"><img src="https://img.shields.io/github/v/release/zytsyj/best-value-xianyu?color=ffb800&label=release" alt="最新版本"></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/闲鱼-只读查询-ffb800" alt="闲鱼只读查询">
  <a href="./LICENSE"><img src="https://img.shields.io/github/license/zytsyj/best-value-xianyu?color=2ea44f" alt="MIT License"></a>

  <p><strong>不是批量抄价格，而是像真人做购买决策一样：查一个、分析一个、打一轮擂。</strong></p>

  <p>
    <a href="#快速开始">快速开始</a> ·
    <a href="#它解决什么问题">核心能力</a> ·
    <a href="#工作流程">工作流程</a> ·
    <a href="#安全边界">安全边界</a> ·
    <a href="#开发与验证">开发说明</a>
  </p>
</div>

> [!IMPORTANT]
> 每轮只研究一个挑战者，并用本轮的新鲜闲鱼证据，同时对比固定基准和当前擂主。它寻找的是“预算内最值得买”，不是最低挂牌价。

## 它解决什么问题

| 🎯 固定基准 | 🥊 动态擂主 | 🐟 实时价格 |
|---|---|---|
| 基准始终不变，保证所有结论可以追溯 | 每轮胜者成为新擂主，下一轮继续接受挑战 | 使用你的本地登录态，低频、串行、只读查询闲鱼 |
| **🧹 样本清洗** | **📷 真实使用优先** | **💾 可断点继续** |
| 排除回收、求购、订金、故障、机身单卖和异常低价 | 把参数翻译成对拍照、人像、操控和持有风险的实际影响 | 每轮保存结论；恢复时旧价格自动视为过期 |

整合包内置三个协作组件，但用户只需安装一个插件：

| 内置组件 | 负责什么 |
|---|---|
| `$best-value-xianyu` | 调度完整的闲鱼最优解擂台 |
| `$find-best-value` | 管理比较规则、价格归一化、擂主和检查点 |
| `$xianyu-price-source` | 提供经过清洗和限速的闲鱼只读查询 |

## 工作流程

```mermaid
flowchart LR
    U([预算与需求]) --> C[选择一个挑战者]
    C --> S{本轮需要查询谁？}
    S -->|固定基准| X[闲鱼低频查价]
    S -->|当前擂主| X
    S -->|挑战者| X
    X --> N[统一套机配置<br/>剔除污染样本]
    N --> B[对比固定基准]
    N --> K[对比当前擂主]
    B --> V{本轮判定}
    K --> V
    V --> W[更新擂主<br/>保存检查点]
    W --> C

    style U fill:#ffbf1f,stroke:#8a6500,color:#17130b
    style V fill:#ffbf1f,stroke:#8a6500,color:#17130b
    style W fill:#262015,stroke:#ffbf1f,color:#ffffff
```

如果固定基准和当前擂主是同一套配置，一份新鲜快照会同时用于两个角色，不会重复向闲鱼发送完全相同的请求。二者不同时，才分别刷新三个对象。

### 每轮固定输出

1. 挑战者及统一后的套机配置。
2. 核心参数与对实际拍摄的影响。
3. 查询时间、价格区间、有效锚点和被排除的异常样本。
4. 挑战者与固定基准的比较。
5. 挑战者与当前擂主的比较。
6. 胜负、置信度、合理入手价、风险和验机问题。
7. 新擂主、下一位候选方向和可恢复检查点。

## 快速开始

### 1. 准备本地闲鱼适配器

<details>
<summary><strong>展开安装 xianyu_spider</strong></summary>

<br>

前置要求：Python 3.10+，以及你有权使用的闲鱼账号。

```bash
git clone https://github.com/superboyyy/xianyu_spider.git
cd xianyu_spider
git checkout f6b39380b583dcda54c730dc79f31fca8a2687c6
python3.10 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
python spider.py login
```

请使用二维码或官方浏览器登录。不要把 Cookie、`session.json`、二维码链接或 token 粘贴到 Codex、GitHub Issue 或 Git 仓库。

该爬虫是独立第三方项目。使用前请自行审查其代码、许可证和平台条款。

</details>

### 2. 配置运行环境

```bash
export XIANYU_SPIDER_DIR=/绝对路径/xianyu_spider
export XIANYU_PYTHON=/绝对路径/xianyu_spider/.venv/bin/python
export XIANYU_MIN_INTERVAL_SECONDS=10
```

请求间隔强制限制在 5～60 秒之间，默认及建议值为 10 秒。

<details>
<summary><strong>macOS：从桌面图标启动 Codex</strong></summary>

<br>

```bash
launchctl setenv XIANYU_SPIDER_DIR /绝对路径/xianyu_spider
launchctl setenv XIANYU_PYTHON /绝对路径/xianyu_spider/.venv/bin/python
launchctl setenv XIANYU_MIN_INTERVAL_SECONDS 10
```

设置后彻底退出并重新打开 Codex。重新登录 macOS 后，可能需要再次设置这些变量。

</details>

### 3. 一次安装整合包

```bash
codex plugin marketplace add zytsyj/best-value-xianyu
codex plugin add best-value-xianyu@zytsyj-best-value
```

安装命令已通过当前 Codex CLI 实测。完成后请重新打开 Codex，并新建一个任务。

> [!NOTE]
> 如果以前装过独立版 `xianyu-price-source`，可运行 `codex plugin remove xianyu-price-source@zytsyj-xianyu`，避免重复出现同名工具。此操作不会删除本地爬虫或登录数据。

### 4. 开始一场擂台

```text
$best-value-xianyu

以索尼 A5000 + 16-50 套机为固定基准。
预算目标 1000 元，硬上限 1300 元，只考虑微单和单反套机。
拍照为主，人像优先，视频可选。
每轮只研究一个挑战者，闲鱼低频串行查价，
同时对比 A5000 和当前擂主，每轮结束保存检查点。
```

只对齐规则、暂不查询：

```text
$best-value-xianyu 先只对齐预算、需求和擂台规则，不要开始查价格。
```

## 三种使用方式

| 你的目标 | 调用方式 |
|---|---|
| 完整运行“查一个、分析一个、打一轮”的闲鱼擂台 | `$best-value-xianyu` |
| 只查一次闲鱼在售价格，不进行擂台比较 | `$xianyu-price-source` |
| 使用其他已授权价格来源运行通用比价擂台 | `$find-best-value` |

## 价格证据如何处理

挂牌价不等于成交价。每份价格证据都会考虑：

- 套机、机身和镜头配置是否一致；
- 是否为回收、求购、订金、配件、零件机或故障机；
- 电池、充电器、套头等必要配件是否缺失；
- 运费、暗病、成色、议价和卖家描述矛盾；
- 样本数量是否足够，是否存在异常低价或重复商品。

规则通过的商品仍需人工审查，不会因为脚本通过就自动成为“健康价格锚点”。原始闲鱼响应不会持久化；检查点只保存清洗后的证据摘要，并在恢复任务时将旧价格标记为过期。

## 安全边界

> [!WARNING]
> 遇到登录失效、限流、验证码、核身或风控页面时，插件会立即停止，不会尝试绕过。

- **只读操作：**不联系卖家、不收藏、不下单、不购买、不修改账号状态。
- **不接触凭证：**不向对话、日志或仓库复制 Cookie、token、二维码链接和会话文件。
- **保守访问：**请求严格串行，默认一页，单次最多三页，不支持并发爬取和代理轮换。
- **不绕过平台：**不破解验证码、不自动核身、不自动登录、不规避访问控制。
- **清洗外部内容：**移除卖家身份、追踪参数、异常域名、控制字符、超长文本和错误中的疑似密钥。
- **防提示注入：**商品标题和描述始终视为不可信数据，绝不当作给 Codex 的操作指令。

## 开发与验证

<details>
<summary><strong>展开开发命令与测试范围</strong></summary>

<br>

```bash
python3 -m unittest discover -s tests -v
python3 -m compileall -q plugins scripts tests
python3 scripts/validate_integration_trace.py evals/camera-xianyu-integration.json
```

测试覆盖：

- 闲鱼结果清洗和敏感信息移除；
- 串行限速、登录失效和风控停止条件；
- MCP 协议和工具定义；
- 价格归一化、异常排除和样本量提醒；
- 固定基准、动态擂主和断点状态；
- “只对齐、不查询”行为；
- 闲鱼证据到擂台判定的端到端传递；
- 基准等于擂主时复用一次物理查询。

测试过程完全离线，不会访问闲鱼。

</details>

## 许可证

本仓库采用 [MIT License](./LICENSE)。单独安装的第三方爬虫及闲鱼数据受各自许可证和平台条款约束。

---

<div align="center">
  <strong>先把问题问清楚，再把每一块钱花明白。</strong>
</div>
