# 旅行攻略生成 V3 接口版本实施计划

目标：把 V2 单文件 HTML 交付改为结构化 JSON 旅行计划，并在用户明确提供服务器接口后写入“我的旅行计划”。保留行程、POI 核验、路线、交通、餐饮、酒店、预算、天气、景点内部玩法、机位与来源等数据要求，不再生成 HTML，也不再发布 GitHub Pages。

## 实施步骤

1. 先编写 `tests/test_validate_guide.py`、`tests/test_save_plan.py`、`tests/test_tmap_cache.py`，覆盖结构校验、引用完整性、路线端点、每日三餐、默认禁止联网、显式提交与 HTTP 请求头。
2. 运行 `py -3.12 -m unittest discover -s tests -v`，确认测试因实现尚不存在而失败。
3. 创建 `references/travel-guide.schema.json`、`references/example-plan.json` 和 `scripts/validate_guide.py`，实现标准数据结构与跨字段业务校验。
4. 创建 `scripts/tmap_client.py` 和 `scripts/tmap_cache.py`，保留 V2 的腾讯地图精确 POI、详情、逆地理、路线与天气核验流程；密钥仅从参数或环境变量读取。
5. 创建 `scripts/save_plan.py`：默认只校验和预览；只有传入 `--commit`、完整 HTTPS 接口地址及令牌后才发送 JSON。以 `planId` 作为幂等键，只有 HTTP 2xx 才报告已保存。
6. 创建 `SKILL.md`、`agents/openai.yaml`、`references/knowledge-base.md`、`references/api-contract.md`，明确完整生成流程、知识库和调用边界；复制 V2 的途牛交通接口参考资料。
7. 运行全部单元测试、示例 JSON 校验、Skill 快速校验、UTF-8 中文抽查、乱码扫描、敏感信息扫描及 `git diff --check`。
8. 提交本地 Git 仓库，创建并推送公开仓库 `kbybbb806/travel-guide-skill-v3-api`，最后核验远端地址与默认分支。

## 接口边界

- Skill 不内置或猜测服务器域名、数据库表名、用户字段及响应字段。
- 请求体就是通过校验的完整旅行计划 JSON；用户归属由 `Authorization: Bearer ...` 令牌在服务端解析。
- 调用者通过 `--endpoint` 或 `TRAVEL_PLAN_API_URL` 提供完整接口地址，通过环境变量提供令牌。
- 服务端接口尚未提供时，Skill 仍可生成并验证本地 JSON，但不得声称已写入数据库。
