import tkinter as tk
from tkinter import filedialog, messagebox
from openpyxl import load_workbook


def choose_file():
    file_path = filedialog.askopenfilename(
        title="请选择Excel文件",
        filetypes=[("Excel 文件", "*.xlsx")]
    )
    if file_path:
        entry_file.delete(0, tk.END)
        entry_file.insert(0, file_path)


def adjust_row_height():
    file_path = entry_file.get().strip()
    sheet_name = entry_sheet.get().strip()
    extra_height_text = entry_height.get().strip()

    if not file_path:
        messagebox.showwarning("提示", "请先选择Excel文件")
        return

    if not sheet_name:
        messagebox.showwarning("提示", "请输入表名")
        return

    if not extra_height_text:
        messagebox.showwarning("提示", "请输入行高")
        return

    try:
        extra_height = float(extra_height_text)
    except ValueError:
        messagebox.showerror("错误", "行高必须是数字")
        return

    try:
        wb = load_workbook(file_path)
    except Exception as e:
        messagebox.showerror("错误", f"打开Excel失败：\n{e}")
        return

    if sheet_name not in wb.sheetnames:
        messagebox.showerror("错误", f"工作表 '{sheet_name}' 不存在")
        return

    try:
        ws = wb[sheet_name]
        default_height = ws.sheet_format.defaultRowHeight or 15

        for row in range(1, ws.max_row + 1):
            current_height = ws.row_dimensions[row].height
            if current_height is None:
                current_height = default_height
            ws.row_dimensions[row].height = current_height + extra_height

        wb.save(file_path)
        messagebox.showinfo("完成", "行高已调整完成")
    except Exception as e:
        messagebox.showerror("错误", f"处理失败：\n{e}")


# 主窗口
root = tk.Tk()
root.title("Excel 行高调整工具")
root.geometry("520x220")
root.resizable(False, False)

# 文件选择
tk.Label(root, text="Excel文件：").place(x=20, y=30)
entry_file = tk.Entry(root, width=45)
entry_file.place(x=100, y=30)
tk.Button(root, text="浏览", width=8, command=choose_file).place(x=430, y=26)

# 表名输入
tk.Label(root, text="表名：").place(x=20, y=80)
entry_sheet = tk.Entry(root, width=20)
entry_sheet.place(x=100, y=80)
entry_sheet.insert(0, "总表")

# 行高输入
tk.Label(root, text="增加行高：").place(x=20, y=130)
entry_height = tk.Entry(root, width=20)
entry_height.place(x=100, y=130)
entry_height.insert(0, "20")

# 执行按钮
tk.Button(root, text="开始调整", width=15, command=adjust_row_height).place(x=200, y=170)

root.mainloop()