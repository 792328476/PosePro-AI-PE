package com.example.poseonnxdemo.utils

import android.content.Context
import android.content.res.AssetFileDescriptor
import android.media.MediaPlayer
import android.os.Handler
import android.os.Looper
import android.util.Log
import android.widget.Toast
import java.io.IOException
import kotlin.random.Random

/**
 * AI语音播报播放器
 * 播放 assets/sounds/ 目录下的语音提示音频
 */
class VoicePromptPlayer(private val context: Context) {

    companion object {
        private const val TAG = "AUDIO_DEBUG"  // 改用统一的TAG方便过滤
        private const val SOUNDS_DIR = "sounds"
    }

    private var mediaPlayer: MediaPlayer? = null
    private var currentlyPlaying = false
    private val mainHandler = Handler(Looper.getMainLooper())

    /**
     * 播放指定的语音文件
     */
    private fun playAudio(fileName: String) {
        if (currentlyPlaying) {
            Log.d(TAG, "⏸️ playAudio BLOCKED: $fileName (currentlyPlaying=true)")
            if (com.example.poseonnxdemo.data.UserPreferences.isDebugMode(context)) {
                mainHandler.post {
                    Toast.makeText(context, "❌音频被阻止: $fileName", Toast.LENGTH_SHORT).show()
                }
            }
            return
        }
        Log.d(TAG, "▶️ playAudio START: $fileName")
        if (com.example.poseonnxdemo.data.UserPreferences.isDebugMode(context)) {
            mainHandler.post {
                Toast.makeText(context, "▶️开始播放: $fileName", Toast.LENGTH_SHORT).show()
            }
        }

        try {
            // 释放之前的MediaPlayer
            mediaPlayer?.release()
            mediaPlayer = null

            // 创建新的MediaPlayer
            mediaPlayer = MediaPlayer()

            val afd: AssetFileDescriptor = context.assets.openFd("$SOUNDS_DIR/$fileName")
            mediaPlayer?.setDataSource(afd.fileDescriptor, afd.startOffset, afd.length)
            afd.close()

            mediaPlayer?.setOnPreparedListener { mp ->
                currentlyPlaying = true
                Log.d(TAG, "✅ Audio PREPARED and PLAYING: $fileName")
                mp.start()
            }

            mediaPlayer?.setOnCompletionListener {
                currentlyPlaying = false
                Log.d(TAG, "🏁 Audio COMPLETED: $fileName")
            }

            mediaPlayer?.setOnErrorListener { _, what, extra ->
                Log.e(TAG, "MediaPlayer error: what=$what, extra=$extra, file=$fileName")
                currentlyPlaying = false
                true
            }

            mediaPlayer?.prepareAsync()

        } catch (e: Exception) {
            Log.e(TAG, "Failed to play audio: $fileName", e)
            currentlyPlaying = false
        }
    }

    /**
     * 播放训练开始提示（教学视频播放时）
     */
    fun playTrainingIntroduction() {
        playAudio("voice_15.mp3")  // "开合跳是一......可以进行。" - 开合跳教练视频过程中放
    }

    /**
     * 播放开合跳准备提示（教练视频结束后）
     */
    fun playJumpingJacksStart() {
        playAudio("voice_20.mp3")  // 双脚并拢站......吗？___. - 开合跳教练视频结束后可用开始播放
    }

    /**
     * 播放开合跳跳起来的指令（准备语音后）
     */
    fun playJumpingJacksJump() {
        playAudio("voice_21.mp3")  // 跳起来！ - 开合跳准备词结束后播放
    }

    /**
     * 播放开合跳正式开始动作指令（跳起来后）
     */
    fun playJumpingJacksActionStart() {
        playAudio("voice_16.mp3")  // 开合跳准备......一，开始！ - 开合跳教练视频结束后可用开始播放
    }

    /**
     * 播放动作开始指令
     */
    fun playActionStart() {
        playAudio("voice_17.mp3")  // 开始(语气......)！！！！ - 高抬腿第二组第三组播放
    }

    /**
     * 播放组间休息结束后开始下一组的指令
     */
    fun playNextGroupStart() {
        playAudio("voice_17.mp3")  // 开始(语气......)！！！！ - 高抬腿第二组第三组播放
    }

    /**
     * 播放高抬腿准备提示（教学视频结束后）
     */
    fun playHighKneePrepare() {
        playAudio("voice_14.mp3")  // 接下来是高抬腿了就开始！ - 暂时不用
    }

    /**
     * 播放高抬腿听口令（准备语音后）
     */
    fun playHighKneeListenCommand() {
        playAudio("voice_22.mp3")  // 听我口令 ！！ - 高抬腿教练视频播放完后播放这第一段
    }

    /**
     * 播放高抬腿转向提示
     */
    fun playHighKneeTurn() {
        playAudio("voice_25.mp3")  // 向————......！！转！！ - 高抬腿教练视频播放完后播放第一段后播放这段
    }

