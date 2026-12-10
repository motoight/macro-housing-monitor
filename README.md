# 中国核心城市楼市周期观察 · V4.3

本地 / GitHub Pages 均可打开的纯宏观与楼市观察看板。仓库不包含个人账户、持仓、日记、密钥或付费内容。此轮仅本地生成，未经审核不推送。

## 运行

```sh
python3 -m pip install -r requirements.txt
python3 scripts/update_and_build.py --full-refresh
python3 scripts/update_and_build.py --incremental
python3 scripts/update_and_build.py --build-only
python3 -m unittest discover -s tests
python3 scripts/check_dashboard.py
python3 scripts/verify_browser.py
```

双击 `docs/index.html` 即可离线使用；HTTP 优先读取同目录 JSON，失败回退页面内联数据，无外部图表库或字体 CDN。Python 3.11 Actions 支持 XLS（xlrd）、XLSX（openpyxl）及官方问卷 PDF（PyMuPDF）。浏览器验收脚本使用本机 Chrome。

## 页面

- 五维信号：居民居净/GDP、京沪住户贷款、M2、香港出清参照。
- 全国年度双轴资产负债表、月度去杠杆与中长期贷款余额月差。
- 六个内地城市和香港的价格 / 环比；京沪住户分项；香港售价、租金、A/B/C 类回报率和成交。
- 流动性、通胀、名义/实际GDP、居民信心与储户问卷。
- 全国供给出清，默认折叠的来源审计明细。

图表支持范围选择、精确期间悬浮数据、十字准线、图例开关、零轴/阈值。默认炭黑，支持本地记忆纸白浅色模式。

## 数据边界

1. 内地房价及部分宏观为国家统计局/央行数据经东财免费接口转发，不能称作100%官方直连。2021年内峰值归一为100采用连续环比链式换算，不混用不同定基序列。
2. 香港数据官方直连RVD：售价/租金 All Classes（1999=100）；住宅A/B/C类回报率分别保留，无综合回报率。成交总宗数明确为一手+二手。
3. 全国住户人民币，京沪本外币折合人民币，深圳为人民币年内流量。余额月差不是官方新增贷款流量。
4. 京沪旧表结构不同：北京2024年及以前逐月文件，2025年起全年并列。上海2024年起目录已核验；可由月末余额减YTD增减精确恢复上一年12月基数。2023-11基数未取得时，上海24个月视窗首月同比为空，不插值。详见本轮验收报告。
5. 居净/GDP是自定义资产负债表代理指标，使用同季度末余额/GDP TTM，不是官方悲观调查。
6. 上海网签与样本租金收益率为用户提供网页核验补充；原始网页链接仍待补，单列MANUAL，不冒充官方API。

## 增量与恢复

`data/history/indicators_history.json` 按指标/期间幂等upsert，失败值不覆盖成功历史。封账全国年度不重拉；京沪已入库旧月不重拉，增量仅更新最新1–2月（北京年表文件包含该年全部月列）。内地价格接口加最新两月过滤；香港官方仅提供整张累计XLS，因此每轮下载4个文件，文件内已封账记录幂等合并，不能声称按月网络增量。

抓取错误通过逐模块容错记录；发布质量门禁失败保留原页面。海外Actions访问国内官网失败时，可本地更新后人工推送已验证轻量JSON和docs。原始缓存、运行日志、截图不入Git。GitHub Actions提供手动及月度更新模板，不自动创建仓库。

### V4.2 本地增量库

- 手记追加到 `data/research_notes.json` 的 `notes`，以 `timestamp` 或 `date` 倒序展示，最新一条默认展开。
- 沪杭网签按年月追加到 `data/cross_validation_series.json`，约数记录写 `"approx": true`。
- 房见记录按楼盘追加到 `data/bellwether_compounds.json` 的 `monthly_transactions`，填入 `period`、`avg_price_wan`、`range_wan` 和 `source`，并标记 `"source_kind": "fangjian"`。累计三个不同月份后展示走势。
- 执行 `python3 scripts/update_and_build.py --build-only` 可从本地库及现有宏观快照重建看板。综合评分在加载时从快照计算，具体分值和当前证据见评分弹窗。

### 中指百城二手住宅

常规增量采集包含中指研究院公开页面。每月 1 日的任务运行 `python3 scripts/update_and_build.py --cih-only`，从发布源获取当期并刷新静态看板。全国展示近 12 个月，六城按月累积到 `data/history/indicators_history.json`。中指采用固定样本小区挂牌价，房见与盲牤采用成交样本，分别展示所属月和变化幅度。
