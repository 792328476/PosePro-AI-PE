package com.example.poseonnxdemo.pose

data class ClassificationResult(
    val actionName: String,
    val confidence: Float,
    val timestamp: Long
)