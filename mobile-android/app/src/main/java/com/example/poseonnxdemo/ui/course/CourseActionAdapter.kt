package com.example.poseonnxdemo.ui.course

import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.widget.TextView
import androidx.recyclerview.widget.RecyclerView
import com.example.poseonnxdemo.R

class CourseActionAdapter(
    private val actions: List<CourseAction>,
    private val onActionClick: (CourseAction) -> Unit
) : RecyclerView.Adapter<CourseActionAdapter.ViewHolder>() {

    inner class ViewHolder(view: View) : RecyclerView.ViewHolder(view) {
        val tvActionName: TextView = view.findViewById(R.id.tvActionName)
        val tvActionCount: TextView = view.findViewById(R.id.tvActionCount)
        val tvActionIndex: TextView = view.findViewById(R.id.tvActionIndex)
        val cardRoot: View = view.findViewById(R.id.cardRoot)

        fun bind(action: CourseAction, position: Int) {
            tvActionName.text = action.title
            tvActionCount.text = action.subtitle
            tvActionIndex.text = "${position + 1}/${actions.size}"

            cardRoot.setOnClickListener {
                onActionClick(action)
            }
        }
    }

    override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): ViewHolder {
        val view = LayoutInflater.from(parent.context)
            .inflate(R.layout.item_course_action, parent, false)
        return ViewHolder(view)
    }

    override fun onBindViewHolder(holder: ViewHolder, position: Int) {
        holder.bind(actions[position], position)
    }

    override fun getItemCount(): Int = actions.size

    /**
     * 获取指定位置卡片的 View
     */
    fun getCardViewAt(position: Int, recyclerView: RecyclerView): View? {
        val viewHolder = recyclerView.findViewHolderForAdapterPosition(position)
        return viewHolder?.itemView?.findViewById(R.id.cardRoot)
    }
}
