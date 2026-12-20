"""加固项回归：跨用户记忆隔离、统一密码校验、LLM 通道路由、时区口径。

这些点各自的失效都不会报错、只会静默出错（记忆串用户、时间侧信道、
通道路由退化、改时区后两处口径不一致），因此逐条断言而不是抽样。
"""
import asyncio
import sys

sys.path.insert(0, ".")

from app.config import config
from app.core.ai.llm import _resolve_channel
from app.core.ai.memory_context import get_memory_context, use_memory_context
from app.modules.user.auth import PasswordManager
from app.shared.utils.datetime_util import LOCAL_TZ

ok_n = fail_n = 0


def check(label: str, ok: bool, detail: str = "") -> None:
    global ok_n, fail_n
    ok_n += 1 if ok else 0
    fail_n += 0 if ok else 1
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f" — {detail}" if detail else ""))


print("=== 1. 密码校验统一（时间侧信道）===")
hashed = PasswordManager.hash("Correct#1")
check("存在的用户 + 正确密码 → True", PasswordManager.verify_uniform("Correct#1", hashed) is True)
check("存在的用户 + 错误密码 → False", PasswordManager.verify_uniform("Wrong#1", hashed) is False)
check("不存在的用户（哈希为 None）→ False", PasswordManager.verify_uniform("anything", None) is False)

# 时间侧信道：不存在用户的分支也必须发生一次真实哈希校验，不能秒回
import time

t0 = time.perf_counter()
for _ in range(3):
    PasswordManager.verify_uniform("probe", None)
missing_ms = (time.perf_counter() - t0) / 3 * 1000
check("不存在的用户仍付出 Argon2 校验开销（>5ms/次）", missing_ms > 5.0, f"{missing_ms:.1f}ms/次")

print("\n=== 2. LLM 通道路由（仅 opencode / deepseek）===")
orig_ch = config.LLM_CHANNEL
try:
    config.LLM_CHANNEL = "opencode"
    check("opencode 通道返回 OPENCODE_GO_URL", _resolve_channel()[0] == config.OPENCODE_GO_URL)
    config.LLM_CHANNEL = "deepseek"
    check("deepseek 通道返回 DEEPSEEK_BASE_URL", _resolve_channel()[0] == config.DEEPSEEK_BASE_URL)
    config.LLM_CHANNEL = "unknown-channel"
    check("未知通道兜底回退到 opencode", _resolve_channel()[0] == config.OPENCODE_GO_URL)
finally:
    config.LLM_CHANNEL = orig_ch

print("\n=== 3. 跨用户记忆隔离（contextvar）===")


async def _probe(tag: str, delay: float) -> str:
    with use_memory_context(f"memory-of-{tag}"):
        await asyncio.sleep(delay)  # 模拟并发交错
        return get_memory_context()


async def _run_probes() -> list[str]:
    return await asyncio.gather(_probe("alice", 0.05), _probe("bob", 0.01))


results = asyncio.run(_run_probes())
check("并发任务各自读到自己的记忆", results == ["memory-of-alice", "memory-of-bob"], str(results))
check("退出上下文后复原为空", get_memory_context() == "")

print("\n=== 4. 时区口径统一 ===")
check("展示时区来自 config.APP_TIMEZONE", str(LOCAL_TZ) == config.APP_TIMEZONE, str(LOCAL_TZ))

print("\n=== 5. 全局单例不再持有可变记忆状态 ===")
from app.core.ai import AgentFactory

check("AgentFactory 无 apply_memory（旧全局写法）", not hasattr(AgentFactory, "apply_memory"))
check("AgentFactory 无 _memory_context 全局字段", not hasattr(AgentFactory, "_memory_context"))

print("\n" + "=" * 56)
print(f"加固项回归: {ok_n} 通过 / {fail_n} 失败")
print("=" * 56)
sys.exit(1 if fail_n else 0)
