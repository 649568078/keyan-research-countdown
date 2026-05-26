import os
import pandas as pd

folder_path = r'F:\代码库\院校科研处\卞聪excel分析\魏文静'
output_path = r'.\卞聪excel分析\汇总信息表.xlsx'

sheet_name = '中国医学科学院医学与健康科技创新工程项目信息表'

sections = [
    '一、项目基本情况',
    '二、任务情况',
    '三、项目人员情况',
]

all_data = {s: [] for s in sections}
files_with_many_sheets = []

def clean_cell(x):
    if pd.isna(x):
        return ''
    return str(x).replace('\xa0', ' ').strip()

def clean_row(row):
    return [clean_cell(x) for x in row.tolist()]

def make_unique_columns(cols):
    """处理重复表头"""
    new_cols = []
    count = {}
    for c in cols:
        c = clean_cell(c)
        if c == '':
            c = '空列'
        if c in count:
            count[c] += 1
            new_cols.append(f'{c}_{count[c]}')
        else:
            count[c] = 0
            new_cols.append(c)
    return new_cols

def match_section_title(row):
    first_cell = clean_cell(row.iloc[0])
    for section in sections:
        if first_cell.startswith(section):
            return section
    return None

def get_effective_header(header_row):
    header = clean_row(header_row)

    last_col_idx = None
    for i in range(len(header) - 1, -1, -1):
        if header[i] != '':
            last_col_idx = i
            break

    if last_col_idx is None:
        return []

    header = header[:last_col_idx + 1]
    return make_unique_columns(header)

for filename in os.listdir(folder_path):
    if filename.endswith('.xlsx') and not filename.startswith('~$'):
        file_path = os.path.join(folder_path, filename)

        try:
            xls = pd.ExcelFile(file_path)

            if len(xls.sheet_names) > 3:
                files_with_many_sheets.append(filename)

            if sheet_name not in xls.sheet_names:
                print(f"文件 {filename} 没有 sheet：{sheet_name}")
                continue

            df = pd.read_excel(
                file_path,
                sheet_name=sheet_name,
                header=None,
                dtype=str
            )

            section_positions = []
            for idx, row in df.iterrows():
                section = match_section_title(row)
                if section:
                    section_positions.append({
                        'section': section,
                        'title_idx': idx
                    })

            found_sections = [x['section'] for x in section_positions]
            missing_sections = [s for s in sections if s not in found_sections]

            if missing_sections:
                print(f"文件 {filename} 缺少以下分表：{missing_sections}")
                continue

            for i, item in enumerate(section_positions):
                section = item['section']
                title_idx = item['title_idx']

                if i + 1 < len(section_positions):
                    end_idx = section_positions[i + 1]['title_idx']
                else:
                    end_idx = len(df)

                header_idx = title_idx + 1

                if header_idx >= end_idx:
                    print(f"文件 {filename} 的【{section}】没有表头行")
                    continue

                target_header = get_effective_header(df.iloc[header_idx])

                if len(target_header) == 0:
                    print(f"文件 {filename} 的【{section}】表头为空")
                    continue

                data = df.iloc[
                    header_idx + 1:end_idx,
                    :len(target_header)
                ].copy()

                data.columns = target_header

                # 统一清理全部单元格
                data = data.map(clean_cell)

                # 去掉全空行
                mask = data.eq('').all(axis=1)
                data = data.loc[~mask].copy()

                if data.empty:
                    continue

                # 去掉注释行
                if '序号' in data.columns:
                    data = data[~data['序号'].astype(str).str.contains('注', na=False)]

                data['来源文件'] = filename
                all_data[section].append(data)

        except Exception as e:
            print(f"读取文件 {filename} 出错: {e}")

with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
    for section in sections:
        data_list = all_data[section]

        if data_list:
            result_df = pd.concat(data_list, ignore_index=True)
        else:
            result_df = pd.DataFrame(columns=['来源文件'])

        result_df.to_excel(writer, sheet_name=section[:31], index=False)

print(f"已生成汇总文件：{output_path}")
print("sheet数量大于3的 Excel 文件：", files_with_many_sheets)