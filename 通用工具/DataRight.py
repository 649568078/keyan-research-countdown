import re
from datetime import datetime, timedelta
import tkinter as tk
from tkinter import messagebox


def format_year_month(year: int, month: int) -> str:
    return f"{year:04d}-{month:02d}"


def excel_serial_to_year_month(value: int) -> str:
    """Windows Excel 默认日期系统：1899-12-30 起算。"""
    base_date = datetime(1899, 12, 30)
    date_value = base_date + timedelta(days=value)
    return format_year_month(date_value.year, date_value.month)


def cannot_recognize(text: str) -> str:
    return f"无法识别：{text}"


def normalize_date_to_year_month(text: str) -> str:
    """
    把各种日期格式统一成 年-月。

    支持示例：
    2026-05
    2026.5
    2026.05
    46023
    2025-12-01 00:00:00
    2025.12.01

    仅有年份（如 2026）无法判断月份，返回无法识别。
    """
    original_text = str(text).strip()

    if original_text == "":
        return ""

    # 仅有年份不能识别月份。
    if re.fullmatch(r"\d{4}", original_text):
        return cannot_recognize(original_text)

    # Excel 日期序列号，例如 46023。
    if re.fullmatch(r"[45]\d{4}", original_text):
        return excel_serial_to_year_month(int(original_text))

    # 去掉常见的时间部分：2025-12-01 00:00:00 / 2025.12.01 00:00:00
    date_text = re.sub(r"\s+\d{1,2}:\d{2}(?::\d{2})?$", "", original_text)

    # 完整日期：2025-12-01 / 2025.12.01 / 2025-1-1 / 2025.1.1
    match_full_date = re.fullmatch(r"(\d{4})[-.](\d{1,2})[-.](\d{1,2})", date_text)
    if match_full_date:
        year = int(match_full_date.group(1))
        month = int(match_full_date.group(2))
        day = int(match_full_date.group(3))

        try:
            datetime(year, month, day)
            return format_year_month(year, month)
        except ValueError:
            return cannot_recognize(original_text)

    # 年月：2026-05 / 2026.5 / 2026.05
    match_year_month = re.fullmatch(r"(\d{4})[-.](\d{1,2})", date_text)
    if match_year_month:
        year = int(match_year_month.group(1))
        month = int(match_year_month.group(2))

        if 1 <= month <= 12:
            return format_year_month(year, month)
        return cannot_recognize(original_text)

    return cannot_recognize(original_text)


def process_data():
    raw_text = input_text.get("1.0", tk.END)
    lines = raw_text.splitlines()

    results = []
    for line in lines:
        result = normalize_date_to_year_month(line)
        results.append(result)

    output_text.delete("1.0", tk.END)
    output_text.insert(tk.END, "\n".join(results))


def copy_result():
    result = output_text.get("1.0", tk.END).strip()

    if not result:
        messagebox.showwarning("提示", "没有可复制的结果")
        return

    root.clipboard_clear()
    root.clipboard_append(result)
    root.update()
    messagebox.showinfo("提示", "结果已复制，可以粘贴到 Excel")


def clear_all():
    input_text.delete("1.0", tk.END)
    output_text.delete("1.0", tk.END)


def create_app():
    global root, input_text, output_text

    root = tk.Tk()
    root.title("日期转年月工具")
    root.geometry("800x600")

    title_label = tk.Label(
        root,
        text="粘贴一列日期数据，自动转换为 年-月",
        font=("Microsoft YaHei", 14),
    )
    title_label.pack(pady=10)

    frame = tk.Frame(root)
    frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

    left_frame = tk.Frame(frame)
    left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5)

    right_frame = tk.Frame(frame)
    right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=5)

    input_label = tk.Label(left_frame, text="输入数据")
    input_label.pack()

    input_text = tk.Text(left_frame, wrap=tk.NONE)
    input_text.pack(fill=tk.BOTH, expand=True)

    output_label = tk.Label(right_frame, text="输出结果")
    output_label.pack()

    output_text = tk.Text(right_frame, wrap=tk.NONE)
    output_text.pack(fill=tk.BOTH, expand=True)

    button_frame = tk.Frame(root)
    button_frame.pack(pady=10)

    process_button = tk.Button(
        button_frame,
        text="开始转换",
        width=15,
        command=process_data,
    )
    process_button.pack(side=tk.LEFT, padx=10)

    copy_button = tk.Button(
        button_frame,
        text="复制结果",
        width=15,
        command=copy_result,
    )
    copy_button.pack(side=tk.LEFT, padx=10)

    clear_button = tk.Button(
        button_frame,
        text="清空",
        width=15,
        command=clear_all,
    )
    clear_button.pack(side=tk.LEFT, padx=10)

    return root


if __name__ == "__main__":
    app = create_app()
    app.mainloop()
