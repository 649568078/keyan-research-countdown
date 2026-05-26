import os
import pandas as pd

folder_path = r'F:\代码库\院校科研处\卞聪excel分析\卞聪'
all_data = []
files_missing_header = []

for filename in os.listdir(folder_path):
    if filename.endswith('.xlsx'):
        file_path = os.path.join(folder_path, filename)
        try:
            xls = pd.ExcelFile(file_path)
            if '代表性成果' in xls.sheet_names:
                df = pd.read_excel(file_path, sheet_name='代表性成果', header=None)

                header_idx = None
                for idx, row in df.iterrows():
                    first5 = [str(x).strip() if pd.notna(x) else '' for x in row[:5]]
                    # print(first5)
                    if first5 == ['项目编号','项目名称', '项目负责人', '项目承担单位', '项目执行期']:
                        # print('找到表头')
                        header_idx = idx
                        break

                # 循环结束后再检查
                if header_idx is None:
                    print(f"未在文件 {filename} 找到表头")
                    files_missing_header.append(filename)
                    continue  # 跳过这个文件

                # 读取表头行及其后所有数据
                data = df.iloc[header_idx:].reset_index(drop=True)
                data.columns = data.iloc[0]  # 设置表头
                data = data[1:]  # 去掉原表头行
                data['来源文件'] = filename
                all_data.append(data)

        except Exception as e:
            print(f"读取文件 {filename} 出错: {e}")

if all_data:
    final_df = pd.concat(all_data, ignore_index=True)
    final_df.to_excel(r'.\卞聪excel分析\汇总数据.xlsx', index=False)
    print("已生成汇总文件：汇总数据.xlsx")
else:
    print("没有找到任何数据。")

print("未找到表头的文件：", files_missing_header)