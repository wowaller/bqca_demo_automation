import os
import time
from google.cloud import geminidataanalytics_v1alpha as geminidataanalytics

# 配置信息
PROJECT_ID = "binggang-lab"
LOCATION = "global"
TPC_DS_AGENT_ID = "agent_43f5970c-5ca6-47b1-8871-11615bf9e88a"
GA4_DATASET_PROJECT = "bigquery-public-data"
GA4_DATASET_ID = "ga4_obfuscated_sample_ecommerce"

# 完整的资源路径
TPC_DS_AGENT_PATH = f"projects/{PROJECT_ID}/locations/{LOCATION}/dataAgents/{TPC_DS_AGENT_ID}"

def test_tpc_ds_agent():
    """测试 TPC-DS Agent (多零售业务场景)"""
    print("\n=== 开始展示 TPC-DS Agent 零售问答能力 ===")
    
    client = geminidataanalytics.DataChatServiceClient()
    
    # 场景 1：客户分层与异常退货监控；场景 2：地理维度畅销品偏好分析
    questions = [
        "哪些客户在 2001 年的退货率超过了 20%？他们的总退货金额是多少？",
        "帮我分析 2001 年在 TN 州（田纳西州）最受欢迎的 5 个商品类别是哪些？并列出它们的总销售额。"
    ]
    
    for q in questions:
        print(f"\n提问: {q}")
        try:
            message = geminidataanalytics.Message()
            message.user_message.text = q
            
            parent = f"projects/{PROJECT_ID}/locations/{LOCATION}"
            
            request = geminidataanalytics.ChatRequest(
                parent=parent,
                messages=[message],
                data_agent_context=geminidataanalytics.DataAgentContext(
                    data_agent=TPC_DS_AGENT_PATH
                )
            )
            
            print("回答 (流式):")
            stream = client.chat(request=request)
            for response in stream:
                print(response)
                
        except Exception as e:
            print(f"调用失败: {e}")

def create_ga4_agent():
    """创建 GA4 Agent (包含 Verified Queries 提升准确性)"""
    print("\n=== 开始创建加强版的 GA4 Agent ===")
    
    client = geminidataanalytics.DataAgentServiceClient()
    
    datasource_references = {
        "bq": {
            "table_references": [
                {
                    "project_id": GA4_DATASET_PROJECT,
                    "dataset_id": GA4_DATASET_ID,
                    "table_id": "events_*"
                }
            ]
        }
    }
    
    system_instruction = """
    你是一个针对电商独立站流量与转化分析的智能助手。
    本数据集源自 Google Analytics 4 (GA4) 对 Google 官方品牌商品店的导出数据。
    
    核心业务名词：
    - 会话 (Session): 通过提取 event_params 中的 ga_session_id 来标识。
    - 漏斗事件: view_item (浏览), add_to_cart (加购), begin_checkout (结算), purchase (购买)。
    - 流量来源: collected_traffic_source.manual_source 和 manual_medium。
    
    业务分析逻辑：
    1. 漏斗转化逻辑：关注用户在同一个会话内，按照 浏览 -> 加购 -> 结算 -> 购买 的严格时间顺序推进的转化率。
    2. 归因分析逻辑：采用事件级归因，直接统计发生 purchase 事件时所记录的采集流量来源。
    
    数据约束与默认规则：
    - 默认时间范围为 2020 年 11 月的全月数据。如果问题中未指定时间，所有的 SQL 查询都应当自动带上 _TABLE_SUFFIX BETWEEN '20201101' AND '20201130' 的条件。
    """
    
    # 引入 Golden SQL 作为 Example Queries
    example_queries = [
        {
            "natural_language_question": "请分析 2020 年 11 月用户从浏览商品到最终购买的漏斗转化率。",
            "sql_query": """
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
            """
        },
        {
            "natural_language_question": "哪些营销渠道（Source/Medium）带来的购买用户最多，贡献的销售额最高？",
            "sql_query": """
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
            """
        }
    ]
    
    # 构建发布上下文
    published_context = {
        "system_instruction": system_instruction,
        "datasource_references": datasource_references,
        "example_queries": example_queries
    }
    
    data_agent = geminidataanalytics.DataAgent(
        display_name="GA4 高级分析助手 (With Verified Queries)",
        description="嵌入了高阶归因与漏斗 SQL 逻辑的智能助手",
        data_analytics_agent={
            "published_context": published_context
        }
    )
    
    try:
        print("发送 Agent 创建/更新请求中...")
        operation = client.create_data_agent(
            parent=f"projects/{PROJECT_ID}/locations/{LOCATION}",
            data_agent=data_agent
        )
        print("等待后端生效...")
        response = operation.result()
        print(f"GA4 加强版 Agent 准备就绪！ID: {response.name}")
        return response.name
    except Exception as e:
        print(f"创建加强版助手失败: {e}")
        return None

def verify_ga4_agent(agent_path):
    """验证新助手的专业度 (考察归因分析)"""
    if not agent_path:
        print("\n无法执行高级验证流程。")
        return
        
    print(f"\n=== 测试归因分析黄金通道 ({agent_path}) ===")
    
    question = "哪些营销渠道（Source/Medium）带来的购买用户最多，贡献的销售额最高？"
    print(f"提问: {question}")
    
    try:
        client = geminidataanalytics.DataChatServiceClient()
        message = geminidataanalytics.Message()
        message.user_message.text = question
        
        parent = f"projects/{PROJECT_ID}/locations/{LOCATION}"
        
        request = geminidataanalytics.ChatRequest(
            parent=parent,
            messages=[message],
            data_agent_context=geminidataanalytics.DataAgentContext(
                data_agent=agent_path
            )
        )
        
        print("回答 (流式展示渠道 ROI 数据):")
        stream = client.chat(request=request)
        for response in stream:
            print(response)
            
    except Exception as e:
        print(f"归因流验证失败: {e}")

if __name__ == "__main__":
    # 1. 运行全面正向的 TPC-DS 演示
    test_tpc_ds_agent()
    
    # 2. 嵌入 Golden SQL 创建高精度的 GA4 Agent
    new_agent_path = create_ga4_agent()
    
    # 3. 通过渠道归因问题验证其响应
    verify_ga4_agent(new_agent_path)
