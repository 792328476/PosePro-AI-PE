package com.example.poseonnxdemo.pose

import android.graphics.Color

data class LowPolyMesh(
    val palette: List<Int>,
    val polygons: List<IntArray>
) {
    companion object {
        val DEFAULT = LowPolyMesh(emptyList(), emptyList())
    }
}
