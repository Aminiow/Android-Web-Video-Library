package com.webmedialive.library

import androidx.lifecycle.MutableLiveData

/**
 * Process-wide, in-memory view of the embedded server's lifecycle so every fragment
 * reflects the same status without binding to the service. The service runs in the
 * same process, so a plain singleton is enough (no IPC needed).
 */
object ServerRuntime {

    enum class Status { STOPPED, STARTING, RUNNING, FAILED }

    val status: MutableLiveData<Status> = MutableLiveData(Status.STOPPED)

    @Volatile
    var lastError: String? = null

    fun isRunning(): Boolean = status.value == Status.RUNNING
}
