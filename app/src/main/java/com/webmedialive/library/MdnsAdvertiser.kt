package com.webmedialive.library

import android.net.wifi.WifiManager
import android.util.Log
import java.net.Inet4Address
import java.net.NetworkInterface
import javax.jmdns.JmDNS
import javax.jmdns.ServiceInfo

/**
 * Advertises a real, browser-resolvable mDNS name on the LAN:
 *
 *     http://{id}.video-library.local:{port}
 *
 * Android's framework NsdManager cannot set an arbitrary hostname from a normal app
 * (its setHostname() is @hide), so we bundle JmDNS — a pure-Java mDNS responder — and
 * register the host A record ourselves. This is the same technique used by other
 * "custom .local" Android apps.
 *
 * Caveat: the client device must also run an mDNS resolver (macOS/iOS/Linux w/ avahi
 * do; Windows needs Bonjour). See README.
 */
class MdnsAdvertiser(private val wifi: WifiManager?) {
    private var jmdns: JmDNS? = null
    private var serviceInfo: ServiceInfo? = null

    fun start(id: String, port: Int): Boolean {
        return try {
            val addr = siteLocalIPv4() ?: return false
            // JmDNS hostname is the name WITHOUT the trailing ".local".
            val host = "$id.video-library"
            val dns = JmDNS.create(addr, host)
            // Register the HTTP service so service browsers also see it.
            val info = ServiceInfo.create(
                "_http._tcp.local.",
                "Video Library $id",
                port,
                0, 0,
                mapOf("path" to "/", "id" to id)
            )
            dns.registerService(info)
            jmdns = dns
            serviceInfo = info
            Log.i(TAG, "Advertised $host.local on $addr:$port")
            true
        } catch (e: Exception) {
            Log.e(TAG, "mDNS start failed", e)
            false
        }
    }

    fun stop() {
        try {
            serviceInfo?.let { jmdns?.unregisterService(it) }
            jmdns?.close()
        } catch (e: Exception) {
            Log.e(TAG, "mDNS stop failed", e)
        } finally {
            jmdns = null
            serviceInfo = null
        }
    }

    private fun siteLocalIPv4(): java.net.InetAddress? {
        try {
            for (ni in NetworkInterface.getNetworkInterfaces()) {
                if (!ni.isUp || ni.isLoopback) continue
                for (ia in ni.inetAddresses) {
                    if (!ia.isLoopbackAddress && ia is Inet4Address && ia.isSiteLocalAddress) {
                        return ia
                    }
                }
            }
        } catch (e: Exception) {
            Log.e(TAG, "no site-local IPv4", e)
        }
        return null
    }

    companion object { private const val TAG = "MdnsAdvertiser" }
}
