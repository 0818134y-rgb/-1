package com.zen.partygame.game

/**
 * 1人ごとの「送りすぎ」止め（トークンバケット）。
 * 普通に遊ぶ分（連打しても1秒に数回）は止まらず、機械的に大量に送ってくる相手だけ止める。
 * - burst 通まで一気に受け、そのあとは 1秒に perSec 通ずつ回復
 * - 回復を待たずに送り続けた分は捨て、捨てた数が kickAfter を超えたら「追い出すべき」と返す
 */
class RateLimit(
    private val burst: Double = 40.0,
    private val perSec: Double = 15.0,
    private val kickAfter: Int = 300,
) {
    enum class Verdict { OK, DROP, KICK }
    private class Bucket(var tokens: Double, var at: Long, var dropped: Int)
    private val buckets = HashMap<String, Bucket>()

    fun check(id: String, now: Long): Verdict {
        val b = buckets.getOrPut(id) { Bucket(burst, now, 0) }
        b.tokens = minOf(burst, b.tokens + (now - b.at).coerceAtLeast(0) / 1000.0 * perSec); b.at = now
        if (b.tokens >= 1.0) { b.tokens -= 1.0; if (b.dropped > 0 && b.tokens >= burst / 2) b.dropped = 0; return Verdict.OK }
        return if (++b.dropped > kickAfter) Verdict.KICK else Verdict.DROP
    }
    fun forget(id: String) { buckets.remove(id) }
    fun clear() = buckets.clear()
}
