package com.example.poseonnxdemo.data

import android.content.res.AssetManager
import android.util.Log
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.io.InputStreamReader
import java.nio.charset.StandardCharsets

class MobilePackageManager(
    private val assetManager: AssetManager,
    private val filesDir: File,
    explicitPackageDir: String? = null
) {

    private val packageDir: String = explicitPackageDir
        ?.trim('/')
        ?.takeIf { it.isNotBlank() }
        ?: resolveLatestPackage()

    private fun resolveLatestPackage(): String {
        val packages = assetManager
            .list(PACKAGE_ROOT)
            ?.filter { it.isNotBlank() }
            ?.sorted()
        require(!packages.isNullOrEmpty()) {
            "No exported model package found under assets/$PACKAGE_ROOT."
        }
        return "$PACKAGE_ROOT/${packages.last()}"
    }

    private fun assetExists(path: String): Boolean {
        val parent = path.substringBeforeLast('/', "")
        val name = path.substringAfterLast('/')
        val entries = assetManager.list(parent)
        return entries?.contains(name) == true
    }

    private fun readAssetUtf8(path: String): String {
        return assetManager.open(path).use { input ->
            InputStreamReader(input, StandardCharsets.UTF_8).use { reader ->
                reader.readText()
            }
        }
    }

    fun copyAssetToFiles(fileName: String): String {
        val candidates = listOf(
            "$packageDir/$fileName",
            "$packageDir/model/$fileName",
            fileName
        )
        val assetPath = candidates.firstOrNull { path ->
            try {
                assetManager.open(path).close()
                true
            } catch (_: Exception) {
                false
            }
        } ?: throw IllegalStateException(
            "Asset $fileName not found in package $packageDir"
        )

        val outFile = File(filesDir, fileName)
        outFile.parentFile?.mkdirs()
        if (!outFile.exists()) {
            assetManager.open(assetPath).use { input ->
                FileOutputStream(outFile).use { output ->
                    input.copyTo(output)
                }
            }
        }
        return outFile.absolutePath
    }

    fun loadPackageData(): MobilePackageData {
        val actions = loadActionMapping()
        val angles = loadAngleSettings()
        return MobilePackageData(
            packageDir = packageDir,
            actions = actions,
            angles = angles
        )
    }

    fun loadActionMapping(): List<ActionInfo> {
        if (!assetExists("$packageDir/action_mapping.json")) {
            return emptyList()
        }
        val jsonText = readAssetUtf8("$packageDir/action_mapping.json")
        val root = JSONObject(jsonText)
        val array = root.getJSONArray("action_mapping")
        val result = mutableListOf<ActionInfo>()
        for (i in 0 until array.length()) {
            val obj = array.getJSONObject(i)
            result += ActionInfo(
                index = obj.getInt("index"),
                chineseName = obj.optString("chinese_name", obj.optString("name")),
                folderName = obj.optString("folder_name", obj.optString("id"))
            )
        }
        return result.sortedBy { it.index }
    }

    fun loadAngleSettings(): Map<String, AngleSetting> {
        val jsonText = readAssetUtf8("$packageDir/angle_settings.json")
        val root = JSONObject(jsonText)
        val result = mutableMapOf<String, AngleSetting>()
        val keys = root.keys()
        while (keys.hasNext()) {
            val key = keys.next()
            val obj = root.getJSONObject(key)
            val jointArray = obj.optJSONArray("joint_points") ?: JSONArray()
            val joints = mutableListOf<String>()
            for (i in 0 until jointArray.length()) {
                joints += jointArray.getString(i)
            }
            val scoreItems = parseScoreItems(obj.optJSONArray("score_items"))
            val correctionRules = parseScoreItems(obj.optJSONArray("correction_rules"))
            result[key] = AngleSetting(
                maxAngle = obj.optDouble("max_angle", 0.0),
                minAngle = obj.optDouble("min_angle", 0.0),
                angleWeight = obj.optDouble("angle_weight", 1.0),
                stabilityWeight = obj.optDouble("stability_weight", 0.5),
                jointPoints = joints,
                scoreItems = scoreItems + correctionRules,
                direction = obj.optString("direction").takeIf { it.isNotBlank() }
            )
        }
        return result
    }

    private fun parseScoreItems(array: JSONArray?): List<ScoreItem> {
        if (array == null) return emptyList()
        val list = mutableListOf<ScoreItem>()
        for (i in 0 until array.length()) {
            val item = array.optJSONObject(i) ?: continue
            list += ScoreItem(
                name = item.optString("name", null),
                weight = if (item.has("weight")) item.optDouble("weight") else null,
                extra = item.toMap()
            )
        }
        return list
    }

    fun logSummary(tag: String = "MobilePackage") {
        try {
            val data = loadPackageData()
            Log.i(
                tag,
                "Loaded actions=${data.actions.size}, angleSettings=${data.angles.size}, packageDir=${data.packageDir}"
            )
        } catch (t: Throwable) {
            Log.e(tag, "Failed to load configs", t)
        }
    }

    fun getPackageDir(): String = packageDir

    companion object {
        private const val PACKAGE_ROOT = "mobile_package"
    }
}

private fun JSONObject.toMap(): Map<String, Any?> {
    val map = mutableMapOf<String, Any?>()
    val keys = keys()
    while (keys.hasNext()) {
        val key = keys.next()
        val value = when (val raw = get(key)) {
            is JSONObject -> raw.toMap()
            is JSONArray -> raw.toList()
            JSONObject.NULL -> null
            else -> raw
        }
        map[key] = value
    }
    return map
}

private fun JSONArray.toList(): List<Any?> {
    val list = mutableListOf<Any?>()
    for (i in 0 until length()) {
        val value = when (val raw = get(i)) {
            is JSONObject -> raw.toMap()
            is JSONArray -> raw.toList()
            JSONObject.NULL -> null
            else -> raw
        }
        list += value
    }
    return list
}

