package com.example.poseonnxdemo.data

object AppRepository {

    @Volatile
    private var currentData: MobilePackageData? = null

    @Synchronized
    fun refresh(mobilePackageManager: MobilePackageManager): MobilePackageData {
        val data = mobilePackageManager.loadPackageData()
        currentData = data
        return data
    }

    @Synchronized
    fun get(): MobilePackageData? = currentData

    val actions: List<ActionInfo>
        @Synchronized get() = currentData?.actions ?: emptyList()

    val angles: Map<String, AngleSetting>
        @Synchronized get() = currentData?.angles ?: emptyMap()

    @Synchronized
    fun actionByIndex(index: Int): ActionInfo? = currentData?.actions?.firstOrNull { it.index == index }
}