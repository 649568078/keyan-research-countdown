import pandas as pd
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog
import os
import sys

# 创建并隐藏主窗口
root = tk.Tk()
root.withdraw()

# 选择输入文件
file_path = filedialog.askopenfilename(
    title="请选择原始数据文件",
    filetypes=[("Excel 文件", "*.xlsx *.xls"), ("CSV 文件", "*.csv")]
)

if not file_path:
    messagebox.showinfo("提示", "未选择文件，程序已退出。")
    sys.exit()

try:
    # 读取文件
    if file_path.lower().endswith(".csv"):
        df = pd.read_csv(file_path)
    else:
        # 让用户输入 sheet 名称
        sheet_name = simpledialog.askstring("输入", "请输入要读取的 sheet 表名称：")
        if not sheet_name:
            messagebox.showinfo("提示", "未输入 sheet 名称，程序已退出。")
            sys.exit()

        df = pd.read_excel(file_path, sheet_name=sheet_name)

    # 检查必要列
    required_cols = ["立项年份", "项目负责人"]
    for col in required_cols:
        if col not in df.columns:
            raise ValueError(f"缺少必要列：{col}")

    # 找出“立项年份”和“项目负责人”都相同的所有记录
    df_dup = df[df.duplicated(subset=["立项年份", "立项编号去除最后一位"], keep=False)]

    # 导出路径
    folder = os.path.dirname(file_path)
    output_path = os.path.join(folder, "重复数据.xlsx")

    # 导出，并自定义输出 sheet 名称
    output_sheet_name = simpledialog.askstring("输入", "请输入导出 sheet 表名称：", initialvalue="重复数据")
    if not output_sheet_name:
        output_sheet_name = "重复数据"

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        df_dup.to_excel(writer, sheet_name=output_sheet_name, index=False)

    messagebox.showinfo("完成", f"处理完成，结果已导出到：\n{output_path}")

except Exception as e:
    messagebox.showerror("错误", f"处理失败：\n{e}")