import os
import time
from google.cloud import geminidataanalytics_v1alpha as geminidataanalytics
from google.protobuf.field_mask_pb2 import FieldMask

# 配置信息
PROJECT_ID = "binggang-lab"
LOCATION = "global"

# 死锁用户锁定或正在使用的 GA4 Agent
TARGET_AGENT_PATH = f"projects/{PROJECT_ID}/locations/{LOCATION}/dataAgents/gda-0d7cf863-b0c1-4944-a7ff-404e283650b9"

REPORT_FILE = "demo_test_results.md"

def append_to_report(text):
    with open(REPORT_FILE, "a", encoding="utf-8") as f:
        f.write(text)

def patch_agent():
    print(f"\n🔍 正在原位带有 FieldMask 的升级 Agent: {TARGET_AGENT_PATH}")
    client = geminidataanalytics.DataAgentServiceClient()
    
    datasource_references = {
        "bq": {
            "table_references": [
                {
                    "project_id": "bigquery-public-data",
                    "dataset_id": "ga4_obfuscated_sample_ecommerce",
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
    
    数据约束与默认规则：
    - 默认时间范围为 2020 年 11 月的全月数据。如果问题中未指定时间，所有的 SQL 查询都应当自动带上 _TABLE_SUFFIX BETWEEN '20201101' AND '20201130' 的条件。
    """
    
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
    
    published_context = {
        "system_instruction": system_instruction,
        "datasource_references": datasource_references,
        "example_queries": example_queries
    }
    
    # 构造含 name 的 DataAgent 原位覆盖
    data_agent = geminidataanalytics.DataAgent(
        name=TARGET_AGENT_PATH,
        data_analytics_agent={
            "published_context": published_context
        }
    )
    
    # 使用 FieldMask 明确告诉云端：我们要更新的只是 published_context
    mask = FieldMask(paths=["data_analytics_agent.published_context"])
    
    try:
        operation = client.update_data_agent(data_agent=data_agent, update_mask=mask)
        response = operation.result()
        print(f"✅ 原位 Patch 成功！当前属性已更新。")
        return True
    except Exception as e:
        print(f"❌ 原位 Patch 失败: {e}")
        return False

def run_5_rounds():
    append_to_report("\n---\n## 🎭 修复回归测试: GA4 (植入高精 Verified Queries 版)\n\n")
    print(f"\n🚀 开始对 GA4 进行回归连贯演练...")
    
    client = geminidataanalytics.DataChatServiceClient()
    messages = []
    
    questions = [
        "请帮我分析 2020 年 11 月全月访问商城的用户，从浏览商品、加购、结算到最终购买的各层级漏斗转化率分别是多少？",
        "既然最终完成了转化，在这些成功购买的流量里，哪个来源和媒介（Source/Medium）带货最多？列出它们的总销售额排名。",
        "针对表现最好的自然搜索流量，他们在此前漏斗中的哪一个环节流失最为严重？",
        "对于那些把商品加了购物车却没买的人，最常被遗留在购物车里的商品名叫什么（Item Name）？",
        "结合这些高频被遗弃在购物车里的商品，系统推荐我们在下季度采取怎样的付费广告（CPC）重定向挽回文案？"
    ]
    
    for i, q in enumerate(questions):
        rnd_title = f"### 定点回归第 {i+1} 轮: {q}"
        print(f"\n{rnd_title}")
        append_to_report(f"### 📍 定点回归第 {i+1} 轮问答\n")
        append_to_report(f"**提问**: *{q}*\n\n")
        
        user_msg = geminidataanalytics.Message()
        user_msg.user_message.text = q
        messages.append(user_msg)
        
        parent = f"projects/{PROJECT_ID}/locations/{LOCATION}"
        request = geminidataanalytics.ChatRequest(
            parent=parent,
            messages=messages,
            data_agent_context=geminidataanalytics.DataAgentContext(
                data_agent=TARGET_AGENT_PATH
            )
        )
        
        full_text = ""
        sql_captured = ""
        
        try:
            stream = client.chat(request=request)
            for response in stream:
                if response.system_message and response.system_message.analysis:
                    sql = response.system_message.analysis.sql_query
                    if sql and sql not in sql_captured:
                        sql_captured += sql + "\n"
                        
                if response.system_message and response.system_message.text:
                    parts = response.system_message.text.parts
                    if parts:
                        full_text += "".join(parts)
                        
            print(f"完成对话获取。")
            
            if sql_captured:
                append_to_report("**📡 拦截生成的底座 SQL**:\n```sql\n" + sql_captured + "\n```\n\n")
                
            if full_text:
                append_to_report("**💡 吐出的中文业务洞察**:\n" + full_text + "\n\n")
            else:
                append_to_report("**💡 吐出的中文业务洞察**: (该轮未返回文本)\n\n")
                
            sys_msg = geminidataanalytics.Message()
            if full_text:
                sys_msg.system_message.text.parts.append(full_text)
            else:
                sys_msg.system_message.text.parts.append("分析结束。")
            messages.append(sys_msg)
            
        except Exception as e:
            err_msg = f"该轮执行失败: {e}"
            print(err_msg)
            append_to_report(f"❌ **执行出错**: {err_msg}\n\n")
            sys_msg = geminidataanalytics.Message()
            sys_msg.system_message.text.parts.append("错误")
            messages.append(sys_msg)
            
        time.sleep(15)

def main():
    if patch_agent():
        run_5_rounds()
        print("\n🎉 定点修复回归测试收工！请前往 `demo_test_results.md` 检阅纯正成果！")
    else:
        print("停止回归，因原地升级未遂。")

if __name__ == "__main__":
    main()
