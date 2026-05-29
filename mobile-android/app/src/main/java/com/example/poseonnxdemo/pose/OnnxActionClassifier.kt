package com.example.poseonnxdemo.pose

import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import com.example.poseonnxdemo.data.AppRepository
import com.example.poseonnxdemo.data.MobilePackageManager
import java.io.Closeable
import kotlin.math.exp

data class OnnxClassificationResult(
    val actionIndex: Int,
    val probabilities: FloatArray
) {
    val topProbability: Float
        get() = if (probabilities.isEmpty()) 0f else probabilities[actionIndex]
    val actionName: String?
        get() = AppRepository.actionByIndex(actionIndex)?.chineseName
}

class OnnxActionClassifier(
    mobilePackageManager: MobilePackageManager
) : Closeable {

    private val env: OrtEnvironment = OrtEnvironment.getEnvironment()
    private val session: OrtSession

    init {
        val modelPath = mobilePackageManager.copyAssetToFiles(MODEL_FILE)
        val options = OrtSession.SessionOptions().apply {
            setIntraOpNumThreads(1)
        }
        session = env.createSession(modelPath, options)
    }

    fun warmup() {
        classifyInternal(List(SEQUENCE_LENGTH) { FloatArray(INPUT_SIZE) })
    }

    fun classify(landmarks: List<FloatArray>): OnnxClassificationResult? {
        if (landmarks.isEmpty()) return null
        return classifyInternal(landmarks)
    }

    private fun classifyInternal(landmarks: List<FloatArray>): OnnxClassificationResult? {
        val sequence = Array(1) { Array(SEQUENCE_LENGTH) { FloatArray(INPUT_SIZE) } }
        for (i in 0 until SEQUENCE_LENGTH) {
            val source = landmarks.getOrNull(i)
            if (source != null && source.size >= INPUT_SIZE) {
                for (j in 0 until INPUT_SIZE) {
                    sequence[0][i][j] = source[j]
                }
            } else {
                for (j in 0 until INPUT_SIZE) {
                    sequence[0][i][j] = 0f
                }
            }
        }
        val tensor = OnnxTensor.createTensor(env, sequence)
        val logits = session.run(mapOf("pose_sequence" to tensor)).use { result ->
            val outputValue = result.get(0)?.value
            when (outputValue) {
                is Array<*> -> {
                    @Suppress("UNCHECKED_CAST")
                    (outputValue[0] as? FloatArray) ?: FloatArray(0)
                }
                is FloatArray -> outputValue
                else -> FloatArray(0)
            }
        }
        tensor.close()
        if (logits.isEmpty()) return null
        val probs = softmax(logits)
        var maxIdx = 0
        var maxProb = probs[0]
        for (i in 1 until probs.size) {
            if (probs[i] > maxProb) {
                maxProb = probs[i]
                maxIdx = i
            }
        }
        return OnnxClassificationResult(maxIdx, probs)
    }

    override fun close() {
        session.close()
    }

    companion object {
        private const val MODEL_FILE = "lstm_model.onnx"
        private const val SEQUENCE_LENGTH = 33
        private const val INPUT_SIZE = 3

        private fun softmax(logits: FloatArray): FloatArray {
            if (logits.isEmpty()) return floatArrayOf()
            val max = logits.max()
            var sum = 0.0
            val exps = DoubleArray(logits.size)
            for (i in logits.indices) {
                val value = exp((logits[i] - max).toDouble())
                exps[i] = value
                sum += value
            }
            val result = FloatArray(logits.size)
            if (sum == 0.0) return result
            for (i in logits.indices) {
                result[i] = (exps[i] / sum).toFloat()
            }
            return result
        }
    }
}
