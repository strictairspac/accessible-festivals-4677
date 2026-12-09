# 晴棚节场·展道通行确认

露天活动的无障碍领路岗把巡测净宽和坡度换算到统一量纲。雨后更新与测绘 App 换版同时发生，未知格式只进入复测名单。

交接结果为带明确测量来源或待实地复测状态的无障碍展道指引。

## 本地运行

使用 Python 3.11.2。应用只依赖标准库，SQLite 以 WAL 模式保存状态。
在新数据文件上运行演示。命令接受 JSON 文件，也可使用 `-` 从标准输入读取。

```sh
export CATALOG_DB=data/example.sqlite3
python3 -m app seed
python3 -m app demo
python3 -m app --actor demo-viewer --role viewer search examples/query.json
python3 -m app --actor demo-viewer --role viewer search examples/dirty-query.json
python3 -m app operate examples/operation.json --key sample-operation
python3 -m app --actor demo-viewer --role viewer search examples/after-query.json
python3 -m app deltas --limit 4
python3 -m unittest
```

正常样例首条结果为 `FA-WALK`。异常样例结果为空或需澄清。
可在已配置 pytest 的测试环境中运行 `pytest -q`。

## 业务流程

- 接收志愿者旧版通道巡测。
- 换算为毫米与坡度基点。
- 核对最新版是否可采信。
- 上报雨后净宽收缩。
- 搜索读回更新后的可确认展道。

## 同分钟读数与复测名单

- 同分钟多岗读数先换算到统一量纲再判等：等值（如 100 厘米与 1000 毫米）不冲突，
  净宽、坡度和铺装都达标的展道照常放行；只有实测不一致（如 95 厘米与 85 厘米）才转复测。
- 断网恢复后允许补传同分钟的晚到记录，但不得倒退到更早的分钟；
  重试按同分钟等值读数幂等确认，不重复登记。
- 复测名单（`allow_review` 结果中 `pending_manual_review` 条目）按派人优先级排序：
  无绕行的唯一入口优先，受影响轮椅数次之，可绕行入口最后；领路岗按首项派人。
  展道记录可用 `wheelchairs` 和 `detour_minutes` 字段声明依赖轮椅数与绕行分钟数。
- 名单回读性能：256 条展道、8 人并发查看时 P95 ≤ 120 毫秒，由 `tests/test_review.py` 覆盖。

## HTTP 服务

通过环境变量传入三枚不同、长度至少 24 位的 ASCII 令牌。
`viewer` 可查询和反馈，`editor` 可导入和预演，`publisher` 可发布、回滚和审计。
`CATALOG_DB` 指定本地 SQLite 文件。`CATALOG_PORT` 可覆盖 Compose 的宿主机端口。

```sh
export CATALOG_VIEWER_TOKEN=$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')
export CATALOG_EDITOR_TOKEN=$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')
export CATALOG_PUBLISHER_TOKEN=$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')
docker compose up --build -d
```

默认 Compose 端口为 19824，健康检查为 `/healthz`。本地可运行 `python3 -m app serve --seed`。
可用接口见 [HTTP 字段](docs/http.md)，上线与回滚规则见 [变更发布](docs/releases.md)。

## 目录结构

```text
app/                  Python 应用入口、命令和 HTTP 服务
  access.py           三角色授权与请求身份
  cli*.py             JSON 子命令、输入解析和错误退出
  http_api.py         ThreadingHTTPServer 与请求并发上限
  protocol.py         版本化 HTTP 路由及 JSON 请求边界
  db.py / schema.py   SQLite WAL 初始化、事务和表约束
  inventory.py        有序输入、软撤回与草稿快照
  postings.py         版本化倒排词项及增量更新
  releases.py         发布代次、校验与回滚
  release_checks.py   样例预演及校验签名
  search.py           请求读取固定代次并分发给领域引擎
  mutations.py        在同一事务内执行领域操作和重新发布
  feedback.py        曝光与反馈登记
  journal.py         幂等回执和审计事件
  domain/            本业务查询、写入规则与演示数据
    contracts.py    项目约定、演示数据和可用操作
    engine.py       在线检索、推荐或答案选择
    workflow.py     业务变更校验及生成记录变更
    access_records.py 查询和写入共用的业务规则
tests/               unittest 业务规则、并发、发布与端到端测试
examples/            正常查询、异常查询和上线操作 JSON
docs/                HTTP 合约和发布运行说明
Dockerfile           固定到 Python 3.11.2 的基础镜像
compose.yaml         API 服务和 SQLite 命名卷
requirements.txt     空依赖清单
pyproject.toml       工程元数据和可选 pytest 发现配置
```
