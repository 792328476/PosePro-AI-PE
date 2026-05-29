package com.example.poseonnxdemo.ui.course

import android.graphics.RectF
import android.os.SystemClock
import java.util.concurrent.ConcurrentHashMap

/**
 * Simple dwell-based gesture controller that maps hand coordinates to button regions.
 */
class HandGestureController(
    private val dwellDurationMs: Long = DEFAULT_DWELL_DURATION_MS
) {
    private val buttonRegions = ConcurrentHashMap<Int, RectF>()
    private var currentHoverButton: Int? = null
    private var currentHoverStartTime = 0L

    /**
     * Register or update the region for the given button id in absolute screen coordinates.
     */
    fun registerButton(id: Int, rect: RectF) {
        buttonRegions[id] = RectF(rect)
    }

    fun removeButton(id: Int) {
        buttonRegions.remove(id)
        if (currentHoverButton == id) {
            resetHoverState()
        }
    }

    fun clearButtons() {
        buttonRegions.clear()
        resetHoverState()
    }

    /**
     * Call when a hand is detected. Coordinates should be in the same space as registered rects.
     */
    fun onHandPosition(x: Float, y: Float): GestureEvent? {
        val hitButtonId = buttonRegions.entries.firstOrNull { (_, rect) ->
            rect.contains(x, y)
        }?.key

        val now = SystemClock.uptimeMillis()
        val current = currentHoverButton

        return when {
            hitButtonId == null -> {
                if (current != null) {
                    resetHoverState()
                    GestureEvent.HoverExit
                } else {
                    null
                }
            }

            hitButtonId == current -> {
                val progress = ((now - currentHoverStartTime).toFloat() / dwellDurationMs)
                    .coerceIn(0f, 1f)
                if (progress >= 1f) {
                    resetHoverState()
                    GestureEvent.Click(hitButtonId)
                } else {
                    GestureEvent.Hovering(hitButtonId, progress)
                }
            }

            else -> {
                currentHoverButton = hitButtonId
                currentHoverStartTime = now
                GestureEvent.HoverEnter(hitButtonId)
            }
        }
    }

    /**
     * Call when no hand is visible so the hover state can reset.
     */
    fun onHandLost(): GestureEvent? {
        return if (currentHoverButton != null) {
            resetHoverState()
            GestureEvent.HoverExit
        } else {
            null
        }
    }

    private fun resetHoverState() {
        currentHoverButton = null
        currentHoverStartTime = 0L
    }

    companion object {
        private const val DEFAULT_DWELL_DURATION_MS = 3_000L
    }
}

sealed class GestureEvent {
    data class HoverEnter(val buttonId: Int) : GestureEvent()
    data class Hovering(val buttonId: Int, val progress: Float) : GestureEvent()
    object HoverExit : GestureEvent()
    data class Click(val buttonId: Int) : GestureEvent()
}
