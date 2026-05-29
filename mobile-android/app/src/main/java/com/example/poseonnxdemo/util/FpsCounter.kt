package com.example.poseonnxdemo.util

import android.os.SystemClock
import java.util.concurrent.atomic.AtomicReference

class FpsCounter(private val windowMs: Long = 1000L) {
    private var lastSampleTime = SystemClock.elapsedRealtime()
    private var frameCount = 0
    private val fpsRef = AtomicReference(0f)

    @Synchronized
    fun onFrame(): Float {
        frameCount++
        val now = SystemClock.elapsedRealtime()
        val elapsed = now - lastSampleTime
        if (elapsed >= windowMs) {
            val fps = frameCount * 1000f / elapsed.coerceAtLeast(1L)
            fpsRef.set(fps)
            frameCount = 0
            lastSampleTime = now
            return fps
        }
        return fpsRef.get()
    }

    fun getFps(): Float = fpsRef.get()

    @Synchronized
    fun reset() {
        frameCount = 0
        fpsRef.set(0f)
        lastSampleTime = SystemClock.elapsedRealtime()
    }
}
