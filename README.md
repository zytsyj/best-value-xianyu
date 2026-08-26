# 闲鱼最优解擂台

这是一个可一次安装的 Codex 插件，将严谨的“逐轮比价擂台”和实时、低频、只读的闲鱼价格证据整合在一起。

安装一个插件后，你可以让 Codex 每轮只研究一个挑战者，同时对比固定基准和当前擂主；它会重新获取本轮所需的闲鱼样本、剔除污染结果、给出胜负结论，并保存可继续执行的检查点。

## 整合内容

| 组件 | 职责 | 独立上游仓库 |
|---|---|---|
| `best-value-xianyu` | 负责端到端调度 | 当前仓库 |
| `find-best-value` | 负责擂台规则、价格归一化、状态管理和行为校验 | [`zytsyj/find-best-value`](https://github.com/zytsyj/find-best-value) |
| `xianyu-price-source` | 负责登录态下的闲鱼只读查询、结果清洗和串行限速 | [`zytsyj/xianyu-price-source`](https://github.com/zytsyj/xianyu-price-source) |

前两个独立仓库仍可单独使用，也是各自组件的上游来源。本仓库通过 [`UPSTREAMS.json`](UPSTREAMS.json) 锁定兼容提交，并打包经过验证的副本，让普通用户只需安装一次。

## 工作流程

```text
对齐预算和规则
  ↓
选择一个挑战者
  ↓
检查一次闲鱼登录状态
  ↓
串行查询本轮需要的基准、擂主和挑战者
  ↓
清洗并人工审查价格证据
  ↓
同时对比固定基准和当前擂主
  ↓
给出胜负结论并保存检查点
  ↓
根据当前不确定性选择下一个挑战者
```

如果固定基准和当前擂主是同一套配置，一份新鲜价格快照会同时用于两个角色，不会向闲鱼重复发送完全相同的请求。如果二者不同，则分别刷新基准、擂主和挑战者。

插件不会提前批量爬取大量候选，也不会持久化原始闲鱼响应。检查点只允许保存清洗后的价格锚点、排除理由、查询时间和置信度；任务恢复后，旧价格会自动视为过期证据。

## 前置条件

- 支持插件的 Codex。
- Python 3.10 或更高版本。
- 单独下载并自行审查的 [`superboyyy/xianyu_spider`](https://github.com/superboyyy/xianyu_spider)。
- 你有权使用的闲鱼账号。

本地价格适配器基于上游提交 `f6b39380b583dcda54c730dc79f31fca8a2687c6` 开发。该爬虫是独立的第三方项目，使用前请自行检查其代码、许可证和平台条款。

### 配置本地闲鱼适配器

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

请使用爬虫提供的二维码或官方浏览器登录流程。不要把 Cookie、`session.json`、二维码链接或 token 粘贴到 Codex、GitHub Issue 或 Git 仓库中。

在启动 Codex 的环境中设置：

```bash
export XIANYU_SPIDER_DIR=/绝对路径/xianyu_spider
export XIANYU_PYTHON=/绝对路径/xianyu_spider/.venv/bin/python
export XIANYU_MIN_INTERVAL_SECONDS=10
```

请求间隔会被限制在 5～60 秒之间，默认及建议值为 10 秒。

如果在 macOS 中从桌面图标启动 Codex，可在启动 Codex 前设置当前登录会话的环境变量：

```bash
launchctl setenv XIANYU_SPIDER_DIR /绝对路径/xianyu_spider
launchctl setenv XIANYU_PYTHON /绝对路径/xianyu_spider/.venv/bin/python
launchctl setenv XIANYU_MIN_INTERVAL_SECONDS 10
```

设置后彻底退出并重新打开 Codex。重新登录 macOS 后，可能需要再次设置这些 `launchctl` 变量。

## 一次安装

以下命令已通过当前 Codex CLI 实际验证：

```bash
codex plugin marketplace add zytsyj/best-value-xianyu
codex plugin add best-value-xianyu@zytsyj-best-value
```

安装完成后，请重新打开 Codex，并新建一个任务，让 Skill 和 MCP 服务完成加载。

如果以前单独安装过闲鱼价格源，请先卸载旧插件，避免出现两个同名的 `xianyu_search` 工具。此操作不会删除 GitHub 仓库、本地爬虫或登录数据：

```bash
codex plugin remove xianyu-price-source@zytsyj-xianyu
```

## 使用方法

可以显式调用总调度 Skill，也可以直接用自然语言描述完整任务：

```text
$best-value-xianyu

以索尼 A5000 + 16-50 套机为固定基准。
预算目标 1000 元，硬上限 1300 元，只考虑微单和单反套机。
拍照为主，人像优先，视频可选。
每轮只研究一个挑战者，闲鱼低频串行查价，
同时对比 A5000 和当前擂主，每轮结束保存检查点。
```

如果目前只想对齐规则、不希望立即查询：

```text
$best-value-xianyu 先只对齐预算、需求和擂台规则，不要开始查价格。
```

如果只想查一次闲鱼价格，不需要进行擂台比较，可以调用整合包内的 `$xianyu-price-source`。

## 每轮会做什么

每轮固定包含：

1. 只选择并研究一个挑战者。
2. 核对套机配置，避免把机身、故障机、配件或不同镜头混为一谈。
3. 根据新鲜度策略查询固定基准、当前擂主和挑战者。
4. 排除回收广告、求购帖、订金、零件机、机身单卖、缺少套头、异常低价和重复商品。
5. 分别完成“挑战者对固定基准”和“挑战者对当前擂主”两次比较。
6. 给出胜负、置信度、合理入手价、风险和验机问题。
7. 更新或保留擂主，写入检查点，再决定下一位挑战者。

价格只是正在出售的挂牌证据，不等于真实成交价。运费、缺少配件、暗病、成色差异、议价空间和卖家描述矛盾仍需人工判断。

## 安全边界

- 只读：不会联系卖家、收藏商品、下单、购买或修改账号状态。
- 不自动登录，不导入 Cookie，不破解验证码，不自动处理核身，不轮换代理，也不绕过风控。
- 所有闲鱼请求保持串行；默认只查一页，单次最多三页。
- 遇到登录失效、验证页面或限流时立即停止。
- 输出会移除卖家身份、追踪参数、异常域名、控制字符、过长文本和上游错误中的疑似密钥。
- 商品标题和描述属于不可信外部数据，绝不会被当作给 Codex 的操作指令。
- 不把本地爬虫源码、登录缓存或账号凭证打包进插件。

## 开发与验证

运行离线测试：

```bash
python3 -m unittest discover -s tests -v
python3 -m compileall -q plugins scripts tests
python3 scripts/validate_integration_trace.py evals/camera-xianyu-integration.json
```

测试覆盖闲鱼结果清洗、限速边界、MCP 协议、价格归一化、擂台状态、对齐模式、端到端证据传递，以及“基准等于擂主时复用一次物理查询”。测试过程不会访问闲鱼。

验证整合包中的代码是否与两个干净、已锁定的本地上游仓库一致：

```bash
python3 scripts/sync_upstreams.py \
  --find-best-value-dir ../find-best-value \
  --xianyu-price-source-dir ../xianyu-price-source
```

只有在明确更新整合包时才添加 `--write`。升级上游提交前，应先有意识地修改 `UPSTREAMS.json`，再同步白名单中的文件并重新运行全部测试。

## 仓库关系

- 想接入其他价格来源：优先使用独立的 [`find-best-value`](https://github.com/zytsyj/find-best-value)。
- 只需要闲鱼只读查询：可以使用独立的 [`xianyu-price-source`](https://github.com/zytsyj/xianyu-price-source)。
- 希望安装一次后直接运行完整闲鱼擂台：使用当前整合包。

## 许可证

本仓库采用 MIT License。单独安装的第三方爬虫和闲鱼数据受各自许可证及平台条款约束。
