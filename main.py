import os
import sys
import queue
import threading
import time
from datetime import datetime
from pathlib import Path

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler, FileCreatedEvent, FileDeletedEvent, FileModifiedEvent, FileMovedEvent, DirCreatedEvent, DirDeletedEvent, DirModifiedEvent, DirMovedEvent


class EventType:
    CREATED = "创建"
    DELETED = "删除"
    MODIFIED = "修改"
    MOVED = "重命名/移动"

    @classmethod
    def get_color(cls, event_type):
        return {
            cls.CREATED: "#22c55e",
            cls.DELETED: "#ef4444",
            cls.MODIFIED: "#3b82f6",
            cls.MOVED: "#f59e0b",
        }.get(event_type, "#1f2937")


class MonitorHandler(FileSystemEventHandler):
    def __init__(self, event_queue, filters=None):
        super().__init__()
        self.event_queue = event_queue
        self.filters = filters or {}

    def _should_skip(self, src_path):
        include_ext = self.filters.get("include_ext")
        exclude_ext = self.filters.get("exclude_ext")
        include_keyword = self.filters.get("include_keyword")
        exclude_keyword = self.filters.get("exclude_keyword")

        filename = os.path.basename(src_path)
        ext = os.path.splitext(filename)[1].lower()

        if include_ext:
            if not any(ext == e.lower() for e in include_ext):
                return True

        if exclude_ext:
            if any(ext == e.lower() for e in exclude_ext):
                return True

        if include_keyword:
            if not any(kw.lower() in filename.lower() for kw in include_keyword):
                return True

        if exclude_keyword:
            if any(kw.lower() in filename.lower() for kw in exclude_keyword):
                return True

        return False

    def _emit(self, event_type, src_path, dest_path=None, is_dir=False):
        if not self._should_skip(src_path) and (dest_path is None or not self._should_skip(dest_path)):
            self.event_queue.put({
                "type": event_type,
                "src": src_path,
                "dest": dest_path,
                "is_dir": is_dir,
                "time": datetime.now(),
            })

    def on_created(self, event):
        is_dir = isinstance(event, DirCreatedEvent)
        self._emit(EventType.CREATED, event.src_path, is_dir=is_dir)

    def on_deleted(self, event):
        is_dir = isinstance(event, DirDeletedEvent)
        self._emit(EventType.DELETED, event.src_path, is_dir=is_dir)

    def on_modified(self, event):
        is_dir = isinstance(event, DirModifiedEvent)
        self._emit(EventType.MODIFIED, event.src_path, is_dir=is_dir)

    def on_moved(self, event):
        is_dir = isinstance(event, DirMovedEvent)
        self._emit(EventType.MOVED, event.src_path, dest_path=event.dest_path, is_dir=is_dir)


class FileMonitorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("文件实时监控工具")
        self.root.geometry("1000x650")
        self.root.minsize(800, 500)

        self.observer = None
        self.handler = None
        self.event_queue = queue.Queue()
        self.monitoring = False
        self.watch_path = tk.StringVar()
        self.recursive = tk.BooleanVar(value=True)
        self.monitor_dirs = tk.BooleanVar(value=True)
        self.monitor_files = tk.BooleanVar(value=True)
        self.auto_scroll = tk.BooleanVar(value=True)
        self.status_text = tk.StringVar(value="就绪")
        self.event_count = {"创建": 0, "删除": 0, "修改": 0, "重命名/移动": 0}

        self._setup_ui()
        self._process_queue()

    def _setup_ui(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass

        main_frame = ttk.Frame(self.root, padding=10)
        main_frame.pack(fill=tk.BOTH, expand=True)

        self._setup_path_frame(main_frame)
        self._setup_filters_frame(main_frame)
        self._setup_control_frame(main_frame)
        self._setup_log_frame(main_frame)
        self._setup_status_bar(main_frame)

    def _setup_path_frame(self, parent):
        frame = ttk.LabelFrame(parent, text="监控路径", padding=8)
        frame.pack(fill=tk.X, pady=(0, 8))

        path_entry = ttk.Entry(frame, textvariable=self.watch_path)
        path_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))

        browse_btn = ttk.Button(frame, text="浏览...", command=self._browse_path)
        browse_btn.pack(side=tk.LEFT, padx=(0, 8))

        ttk.Checkbutton(frame, text="包含子目录", variable=self.recursive).pack(side=tk.LEFT)

    def _setup_filters_frame(self, parent):
        frame = ttk.LabelFrame(parent, text="过滤选项（留空表示不过滤）", padding=8)
        frame.pack(fill=tk.X, pady=(0, 8))

        row1 = ttk.Frame(frame)
        row1.pack(fill=tk.X, pady=2)

        ttk.Label(row1, text="包含扩展名:", width=12).pack(side=tk.LEFT)
        self.include_ext = ttk.Entry(row1)
        self.include_ext.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 12))
        ttk.Label(row1, text="例: .txt,.pdf,.docx", foreground="#6b7280").pack(side=tk.LEFT)

        row2 = ttk.Frame(frame)
        row2.pack(fill=tk.X, pady=2)

        ttk.Label(row2, text="排除扩展名:", width=12).pack(side=tk.LEFT)
        self.exclude_ext = ttk.Entry(row2)
        self.exclude_ext.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 12))

        row3 = ttk.Frame(frame)
        row3.pack(fill=tk.X, pady=2)

        ttk.Label(row3, text="包含关键词:", width=12).pack(side=tk.LEFT)
        self.include_kw = ttk.Entry(row3)
        self.include_kw.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 12))
        ttk.Label(row3, text="例: report,data", foreground="#6b7280").pack(side=tk.LEFT)

        row4 = ttk.Frame(frame)
        row4.pack(fill=tk.X, pady=2)

        ttk.Label(row4, text="排除关键词:", width=12).pack(side=tk.LEFT)
        self.exclude_kw = ttk.Entry(row4)
        self.exclude_kw.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 12))

        row5 = ttk.Frame(frame)
        row5.pack(fill=tk.X, pady=(4, 0))

        ttk.Checkbutton(row5, text="监控文件", variable=self.monitor_files).pack(side=tk.LEFT)
        ttk.Checkbutton(row5, text="监控文件夹", variable=self.monitor_dirs).pack(side=tk.LEFT, padx=16)
        ttk.Checkbutton(row5, text="自动滚动", variable=self.auto_scroll).pack(side=tk.LEFT)

    def _setup_control_frame(self, parent):
        frame = ttk.Frame(parent)
        frame.pack(fill=tk.X, pady=(0, 8))

        self.start_btn = ttk.Button(frame, text="▶ 开始监控", command=self._start_monitoring, style="Accent.TButton")
        self.start_btn.pack(side=tk.LEFT)

        self.stop_btn = ttk.Button(frame, text="■ 停止监控", command=self._stop_monitoring, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, padx=8)

        ttk.Button(frame, text="清空日志", command=self._clear_log).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(frame, text="导出日志", command=self._export_log).pack(side=tk.LEFT, padx=(0, 8))

        self.stats_label = ttk.Label(frame, text="创建:0  删除:0  修改:0  移动:0")
        self.stats_label.pack(side=tk.RIGHT)

    def _setup_log_frame(self, parent):
        frame = ttk.LabelFrame(parent, text="监控日志", padding=4)
        frame.pack(fill=tk.BOTH, expand=True)

        columns = ("time", "type", "category", "path")
        self.tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="extended")

        self.tree.heading("time", text="时间")
        self.tree.heading("type", text="事件类型")
        self.tree.heading("category", text="类别")
        self.tree.heading("path", text="路径")

        self.tree.column("time", width=160, anchor=tk.W, stretch=False)
        self.tree.column("type", width=90, anchor=tk.CENTER, stretch=False)
        self.tree.column("category", width=70, anchor=tk.CENTER, stretch=False)
        self.tree.column("path", width=600, anchor=tk.W, stretch=True)

        self.tree.tag_configure("创建", foreground=EventType.get_color("创建"))
        self.tree.tag_configure("删除", foreground=EventType.get_color("删除"))
        self.tree.tag_configure("修改", foreground=EventType.get_color("修改"))
        self.tree.tag_configure("重命名/移动", foreground=EventType.get_color("重命名/移动"))

        scrollbar_y = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=self.tree.yview)
        scrollbar_x = ttk.Scrollbar(frame, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.configure(yscrollcommand=scrollbar_y.set, xscrollcommand=scrollbar_x.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        scrollbar_y.grid(row=0, column=1, sticky="ns")
        scrollbar_x.grid(row=1, column=0, sticky="ew")

        frame.grid_rowconfigure(0, weight=1)
        frame.grid_columnconfigure(0, weight=1)

        self.tree.bind("<Double-1>", self._on_double_click)

    def _setup_status_bar(self, parent):
        frame = ttk.Frame(parent)
        frame.pack(fill=tk.X, pady=(8, 0))

        status_bar = ttk.Label(frame, textvariable=self.status_text, relief=tk.SUNKEN, anchor=tk.W, padding=(8, 4))
        status_bar.pack(fill=tk.X)

    def _browse_path(self):
        path = filedialog.askdirectory(title="选择要监控的文件夹")
        if path:
            self.watch_path.set(path)

    def _parse_filters(self):
        def parse_list(entry):
            text = entry.get().strip()
            if not text:
                return None
            return [item.strip() for item in text.split(",") if item.strip()]

        return {
            "include_ext": parse_list(self.include_ext),
            "exclude_ext": parse_list(self.exclude_ext),
            "include_keyword": parse_list(self.include_kw),
            "exclude_keyword": parse_list(self.exclude_kw),
        }

    def _start_monitoring(self):
        path = self.watch_path.get().strip()
        if not path:
            messagebox.showwarning("提示", "请先选择要监控的文件夹路径")
            return
        if not os.path.exists(path):
            messagebox.showerror("错误", f"路径不存在: {path}")
            return
        if not os.path.isdir(path):
            messagebox.showerror("错误", f"路径不是文件夹: {path}")
            return

        filters = self._parse_filters()
        self.handler = MonitorHandler(self.event_queue, filters=filters)
        self.observer = Observer()
        self.observer.schedule(self.handler, path, recursive=self.recursive.get())
        self.observer.start()
        self.monitoring = True

        self.start_btn.configure(state=tk.DISABLED)
        self.stop_btn.configure(state=tk.NORMAL)
        self.status_text.set(f"正在监控: {path}")

    def _stop_monitoring(self):
        if self.observer:
            self.observer.stop()
            self.observer.join(timeout=3)
            self.observer = None
        self.handler = None
        self.monitoring = False

        self.start_btn.configure(state=tk.NORMAL)
        self.stop_btn.configure(state=tk.DISABLED)
        self.status_text.set("监控已停止")

    def _clear_log(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.event_count = {"创建": 0, "删除": 0, "修改": 0, "重命名/移动": 0}
        self._update_stats()

    def _export_log(self):
        items = self.tree.get_children()
        if not items:
            messagebox.showinfo("提示", "没有可导出的日志")
            return

        filepath = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV 文件", "*.csv"), ("文本文件", "*.txt"), ("所有文件", "*.*")],
            initialfile=f"file_monitor_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        )
        if not filepath:
            return

        try:
            with open(filepath, "w", encoding="utf-8-sig") as f:
                f.write("时间,事件类型,类别,路径,目标路径\n")
                for item in items:
                    values = self.tree.item(item, "values")
                    line = ",".join(f'"{v}"' if "," in str(v) or '"' in str(v) else str(v) for v in values)
                    f.write(line + "\n")
            messagebox.showinfo("成功", f"日志已导出到:\n{filepath}")
        except Exception as e:
            messagebox.showerror("错误", f"导出失败: {str(e)}")

    def _on_double_click(self, event):
        selection = self.tree.selection()
        if not selection:
            return
        values = self.tree.item(selection[0], "values")
        if not values:
            return
        path = values[3]
        if path and os.path.exists(os.path.dirname(path)):
            try:
                os.startfile(os.path.dirname(path))
            except Exception as e:
                messagebox.showerror("错误", f"无法打开目录: {str(e)}")

    def _process_queue(self):
        try:
            while True:
                event = self.event_queue.get_nowait()
                self._handle_event(event)
        except queue.Empty:
            pass
        finally:
            self.root.after(100, self._process_queue)

    def _handle_event(self, event):
        event_type = event["type"]
        src = event["src"]
        dest = event.get("dest")
        is_dir = event["is_dir"]
        ts = event["time"].strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

        if is_dir and not self.monitor_dirs.get():
            return
        if not is_dir and not self.monitor_files.get():
            return

        category = "文件夹" if is_dir else "文件"
        path_display = f"{src}"
        if dest:
            path_display = f"{src}  →  {dest}"

        values = (ts, event_type, category, path_display)
        self.tree.insert("", tk.END, values=values, tags=(event_type,))
        self.event_count[event_type] = self.event_count.get(event_type, 0) + 1
        self._update_stats()

        if self.auto_scroll.get():
            children = self.tree.get_children()
            if children:
                self.tree.see(children[-1])

    def _update_stats(self):
        self.stats_label.configure(
            text=f"创建:{self.event_count['创建']}  删除:{self.event_count['删除']}  修改:{self.event_count['修改']}  移动:{self.event_count['重命名/移动']}"
        )

    def on_close(self):
        if self.monitoring:
            self._stop_monitoring()
        self.root.destroy()


def main():
    root = tk.Tk()
    app = FileMonitorApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_close)
    root.mainloop()


if __name__ == "__main__":
    main()
