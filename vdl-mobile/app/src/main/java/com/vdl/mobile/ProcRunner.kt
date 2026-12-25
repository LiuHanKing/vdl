package com.vdl.mobile

import java.io.File
import java.util.concurrent.TimeUnit

/**
 * 供 Python 侧调用的外部进程执行器。
 *
 * 背景：Chaquopy 的 Python 缺少 _posixsubprocess 扩展，subprocess 无法启动外部程序，
 * 而 yt-dlp 合并音视频必须执行 ffmpeg。这里用 Java 的 ProcessBuilder 补上这一层，
 * Python 通过 Chaquopy 调用本类完成执行，行为与 subprocess.run 保持一致。
 *
 * 安全要点：只接受本应用 native 库目录下的可执行文件，杜绝被诱导执行任意程序。
 */
object ProcRunner {

    private const val TIMEOUT_SECONDS = 600L
    private const val MAX_OUTPUT_CHARS = 8 * 1024 * 1024

    @Volatile
    private var allowedDir: String = ""

    fun setAllowedDir(dir: String) {
        allowedDir = dir ?: ""
    }

    /** 执行命令，返回 [退出码, 标准输出, 标准错误]。 */
    fun run(args: Array<String>, stdin: String?): Array<Any> {
        if (args.isEmpty()) {
            return arrayOf(-1, "", "空命令")
        }
        val exe = File(args[0])
        if (allowedDir.isNotEmpty() && !exe.absolutePath.startsWith(allowedDir)) {
            return arrayOf(-1, "", "拒绝执行非应用目录下的程序：${exe.absolutePath}")
        }
        if (!exe.isFile || !exe.canExecute()) {
            return arrayOf(-1, "", "无法执行：${exe.absolutePath}")
        }
        var process: Process? = null
        return try {
            val pb = ProcessBuilder(*args)
            pb.directory(File(exe.parent ?: "/"))
            process = pb.start()
            if (!stdin.isNullOrEmpty()) {
                process.outputStream.use { it.write(stdin.toByteArray()) }
            } else {
                process.outputStream.close()
            }
            val out = readLimited(process.inputStream)
            val err = readLimited(process.errorStream)
            val finished = process.waitFor(TIMEOUT_SECONDS, TimeUnit.SECONDS)
            if (!finished) {
                process.destroyForcibly()
                arrayOf(-1, out, err + "\n执行超时")
            } else {
                arrayOf(process.exitValue(), out, err)
            }
        } catch (t: Throwable) {
            try {
                process?.destroyForcibly()
            } catch (_: Throwable) {
            }
            arrayOf(-1, "", t.message ?: t.toString())
        }
    }

    /** 有界读取，避免异常程序把内存吃满。 */
    private fun readLimited(stream: java.io.InputStream): String {
        stream.use {
            val sb = StringBuilder()
            val buf = ByteArray(8192)
            while (true) {
                val n = it.read(buf)
                if (n <= 0) break
                sb.append(String(buf, 0, n, Charsets.UTF_8))
                if (sb.length >= MAX_OUTPUT_CHARS) break
            }
            return sb.toString()
        }
    }
}