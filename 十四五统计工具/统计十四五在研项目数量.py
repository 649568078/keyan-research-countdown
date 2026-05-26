import pandas as pd
import tkinter as tk
from tkinter import filedialog, simpledialog
import os

# 创建Tk窗口
root = tk.Tk()
root.withdraw()

# 选择Excel文件
file_path = filedialog.askopenfilename(
    title='请选择Excel文件',
    filetypes=[('Excel文件', '*.xlsx *.xls')]
)

# 未选择文件
if not file_path:
    print('未选择文件')
    exit()

# 获取所有Sheet
excel_file = pd.ExcelFile(file_path)

print('当前Excel包含以下Sheet：')
for i, sheet in enumerate(excel_file.sheet_names):
    print(f'{i}: {sheet}')

# 输入Sheet序号
sheet_index = simpledialog.askinteger(
    '选择Sheet',
    '请输入要读取的Sheet序号：'
)

# 校验
if sheet_index is None or sheet_index >= len(excel_file.sheet_names):
    print('Sheet选择无效')
    exit()

sheet_name = excel_file.sheet_names[sheet_index]

print(f'当前读取Sheet：{sheet_name}')

# 读取Sheet
df = pd.read_excel(file_path, sheet_name=sheet_name)

# 统计年份
years = [2021, 2022, 2023, 2024, 2025]

# 汇总结果
summary = []

# 输出文件
output_path = os.path.join(
    os.path.dirname(file_path),
    '五年统计结果.xlsx'
)

# 创建ExcelWriter
with pd.ExcelWriter(output_path, engine='openpyxl') as writer:

    # 每年生成一个附表
    for year in years:

        # 筛选覆盖该年份的数据
        year_df = df[
            df.apply(
                lambda row:
                str(row['执行期开始'])[:4].isdigit()
                and str(row['执行期结束'])[:4].isdigit()
                and int(str(row['执行期开始'])[:4]) <= year <= int(str(row['执行期结束'])[:4]),
                axis=1
            )
        ]

        # 写入附表
        sheet_name_year = f'{year}年项目'

        year_df.to_excel(
            writer,
            sheet_name=sheet_name_year,
            index=False
        )

        # 汇总数量
        summary.append({
            '年份': year,
            '项目数量': len(year_df)
        })

    # 汇总Sheet
    summary_df = pd.DataFrame(summary)

    summary_df.to_excel(
        writer,
        sheet_name='汇总统计',
        index=False
    )

print('统计完成')
print(f'结果已保存：{output_path}')