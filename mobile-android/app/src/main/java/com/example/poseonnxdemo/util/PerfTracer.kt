package com.example.poseonnxdemo.util

import android.os.SystemClock
import android.util.Log
import java.util.Locale
import kotlin.math.ceil

object PerfTracer {
    private const val TAG = "PerfTracer"
    private const val WINDOW_MS = 5000L
    private val samples = mutableMapOf<String, MutableList<Double>>()
    private var lastLogTimestamp = SystemClock.elapsedRealtime()

    @Synchronized
    fun tick(name: String, durationMs: Double) {
        val list = samples.getOrPut(name) { mutableListOf() }
        list.add(durationMs)
        val now = SystemClock.elapsedRealtime()
        if (now - lastLogTimestamp >= WINDOW_MS && samples.isNotEmpty()) {
            samples.forEach { (key, values) ->
                if (values.isNotEmpty()) {
                    values.sort()
                    val avg = values.average()
                    val p95Index = ceil(values.size * 0.95).toInt().coerceAtMost(values.size - 1)
                    val p95 = values[p95Index]
                    Log.i(
                        TAG,
                        "$key avg=${String.format(Locale.US, "%.2f", avg)}ms p95=${String.format(Locale.US, "%.2f", p95)}ms n=${values.size}"
                    )
                }
            }
            samples.clear()
            lastLogTimestamp = now
        }
    }
}
