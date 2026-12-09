# 宏观观察台 · 重远投资观 × 大摩

独立、轻量、可离线查看的公开宏观数据看板。仅含公开宏观统计、城市金融统计与指数观察值；人工补充单列来源。没有账户连接、个人资料或凭据。本地交付没有创建远程仓库或推送，仓库可见性由管理员决定。

## 查看

双击 `docs/index.html` 即可。在线部署后优先读取同目录 `dashboard_data.json`，失败则回退内联数据；本地 `file://` 直接读取内联快照，无 CDN、网络字体或外部图表脚本。

六模块：红绿灯 KPI、居民净存款/GDP 双轴图、楼市与城市住户资产负债表、流动性/通胀/储户调查、MA60 风控、106字段可搜索审计表。支持深浅主题、SVG精确悬停提示、模块/状态筛选、手机布局。两项人工补充在对应槽位显示，仍保留自动槽位的原始待补状态。

## 一键更新

Python 3.9+、Node 18+；抓取依赖见 `requirements.txt`。

```bash
python3 -m pip install -r requirements.txt
python3 scripts/update_and_build.py --full-refresh  # 初始化或全历史校正
python3 scripts/update_and_build.py --incremental   # 默认模式
python3 scripts/update_and_build.py                 # 同上
python3 scripts/check_dashboard.py
python3 -m unittest discover -s tests -p 'test_*.py'
```

抓取脚本也可以独立运行，默认增量：

```bash
python3 scripts/fetch_monthly_chen_indicators.py --incremental
python3 scripts/fetch_monthly_chen_indicators.py --full-refresh
```

支持 `--as-of YYYY-MM-DD`，但历史 API 可能经过修订，此选项不构成PIT回测。抓取脚本支持 `--history-path` 指定共享历史库。主工程和独立目录的抓取脚本及历史库模块保持相同；主工程发现此独立目录时默认复用这里的历史库。

## 增量存储

- `data/history/indicators_history.json`：`indicator_id -> period -> {value,unit,status,source,notes,updated_at}`。缺少期间的待补字段只存在最新快照，不伪造历史日期。
- 同一指标/期间幂等更新；内容无变化不重写观察更新时间；失败或空值不覆盖已有有效数据。
- 封账年为当年前两年及以前，且央行该年度十二个月住户存款、贷款、活期、定期及其他、中长期余额全部存在、单位核对通过。增量从历史库恢复这些年份，不访问其年度目录/信贷表，且不改写已封账观测；仍访问最新总目录并更新最近两年。
- `--full-refresh` 强制重拉全部年度、允许历史修订更新。当前免费接口单次返回历史序列时仍接收该序列；不会为了省流量编造不受支持的增量 API。央行封账年度请求可确实省去。增量模式只请求LPR/融资买入最新一条，10Y国债使用官方中债曲线，不重复抓未使用的第三方国债全历史分页。
- `data/history/snapshots_index.json`：每天一条运行摘要，同日重跑更新同一条，不虚构过去运行记录。
- `data/public_latest.json`：轻量公开投影，不含原始响应、任务标识或机器路径；原始抓取缓存/完整中间文件只在本机，已被忽略。

## 口径

居民净存款/GDP是用户定义研究代理，不是官方情绪指数或居民净资产；年度余额匹配年度名义GDP，最新季度匹配滚动四季度名义GDP。样本最高仅指2015起可用序列。图中文字阶段标签为观察框架，不证明因果。

沪京使用本外币住户余额、同月同比，币种折算变化可能影响同比。深圳正文只有人民币YTD增减，不能推导余额同比。全国中长期贷款余额差不冒充官方新增流量。70城累计跌幅为四舍五入月环比链乘近似；不直接比较不同基年的定基指数。MVP只观察创业板战术规则，不执行交易；M2历史披露日期假设不属于经过审计的PIT资料。

`data/manual_supplements.json` 中两个初始值由需求方提供并称已核实：2026-11上海二手房网签26499套、2026年上海134热点板块平均租金回报率2.39%。明确记为 `source: web_verified`；本轮未提供原始链接，`source_url: null`，网页中提示待补链接、样本/毛净口径。它们不是本轮官方API返回，不能推广成全市住房总体收益率。

## GitHub Pages / Actions（尚未启用）

管理员先确认可见性与行情数据再分发许可。公开可读数据不自动意味着任意再分发许可。私有仓库的Pages可用性及站点可见性取决于GitHub账户方案，不保证私有仓库会提供私有站点。

创建远程仓库和首次推送由后续批准步骤完成。此目录本地已就绪。部署采用 Settings → Pages → Deploy from a branch → `main` / `docs`；工作流定期更新并提交这些静态文件。

`.github/workflows/update_dashboard.yml` 提供手动运行与每月18日02:00 UTC的定时模板。使用仓库内置 `GITHUB_TOKEN`，不硬编码凭据。海外runner可能无法访问国内官网：存在ERROR或有效字段明显下降时构建失败，不替换现有页面，也不提交失败结果。历史库保留已有有效观测；本机可重跑、审阅轻量公开变更后再同步。首次使用需确认Actions的仓库写权限及分支保护策略。

## 验证与体积

`check_dashboard.py` 提取全部内嵌script执行 `node --check`，比对内联/JSON一致性，检查外链资源和公开文件路径泄露。历史库约数百KiB，页面与展示JSON约数十KiB。`verification/`、完整中间快照、raw、日志、虚拟环境都被忽略，不提交。

抓取器中的Sina解码段源自AkShare（MIT，原有署名保留）；数据本身沿用对应提供方的使用条件。本项目不声称复制大摩专有模型。
