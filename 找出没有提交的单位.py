import pandas as pd
import tkinter as tk
from tkinter import filedialog

# 全称
unit_order = [
    "协和医院", "阜外医院", "肿瘤医院", "整形医院",
    "基础所", "药物所", "药生所", "药植所",
    "信息所", "动研所", "微循环所", "病原所", "血研所", "放射所",
    "医工所", "皮研所", "输血所", "生物所",
    "系统院", "护理学院", "群公学院", "生策学院", "马院 人文学院",
    "健研院", "脑所",
]

# 简称 -> 全称
unit_map = {
    "协和": "协和医院",
    "北京协和医院":"协和医院",
    "阜外": "阜外医院",
    "肿瘤": "肿瘤医院",
    "整形": "整形医院",
    "基础": "基础所",
    "药物": "药物所",
    "药物所": "药物所",
    "药生": "药生所",
    "药植": "药植所",
    "药植所云南分所":"药植所",
    "信息": "信息所",
    "动研": "动研所",
    "病原": "病原所",
    "血研": "血研所",
    "放射": "放射所",
    "医工": "医工所",
    "皮研": "皮研所",
    "皮肤病医院":"皮研所",
    "输血": "输血所",
    "生物": "生物所",
    "系统": "系统院",
    "生策": "生策学院",
    "脑院": "脑所",
    "脑和类脑研究院": "脑所",
    "马院人文学院":"马院 人文学院"
}

# 弹出文件选择框
root = tk.Tk()
root.withdraw()

file_path = filedialog.askopenfilename(
    title="请选择Excel文件",
    filetypes=[("Excel 文件", "*.xlsx *.xls")]
)

if not file_path:
    print("未选择文件，程序结束。")
    exit()

colname = "单位名称（简称）"
sheet_name = "表2"

# 读取 Excel
df = pd.read_excel(file_path, sheet_name=sheet_name)

# 读取 Excel 中的单位，去空、去空格、去重
excel_units_raw = (
    df[colname]
    .dropna()
    .astype(str)
    .str.strip()
    .unique()
)

# 原始单位排序
excel_units_raw = sorted(excel_units_raw)

# 映射成全称（简称也会转成全称）
excel_units_mapped = sorted({unit_map.get(u, u) for u in excel_units_raw})

# 找出 unit_order 中缺少的单位
missing_units = [u for u in unit_order if u not in excel_units_mapped]

print("=== Excel中去重后的原始单位 ===")
for u in excel_units_raw:
    print(u)

print("\n=== 映射后的单位（用于和 unit_order 对比） ===")
for u in excel_units_mapped:
    print(u)

print("\n=== unit_order 中缺少的单位 ===")
for u in missing_units:
    print(u)