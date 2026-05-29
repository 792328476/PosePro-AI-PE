package com.example.poseonnxdemo.ui.course

import android.widget.Toast
import com.example.poseonnxdemo.utils.VoicePromptPlayer

/**
 * 音频绑定管理器 - 根据索引表播放时机要求播放音频
 * 确保在正确的时间播放正确的音频，不受动作名称影响
 */
class AudioBindingManager(
    private val voicePromptPlayer: VoicePromptPlayer?,
    private val context: android.content.Context? = null
) {

    /**
     * 根据动作索引播放准备阶段的音频序列
     * 基于索引表的播放时机要求
     */
    fun playPreparationAudio(actionIndex: Int) {
        when (actionIndex) {
            0 -> {
                // 开合跳 - voice_20.mp3: "双脚并拢站......吗？___." - 开合跳教练视频结束后可用开始播放
                voicePromptPlayer?.playJumpingJacksStart()
            }
            1 -> {
                // 高抬腿第1组 - voice_22.mp3: "听我口令！！" - 高抬腿教练视频播放完后播放这第一段
                voicePromptPlayer?.playHighKneeListenCommand()
            }
            2, 3 -> {
                // 高抬腿第2、3组不播放准备音频（在休息后播放voice_28）
            }
        }
    }

    /**
     * 根据动作索引播放动作开始前的延迟音频序列
     * 基于索引表的播放时机要求
     */
    fun playDelayedStartAudio(actionIndex: Int, delayCallback: (Long, () -> Unit) -> Unit) {
        when (actionIndex) {
            0 -> {
                // 开合跳序列: voice_20 -> voice_21 -> voice_16
                delayCallback(1500) {
                    // voice_21.mp3: "跳起来！" - 开合跳准备词结束后播放
                    voicePromptPlayer?.playJumpingJacksJump()
                }
                delayCallback(3000) {
                    // voice_16.mp3: "开合跳准备......一，开始！" - 开合跳教练视频结束后可用开始播放
                    voicePromptPlayer?.playJumpingJacksActionStart()
                }
            }
            1 -> {
                // 高抬腿第1组序列: voice_22 -> voice_25 -> voice_17
                delayCallback(1500) {
                    // voice_25.mp3: "向————......！！转！！" - 高抬腿教练视频播放完后播放第一段后播放这段
                    voicePromptPlayer?.playHighKneeTurn()
                }
                delayCallback(3000) {
                    // voice_17.mp3: "开始(语气......)！！！！" - 高抬腿第二组第三组播放
                    voicePromptPlayer?.playActionStart()
                }
            }
            2, 3 -> {
                // 高抬腿第2、3组：直接播放voice_17
                delayCallback(500) {
                    // voice_17.mp3: "开始(语气......)！！！！" - 高抬腿第二组第三组播放
                    voicePromptPlayer?.playActionStart()
                }
            }
        }
    }

    /**
     * 根据动作索引播放动作指导语音
     * 基于索引表：开合跳/高抬腿过程中随机放
     * 一组动作中最多播放3次：第2次（开始）、第8次（中间）、第15次（快结束）
     */
    fun playActionGuidance(actionIndex: Int, count: Int) {
        // 一组动作中只在第2、8、15次播放动作指导（最多3次）
        if (count in listOf(2, 8, 15)) {
            android.util.Log.d("AUDIO_DEBUG", "=== playActionGuidance: actionIndex=$actionIndex, count=$count ===")

            // 只在调试模式显示Toast
            val isDebugMode = context?.let { com.example.poseonnxdemo.data.UserPreferences.isDebugMode(it) } ?: false
            if (isDebugMode) {
                context?.let {
                    Toast.makeText(it, "【调试】应该播放动作指导 count=$count", Toast.LENGTH_SHORT).show()
                }
            }

            when (actionIndex) {
                0 -> {
                    android.util.Log.d("AUDIO_DEBUG", ">>> Calling playJumpingJacksRandomGuidance()")
                    if (isDebugMode) {
                        context?.let {
                            Toast.makeText(it, "【调试】调用开合跳指导", Toast.LENGTH_SHORT).show()
                        }
                    }
                    if (voicePromptPlayer == null) {
                        if (isDebugMode) {
                            context?.let {
                                Toast.makeText(it, "❌错误：voicePromptPlayer是null！", Toast.LENGTH_LONG).show()
                            }
                        }
                    } else {
                        if (isDebugMode) {
                            context?.let {
                                Toast.makeText(it, "✅voicePromptPlayer不是null", Toast.LENGTH_SHORT).show()
                            }
                        }
                        voicePromptPlayer.playJumpingJacksRandomGuidance()
                    }
                }
                // 开合跳跳跃过程中随机放: voice_06,07,08,18,19
                1, 2, 3 -> {
                    android.util.Log.d("AUDIO_DEBUG", ">>> Calling playHighKneeRandomGuidance()")
                    voicePromptPlayer?.playHighKneeRandomGuidance()
                }
                // 高抬腿过程中随机放: voice_06,07,08,09,13,24
            }
        } else {
            android.util.Log.d("AUDIO_DEBUG", "Skip guidance: count=$count")
        }
    }

    /**
     * 根据当前动作索引播放过渡语音
     * 基于索引表：索引14暂时不用
     */
    fun playTransitionAudio(currentActionIndex: Int) {
        when (currentActionIndex) {
            0 -> {
                // 开合跳完成后，准备进入高抬腿
                // voice_14.mp3: "接下来是高......了就开始！" - 暂时不用
                // voicePromptPlayer?.playJumpingJacksToHighKneeTransition()
            }
            // 高抬腿组之间不播放过渡语音
        }
    }

    /**
     * 获取动作类型的显示名称
     */
    fun getActionDisplayName(actionIndex: Int, originalName: String): String {
        // 强制按照索引返回正确的动作名称，不依赖原始名称
        return when (actionIndex) {
            0 -> "开合跳"
            1, 2, 3 -> "高抬腿"
            else -> originalName
        }
    }

    /**
     * 检查是否为开合跳动作
     */
    fun isJumpingJacks(actionIndex: Int): Boolean {
        return actionIndex == 0
    }

    /**
     * 检查是否为高抬腿动作
     */
    fun isHighKnee(actionIndex: Int): Boolean {
        return actionIndex in 1..3
    }

    /**
     * 获取高抬腿的组别（1,2,3）
     */
    fun getHighKneeGroupNumber(actionIndex: Int): Int {
        return when (actionIndex) {
            1 -> 1  // 第1组
            2 -> 2  // 第2组
            3 -> 3  // 第3组
            else -> 0
        }
    }

    /**
     * 播放休息后的准备音频
     * voice_28.mp3: "准备好了吗！！！" - 高抬腿三组间歇休息后播放
     */
    fun playRestEndAudio(actionIndex: Int) {
        if (isHighKnee(actionIndex)) {
            voicePromptPlayer?.playHighKneeRestEnd()
        }
    }

    /**
     * 播放高抬腿第三组特殊激励
     * voice_12.mp3: "加油！你可以的！" - 高抬腿第三组放
     */
    fun playHighKneeThirdGroupEncouragement() {
        voicePromptPlayer?.playHighKneeThirdGroupEncouragement()
    }
}