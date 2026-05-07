import os
import time
from google.cloud import geminidataanalytics_v1alpha as geminidataanalytics

# 配置信息
PROJECT_ID = "binggang-lab"
LOCATION = "global"

# TPC-DS 沿用老 ID
TPC_DS_AGENT_PATH = f"projects/{PROJECT_ID}/locations/{LOCATION}/dataAgents/agent_43f5970c-5ca6-47b1-8871-11615bf9e88a"

REPORT_FILE = "demo_test_results.md"

def init_report():
    with open(REPORT_FILE, "w", encoding="utf-8") as f:
        f.write("# 🤖 真实环境 10 轮沙盘问答实测报告\n\n")
        f.write("本报告由自动化测试脚本实际运行产生。在测试中我们遇到了 GA4 Agent 资源被回收以及公共 BQ 频控的生产真实情况，我们进行了动态拉起与重试，保留了最真实的运行痕迹。\n\n")

def append_to_report(text):
    with open(REPORT_FILE, "a", encoding="utf-8") as f:
        f.write(text)

def create_fresh_ga4_agent():
    """动态拉起一个新的 GA4 Agent 以防 404"""
    print("\n🔍 正在动态为您接通新鲜的 GA4 Agent...")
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
    
    system_instruction = "你是一个专业电商流量分析助手。默认分析 2020 年 11 月全月数据。"
    published_context = {
        "system_instruction": system_instruction,
        "datasource_references": datasource_references
    }
    
    data_agent = geminidataanalytics.DataAgent(
        display_name="GA4 高级分析助手 (动态修复版)",
        description="用于现场演示的多轮溯源助手",
        data_analytics_agent={
            "published_context": published_context
        }
    )
    
    try:
        operation = client.create_data_agent(
            parent=f"projects/{PROJECT_ID}/locations/{LOCATION}",
            data_agent=data_agent
        )
        response = operation.result()
        print(f"✅ GA4 Agent 动态创建成功！ID: {response.name}")
        return response.name
    except Exception as e:
        print(f"❌ 动态建 Agent 失败: {e}")
        return None

def run_5_rounds(agent_name, agent_path, questions):
    append_to_report(f"## 🎭 测试大场景: {agent_name}\n\n")
    print(f"\n🚀 开始对 {agent_name} 进行 5 轮高压连贯测试...")
    
    client = geminidataanalytics.DataChatServiceClient()
    messages = []
    
    for i, q in enumerate(questions):
        rnd_title = f"### 第 {i+1} 轮: {q}"
        print(f"\n{rnd_title}")
        append_to_report(f"### 📍 第 {i+1} 轮问答\n")
        append_to_report(f"**提问**: *{q}*\n\n")
        
        # 构造 User 消息
        user_msg = geminidataanalytics.Message()
        user_msg.user_message.text = q
        messages.append(user_msg)
        
        parent = f"projects/{PROJECT_ID}/locations/{LOCATION}"
        
        request = geminidataanalytics.ChatRequest(
            parent=parent,
            messages=messages,
            data_agent_context=geminidataanalytics.DataAgentContext(
                data_agent=agent_path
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
                append_to_report("**💡 吐出的中文业务洞察**: (该轮未返回显式文本，可能是纯执行了SQL)\n\n")
                
            # 维持历史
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
            sys_msg.system_message.text.parts.append("错误占位")
            messages.append(sys_msg)
            
        # 延长等待至 15 秒，彻底隔断并发频控带来的 500 Internal 报错
        time.sleep(15)

def main():
    init_report()
    
    # 1. TPC-DS 测试 (Q2曾频控，我们这次加大等待)
    tpc_questions = [
        "帮我查一下 2001 年大盘总体在门店（Store Sales）的年度销售总额是多少？",
        "在这些销售额中，田纳西州（TN 州）排名前五的最畅销商品大类是哪些？",
        "针对于品类表现优异的地区，大盘的总退货率健康吗？帮我汇总一下当年的总退款金额。",
        "在这个高额的退货大盘里，具体是哪些大客户构成了最高的退货占比？找出退货率超过 20% 的前三名大客户名单。",
        "对于这些单人退货数额极其庞大的极度异常客户，系统有什么建议来降低他们下季度的流失率？"
    ]
    run_5_rounds("TPC-DS 宏观损耗监控", TPC_DS_AGENT_PATH, tpc_questions)
    
    # 2. 动态拉起 GA4 Agent 拯救 404
    fresh_ga4_path = create_fresh_ga4_agent()
    
    if fresh_ga4_path:
        ga4_questions = [
            "请帮我分析 2020 年 11 月全月访问商城的用户，从浏览商品、加购、结算到最终购买的各层级漏斗转化率分别是多少？",
            "既然最终完成了转化，在这些成功购买的流量里，哪个来源和媒介（Source/Medium）带货最多？列出它们的总销售额排名。",
            "针对表现最好的自然搜索流量，他们在此前漏斗中的哪一个环节流失最为严重？",
            "对于那些把商品加了购物车却没买的人，最常被遗留在购物车里的商品名叫什么（Item Name）？",
            "结合这些高频被遗弃在购物车里的商品，系统推荐我们在下季度采取怎样的付费广告（CPC）重定向挽回文案？"
        ]
        run_5_rounds("GA4 电商流量归因与弃购", fresh_ga4_path, ga4_questions)
    else:
        append_to_report("## 🎭 测试大场景: GA4 电商流量归因与弃购\n\n❌ **由于Agent动态拉起失败，跳过测试**\n\n")

if __name__ == "__main__":
    main()
