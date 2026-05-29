package com.example.poseonnxdemo.util

import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

object SessionLogger {
    private val sdf = SimpleDateFormat("HH:mm:ss.SSS", Locale.US)
    private val buffer = StringBuilder()
    private var lineCount = 0
    private const val maxLines = 500

    @Synchronized
    fun append(tag: String, message: String) {
        val line = "[${sdf.format(Date())}][$tag] $message\n"
        buffer.append(line)
        lineCount++
        if (lineCount > maxLines) {
            val lines = buffer.toString().split('\n')
            val start = if (lines.size > maxLines) lines.size - maxLines else 0
            val last = lines.subList(start, lines.size).joinToString("\n")
            buffer.setLength(0)
            buffer.append(last)
            if (buffer.isNotEmpty() && !buffer.endsWith("\n")) buffer.append("\n")
            lineCount = kotlin.math.min(maxLines, lines.size)
        }
    }

    @Synchronized fun dump(): String = buffer.toString()

    @Synchronized fun clear() { buffer.setLength(0); lineCount = 0 }
}
