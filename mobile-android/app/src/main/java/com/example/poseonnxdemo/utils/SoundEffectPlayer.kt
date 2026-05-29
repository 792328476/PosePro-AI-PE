package com.example.poseonnxdemo.utils

import android.content.Context
import android.media.AudioAttributes
import android.media.SoundPool

/**
 * 音效播放器
 */
class SoundEffectPlayer(private val context: Context) {

    private var soundPool: SoundPool? = null
    private val soundIds = mutableMapOf<SoundEffect, Int>()

    enum class SoundEffect {
        COUNT,      // 计数音
        COMPLETE,   // 完成音
        REST        // 休息提示音
    }

    init {
        val audioAttributes = AudioAttributes.Builder()
            .setUsage(AudioAttributes.USAGE_GAME)
            .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
            .build()

        soundPool = SoundPool.Builder()
            .setMaxStreams(3)
            .setAudioAttributes(audioAttributes)
            .build()

        // 加载系统音效（暂时使用系统默认音）
        // 后续可以替换为自定义音频文件
    }

    /**
     * 播放音效
     */
    fun play(effect: SoundEffect) {
        val soundId = soundIds[effect] ?: return
        soundPool?.play(soundId, 0.5f, 0.5f, 1, 0, 1.0f)
    }

    /**
     * 播放计数音（简单的beep音）
     */
    fun playCountSound() {
        // 使用 ToneGenerator 生成简单的提示音
        try {
            val toneGen = android.media.ToneGenerator(
                android.media.AudioManager.STREAM_MUSIC,
                50  // 音量 (0-100)
            )
            toneGen.startTone(android.media.ToneGenerator.TONE_PROP_BEEP, 100)
            android.os.Handler(android.os.Looper.getMainLooper()).postDelayed({
                toneGen.release()
            }, 150)
        } catch (e: Exception) {
            android.util.Log.e("SoundEffectPlayer", "播放音效失败", e)
        }
    }

    /**
     * 播放完成音
     */
    fun playCompleteSound() {
        try {
            val toneGen = android.media.ToneGenerator(
                android.media.AudioManager.STREAM_MUSIC,
                70
            )
            // 播放两个音符
            toneGen.startTone(android.media.ToneGenerator.TONE_CDMA_ALERT_CALL_GUARD, 100)
            android.os.Handler(android.os.Looper.getMainLooper()).postDelayed({
                toneGen.startTone(android.media.ToneGenerator.TONE_CDMA_ALERT_CALL_GUARD, 150)
                android.os.Handler(android.os.Looper.getMainLooper()).postDelayed({
                    toneGen.release()
                }, 200)
            }, 150)
        } catch (e: Exception) {
            android.util.Log.e("SoundEffectPlayer", "播放完成音失败", e)
        }
    }

    /**
     * 释放资源
     */
    fun release() {
        soundPool?.release()
        soundPool = null
        soundIds.clear()
    }
}
