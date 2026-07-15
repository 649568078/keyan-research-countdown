import pandas as pd


# 输入文件
input_file = "研究生统计.xlsx"

# 输出文件
output_file = "整理结果.xlsx"


# =========================
# 1.读取科研项目sheet
# =========================

project_cols = [
    "序号",
    "导师姓名",
    "导师号",
    "单位代码",
    "培养单位名称",
    "导师类型",
    "项目级别（下拉选择）",
    "项目/课题名称",
    "项目/课题编号",
    "立项日期",
    "结题日期",
    "项目获批总经费（万元）",
    "总表id",
    "备注（单位上报）",
    "支持建议",
    "备注",
    "是否支持（科研部门意见）"
]


project_df = pd.read_excel(
    input_file,
    sheet_name="科研项目",
    usecols=project_cols
)


# =========================
# 2.读取数据台账
# =========================

ledger_df = pd.read_excel(
    input_file,
    sheet_name="数据台账"
)


# 确保id类型一致
project_df["总表id"] = project_df["总表id"].astype(str)
ledger_df["序号"] = ledger_df["序号"].astype(str)



# =========================
# 3.循环生成结果
# =========================

result = []


for _, project_row in project_df.iterrows():

    # 先写科研项目数据
    project_data = project_row.to_dict()
    
    # 标记类型（可选）
    project_data["数据类型"] = "科研项目"
    
    result.append(project_data)


    # 当前项目id
    pid = project_row["总表id"]


    # 找数据台账
    ledger_rows = ledger_df[
        ledger_df["序号"] == pid
    ]


    if len(ledger_rows) > 0:

        # 找到多少写多少
        for _, ledger_row in ledger_rows.iterrows():

            data = ledger_row.to_dict()
            data["数据类型"] = "数据台账"

            result.append(data)


    else:

        # 没找到，补空行
        empty_row = {
            col: ""
            for col in ledger_df.columns
        }

        empty_row["数据类型"] = "数据台账(未找到)"

        result.append(empty_row)



# =========================
# 4.输出Excel
# =========================

result_df = pd.DataFrame(result)


result_df.to_excel(
    output_file,
    index=False
)


print("处理完成:", output_file)