package com.example.poseonnxdemo.data

import android.content.Context
import android.content.SharedPreferences

/**
 * 用户偏好设置管理
 */
object UserPreferences {
    private const val PREFS_NAME = "pose_onnx_demo_prefs"

    // 设置项键名
    private const val KEY_VIBRATION_ENABLED = "vibration_enabled"
    private const val KEY_SOUND_ENABLED = "sound_enabled"
    private const val KEY_LAST_COURSE_ID = "last_course_id"
    private const val KEY_TOTAL_TRAINING_COUNT = "total_training_count"
    private const val KEY_DEBUG_MODE = "debug_mode_enabled"

    // 默认值
    private const val DEFAULT_VIBRATION_ENABLED = true
    private const val DEFAULT_SOUND_ENABLED = true
    private const val DEFAULT_DEBUG_MODE = false

    private fun getPrefs(context: Context): SharedPreferences {
        return context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
    }

    // 震动设置
    fun isVibrationEnabled(context: Context): Boolean {
        return getPrefs(context).getBoolean(KEY_VIBRATION_ENABLED, DEFAULT_VIBRATION_ENABLED)
    }

    fun setVibrationEnabled(context: Context, enabled: Boolean) {
        getPrefs(context).edit().putBoolean(KEY_VIBRATION_ENABLED, enabled).apply()
    }

    // 音效设置
    fun isSoundEnabled(context: Context): Boolean {
        return getPrefs(context).getBoolean(KEY_SOUND_ENABLED, DEFAULT_SOUND_ENABLED)
    }

    fun setSoundEnabled(context: Context, enabled: Boolean) {
        getPrefs(context).edit().putBoolean(KEY_SOUND_ENABLED, enabled).apply()
    }

    // 上次选择的课程
    fun getLastCourseId(context: Context): String? {
        return getPrefs(context).getString(KEY_LAST_COURSE_ID, null)
    }

    fun setLastCourseId(context: Context, courseId: String) {
        getPrefs(context).edit().putString(KEY_LAST_COURSE_ID, courseId).apply()
    }

    // 训练次数统计
    fun getTotalTrainingCount(context: Context): Int {
        return getPrefs(context).getInt(KEY_TOTAL_TRAINING_COUNT, 0)
    }

    fun incrementTrainingCount(context: Context) {
        val current = getTotalTrainingCount(context)
        getPrefs(context).edit().putInt(KEY_TOTAL_TRAINING_COUNT, current + 1).apply()
    }

    // 调试模式设置
    fun isDebugMode(context: Context): Boolean {
        return getPrefs(context).getBoolean(KEY_DEBUG_MODE, DEFAULT_DEBUG_MODE)
    }

    fun setDebugMode(context: Context, enabled: Boolean) {
        getPrefs(context).edit().putBoolean(KEY_DEBUG_MODE, enabled).apply()
    }
}
