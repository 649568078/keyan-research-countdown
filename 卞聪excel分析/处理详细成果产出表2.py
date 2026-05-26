import os
import pandas as pd

# 当前文件夹
folder_path = r'F:\代码库\院校科研处\卞聪excel分析\卞聪'

# 输出文件
output_path = r'.\卞聪excel分析\汇总详细成果产出.xlsx'

# 只配置分表名称，不再写死字段
sections = [
    '发表论文信息',
    '申请和获批专利信息',
    '获得奖励信息',
    '其他成果产出信息',
    '获批纵向项目支持信息'
]

# 每个分表分别保存数据
all_data = {
    section: []
    for section in sections
}

# 新增：sheet数量大于3的文件列表
files_with_many_sheets = []

def clean_cell(x):
    """清理单元格内容"""
    if pd.isna(x):
        return ''
    return str(x).replace('\xa0', ' ').strip()


def clean_row(row):
    """清理整行"""
    return [clean_cell(x) for x in row]


def match_section_title(row):
    """
    判断当前行是不是五个分表标题之一
    只看第一个单元格
    """
    first_cell = clean_cell(row.iloc[0])

    for section in sections:
        if first_cell.startswith(section):
            return section

    return None


def get_effective_header(header_row):
    """
    获取实际表头：
    保留从第1列到最后一个非空列之间的字段
    """
    header = clean_row(header_row)

    # 找最后一个非空列
    last_col_idx = None
    for i in range(len(header) - 1, -1, -1):
        if header[i] != '':
            last_col_idx = i
            break

    if last_col_idx is None:
        return []

    return header[:last_col_idx + 1]


# 遍历所有 xlsx 文件
for filename in os.listdir(folder_path):
    if filename.endswith('.xlsx') and not filename.startswith('~$'):
        file_path = os.path.join(folder_path, filename)

        try:
            xls = pd.ExcelFile(file_path)

            # 新增：统计 sheet 数量大于3
            if len(xls.sheet_names) > 3:
                files_with_many_sheets.append(filename)

            if '详细成果产出' not in xls.sheet_names:
                print(f"文件 {filename} 没有 sheet：详细成果产出")
                continue

            df = pd.read_excel(file_path, sheet_name='详细成果产出', header=None, dtype=str)

            # 找到五个分表标题所在行
            section_positions = []
            for idx, row in df.iterrows():
                section = match_section_title(row)
                if section:
                    section_positions.append({
                        'section': section,
                        'title_idx': idx
                    })
            
            # 检查是否找到全部分表
            found_sections = [item['section'] for item in section_positions]
            missing_sections = [s for s in sections if s not in found_sections]

            if missing_sections:
                print(f"文件 {filename} 缺少以下分表：{missing_sections}")
                continue  # 或者 raise Exception(f"{filename} 缺少分表 {missing_sections}")

            if not section_positions:
                print(f"文件 {filename} 未找到任何分表")
                continue

            # 逐个分表处理
            for i, item in enumerate(section_positions):
                section = item['section']
                title_idx = item['title_idx']

                # 当前分表结束行：到下一个分表标题前
                if i + 1 < len(section_positions):
                    end_idx = section_positions[i + 1]['title_idx']
                else:
                    end_idx = len(df)

                # 表头行一般是标题下一行
                header_idx = title_idx + 1

                if header_idx >= end_idx:
                    print(f"文件 {filename} 的【{section}】没有表头行")
                    continue

                # 自动读取完整表头
                target_header = get_effective_header(df.iloc[header_idx])

                # print(f"文件：{filename}")
                # print(f"分表：{section}")
                # print(f"分表标题在 Excel 第 {title_idx + 1} 行")
                # print(f"表头默认取 Excel 第 {header_idx + 1} 行")
                # print(f"识别到的表头：{target_header}")
                # print("-" * 80)

                if not target_header:
                    print(f"文件 {filename} 的【{section}】表头为空")
                    continue

                # print(f"文件：{filename} | 分表：{section} | 表头在第 {header_idx + 1} 行 | 表头：{target_header}")

                # 取表头后面的数据，直到下一个分表标题前
                data = df.iloc[
                    header_idx + 1:end_idx,
                    :len(target_header)
                ].copy()

                # 设置列名
                data.columns = target_header

                # 去掉全空行
                data = data.dropna(how='all')

                if data.empty:
                    continue

                # 清理每个单元格前后空格
                for col in data.columns:
                    data[col] = data[col].apply(clean_cell)

                # 去掉清理后全空行
                data = data[~(data[target_header].eq('').all(axis=1))]

                if data.empty:
                    continue

                # 去掉注释行
                if '序号' in data.columns:
                    data = data[~data['序号'].astype(str).str.contains('注', na=False)]

                # 添加来源文件
                data['来源文件'] = filename

                all_data[section].append(data)

        except Exception as e:
            print(f"读取文件 {filename} 出错: {e}")


# 写入一个 Excel，5个 sheet
with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
    for section, data_list in all_data.items():
        if data_list:
            result_df = pd.concat(data_list, ignore_index=True)
        else:
            result_df = pd.DataFrame(columns=['来源文件'])

        sheet_name = section[:31]
        result_df.to_excel(writer, sheet_name=sheet_name, index=False)

print(f"已生成汇总文件：{output_path}")

# 最后打印 sheet 数量大于3的文件列表
print("sheet数量大于3的 Excel 文件：", files_with_many_sheets)