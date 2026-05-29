package com.example.poseonnxdemo.pose

@Suppress("ArrayInDataClass")
data class LivePrediction(
    val actionName: String?,
    val actionIndex: Int,
    val confidence: Float,
    val probabilities: FloatArray
)
