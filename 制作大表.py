import pandas as pd
import re

# ========= 1. 读取 Excel =========
file_path = "input.xlsx"
df = pd.read_excel(file_path)

# ========= 2. 统一清洗字段 =========
for col in ["单位", "资助类别", "申请人姓名"]:
    df[col] = df[col].fillna("").astype(str).str.strip()

# ========= 3. 所有单位 =========
units = [
    "中国医学科学院","协和医院", "阜外医院", "肿瘤医院", "整形医院", "基础所", "微循环所","药物所", "药生所", "药植所",
    "信息所", "动研所", "病原所", "血研所", "放射所", "医工所", "皮研所", "输血所",
    "生物所", "系统院", "护理学院", "群公学院", "生策学院", "马院 人文学院", "健研院", "脑所","泰心医院"
]

# ========= 4. 需要统计的资助类别 =========
main_categories = [
    "青年科学基金项目（A类）",
    "青年科学基金项目（B类）",
    "重大项目",
    "重点项目",
    "创新研究群体项目",
    "卓越研究群体项目",
    "重大研究计划",
    "国家重大科研仪器研制项目",
    "青年科学基金项目（C类）",
    "面上项目",
    "联合基金项目",
    "国际(地区)合作与交流项目",
    "Research Fund for International Scientists",
    "Science Fund for Global Challenges and Sustainability",
    "专项项目",
]

# 最终输出列顺序
output_columns = [
    "项目总数",
    "青年科学基金项目（A类）",
    "青年科学基金项目（B类）",
    "重大项目",
    "重点项目",
    "创新研究群体项目",
    "卓越研究群体项目",
    "重大研究计划",
    "国家重大科研仪器研制项目",
    "青年科学基金项目（C类）",
    "面上项目",
    "联合基金项目",
    "国际(地区)合作与交流项目",
    "Research Fund for International Scientists",
    "Science Fund for Global Challenges and Sustainability",
    "专项项目",
    "其他项目"
]

# 这些类别只显示数量，不显示人名
count_only_categories = {"青年科学基金项目（C类）", "面上项目", "其他项目"}

# ========= 5. 格式化函数 =========
def format_with_names(sub_df, show_names=True):
    count = len(sub_df)
    if count == 0:
        return "0"

    if not show_names:
        return str(count)

    names = (
        sub_df["申请人姓名"]
        .replace("", pd.NA)
        .dropna()
        .drop_duplicates()
        .tolist()
    )

    if not names:
        return str(count)

    return f"{count}（{'、'.join(names)}）"

# ========= 6. 生成结果表 =========
result_rows = []

for unit in units:
    unit_df = df[df["单位"] == unit].copy()

    row_data = {"单位": unit}

    # 项目总数
    total_count = len(unit_df)
    row_data["项目总数"] = total_count

    # 记录已统计的索引，用于计算“其他项目”
    used_index = set()

    for category in main_categories:
        cat_df = unit_df[unit_df["资助类别"] == category].copy()
        used_index.update(cat_df.index.tolist())

        show_names = category not in count_only_categories
        row_data[category] = format_with_names(cat_df, show_names=show_names)

    # 其他项目
    other_df = unit_df.loc[~unit_df.index.isin(used_index)].copy()
    row_data["其他项目"] = format_with_names(other_df, show_names=False)

    result_rows.append(row_data)

# 转成 DataFrame
result_df = pd.DataFrame(result_rows)

# 调整列顺序
result_df = result_df[["单位"] + output_columns]

# ========= 7. 添加“总计”行 =========
def extract_count(value):
    """
    从单元格中提取前面的数量：
    '3' -> 3
    '2（张三、李四）' -> 2
    0 / NaN / 空字符串 -> 0
    """
    if pd.isna(value):
        return 0

    s = str(value).strip()
    if not s:
        return 0

    match = re.match(r"^(\d+)", s)
    if match:
        return int(match.group(1))
    return 0

total_row = {"单位": "总计"}
for col in output_columns:
    total_row[col] = result_df[col].apply(extract_count).sum()

# 把“总计”放到第一行
result_df = pd.concat([pd.DataFrame([total_row]), result_df], ignore_index=True)

# ========= 8. 导出 Excel =========
output_file = "统计结果.xlsx"
result_df.to_excel(output_file, index=False)

print(f"统计完成，结果已保存到：{output_file}")