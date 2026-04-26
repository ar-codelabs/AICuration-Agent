"""
시청 이력을 AgentCore Memory에 적재
invoke_agent를 ThreadPoolExecutor + timeout으로 감싸서 블로킹 방지

Usage: python3 art-curation-ai/backend/batch/load_memory.py
"""
import json, boto3, time, uuid, os
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout

REGION        = "us-east-1"
AGENT_ID      = os.environ.get("AGENT_ID", "")
AGENT_ALIAS   = os.environ.get("AGENT_ALIAS_ID", "")
HISTORY_TABLE = "art-viewing-history"
SAMPLE_DIR    = Path(__file__).parent.parent.parent / "sample_data"
CALL_TIMEOUT  = 25   # 초 — 이 안에 응답 없으면 포기하고 다음으로

dynamodb         = boto3.resource("dynamodb", region_name=REGION)
bedrock_agent_rt = boto3.client("bedrock-agent-runtime", region_name=REGION)


def _invoke_and_drain(session_id: str, memory_id: str, text: str) -> str:
    """invoke_agent 호출 후 스트림 완전 소비 (별도 스레드에서 실행)"""
    resp = bedrock_agent_rt.invoke_agent(
        agentId=AGENT_ID,
        agentAliasId=AGENT_ALIAS,
        sessionId=session_id,
        memoryId=memory_id,
        inputText=text,
        enableTrace=False,
    )
    result = ""
    for event in resp.get("completion", []):
        if "chunk" in event:
            b = event["chunk"].get("bytes", b"")
            result += b.decode("utf-8") if isinstance(b, bytes) else ""
    return result


def write_memory_event(uid: str, event_text: str) -> bool:
    """타임아웃 보호된 Memory 이벤트 저장"""
    session_id = f"hist-{uid}-{uuid.uuid4().hex[:8]}"
    memory_id  = f"mem-{uid}"

    with ThreadPoolExecutor(max_workers=1) as ex:
        future = ex.submit(_invoke_and_drain, session_id, memory_id, event_text)
        try:
            future.result(timeout=CALL_TIMEOUT)
            return True
        except FutureTimeout:
            future.cancel()
            raise RuntimeError(f"타임아웃 ({CALL_TIMEOUT}s)")


def main():
    data = json.loads((SAMPLE_DIR / "dummy_viewing_logs.json").read_text(encoding="utf-8"))
    history_table = dynamodb.Table(HISTORY_TABLE)

    print("=" * 55)
    print("시청 이력 → AgentCore Memory 적재")
    print(f"Agent: {AGENT_ID} / Alias: {AGENT_ALIAS}")
    print("=" * 55)

    total_ok = total_fail = 0

    for user in data["users"]:
        uid  = user["user_id"]
        logs = user["viewing_logs"]

        if not logs:
            print(f"\n[{uid}] cold start — 건너뜀")
            continue

        print(f"\n[{uid}] {len(logs)}개 이벤트 적재 중...")

        for log in logs:
            dur       = log["duration"]
            wallpaper = log["wallpaper_set"]
            favorited = log["favorited"]

            if wallpaper or favorited:
                pref = "강한 선호"
            elif dur >= 120:
                pref = "선호"
            elif dur <= 15:
                pref = "비선호"
            else:
                pref = "중립"

            event_text = (
                f"{uid}가 '{log['title']}'({', '.join(log['categories'])}) 작품을 "
                f"{dur}초 시청. 배경화면설정: {wallpaper}. 즐겨찾기: {favorited}. 선호도: {pref}"
            )

            # DynamoDB 이력 저장 (항상)
            history_table.put_item(Item={
                "user_id": uid,
                "timestamp": datetime.now(timezone.utc).isoformat() + f"-{log['art_id']}",
                "art_id": log["art_id"],
                "duration": dur,
                "wallpaper_set": wallpaper,
                "favorited": favorited,
            })

            # Memory 저장 (타임아웃 보호)
            try:
                write_memory_event(uid, event_text)
                print(f"  ✓ {log['art_id']:8s} | {dur:3d}s | {pref}")
                total_ok += 1
            except Exception as e:
                print(f"  ✗ {log['art_id']:8s} | {e}")
                total_fail += 1

            time.sleep(0.5)

    print(f"\n{'='*55}")
    print(f"✅ 완료 — 성공: {total_ok}, 실패: {total_fail}")
    print(f"{'='*55}")
    if total_fail > 0:
        print("⚠️  실패한 이벤트는 DynamoDB에는 저장됨.")
        print("   큐레이션은 DynamoDB 이력 기반으로도 동작합니다.")


if __name__ == "__main__":
    main()
