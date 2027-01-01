package com.webmedialive.library

import android.content.Context
import java.net.BindException
import java.net.Inet4Address
import java.net.InetSocketAddress
import java.net.NetworkInterface
import java.net.ServerSocket
import kotlin.random.Random

/** One active IPv4 address plus a friendly connection label. */
data class NetAddr(val ip: String, val label: String)

object NetworkUtils {

    /** Every non-loopback IPv4 on active interfaces, with a human label. */
    fun activeIPv4(context: Context): List<NetAddr> {
        val out = ArrayList<NetAddr>()
        try {
            for (ni in NetworkInterface.getNetworkInterfaces()) {
                if (!ni.isUp || ni.isLoopback) continue
                val base = labelFor(ni.name)
                for (ia in ni.inetAddresses) {
                    if (ia is Inet4Address && !ia.isLoopbackAddress) {
                        val ip = ia.hostAddress ?: continue
                        val tag = if (ip.startsWith("169.254."))
                            context.getString(R.string.net_link_local) else base
                        out.add(NetAddr(ip, "$tag · ${ni.name}"))
                    }
                }
            }
        } catch (_: Exception) {
        }
        return out
    }

    /** Best single site-local address to reach the running server, or 127.0.0.1. */
    fun primaryIp(): String {
        try {
            for (ni in NetworkInterface.getNetworkInterfaces()) {
                if (!ni.isUp || ni.isLoopback) continue
                for (ia in ni.inetAddresses) {
                    if (!ia.isLoopbackAddress && ia is Inet4Address && ia.isSiteLocalAddress) {
                        return ia.hostAddress ?: "127.0.0.1"
                    }
                }
            }
        } catch (_: Exception) {
        }
        return "127.0.0.1"
    }

    /** True when [port] can be bound on the wildcard address (i.e. it is free). */
    fun isPortFree(port: Int): Boolean {
        if (port < 1 || port > 65535) return false
        var socket: ServerSocket? = null
        return try {
            socket = ServerSocket()
            socket.reuseAddress = true
            socket.bind(InetSocketAddress(port))
            true
        } catch (_: BindException) {
            false
        } catch (_: Exception) {
            false
        } finally {
            try {
                socket?.close()
            } catch (_: Exception) {
            }
        }
    }

    /** A random free port in 5000..9999, else an OS-assigned ephemeral one, else null. */
    fun findRandomAvailablePort(): Int? {
        repeat(40) {
            val p = Random.nextInt(5000, 10000)
            if (isPortFree(p)) return p
        }
        var socket: ServerSocket? = null
        return try {
            socket = ServerSocket(0)
            socket.localPort
        } catch (_: Exception) {
            null
        } finally {
            try {
                socket?.close()
            } catch (_: Exception) {
            }
        }
    }

    private fun labelFor(name: String): String = when {
        name.startsWith("wlan") -> "Wi-Fi"
        name.startsWith("rmnet") || name.startsWith("ccmni") ||
            name.startsWith("mobile") || name.startsWith("vcc") -> "Mobile"
        name.startsWith("tun") || name.startsWith("ppp") || name.startsWith("tap") -> "VPN"
        name.startsWith("eth") || name.startsWith("bond") || name.startsWith("dummy") -> "Ethernet"
        name.startsWith("br") || name.startsWith("docker") -> "Bridge"
        else -> name
    }
}
