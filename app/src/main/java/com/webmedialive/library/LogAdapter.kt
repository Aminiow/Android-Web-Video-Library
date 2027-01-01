package com.webmedialive.library

import android.view.LayoutInflater
import android.view.ViewGroup
import androidx.core.content.ContextCompat
import androidx.recyclerview.widget.RecyclerView
import com.webmedialive.library.databinding.ItemLogBinding

data class LogEntry(
    val level: String,
    val message: String,
    val time: String,
    val category: String
) {
    fun normalizedLevel(): String = when (level.lowercase()) {
        "error", "critical", "fatal" -> "ERROR"
        "warning", "warn" -> "WARN"
        "debug" -> "DEBUG"
        else -> "INFO"
    }
}

class LogAdapter(
    private val onLongPress: (LogEntry) -> Unit
) : RecyclerView.Adapter<LogAdapter.VH>() {

    private var all: List<LogEntry> = emptyList()
    private var shown: List<LogEntry> = emptyList()

    private var levelFilter: String? = null
    private var categoryFilter: String? = null
    private var query: String = ""

    fun submit(list: List<LogEntry>) {
        all = list
        apply()
    }

    fun setLevel(level: String?) {
        levelFilter = level
        apply()
    }

    fun setCategory(category: String?) {
        categoryFilter = category
        apply()
    }

    fun setQuery(q: String) {
        query = q.trim().lowercase()
        apply()
    }

    fun visibleText(): String = shown.joinToString("\n") { e ->
        val t = if (e.time.isNotEmpty()) "${e.time} " else ""
        val c = if (e.category.isNotEmpty()) "[${e.category}] " else ""
        "$t${e.level} $c${e.message}"
    }

    fun visibleCount(): Int = shown.size

    private fun apply() {
        shown = all.filter { e ->
            (levelFilter == null || e.normalizedLevel() == levelFilter) &&
                (categoryFilter == null || e.category == categoryFilter) &&
                (query.isEmpty() ||
                    e.message.lowercase().contains(query) ||
                    e.category.lowercase().contains(query) ||
                    e.level.lowercase().contains(query))
        }
        notifyDataSetChanged()
    }

    class VH(val binding: ItemLogBinding) : RecyclerView.ViewHolder(binding.root)

    override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): VH {
        val b = ItemLogBinding.inflate(LayoutInflater.from(parent.context), parent, false)
        return VH(b)
    }

    override fun getItemCount(): Int = shown.size

    override fun onBindViewHolder(holder: VH, position: Int) {
        val e = shown[position]
        val ctx = holder.binding.root.context
        holder.binding.tvLevel.text = e.level.uppercase().ifEmpty { "INFO" }
        holder.binding.tvLevel.setTextColor(
            ContextCompat.getColor(
                ctx,
                when (e.normalizedLevel()) {
                    "ERROR" -> R.color.log_error
                    "WARN" -> R.color.log_warn
                    "DEBUG" -> R.color.log_debug
                    else -> R.color.log_info
                }
            )
        )
        holder.binding.tvCategory.text = e.category
        holder.binding.tvCategory.visibility =
            if (e.category.isEmpty()) android.view.View.GONE else android.view.View.VISIBLE
        holder.binding.tvTime.text = e.time
        holder.binding.tvMessage.text = e.message
        holder.binding.root.setOnLongClickListener { onLongPress(e); true }
    }
}
