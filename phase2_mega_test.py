import os
import time
from google.cloud import geminidataanalytics_v1alpha as geminidataanalytics

# 配置信息
PROJECT_ID = "binggang-lab"
LOCATION = "global"

# 牢牢锁定那两个战斗力最强的 Agent
TPC_DS_AGENT_PATH = f"projects/{PROJECT_ID}/locations/{LOCATION}/dataAgents/agent_43f5970c-5ca6-47b1-8871-11615bf9e88a"
GA4_AGENT_PATH = f"projects/{PROJECT_ID}/locations/{LOCATION}/dataAgents/gda-0d7cf863-b0c1-4944-a7ff-404e283650b9"

REPORT_FILE = "phase2_test_results.md"

def init_report():
    with open(REPORT_FILE, "w", encoding="utf-8") as f:
        f.write("# 🎭 零售沙盘二阶段：高净值透视与交叉销售穿透报告\n\n")
        f.write("本报告由二期自动化高阶脚本连续测打产生，聚焦监控促销尖峰、抓取巨富多金渠道、以及摸底商品搭售等深水区零售命题。\n\n")

def append_to_report(text):
    with open(REPORT_FILE, "a", encoding="utf-8") as f:
        f.write(text)

def run_5_rounds(agent_name, agent_path, questions):
    append_to_report(f"## 💥 测试波次大场景: {agent_name}\n\n")
    print(f"\n🚀 开始对 {agent_name} 进行 Phase 2 新剧本 5 轮极限打通...")
    
    client = geminidataanalytics.DataChatServiceClient()
    messages = []
    
    for i, q in enumerate(questions):
        rnd_title = f"### 二期第 {i+1} 轮: {q}"
        print(f"\n{rnd_title}")
        append_to_report(f"### 📍 第 {i+1} 轮精密攻防\n")
        append_to_report(f"**提问**: *{q}*\n\n")
        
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
                append_to_report("**💡 吐出的中文业务洞察**: (本轮生成了数据或图表，未提供直接长文)\n\n")
                
            sys_msg = geminidataanalytics.Message()
            if full_text:
                sys_msg.system_message.text.parts.append(full_text)
            else:
                sys_msg.system_message.text.parts.append("分析完毕。")
            messages.append(sys_msg)
            
        except Exception as e:
            err_msg = f"该轮执行失败: {e}"
            print(err_msg)
            append_to_report(f"❌ **执行出错**: {err_msg}\n\n")
            sys_msg = geminidataanalytics.Message()
            sys_msg.system_message.text.parts.append("错误占位")
            messages.append(sys_msg)
            
        # 冷却 15 秒秒控防 BigQuery 反弹熔断
        time.sleep(15)

def main():
    init_report()
    
    # TPC-DS 二波剧本
    tpc_questions = [
        "帮我查一下 2001 年大盘在门店端（Store Sales）的 11 月份各天销售额，哪几天的日销售额发生了极其显眼的激增？",
        "针对于销售额最高的那几天，贡献最大的前五大商品品类是哪些？这与大促相关吗？",
        "这些大卖的品类在田纳西州（TN 州）当天带来了多少退款损耗？",
        "找出 2001 年度在 TN 州单次客单价最高的前 3 名大客户名单。",
        "针对这些高净值且对促销敏感的黄金大客户，系统推荐我们在下个大促季采用怎样的会员留存专案？"
    ]
    run_5_rounds("TPC-DS 促销售峰与巨富忠诚度", TPC_DS_AGENT_PATH, tpc_questions)
    
    # 彻底平复底座 BQ 的长尾负载
    time.sleep(20)
    
    # GA4 二波剧本
    ga4_questions = [
        "请帮我分析 2020 年 11 月全月中，客单价（Average Order Value）表现最高的前三个流量来源和媒介是什么？",
        "针对这个客单价破局的流量来源，他们光顾的核心高价值单品是什么？",
        "购买了这些高价值单品的用户，从浏览到完成支付，平均会触发多少次浏览事件？（长链决策摸底）",
        "凡是买了上述核心爆款的用户，他们最常顺带一起加购打包带走的周边辅助伴侣单品叫什么名字？",
        "结合这份爆款+周边的零售事实，系统推荐我们在独立站首页布置怎样的交叉销售（Cross-sell）捆绑卡片文案？"
    ]
    run_5_rounds("GA4 高客单渠道与交叉搭售", GA4_AGENT_PATH, ga4_questions)
    
    print("\n🎉 史诗级终战：二波 10 轮连环大考全部吐出完毕。")
    print(f"零售实战真迹已完满沉淀在 `{REPORT_FILE}` 中！")

if __name__ == "__main__":
    main()
