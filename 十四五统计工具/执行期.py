import os
import tkinter as tk
from tkinter import filedialog
import pandas as pd


def choose_file():
    """选择单个Excel文件"""
    root = tk.Tk()
    root.withdraw()

    file_path = filedialog.askopenfilename(
        title="请选择Excel文件",
        filetypes=[("Excel Files", "*.xlsx *.xls")]
    )

    return file_path


def show_sheets(excel_file):
    """显示sheet列表"""
    xls = pd.ExcelFile(excel_file)

    print(f"\n文件：{os.path.basename(excel_file)}")
    print("Sheet列表：")

    for idx, sheet in enumerate(xls.sheet_names):
        print(f"{idx} : {sheet}")

    return xls.sheet_names


def main():

    # 选择文件
    file_path = choose_file()

    if not file_path:
        print("未选择文件")
        return

    # 显示sheet
    sheet_names = show_sheets(file_path)

    # 输入sheet序号
    sheet_index = int(input("\n请输入sheet序号："))

    if sheet_index >= len(sheet_names):
        print("sheet序号不存在")
        return

    selected_sheet = sheet_names[sheet_index]

    # 读取sheet
    df = pd.read_excel(file_path, sheet_name=selected_sheet)

    # 显示列名
    print("\n列名如下：")
    for idx, col in enumerate(df.columns):
        print(f"{idx} : {col}")

    # 输入列序号
    col_index = int(input("\n请输入执行期列序号："))

    if col_index >= len(df.columns):
        print("列序号不存在")
        return

    selected_col = df.columns[col_index]

    print(f"\n开始统计列：{selected_col}")

    # 转字符串
    col_data = df[selected_col].astype(str)

    # 找到 "/" 出现两次的数据
    matched_df = df[col_data.str.count("/") >= 2]

    count = len(matched_df)

    print("\n====================")
    print(f'"/" 出现两次的数据数量：{count}')
    print("====================")

    # 导出整条数据
    save_path = os.path.join(
        os.path.dirname(file_path),
        "统计结果.xlsx"
    )

    matched_df.to_excel(save_path, index=False)

    print(f"\n结果已导出：{save_path}")


if __name__ == "__main__":
    main()