    /**
     * 播放计数鼓励
     */
    fun playCountEncouragement(count: Int) {
        when (count) {
            1 -> playAudio("voice_03.mp3")  // 1个！ - 计数用
            5 -> playAudio("voice_05.mp3")  // 5个！不错！ - 计数用
            10 -> playAudio("voice_02.mp3") // 10个！坚持！ - 计数用
            15 -> playAudio("voice_01.mp3") // 15个！真棒！ - 计数用
            20 -> playAudio("voice_04.mp3") // 20个！完美！ - 计数用
        }
    }

    
    /**
     * 播放休息提示
     */
    fun playRest() {
        playAudio("voice_26.mp3")  // 休息一下吧......放松~~~ - 高抬腿第一组第二组结束后播放
    }

    /**
     * 播放开合跳结束后的过渡提示
     */
    fun playJumpingJacksToHighKneeTransition() {
        playAudio("voice_14.mp3")  // "接下来是高......了就开始！" - 暂时不用
    }

    /**
     * 播放训练完成提示
     */
    fun playTrainingComplete() {
        playAudio("voice_27.mp3")  // 已经！！完......好，！！！ - 高抬腿完成15次播放
    }

    /**
     * 播放所有动作结束后的祝贺语音
     * voice_29.mp3: "非常棒，我......拜____." - 所有动作完成后播放
     */
    fun playAllActionsComplete() {
        playAudio("voice_29.mp3")  // 非常棒，我......拜____. - 所有动作完成后播放
    }

    /**
     * 播放动作完成一半提示
     */
    fun playHalfwayComplete() {
        playAudio("voice_23.mp3")  // 完成一半高......古德！！！ - 高抬腿完成第二组10次后播放
    }

    /**
     * 随机播放动作指导语音
     */
    fun playRandomActionGuidance() {
        val guidanceFiles = listOf(
            "voice_06.mp3",  // 保持呼吸均......憋气~~~ - 开合跳用过程中随机放
            "voice_07.mp3",  // 保持匀速呼吸。 - 开合跳用过程中随机放
            "voice_08.mp3"   // 动作稍微慢......！重要！！ - 开合跳与高抬腿用过程中随机放
        )
        val randomFile = guidanceFiles.random()
        playAudio(randomFile)
    }

    /**
     * 播放开合跳随机指导
     */
    fun playJumpingJacksRandomGuidance() {
        val guidanceFiles = listOf(
            "voice_06.mp3",  // 保持呼吸均......憋气~~~ - 开合跳用过程中随机放
            "voice_07.mp3",  // 保持匀速呼吸。 - 开合跳用过程中随机放
            "voice_08.mp3",  // 动作稍微慢......！重要！！ - 开合跳与高抬腿用过程中随机放
            "voice_18.mp3",  // 手臂跟着节......微屈缓冲。 - 开合跳跳跃过程中随机放
            "voice_19.mp3"   // 手臂可以张......更开一些！ - 开合跳跳跃过程中随机放
        )
        val randomFile = guidanceFiles.random()
        Log.d(TAG, "🎲 playJumpingJacksRandomGuidance: selected $randomFile")
        if (com.example.poseonnxdemo.data.UserPreferences.isDebugMode(context)) {
            mainHandler.post {
                Toast.makeText(context, "🎲随机选择: $randomFile", Toast.LENGTH_SHORT).show()
            }
        }
        playAudio(randomFile)
    }

    /**
     * 播放高抬腿随机指导
     */
    fun playHighKneeRandomGuidance() {
        val guidanceFiles = listOf(
            "voice_06.mp3",      // 保持呼吸均......憋气~~~ - 开合跳用过程中随机放
            "voice_07.mp3",      // 保持匀速呼吸。 - 开合跳用过程中随机放
            "voice_08.mp3",      // 动作稍微慢......！重要！！ - 开合跳与高抬腿用过程中随机放
            "voice_09.mp3",      // 很好！继续......不要前倾。 - 高抬腿
            "voice_13.mp3",      // 脚步再轻一......注意节奏。 - 高抬腿过程中随机放
            "voice_24.mp3"       // 膝盖可以再......高一点！！ - 高抬腿过程中播放
        )
        val randomFile = guidanceFiles.random()
        playAudio(randomFile)
    }

    /**
     * 播放快结束时的激励语音
     */
    fun playFinalEncouragement() {
        val encouragementFiles = listOf(
            "voice_10.mp3",  // 加油！！！加油！！！ - 动作最后一组或者快结束了随机放
            "voice_11.mp3"   // 加油！！加......最后！！！ - 动作最后一组或者快结束了随机放
        )
        val randomFile = encouragementFiles.random()
        playAudio(randomFile)
    }

    /**
     * 播放高抬腿纠正提示2
     */
    fun playHighKneeCorrect2() {
        playAudio("voice_08.mp3")  // 动作稍微慢......！重要！！ - 开合跳与高抬腿用过程中随机放
    }

    /**
     * 播放高抬腿纠正提示3
     */
    fun playHighKneeCorrect3() {
        playAudio("voice_06.mp3")  // 保持呼吸均......憋气~~~ - 开合跳用过程中随机放
    }

