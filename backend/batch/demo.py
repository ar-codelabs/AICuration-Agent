"""
데모 시나리오 실행 스크립트
Usage: python demo.py <user_id> <query>
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent.curation_agent import curate


def run_demo():
    user_id = sys.argv[1] if len(sys.argv) > 1 else "user-A"
    query = sys.argv[2] if len(sys.argv) > 2 else "추천해줘"

    print(f"\n🎨 아트 큐레이션 데모")
    print(f"   사용자: {user_id}")
    print(f"   요청: {query}")
    print("-" * 50)

    result = curate(user_id, query)
    print(result)


def run_comparison_demo():
    """user-A vs user-B 비교 데모"""
    print("\n🎨 개인화 비교 데모: user-A vs user-B")
    print("=" * 60)

    for user_id in ["user-A", "user-B"]:
        print(f"\n[{user_id}] 추천 결과:")
        print("-" * 40)
        result = curate(user_id, "추천해줘")
        print(result)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--compare":
        run_comparison_demo()
    else:
        run_demo()
