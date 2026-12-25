package com.vdl.mobile

import android.app.Application
import android.util.Log
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform

/**
 * 应用入口：启动 Python 运行时。
 * Chaquopy 的 Python 与 App 同进程，初始化一次即可全局复用。
 * 初始化失败时不让 App 崩溃，交由主界面提示，避免用户看到闪退。
 */
class VdlApp : Application() {

    @Volatile
    var pythonReady: Boolean = false
        private set

    override fun onCreate() {
        super.onCreate()
        pythonReady = try {
            if (!Python.isStarted()) {
                Python.start(AndroidPlatform(this))
            }
            true
        } catch (t: Throwable) {
            Log.e("VDL", "Python 运行时初始化失败", t)
            false
        }
    }
}