    /**
     * 播放高抬腿进行中鼓励
     */
    fun playHighKneeDoing() {
        val encouragementFiles = listOf(
            "voice_24.mp3",  // 膝盖可以再......高一点！！ - 高抬腿过程中播放
            "voice_13.mp3",  // 脚步再轻一......注意节奏。 - 高抬腿过程中随机放
            "voice_09.mp3"   // 很好！继续......不要前倾。 - 高抬腿
        )
        val randomFile = encouragementFiles.random()
        playAudio(randomFile)
    }

    /**
     * 播放开合跳准备提示
     */
    fun playJumpingJackPrepare() {
        playAudio("voice_20.mp3")  // 双脚并拢站......吗？___. - 开合跳教练视频结束后可用开始播放
    }

    /**
     * 播放开合跳进行中鼓励
     */
    fun playJumpingJackDoing() {
        playAudio("voice_02.mp3")  // 10个！坚持！ - 计数用
    }

    /**
     * 播放开合跳纠正提示1
     */
    fun playJumpingJackCorrect1() {
        playAudio("voice_06.mp3")  // 保持呼吸均......憋气~~~ - 开合跳用过程中随机放
    }

    /**
     * 播放开合跳纠正提示2
     */
    fun playJumpingJackCorrect2() {
        playAudio("voice_13.mp3")  // 脚步再轻一......注意节奏。 - 高抬腿过程中随机放
    }

    /**
     * 播放开合跳纠正提示3
     */
    fun playJumpingJackCorrect3() {
        playAudio("voice_07.mp3")  // 保持匀速呼吸。 - 开合跳用过程中随机放
    }

    /**
     * 播放计数播报
     * 根据voice_index.json中的counting配置
     */
    fun playCount(count: Int) {
        val fileName = when (count) {
            1 -> "voice_03.mp3"   // "1个！" - 计数用
            5 -> "voice_05.mp3"   // "5个！不错！" - 计数用
            10 -> "voice_02.mp3"  // "10个！坚持！" - 计数用
            15 -> "voice_01.mp3"  // "15个！真棒！" - 计数用
            20 -> "voice_04.mp3"  // "20个！完美！" - 计数用
            else -> return
        }
        playAudio(fileName)
    }

    /**
     * 播放随机鼓励语
     */
    fun playRandomEncouragement() {
        val encouragementFiles = listOf(
            "voice_12.mp3",  // 加油！你可以的！ - 高抬腿第三组放
            "voice_10.mp3",  // 加油！！！加油！！！ - 动作最后一组或者快结束了随机放
            "voice_11.mp3",  // 加油！！加......最后！！！ - 动作最后一组或者快结束了随机放
            "voice_23.mp3",  // 完成一半高......古德！！！ - 高抬腿完成第二组10次后播放
            "voice_27.mp3"   // 已经！！完......好，！！！ - 高抬腿完成15次播放
        )
        val randomFile = encouragementFiles.random()
        playAudio(randomFile)
    }

    /**
     * 播放休息提示
     */
    fun playRestPrompt() {
        playAudio("voice_26.mp3")  // 休息一下吧......放松~~~ - 高抬腿第一组第二组结束后播放
    }

    /**
     * 根据动作名称播放准备提示
     */
    fun playPreparationForAction(actionName: String) {
        when {
            actionName.contains("高抬腿") -> playHighKneePrepare()
            actionName.contains("开合跳") -> playJumpingJackPrepare()
        }
    }

    /**
     * 根据动作名称播放进行中鼓励
     */
    fun playDoingForAction(actionName: String) {
        when {
            actionName.contains("高抬腿") -> playHighKneeDoing()
            actionName.contains("开合跳") -> playJumpingJackDoing()
        }
    }

    /**
     * 播放高抬腿休息结束准备音频
     * voice_28.mp3: "准备好了吗！！！" - 高抬腿三组间歇休息后播放
     */
    fun playHighKneeRestEnd() {
        playAudio("voice_28.mp3")  // 准备好了吗！！！ - 高抬腿三组间歇休息后播放
    }

    /**
     * 播放高抬腿第三组特殊激励
     * voice_12.mp3: "加油！你可以的！" - 高抬腿第三组放
     */
    fun playHighKneeThirdGroupEncouragement() {
        playAudio("voice_12.mp3")  // 加油！你可以的！ - 高抬腿第三组放
    }

    /**
     * 停止播放
     */
    fun stop() {
        try {
            mediaPlayer?.stop()
            currentlyPlaying = false
        } catch (e: Exception) {
            Log.e(TAG, "Error stopping audio", e)
        }
    }

    /**
     * 释放资源
     */
    fun release() {
        try {
            mediaPlayer?.release()
            mediaPlayer = null
            currentlyPlaying = false
            Log.d(TAG, "VoicePromptPlayer released")
        } catch (e: Exception) {
            Log.e(TAG, "Error releasing VoicePromptPlayer", e)
        }
    }
}
