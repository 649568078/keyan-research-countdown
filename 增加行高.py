import tkinter as tk
from tkinter import filedialog
from openpyxl import load_workbook

# 隐藏主窗口
root = tk.Tk()
root.withdraw()

# 选择Excel文件
file_path = filedialog.askopenfilename(
    title="请选择Excel文件",
    filetypes=[("Excel 文件", "*.xlsx")]
)

if not file_path:
    print("未选择文件")
    exit()

# 打开Excel
wb = load_workbook(file_path)
ws = wb["Sheet1"]

extra_height = 10  # 每行额外增加的高度
default_height = ws.sheet_format.defaultRowHeight or 15

for row in range(1, ws.max_row + 1):
    current_height = ws.row_dimensions[row].height
    if current_height is None:
        current_height = default_height
    ws.row_dimensions[row].height = current_height + extra_height

wb.save(file_path)

print("行高已调整完成")