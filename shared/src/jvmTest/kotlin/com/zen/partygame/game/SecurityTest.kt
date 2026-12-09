package com.zen.partygame.game

import java.io.File
import kotlin.random.Random
import org.junit.Test
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue

class SecurityTest {
    private val bank = TopicBank.parse(listOf(File("app/src/main/assets/topics.json"), File("../app/src/main/assets/topics.json")).first { it.exists() }.readText())

    @Test fun cleanTextRemovesInvisibleAndBidi() {
        assertEquals("abc", cleanText("a​b‮c", 10))          // 幅ゼロ・向きを変える文字
        assertEquals("a b", cleanText("a\n\t b\u0007", 10))            // 改行・タブ・制御文字
        assertEquals("ゼン", cleanText("  ゼン⁦⁩  ", 10))
        assertEquals("", cleanText("​‎﻿", 10))
    }
    @Test fun cleanTextKeepsEmojiAndLimitsZalgo() {
        assertEquals("👨‍👩‍👧", cleanText("👨‍👩‍👧", 20))   // 絵文字のつなぎは残す
        assertEquals("❤️", cleanText("❤️", 5))
        assertEquals("é́", cleanText("e" + "́".repeat(50), 10)) // 積み重ねは2個まで
        assertEquals("😀", cleanText("😀😀", 3))                                // サロゲートの途中で切らない
    }
    @Test fun namesAreCleanedAndUnique() {
        val e = Engine("123456", false, bank, Random(1)) { 0L }
        e.join("h", "ホスト", isHost = true)
        assertEquals("ノスホ", (e.join("a", "‮ノスホ") as Engine.JoinResult.Ok).player.name)
        assertEquals("ホスト2", (e.join("b", "ホスト​") as Engine.JoinResult.Ok).player.name)   // 見えない文字で同じ名前のふりはできない
        assertTrue((e.join("c", "​​") as Engine.JoinResult.Ok).player.name.startsWith("P"))
        assertEquals("管理者", (e.join("d", "🛡️管理者") as Engine.JoinResult.Ok).player.name)   // 管理者の印は使えない
    }
    @Test fun rateLimitDropsFloodButAllowsNormalPlay() {
        val r = RateLimit(burst = 10.0, perSec = 5.0, kickAfter = 20)
        val t = 1000L
        repeat(10) { assertEquals(RateLimit.Verdict.OK, r.check("x", t)) }
        assertEquals(RateLimit.Verdict.DROP, r.check("x", t))
        assertEquals(RateLimit.Verdict.OK, r.check("x", t + 1000))       // 時間がたてば戻る
        var v = RateLimit.Verdict.OK
        repeat(25) { v = r.check("x", t + 1000) }
        assertEquals(RateLimit.Verdict.KICK, v)
        assertEquals(RateLimit.Verdict.OK, r.check("other", t))          // 他の人には関係ない
        val n = RateLimit()                                                // 本番の設定：1秒に5回を10分続けても止まらない
        for (i in 0 until 3000) assertEquals(RateLimit.Verdict.OK, n.check("y", i * 200L))
    }
}
