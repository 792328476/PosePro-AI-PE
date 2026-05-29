package com.example.poseonnxdemo.pose

import android.content.res.AssetManager
import android.graphics.Color
import android.util.Log
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.FileInputStream
import java.io.InputStream
import java.nio.charset.StandardCharsets

object LowPolyMeshLoader {

    private const val TAG = "LowPolyMeshLoader"
    private val FILE_CANDIDATES = arrayOf("lowpoly_mesh.json", "default_mesh.json")

    fun loadFromAssets(
        assetManager: AssetManager,
        directory: String = "lowpoly"
    ): LowPolyMesh? {
        // 保留加载逻辑，后续切换 3D 网格时可复用 JSON 管道。
        for (name in FILE_CANDIDATES) {
            val assetPath = if (directory.isBlank()) name else "$directory/$name"
            try {
                assetManager.open(assetPath).use { input ->
                    return parseMesh(input)
                }
            } catch (_: Throwable) {
                // Try next candidate
            }
        }
        Log.w(TAG, "Failed to locate low poly mesh under assets/$directory")
        return null
    }

    fun loadFromDirectory(
        directory: File,
        fileName: String? = null
    ): LowPolyMesh? {
        val names = if (fileName.isNullOrBlank()) FILE_CANDIDATES else arrayOf(fileName)
        for (name in names) {
            val file = File(directory, name)
            if (!file.exists() || !file.isFile) continue
            try {
                FileInputStream(file).use { input ->
                    return parseMesh(input)
                }
            } catch (t: Throwable) {
                Log.w(TAG, "Failed to load mesh from file ${file.absolutePath}: ${t.message}")
            }
        }
        return null
    }

    private fun parseMesh(stream: InputStream): LowPolyMesh? {
        val jsonText = stream.readBytes().toString(StandardCharsets.UTF_8)
        val root = JSONObject(jsonText)
        val polygons = parsePolygons(root.optJSONArray("polygons"))
        if (polygons.isEmpty()) {
            Log.w(TAG, "Mesh parsing failed: no polygons defined")
            return null
        }
        val palette = parsePalette(root.optJSONArray("palette"))
        return LowPolyMesh(
            palette = palette.ifEmpty { LowPolyMesh.DEFAULT.palette },
            polygons = polygons
        )
    }

    private fun parsePalette(array: JSONArray?): List<Int> {
        if (array == null) return emptyList()
        val colors = mutableListOf<Int>()
        for (i in 0 until array.length()) {
            val colorText = array.optString(i, null) ?: continue
            try {
                colors += Color.parseColor(colorText)
            } catch (_: IllegalArgumentException) {
                Log.w(TAG, "Ignoring invalid color entry: $colorText")
            }
        }
        return colors
    }

    private fun parsePolygons(array: JSONArray?): List<IntArray> {
        if (array == null) return emptyList()
        val result = mutableListOf<IntArray>()
        for (i in 0 until array.length()) {
            val polygonArray = array.optJSONArray(i) ?: continue
            val polygon = IntArray(polygonArray.length())
            var valid = true
            for (j in 0 until polygonArray.length()) {
                val value = polygonArray.optInt(j, Int.MIN_VALUE)
                if (value == Int.MIN_VALUE) {
                    valid = false
                    break
                }
                polygon[j] = value
            }
            if (valid && polygon.isNotEmpty()) {
                result += polygon
            }
        }
        return result
    }
}
