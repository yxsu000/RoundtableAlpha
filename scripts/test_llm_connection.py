"""快速测试 LLM 连接是否正常"""
import sys
from pathlib import Path

# 确保项目根目录在 sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from src.llm import create_llm_client

def main():
    print("=" * 50)
    print("LLM 连接测试")
    print("=" * 50)

    # 1. 创建客户端
    try:
        client = create_llm_client()
        print(f"✅ 客户端创建成功: {client.__class__.__name__}")
        print(f"   模型: {client.model}")
        print(f"   Base URL: {getattr(client, 'base_url', 'N/A')}")
    except Exception as e:
        print(f"❌ 客户端创建失败: {e}")
        return

    # 2. 发送测试请求
    print("\n发送测试消息...")
    try:
        response = client.chat_with_system("你是一个助手", "你好，请用一句话回复：你是谁？")
        print(f"✅ 收到回复:\n   {response[:200]}")
    except Exception as e:
        print(f"❌ 请求失败: {e}")
        return

    print("\n" + "=" * 50)
    print("🎉 LLM 配置正常，可以使用！")
    print("=" * 50)

if __name__ == "__main__":
    main()
