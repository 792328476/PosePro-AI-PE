package com.example.poseonnxdemo.data

data class ActionInfo(
    val index: Int,
    val chineseName: String,
    val folderName: String
)

data class ScoreItem(
    val name: String?,
    val weight: Double?,
    val extra: Map<String, Any?>
)

data class AngleSetting(
    val maxAngle: Double,
    val minAngle: Double,
    val angleWeight: Double,
    val stabilityWeight: Double,
    val jointPoints: List<String>,
    val scoreItems: List<ScoreItem>,
    val direction: String? = null  // 2点模式方向：horizontal(横向) 或 vertical(纵向)，默认纵向
)

data class MobilePackageData(
    val packageDir: String,
    val actions: List<ActionInfo>,
    val angles: Map<String, AngleSetting>
)