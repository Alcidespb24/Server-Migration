import logging

log = logging.getLogger("server_migration")


def select_programs_gui(programs: list[dict]) -> list[dict] | None:
    import tkinter as tk
    from tkinter import ttk

    selected = []
    cancelled = [False]

    root = tk.Tk()
    root.title("Server Migration - Select Programs to Export")
    root.geometry("750x550")
    root.minsize(600, 400)

    top_frame = ttk.Frame(root, padding=5)
    top_frame.pack(fill=tk.X)

    ttk.Label(top_frame, text="Search:").pack(side=tk.LEFT, padx=(0, 5))
    search_var = tk.StringVar()
    search_entry = ttk.Entry(top_frame, textvariable=search_var)
    search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)

    btn_frame = ttk.Frame(root, padding=5)
    btn_frame.pack(fill=tk.X)

    # Scrollable checkbox area
    list_frame = ttk.Frame(root)
    list_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

    canvas = tk.Canvas(list_frame)
    scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=canvas.yview)
    inner_frame = ttk.Frame(canvas)

    inner_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.create_window((0, 0), window=inner_frame, anchor=tk.NW)
    canvas.configure(yscrollcommand=scrollbar.set)

    canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    # Mouse wheel scrolling
    def on_mousewheel(event):
        canvas.yview_scroll(-1 * (event.delta // 120), "units")
    canvas.bind_all("<MouseWheel>", on_mousewheel)

    check_vars = []
    row_widgets = []

    for prog in programs:
        var = tk.BooleanVar(value=True)
        check_vars.append(var)

        row = ttk.Frame(inner_frame)
        row.pack(fill=tk.X, pady=1)

        cb = ttk.Checkbutton(row, variable=var)
        cb.pack(side=tk.LEFT)

        source_tag = prog["source"]
        label_text = f"{prog['name']}  {prog['version']}"
        label = ttk.Label(row, text=label_text)
        label.pack(side=tk.LEFT, padx=(0, 10))

        tag_color = "green" if source_tag == "winget" else "orange"
        tag_label = tk.Label(row, text=f"[{source_tag}]", fg=tag_color,
                             font=("Segoe UI", 9, "bold"))
        tag_label.pack(side=tk.RIGHT, padx=5)

        row_widgets.append(row)

    def filter_rows(*_args):
        query = search_var.get().lower()
        for i, prog in enumerate(programs):
            if query in prog["name"].lower():
                row_widgets[i].pack(fill=tk.X, pady=1)
            else:
                row_widgets[i].pack_forget()

    search_var.trace_add("write", filter_rows)

    def select_all():
        for var in check_vars:
            var.set(True)

    def deselect_all():
        for var in check_vars:
            var.set(False)

    ttk.Button(btn_frame, text="Select All", command=select_all).pack(side=tk.LEFT, padx=5)
    ttk.Button(btn_frame, text="Deselect All", command=deselect_all).pack(side=tk.LEFT, padx=5)

    # Count label
    count_label = ttk.Label(btn_frame, text="")
    count_label.pack(side=tk.LEFT, padx=15)

    def update_count(*_args):
        n = sum(1 for v in check_vars if v.get())
        count_label.config(text=f"{n} / {len(programs)} selected")

    for var in check_vars:
        var.trace_add("write", update_count)
    update_count()

    # Bottom buttons
    bottom_frame = ttk.Frame(root, padding=10)
    bottom_frame.pack(fill=tk.X)

    def do_export():
        for i, var in enumerate(check_vars):
            if var.get():
                selected.append(programs[i])
        root.destroy()

    def do_cancel():
        cancelled[0] = True
        root.destroy()

    ttk.Button(bottom_frame, text="Cancel", command=do_cancel).pack(side=tk.RIGHT, padx=5)
    ttk.Button(bottom_frame, text="Export Selected", command=do_export).pack(side=tk.RIGHT, padx=5)

    root.mainloop()

    if cancelled[0]:
        return None
    return selected


def select_programs_cli(programs: list[dict]) -> list[dict] | None:
    print(f"\n{'#':>4}  {'Name':<45} {'Version':<15} {'Source'}")
    print("-" * 80)
    for i, prog in enumerate(programs, 1):
        print(f"{i:>4}  {prog['name']:<45} {prog['version']:<15} [{prog['source']}]")

    print(f"\nTotal: {len(programs)} programs found.")
    print("Enter selection (e.g. 1-5,8,12 or 'all' or 'q' to quit):")

    user_input = input("> ").strip()
    if user_input.lower() == 'q':
        return None
    if user_input.lower() == 'all':
        return list(programs)

    indices = set()
    for part in user_input.split(","):
        part = part.strip()
        if "-" in part:
            try:
                start, end = part.split("-", 1)
                for n in range(int(start), int(end) + 1):
                    indices.add(n)
            except ValueError:
                log.warning(f"Invalid range: {part}")
        else:
            try:
                indices.add(int(part))
            except ValueError:
                log.warning(f"Invalid number: {part}")

    selected = []
    for idx in sorted(indices):
        if 1 <= idx <= len(programs):
            selected.append(programs[idx - 1])

    return selected
