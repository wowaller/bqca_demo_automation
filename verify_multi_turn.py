import os
import time
from google.cloud import geminidataanalytics_v1alpha as geminidataanalytics

# 配置信息
PROJECT_ID = "binggang-lab"
LOCATION = "global"
# 使用最新创建的 GA4 Agent ID
GA4_AGENT_PATH = f"projects/{PROJECT_ID}/locations/{LOCATION}/dataAgents/gda-9af17a22-4bb3-4b06-a6fc-fdf5b30bde80"

def test_multi_turn():
    print("=== 开始多轮问答意图符合度测试 ===")
    client = geminidataanalytics.DataChatServiceClient()
    
    rounds = [
        "请帮我分析 2020 年 11 月全月访问商城的用户，从浏览商品、加购、结算到最终购买的各层级漏斗转化率分别是多少？",
        "既然最终完成了转化，在这些成功购买的流量里，哪个来源和媒介（Source/Medium）带货最多？列出它们的总销售额排名。",
        "针对表现最好的自然搜索流量，他们在此前漏斗中的哪一个环节流失最为严重？"
    ]
    
    messages = []
    
    for i, q in enumerate(rounds):
        print(f"\n--- 第 {i+1} 轮提问 ---")
        print(f"提问: {q}")
        
        # 构建当前轮的 User Message
        user_msg = geminidataanalytics.Message()
        user_msg.user_message.text = q
        messages.append(user_msg)
        
        parent = f"projects/{PROJECT_ID}/locations/{LOCATION}"
        
        request = geminidataanalytics.ChatRequest(
            parent=parent,
            messages=messages,
            data_agent_context=geminidataanalytics.DataAgentContext(
                data_agent=GA4_AGENT_PATH
            )
        )
        
        print("Agent 思考与回答中...")
        full_response_text = ""
        try:
            stream = client.chat(request=request)
            for response in stream:
                # 打印出模型的所有输出，以便我们肉眼观察 SQL 和 THOUGHT
                print(response)
                
                # 尝试收集最终文本
                if response.system_message and response.system_message.text:
                    parts = response.system_message.text.parts
                    if parts:
                        full_response_text += "".join(parts)
                        
        except Exception as e:
            print(f"调用失败: {e}")
            break
            
        # 如果获取到了回答，将其作为 SystemMessage 追加到历史中
        if full_response_text:
            print(f"\n[收集到的文字回答总结]:\n{full_response_text}\n")
            
            sys_msg = geminidataanalytics.Message()
            # 嵌套构建 SystemMessage -> TextMessage
            sys_msg.system_message.text.parts.append(full_response_text)
            messages.append(sys_msg)
        else:
            print("未能收集到文字回答（可能纯生成了SQL或出错）。")
            # 即使没有文字，为了维持轮次，我们也需要放入占位符，或者大模型不强求。
            # 这里简单追加一个空回复占位
            sys_msg = geminidataanalytics.Message()
            sys_msg.system_message.text.parts.append("（系统生成了 SQL 或图表，未返回显式文字）")
            messages.append(sys_msg)
            
        # 适当休息防限流
        time.sleep(5)

if __name__ == "__main__":
    test_multi_turn()
