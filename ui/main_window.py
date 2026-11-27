
import tkinter as tk

from tkinter import ttk, messagebox
from pathlib import Path
from threading import Thread
from queue import Queue, Empty

from models.repository import Repository
from models.scan_result import ScanResult, ScanStatus

from services.excel_service import ExcelService
from services.git_service import GitService
from services.tracker_service import TrackerService


class MainWindow:

    def __init__(
        self,
        root: tk.Tk,
        config_file: Path,
        cache_dir: Path,
    ):

        self.root = root
        self.root.title("Git Submodule Tracker")
        self.root.geometry("1400x850")
        self.root.minsize(1000, 650)

        # Services

        self.excel_service = ExcelService(config_file)
        self.git_service = GitService(timeout=300)

        self.tracker_service = TrackerService(
            self.git_service,
            cache_dir,
        )

        # Application state

        self.clients: list[Repository] = []
        self.tracked: list[Repository] = []

        self.branches: dict[str, str] = {}

        self.results: list[ScanResult] = []
        self.displayed_results: list[ScanResult] = []

        self.sort_column = None
        self.sort_reverse = False

        self.busy = False
        self.task_queue = Queue()

        # Interface variables

        self.repository_var = tk.StringVar()
        self.branch_var = tk.StringVar()

        self.filter_var = tk.StringVar(
            value="Matching submodules"
        )

        self.latest_commit_var = tk.StringVar(
            value="Latest commit: -"
        )

        self.status_var = tk.StringVar(
            value="Ready"
        )

        self.progress_var = tk.DoubleVar(value=0)

        self.progress_text_var = tk.StringVar(
            value="Ready"
        )

        self.result_count_var = tk.StringVar(
            value="Showing 0 results"
        )

        self.statistics = {
            "total_results": tk.StringVar(value="0"),
            "UP TO DATE": tk.StringVar(value="0"),
            "BEHIND": tk.StringVar(value="0"),
            "AHEAD": tk.StringVar(value="0"),
            "DIVERGED": tk.StringVar(value="0"),
            "ERROR": tk.StringVar(value="0"),
        }

        # Build interface

        self._configure_styles()
        self._build_ui()

        # Load Excel configuration

        self.reload_configuration()

        # Process background task results

        self.root.after(100, self._process_queue)

        self.root.protocol(
            "WM_DELETE_WINDOW",
            self._on_close,
        )

    # ==========================================
    # STYLES
    # ==========================================

    def _configure_styles(self):

        style = ttk.Style(self.root)

        style.theme_use("clam")

        style.configure(
            "Treeview",
            rowheight=28,
            font=("Sans", 10),
        )

        style.configure(
            "Treeview.Heading",
            font=("Sans", 10, "bold"),
        )

        style.configure(
            "Title.TLabel",
            font=("Sans", 18, "bold"),
        )

        style.configure(
            "Statistic.TLabel",
            font=("Sans", 22, "bold"),
        )

        style.configure(
            "TButton",
            padding=6,
        )

    # ==========================================
    # INTERFACE
    # ==========================================

    def _build_ui(self):

        container = ttk.Frame(
            self.root,
            padding=15,
        )

        container.pack(
            fill=tk.BOTH,
            expand=True,
        )

        self._build_header(container)
        self._build_controls(container)
        self._build_statistics(container)
        self._build_filters(container)
        self._build_results_table(container)
        self._build_details(container)
        self._build_status_bar(container)

    def _build_header(self, parent):

        frame = ttk.Frame(parent)
        frame.pack(fill=tk.X, pady=(0, 15))

        ttk.Label(
            frame,
            text="Git Submodule Tracker",
            style="Title.TLabel",
        ).pack(side=tk.LEFT)

        ttk.Label(
            frame,
            text="v0.1.0",
        ).pack(side=tk.RIGHT)

    def _build_controls(self, parent):

        frame = ttk.LabelFrame(
            parent,
            text="Scan configuration",
            padding=10,
        )

        frame.pack(fill=tk.X, pady=(0, 10))

        frame.columnconfigure(1, weight=1)
        frame.columnconfigure(3, weight=1)

        ttk.Label(
            frame,
            text="Repository:",
        ).grid(row=0, column=0, padx=5, pady=5)

        self.repository_combo = ttk.Combobox(
            frame,
            textvariable=self.repository_var,
            state="readonly",
            width=30,
        )

        self.repository_combo.grid(
            row=0,
            column=1,
            sticky="ew",
            padx=5,
            pady=5,
        )

        self.repository_combo.bind(
            "<<ComboboxSelected>>",
            self._on_repository_selected,
        )

        ttk.Label(
            frame,
            text="Branch:",
        ).grid(row=0, column=2, padx=5, pady=5)

        self.branch_combo = ttk.Combobox(
            frame,
            textvariable=self.branch_var,
            state="readonly",
            width=20,
        )

        self.branch_combo.grid(
            row=0,
            column=3,
            sticky="ew",
            padx=5,
            pady=5,
        )

        self.branch_combo.bind(
            "<<ComboboxSelected>>",
            self._on_branch_selected,
        )

        self.scan_button = ttk.Button(
            frame,
            text="Scan clients",
            command=self.start_scan,
        )

        self.scan_button.grid(
            row=0,
            column=4,
            padx=5,
        )

        self.reload_button = ttk.Button(
            frame,
            text="Reload Excel",
            command=self.reload_configuration,
        )

        self.reload_button.grid(
            row=0,
            column=5,
            padx=5,
        )

        ttk.Label(
            frame,
            textvariable=self.latest_commit_var,
        ).grid(
            row=1,
            column=0,
            columnspan=6,
            sticky="w",
            padx=5,
            pady=(10, 0),
        )

    def _build_statistics(self, parent):

        frame = ttk.Frame(parent)
        frame.pack(fill=tk.X, pady=(0, 10))

        items = [
            ("Total results", "total_results", "#444444"),
            ("Up to date", "UP TO DATE", "#16803d"),
            ("Behind", "BEHIND", "#b87900"),
            ("Ahead", "AHEAD", "#2563eb"),
            ("Diverged", "DIVERGED", "#c62828"),
            ("Errors", "ERROR", "#c62828"),
        ]

        for index, (title, key, color) in enumerate(items):

            frame.columnconfigure(index, weight=1)

            card = ttk.LabelFrame(
                frame,
                text=title,
                padding=10,
            )

            card.grid(
                row=0,
                column=index,
                sticky="nsew",
                padx=3,
            )

            ttk.Label(
                card,
                textvariable=self.statistics[key],
                style="Statistic.TLabel",
                foreground=color,
            ).pack()

    def _build_filters(self, parent):

        frame = ttk.Frame(parent)
        frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(
            frame,
            text="Filter:",
        ).pack(side=tk.LEFT, padx=(0, 5))

        filters = [
            "All results",
            "Matching submodules",
            "UP TO DATE",
            "BEHIND",
            "AHEAD",
            "DIVERGED",
            "DIFFERENT BRANCH",
            "NOT FOUND",
            "UNKNOWN",
            "ERROR",
        ]

        self.filter_combo = ttk.Combobox(
            frame,
            textvariable=self.filter_var,
            values=filters,
            state="readonly",
            width=25,
        )

        self.filter_combo.pack(side=tk.LEFT)

        self.filter_combo.bind(
            "<<ComboboxSelected>>",
            self._on_filter_selected,
        )

        ttk.Label(
            frame,
            textvariable=self.result_count_var,
        ).pack(side=tk.RIGHT)

    def _build_results_table(self, parent):

        frame = ttk.Frame(parent)

        frame.pack(
            fill=tk.BOTH,
            expand=True,
            pady=(0, 10),
        )

        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)

        columns = (
            "client",
            "client_branch",
            "submodule_branch",
            "pinned",
            "latest",
            "ahead",
            "behind",
            "status",
        )

        self.tree = ttk.Treeview(
            frame,
            columns=columns,
            show="headings",
            selectmode="browse",
        )

        headings = [
            ("client", "Client", 180),
            ("client_branch", "Client branch", 140),
            ("submodule_branch", "Submodule branch", 140),
            ("pinned", "Pinned commit", 110),
            ("latest", "Latest commit", 110),
            ("ahead", "Ahead", 65),
            ("behind", "Behind", 65),
            ("status", "Status", 170),
        ]

        self.column_titles = {
            column: title
            for column, title, _ in headings
}

        for column, title, width in headings:

            self.tree.heading(
                column,
                text=title,
                command=lambda col=column: self._sort_table(col),
            )

            self.tree.column(
                column,
                width=width,
                minwidth=50,
                anchor=tk.W if column in (
                    "client",
                    "client_branch",
                    "submodule_branch",
                    "status",
                ) else tk.CENTER,
                stretch=column in (
                    "client",
                    "client_branch",
                    "status",
                ),
            )

        vertical_scroll = ttk.Scrollbar(
            frame,
            orient=tk.VERTICAL,
            command=self.tree.yview,
        )

        horizontal_scroll = ttk.Scrollbar(
            frame,
            orient=tk.HORIZONTAL,
            command=self.tree.xview,
        )

        self.tree.configure(
            yscrollcommand=vertical_scroll.set,
            xscrollcommand=horizontal_scroll.set,
        )

        self.tree.grid(
            row=0,
            column=0,
            sticky="nsew",
        )

        vertical_scroll.grid(
            row=0,
            column=1,
            sticky="ns",
        )

        horizontal_scroll.grid(
            row=1,
            column=0,
            sticky="ew",
        )

        self.tree.tag_configure(
            ScanStatus.UP_TO_DATE.value,
            foreground="#16803d",
        )

        self.tree.tag_configure(
            ScanStatus.BEHIND.value,
            foreground="#b87900",
        )

        self.tree.tag_configure(
            ScanStatus.AHEAD.value,
            foreground="#2563eb",
        )

        self.tree.tag_configure(
            ScanStatus.DIVERGED.value,
            foreground="#c62828",
        )

        self.tree.tag_configure(
            ScanStatus.ERROR.value,
            foreground="#c62828",
        )

        for status in (
            ScanStatus.DIFFERENT_BRANCH,
            ScanStatus.NOT_FOUND,
            ScanStatus.UNKNOWN,
        ):

            self.tree.tag_configure(
                status.value,
                foreground="#777777",
            )

        self.tree.bind(
            "<<TreeviewSelect>>",
            self._on_result_selected,
        )

    def _build_details(self, parent):

        frame = ttk.LabelFrame(
            parent,
            text="Result details",
            padding=10,
        )

        frame.pack(
            fill=tk.X,
            pady=(0, 10),
        )

        self.details_text = tk.Text(
            frame,
            height=10,
            wrap=tk.WORD,
            font=("Monospace", 10),
            relief=tk.FLAT,
            padx=5,
            pady=5,
        )

        scrollbar = ttk.Scrollbar(
            frame,
            orient=tk.VERTICAL,
            command=self.details_text.yview,
        )

        self.details_text.configure(
            yscrollcommand=scrollbar.set,
        )

        scrollbar.pack(
            side=tk.RIGHT,
            fill=tk.Y,
        )

        self.details_text.pack(
            side=tk.LEFT,
            fill=tk.BOTH,
            expand=True,
        )

        self._set_details(
            "Select a result to view its details."
        )

    
    def _build_status_bar(self, parent):

        frame = ttk.Frame(parent)
        frame.pack(fill=tk.X)

        ttk.Label(
            frame,
            textvariable=self.status_var,
            wraplength=950,
        ).pack(
            anchor=tk.W,
            pady=(0, 5),
        )

        progress_frame = ttk.Frame(frame)
        progress_frame.pack(fill=tk.X)

        self.progress_bar = ttk.Progressbar(
            progress_frame,
            mode="determinate",
            variable=self.progress_var,
            maximum=100,
        )

        self.progress_bar.pack(
            side=tk.LEFT,
            fill=tk.X,
            expand=True,
            padx=(0, 10),
        )

        ttk.Label(
            progress_frame,
            textvariable=self.progress_text_var,
            width=30,
            anchor=tk.E,
        ).pack(side=tk.RIGHT)


    # ==========================================
    # CONFIGURATION
    # ==========================================

    def reload_configuration(self):

        if self.busy:
            return

        try:

            clients = [
                repo
                for repo in self.excel_service.load_clients()
                if repo.enabled
            ]

            tracked = [
                repo
                for repo in (
                    self.excel_service.load_tracked_repositories()
                )
                if repo.enabled
            ]

        except Exception as error:

            messagebox.showerror(
                "Configuration error",
                str(error),
            )

            return

        self.clients = clients
        self.tracked = tracked

        self.repository_combo["values"] = [
            repo.name for repo in self.tracked
        ]

        self.repository_var.set("")
        self.branch_var.set("")

        self.branches = {}
        self.branch_combo["values"] = []

        self.latest_commit_var.set(
            "Latest commit: -"
        )

        self._clear_results()

        self.status_var.set(
            f"Loaded {len(self.clients)} clients and "
            f"{len(self.tracked)} tracked repositories."
        )

        if self.tracked:

            self.repository_combo.current(0)
            self._on_repository_selected()

        self._update_controls()

    # ==========================================
    # REPOSITORY AND BRANCH SELECTION
    # ==========================================

    def _get_selected_repository(self):

        index = self.repository_combo.current()

        if index < 0:
            return None

        return self.tracked[index]

    def _on_repository_selected(self, event=None):

        if self.busy:
            return

        repository = self._get_selected_repository()

        if repository is None:
            return

        self.branch_var.set("")
        self.branch_combo["values"] = []

        self.branches = {}

        self.latest_commit_var.set(
            "Latest commit: -"
        )

        self._clear_results()

        self._start_task(
            task_name="branches",
            status=f"Loading branches: {repository.name}...",
            function=self._load_branches,
            args=(repository,),
        )

    def _load_branches(self, repository):

        return self.git_service.get_remote_branches(
            repository.ssh_url
        )

    def _on_branch_selected(self, event=None):

        if self.busy:
            return

        branch = self.branch_var.get()
        commit = self.branches.get(branch)

        self.latest_commit_var.set(
            f"Latest commit: {commit or '-'}"
        )

        self._clear_results()
        self._update_controls()

    # ==========================================
    # SCANNING
    # ==========================================

    def start_scan(self):

        if self.busy:
            return

        repository = self._get_selected_repository()
        branch = self.branch_var.get()

        if repository is None or not branch:

            messagebox.showwarning(
                "Missing configuration",
                "Select a repository and branch.",
            )

            return

        if not self.clients:

            messagebox.showwarning(
                "No clients",
                "No enabled client repositories found.",
            )

            return

        self._clear_results()

        self.latest_commit_var.set(
            "Latest commit: refreshing..."
        )

        self._start_task(
            task_name="scan",
            status=(
                f"Scanning {len(self.clients)} clients "
                f"for {repository.name} / {branch}..."
            ),
            function=self._scan_worker,
            args=(
                repository,
                branch,
                list(self.clients),
            ),
        )

    
    def _scan_worker(
        self,
        repository,
        branch,
        clients,
    ):

        self.task_queue.put((
            "progress",
            "scan",
            (0, len(clients), "Preparing tracked repository..."),
        ))

        tracked_repo_path = (
            self.tracker_service.prepare_tracked_repository(
                repository
            )
        )

        latest_commit = self.git_service.get_cached_commit(
            tracked_repo_path,
            branch,
        )

        def on_progress(completed, total, message):

            self.task_queue.put((
                "progress",
                "scan",
                (completed, total, message),
            ))

        results = self.tracker_service.scan_all_clients(
            clients=clients,
            tracked=repository,
            tracked_branch=branch,
            tracked_repo_path=tracked_repo_path,
            on_progress=on_progress,
        )

        return latest_commit, results


    # ==========================================
    # BACKGROUND TASKS
    # ==========================================

    
    def _start_task(
        self,
        task_name,
        status,
        function,
        args=(),
    ):

        self.busy = True

        self.status_var.set(status)
        self.progress_var.set(0)
        self.progress_text_var.set("Starting...")

        self._update_controls()

        if task_name == "scan":

            self.progress_bar.configure(
                mode="determinate"
            )

        else:

            self.progress_bar.configure(
                mode="indeterminate"
            )

            self.progress_bar.start(10)

        def worker():

            try:

                result = function(*args)

                self.task_queue.put(
                    ("success", task_name, result)
                )

            except Exception as error:

                self.task_queue.put(
                    ("error", task_name, str(error))
                )

        Thread(
            target=worker,
            daemon=True,
        ).start()

    
    def _process_queue(self):

        try:

            while True:

                status, task_name, payload = (
                    self.task_queue.get_nowait()
                )

                # Progress messages do not finish a task.

                if status == "progress":

                    completed, total, message = payload

                    percentage = (
                        completed / total * 100
                        if total
                        else 100
                    )

                    self.progress_var.set(percentage)

                    self.progress_text_var.set(
                        f"{completed}/{total} clients "
                        f"({percentage:.0f}%)"
                    )

                    self.status_var.set(message)

                    continue

                # Success and error messages finish a task.

                self.busy = False
                self.progress_bar.stop()

                self.progress_bar.configure(
                    mode="determinate"
                )

                if status == "error":

                    self.progress_var.set(0)
                    self.progress_text_var.set("Failed")

                    self.status_var.set(
                        f"Operation failed: {task_name}"
                    )

                    if task_name == "scan":

                        self.latest_commit_var.set(
                            "Latest commit: scan failed"
                        )

                    messagebox.showerror(
                        "Operation failed",
                        payload,
                        parent=self.root,
                    )

                elif task_name == "branches":

                    self.branches = payload

                    branch_names = list(self.branches)

                    self.branch_combo["values"] = (
                        branch_names
                    )

                    if branch_names:

                        self.branch_combo.current(0)
                        self._on_branch_selected()

                    self.status_var.set(
                        f"Loaded {len(branch_names)} branches."
                    )

                    self.progress_var.set(100)
                    self.progress_text_var.set("Ready")

                elif task_name == "scan":

                    latest_commit, results = payload

                    self.results = results

                    branch = self.branch_var.get()
                    self.branches[branch] = latest_commit

                    self.latest_commit_var.set(
                        f"Latest commit: {latest_commit}"
                    )

                    self._update_statistics()
                    self._populate_table()

                    summary = self.tracker_service.get_summary(
                        self.results
                    )

                    error_count = summary.get("ERROR", 0)

                    self.progress_var.set(100)

                    self.progress_text_var.set(
                        f"{len(self.clients)}/{len(self.clients)} "
                        f"clients (100%)"
                    )

                    self.status_var.set(
                        f"Scan completed. "
                        f"{len(self.clients)} clients, "
                        f"{len(self.results)} results, "
                        f"{error_count} errors."
                    )

                self._update_controls()

        except Empty:
            pass

        finally:

            self.root.after(
                100,
                self._process_queue,
            )


    def _update_controls(self):

        self.repository_combo.configure(
            state=(
                "disabled"
                if self.busy or not self.tracked
                else "readonly"
            )
        )

        self.branch_combo.configure(
            state=(
                "disabled"
                if self.busy or not self.branches
                else "readonly"
            )
        )

        self.reload_button.configure(
            state=(
                "disabled"
                if self.busy
                else "normal"
            )
        )

        can_scan = (
            not self.busy
            and bool(self.clients)
            and bool(self.branch_var.get())
            and self._get_selected_repository() is not None
        )

        self.scan_button.configure(
            state="normal" if can_scan else "disabled"
        )

    # ==========================================
    # RESULTS
    # ==========================================

    def _clear_results(self):

        self.results = []
        self.displayed_results = []

        self._update_statistics()
        self._populate_table()

    def _update_statistics(self):

        summary = self.tracker_service.get_summary(
            self.results
        )

        for key, variable in self.statistics.items():

            variable.set(
                str(summary.get(key, 0))
            )

    def _on_filter_selected(self, event=None):

        self._populate_table()

    def _get_filtered_results(self):

        selected_filter = self.filter_var.get()

        if selected_filter == "All results":

            return self.results

        if selected_filter == "Matching submodules":

            return [
                result
                for result in self.results
                if result.submodule_path is not None
                or result.status in (
                    ScanStatus.ERROR,
                    ScanStatus.UNKNOWN,
                )
            ]

        return self.tracker_service.filter_results(
            self.results,
            [ScanStatus(selected_filter)],
        )

    @staticmethod
    def _format_count(value):

        return "-" if value is None else str(value)

    def _populate_table(self):

        self.tree.delete(
            *self.tree.get_children()
        )

        self.displayed_results = (
            self._get_filtered_results()
        )

        for index, result in enumerate(
            self.displayed_results
        ):

            pinned = (
                result.pinned_commit[:7]
                if result.pinned_commit
                else "-"
            )

            latest = (
                result.latest_commit[:7]
                if result.latest_commit
                else "-"
            )

            self.tree.insert(
                "",
                tk.END,
                iid=str(index),
                values=(
                    result.client_name,
                    result.client_branch,
                    result.submodule_branch or "-",
                    pinned,
                    latest,
                    self._format_count(
                        result.commits_ahead
                    ),
                    self._format_count(
                        result.commits_behind
                    ),
                    result.status.value,
                ),
                tags=(result.status.value,),
            )

        self.result_count_var.set(
            f"Showing {len(self.displayed_results)} "
            f"of {len(self.results)} results"
        )

        self._set_details(
            "Select a result to view its details."
        )

    def _on_result_selected(self, event=None):

        selected = self.tree.selection()

        if not selected:
            return

        index = int(selected[0])

        if index >= len(self.displayed_results):
            return

        result = self.displayed_results[index]

        details = (
            f"Client: {result.client_name}\n"
            f"Client branch: {result.client_branch}\n"
            f"Tracked repository: {result.tracked_name}\n"
            f"Tracked branch: {result.tracked_branch}\n"
            f"Submodule path: {result.submodule_path or '-'}\n"
            f"Configured branch: {result.submodule_branch or '-'}\n"
            f"Pinned commit: {result.pinned_commit or '-'}\n"
            f"Latest commit: {result.latest_commit or '-'}\n"
            f"Commits ahead: {self._format_count(result.commits_ahead)}\n"
            f"Commits behind: {self._format_count(result.commits_behind)}\n"
            f"Status: {result.status.value}\n"
            f"Message: {result.message}"
        )

        self._set_details(details)
        self._apply_table_sort()

    def _set_details(self, text):

        self.details_text.configure(
            state=tk.NORMAL
        )

        self.details_text.delete(
            "1.0",
            tk.END,
        )

        self.details_text.insert(
            tk.END,
            text,
        )

        self.details_text.configure(
            state=tk.DISABLED
        )


    def _sort_table(self, column):

        if self.sort_column == column:

            self.sort_reverse = not self.sort_reverse

        else:

            self.sort_column = column

            self.sort_reverse = column in (
                "ahead",
                "behind",
            )

        self._apply_table_sort()

    def _apply_table_sort(self):

        if not self.sort_column:
            return

        column = self.sort_column

        attributes = {
            "client": "client_name",
            "client_branch": "client_branch",
            "submodule_branch": "submodule_branch",
            "pinned": "pinned_commit",
            "latest": "latest_commit",
            "ahead": "commits_ahead",
            "behind": "commits_behind",
            "status": "status",
        }

        attribute = attributes[column]

        def get_value(item):

            result = self.displayed_results[int(item)]
            value = getattr(result, attribute)

            if isinstance(value, ScanStatus):
                value = value.value

            if isinstance(value, str):
                value = value.lower()

            return value

        items = list(self.tree.get_children(""))

        known = [
            item for item in items
            if get_value(item) is not None
        ]

        unknown = [
            item for item in items
            if get_value(item) is None
        ]

        known.sort(
            key=get_value,
            reverse=self.sort_reverse,
        )

        for index, item in enumerate(known + unknown):

            self.tree.move(item, "", index)

        for col, title in self.column_titles.items():

            if col == column:

                arrow = " ▼" if self.sort_reverse else " ▲"
                title += arrow

            self.tree.heading(col, text=title)

    # ==========================================
    # APPLICATION CLOSE
    # ==========================================

    def _on_close(self):

        if self.busy:

            messagebox.showinfo(
                "Operation in progress",
                "Please allow the current operation "
                "to finish before closing the application.",
            )

            return

        self.root.destroy()
