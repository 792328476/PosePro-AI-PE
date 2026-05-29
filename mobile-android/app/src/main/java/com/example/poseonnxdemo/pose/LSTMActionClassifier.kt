package com.example.poseonnxdemo.pose

import com.google.mediapipe.tasks.components.containers.NormalizedLandmark

/**
 * 占位版 LSTM 动作分类器，返回固定结果以保证工程可编译。
 * 后续可替换为真实的 ONNX LSTM 推理实现。
 */
class LSTMActionClassifier {

    fun classify(landmarks: List<NormalizedLandmark>): LivePrediction {
        return LivePrediction(
            actionName = null,
            actionIndex = -1,
            confidence = 0f,
            probabilities = floatArrayOf()
        )
    }

    fun reset() {
        // no-op
    }
}
