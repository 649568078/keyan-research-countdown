"""端口整理小工具。直接运行即可，无需安装第三方依赖。"""

import re
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk


EXAMPLE = "TCP409,443,4009,4500,40099;UDP409,500,4009,4500,40099;ESP"
PROTOCOL_PATTERN = re.compile(r"\b(TCP|UDP|ESP)\b|(?<![A-Z])(TCP|UDP|ESP)(?=[0-9])")


def organize_ports(text, sort_ports=True, deduplicate=True, one_per_line=False):
    """按协议合并端口，返回可复制的文本；不完整或不合法的输入报错。"""
    text = text.strip().upper().translate(str.maketrans({
        "，": ",", "；": ";", "：": ":", "、": ",",
    }))
    if not text:
        raise ValueError("请先输入需要整理的端口。")

    matches = list(PROTOCOL_PATTERN.finditer(text))
    if not matches:
        if re.fullmatch(r"[0-9,\s]+", text):
            text = "TCP " + text
            matches = list(PROTOCOL_PATTERN.finditer(text))
        else:
            raise ValueError("请输入 TCP、UDP、ESP 协议，或直接输入端口号（默认 TCP）。")
    if text[:matches[0].start()].strip(" \t\r\n;"):
        raise ValueError("协议前存在无法识别的内容，请检查输入。")

    groups = {}
    for index, match in enumerate(matches):
        protocol = match.group(1) or match.group(2)
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        raw = text[match.end():end].strip().lstrip(":").strip()
        raw = raw.rstrip("; \t\r\n")
        if protocol == "ESP":
            if raw:
                raise ValueError("ESP 不使用端口号，请只填写 ESP。")
            groups.setdefault(protocol, [])
            continue
        if not raw:
            raise ValueError(f"{protocol} 后未填写端口号。")
        if not re.fullmatch(r"[0-9]+(?:(?:\s*,\s*|\s+)[0-9]+)*", raw):
            raise ValueError(f"{protocol} 的端口格式有误，请用逗号或空格分隔整数。")
        ports = [int(port) for port in re.split(r"[,\s]+", raw)]
        invalid = next((port for port in ports if not 0 <= port <= 65535), None)
        if invalid is not None:
            raise ValueError(f"端口 {invalid} 超出范围，允许范围为 0–65535。")
        groups.setdefault(protocol, []).extend(ports)

    lines = []
    for protocol in ("TCP", "UDP", "ESP"):
        if protocol not in groups:
            continue
        ports = groups[protocol]
        if deduplicate:
            ports = list(dict.fromkeys(ports))
        if sort_ports:
            ports = sorted(ports)
        if one_per_line and ports:
            lines.extend(f"{protocol}: {port}" for port in ports)
        else:
            lines.append(f"{protocol}: {','.join(map(str, ports))}" if ports else protocol)
    return "\n".join(lines)


class PortOrganizer(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("端口整理工具")
        self.geometry("720x540")
        self.minsize(560, 450)
        self.configure(background="#f3f5f8")
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background="#f3f5f8")
        style.configure("TLabel", background="#f3f5f8", font=("Microsoft YaHei UI", 10))
        style.configure("TCheckbutton", background="#f3f5f8", font=("Microsoft YaHei UI", 10))
        style.configure("TButton", font=("Microsoft YaHei UI", 10), padding=(12, 6))

        body = ttk.Frame(self, padding=20)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="端口整理", font=("Microsoft YaHei UI", 18, "bold")).pack(anchor="w")
        ttk.Label(body, text="支持 TCP / UDP / ESP；只输入端口号时默认 TCP。").pack(anchor="w", pady=(4, 12))
        ttk.Label(body, text="输入内容").pack(anchor="w")
        self.input_box = scrolledtext.ScrolledText(body, height=5, wrap="word", font=("Consolas", 11))
        self.input_box.pack(fill="both", expand=True, pady=(6, 10))

        actions = ttk.Frame(body)
        actions.pack(fill="x")
        self.sort_ports = tk.BooleanVar(value=True)
        self.deduplicate = tk.BooleanVar(value=True)
        self.one_per_line = tk.BooleanVar(value=False)
        ttk.Checkbutton(actions, text="端口升序", variable=self.sort_ports).pack(side="left")
        ttk.Checkbutton(actions, text="同协议去重", variable=self.deduplicate).pack(side="left", padx=10)
        ttk.Button(actions, text="填入示例", command=self.fill_example).pack(side="right")
        ttk.Button(actions, text="整理端口", command=self.organize).pack(side="right", padx=8)
        ttk.Checkbutton(body, text="每个端口单独一行", variable=self.one_per_line).pack(anchor="w", pady=(8, 0))

        ttk.Label(body, text="整理结果").pack(anchor="w", pady=(16, 0))
        self.output_box = scrolledtext.ScrolledText(body, height=5, wrap="word", font=("Consolas", 11), state="disabled")
        self.output_box.pack(fill="both", expand=True, pady=(6, 10))
        footer = ttk.Frame(body)
        footer.pack(fill="x")
        self.status = tk.StringVar(value="端口支持 0–65535；Ctrl+Enter 整理。")
        ttk.Label(footer, textvariable=self.status).pack(side="left")
        ttk.Button(footer, text="清空", command=self.clear).pack(side="right")
        ttk.Button(footer, text="复制结果", command=self.copy_result).pack(side="right", padx=8)
        self.bind("<Control-Return>", lambda event: self.organize())
        self.input_box.focus_set()

    def set_output(self, value):
        self.output_box.configure(state="normal")
        self.output_box.delete("1.0", "end")
        self.output_box.insert("1.0", value)
        self.output_box.configure(state="disabled")

    def organize(self):
        try:
            result = organize_ports(
                self.input_box.get("1.0", "end"),
                sort_ports=self.sort_ports.get(),
                deduplicate=self.deduplicate.get(),
                one_per_line=self.one_per_line.get(),
            )
        except ValueError as error:
            self.set_output("")
            self.status.set("请检查输入内容。")
            messagebox.showwarning("输入有误", str(error), parent=self)
            return
        self.set_output(result)
        self.status.set("整理完成，可复制结果。")

    def copy_result(self):
        result = self.output_box.get("1.0", "end").strip()
        if not result:
            self.status.set("请先整理端口，再复制结果。")
            return
        self.clipboard_clear()
        self.clipboard_append(result)
        self.status.set("结果已复制到剪贴板。")

    def fill_example(self):
        self.input_box.delete("1.0", "end")
        self.input_box.insert("1.0", EXAMPLE)
        self.organize()

    def clear(self):
        self.input_box.delete("1.0", "end")
        self.set_output("")
        self.status.set("已清空。")
        self.input_box.focus_set()


if __name__ == "__main__":
    PortOrganizer().mainloop()
