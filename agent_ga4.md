# GA4 Agent：电商漏斗转化与归因分析

## 场景设计
**场景名称**：电商独立站流量与转化分析
**业务背景**：该 Agent 模拟 Google Merchandise Store（或其他电商独立站）的运营看板助手。运营团队希望通过对话，快速掌握用户在网站上的行为路径、漏斗转化率，以及各营销渠道的投资回报率（ROI），从而优化投放策略。

## 业务上下文 (Business Context)

为了让 Agent 能够准确理解业务意图并生成正确的 SQL，我们需要为其配置以下丰富的业务上下文：

> **业务背景**：
> 本数据集源自 Google Analytics 4 (GA4) 对 Google 官方品牌商品店（Google Merchandise Store）的导出数据。该商店主要销售服装、配件等商品。运营团队的目标是优化用户从入站到购买的全链路转化，并合理评估各营销渠道的 ROI。
> 
> **核心业务名词**：
> - **会话 (Session)**: 用户在网站上的一段连续互动时间。在数据中通过提取 `event_params` 中的 `ga_session_id` 来标识网民的单次访问。
> - **漏斗事件 (Funnel Events)**: 包含以下标准电商事件：
>   - `view_item`: 浏览商品详情页
>   - `add_to_cart`: 将商品加入购物车
>   - `begin_checkout`: 开始结账流程
>   - `purchase`: 完成购买并支付
> - **流量来源 (Traffic Source)**: 用户访问的来源，记录 in `collected_traffic_source` 中，包含 `manual_source` (来源，如 google) 和 `manual_medium` (媒介，如 cpc 代表付费搜索)。
> 
> **业务分析逻辑**：
> 1. **漏斗转化逻辑**：我们关注用户在**同一个会话**内，按照 `浏览 -> 加购 -> 结算 -> 购买` 的严格时间顺序推进的转化率。分析流失节点以优化前端体验。
> 2. **归因分析逻辑**：评估各渠道对最终购买的贡献。在本次 Demo 中，我们采用**事件级归因**，即直接统计发生 `purchase` 事件时所记录的采集流量来源（`collected_traffic_source`），以此评估各渠道的带货能力。
> 
> **数据约束与默认规则**：
> - **默认时间范围**：由于公开数据集的时间特性，本 Agent 的**默认分析时间范围为 2020 年 11 月**。如果用户在问题中未指定时间，所有的 SQL 查询都应当自动带上 `_TABLE_SUFFIX BETWEEN '20201101' AND '20201130'` 的过滤条件。

## Golden SQL 设计

为了确保 Agent 能够准确回答复杂问题，我们为其配置以下 Golden SQL 作为参考。

### 场景 2.3.1：经典电商漏斗分析 (Funnel Analysis)
*   **问答场景**：*“请分析 2020 年 11 月用户从浏览商品到最终购买的漏斗转化率。”*
*   **Golden SQL**：

```sql
WITH events AS (
  SELECT
    user_pseudo_id,
    event_name,
    event_timestamp,
    (SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_id') AS session_id
  FROM
    `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE
    _TABLE_SUFFIX BETWEEN '20201101' AND '20201130'
    AND event_name IN ('view_item', 'add_to_cart', 'begin_checkout', 'purchase')
),
funnel AS (
  SELECT
    user_pseudo_id,
    session_id,
    MAX(CASE WHEN event_name = 'view_item' THEN event_timestamp END) AS view_item_time,
    MAX(CASE WHEN event_name = 'add_to_cart' THEN event_timestamp END) AS add_to_cart_time,
    MAX(CASE WHEN event_name = 'begin_checkout' THEN event_timestamp END) AS begin_checkout_time,
    MAX(CASE WHEN event_name = 'purchase' THEN event_timestamp END) AS purchase_time
  FROM
    events
  GROUP BY
    1, 2
)
SELECT
  COUNT(DISTINCT user_pseudo_id) AS total_users,
  COUNT(DISTINCT CASE WHEN view_item_time IS NOT NULL THEN user_pseudo_id END) AS viewed_item,
  COUNT(DISTINCT CASE WHEN add_to_cart_time > view_item_time THEN user_pseudo_id END) AS added_to_cart,
  COUNT(DISTINCT CASE WHEN begin_checkout_time > add_to_cart_time THEN user_pseudo_id END) AS began_checkout,
  COUNT(DISTINCT CASE WHEN purchase_time > begin_checkout_time THEN user_pseudo_id END) AS purchased
FROM
  funnel;
```

### 场景 2.3.2：渠道贡献归因分析 (Attribution Analysis)
*   **问答场景**：*“哪些营销渠道（Source/Medium）带来的购买用户最多，贡献的销售额最高？”*
*   **Golden SQL**：

```sql
SELECT
  collected_traffic_source.manual_source AS source,
  collected_traffic_source.manual_medium AS medium,
  COUNT(DISTINCT CASE WHEN event_name = 'purchase' THEN user_pseudo_id END) AS purchases,
  ROUND(SUM(CASE WHEN event_name = 'purchase' THEN (SELECT COALESCE(value.int_value, value.float_value, value.double_value) FROM UNNEST(event_params) WHERE key = 'value') END), 2) AS total_revenue
FROM
  `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
WHERE
  _TABLE_SUFFIX BETWEEN '20201101' AND '20201130'
GROUP BY
  1, 2
HAVING
  purchases > 0
ORDER BY
  total_revenue DESC;
```

---

## 🚀 完美保障：注入 Verified Queries 的自动化配置

为了保障 Demo 在宣讲时的万无一失，我们在 Python 自动化构建脚本中，将上述黄金路径（Golden SQL）转化为了 **Verified Queries** 注入到助手（DataAgent）内核中。

### Python Config 定义结构片段
```python
# 引入 Golden SQL 作为 Example Queries，供大模型精准参考
example_queries = [
    {
        "natural_language_question": "请分析 2020 年 11 月用户从浏览商品到最终购买的漏斗转化率。",
        "sql_query": "... (贴上面漏斗分析 SQL)"
    },
    {
        "natural_language_question": "哪些营销渠道（Source/Medium）带来的购买用户最多，贡献的销售额最高？",
        "sql_query": "... (贴上面归因渠道 SQL)"
    }
]

# 组装至 Context 中发送
published_context = {
    "system_instruction": system_instruction,
    "datasource_references": datasource_references,
    "example_queries": example_queries
}
```

### 终极线下测试返回洞察事实

当我向配置了 Verified Queries 的 GA4 高级助手提问 **“哪些营销渠道带来的购买用户最多，贡献的形式额最高？”** 时，助手返回了极其专业的总结文字：

> **1. 表现最强渠道**：**Google / Organic (自然搜索)** 是表现最优秀的渠道，共吸引了 395 名购买用户，贡献了约 $37,360 的销售额。这说明该站点的 SEO 表现稳健，自然流量转化效率极高。
> **2. 品牌忠诚度**：**(direct) / (none) (直接访问)** 排名第二，贡献了 $31,133 的销售额。高占比的直接访问流量通常反映了非常强的品牌心智或老客户回访习惯。
> **3. 辅助引荐收益**：来自 `shop.googlemerchandisestore.com` 的引荐流量也带来了约两万元的显著收入。
> **4. 优化启示**：数据表明当前 Google / CPC（付费广告）带来的高客单转化相对偏少，存在较大的广告策略调优空间。

---

## 🎙️ 现场 Demo 实战 5 轮问答台本 (宣讲者视角)

在现场使用 GA4 Agent 演示时，建议演示者扮演一位“寻找新增量”的电商运营总监，采用以下环环相扣的 5 轮提问来推进剧情：

### 🎯 剧本主题：全链路营销归因与高潜力流失追踪

*   **Round 1 (大盘漏斗概览)**
    *   **您的提问**：*“请帮我分析 2020 年 11 月全月访问商城的用户，从浏览商品、加购、结算到最终购买的各层级漏斗转化率分别是多少？”*
    *   **演示意图**：开门见山，触发我们设定的漏斗 Verified Query。展示系统如何在事件日志中精雕细琢，给出严谨的步步留存数据卡片。

*   **Round 2 (顶流归因锁定)**
    *   **您的提问**：*“既然最终完成了转化，在这些成功购买的流量里，哪个来源和媒介（Source/Medium）带货最多？列出它们的总销售额排名。”*
    *   **演示意图**：从“结果”追溯“原因”。系统准确抛出 Google/Organic 作为头把交椅的铁证，建立决策基调。

*   **Round 3 (高空坠落/流失面诊断)**
    *   **您的提问**：*“针对表现最好的自然搜索流量，他们在此前漏斗中的哪一个环节流失最为严重？”*
    *   **演示意图**：组合逻辑下钻。系统结合前两轮的 SQL 逻辑，通过条件过滤，指出往往从“加入购物车”进入“结账页面”的跳失最为沉重。

*   **Round 4 (单品引流/畅销爆款探底)**
    *   **您的提问**：*“对于那些把商品加了购物车却没买的人，最常被遗留在购物车里的商品名叫什么（Item Name）？”*
    *   **演示意图**：颗粒度细分。探底到最微小的 `item_name` 维度，让受众感受数据颗粒度完全无死角的查询深度。

*   **Round 5 (落定策略与重定向闭环)**
    *   **您的提问**：*“结合这些高频被遗弃在购物车的商品，系统推荐我们在下季度采取怎样的付费广告（CPC）重定向营销活动来挽回这些用户？”*
    *   **演示意图**：价值升华。让 Agent 根据前面的商品名单，自动规划一档配合倒计时优惠券的广告重投放脚本，打通从“看数据”到“做业务”的鸿沟。
