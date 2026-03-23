import os
import sys
import shutil
import subprocess

from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QLineEdit, QTextEdit,
    QPushButton, QFileDialog, QVBoxLayout, QHBoxLayout,
    QMessageBox
)


class FileCopyTool(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("关键词复制工具")
        self.resize(780, 520)
        self.init_ui()

    def init_ui(self):
        self.input_label = QLabel("输入文件夹：")
        self.input_edit = QLineEdit()
        self.input_btn = QPushButton("选择")
        self.input_btn.clicked.connect(self.select_input_folder)

        input_layout = QHBoxLayout()
        input_layout.addWidget(self.input_label)
        input_layout.addWidget(self.input_edit)
        input_layout.addWidget(self.input_btn)

        self.output_label = QLabel("输出文件夹：")
        self.output_edit = QLineEdit()
        self.output_btn = QPushButton("选择")
        self.output_btn.clicked.connect(self.select_output_folder)

        output_layout = QHBoxLayout()
        output_layout.addWidget(self.output_label)
        output_layout.addWidget(self.output_edit)
        output_layout.addWidget(self.output_btn)

        self.keyword_label = QLabel("关键词列表（每行一个，按回车分隔）：")
        self.keyword_text = QTextEdit()
        self.keyword_text.setPlaceholderText("例如：\n孙婷\n崔铭\n张舒媛")

        self.run_btn = QPushButton("开始复制")
        self.run_btn.clicked.connect(self.copy_items)

        self.result_label = QLabel("执行结果：")
        self.result_text = QTextEdit()
        self.result_text.setReadOnly(True)

        main_layout = QVBoxLayout()
        main_layout.addLayout(input_layout)
        main_layout.addLayout(output_layout)
        main_layout.addWidget(self.keyword_label)
        main_layout.addWidget(self.keyword_text)
        main_layout.addWidget(self.run_btn)
        main_layout.addWidget(self.result_label)
        main_layout.addWidget(self.result_text)

        self.setLayout(main_layout)

    def select_input_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "选择输入文件夹")
        if folder:
            self.input_edit.setText(folder)

    def select_output_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "选择输出文件夹")
        if folder:
            self.output_edit.setText(folder)

    def name_matches(self, name, keywords):
        return any(keyword in name for keyword in keywords)

    def copy_file(self, src_path, dst_path):
        dst_dir = os.path.dirname(dst_path)
        if dst_dir and not os.path.exists(dst_dir):
            os.makedirs(dst_dir, exist_ok=True)
        shutil.copy2(src_path, dst_path)

    def copy_folder_with_robocopy(self, src_path, dst_path):
        """
        用 robocopy 复制整个文件夹
        返回: (success, message)
        """
        os.makedirs(dst_path, exist_ok=True)

        cmd = [
            "robocopy",
            src_path,
            dst_path,
            "/E",          # 复制所有子目录，包括空目录
            "/COPY:DAT",   # 复制数据、属性、时间
            "/R:1",        # 失败重试1次
            "/W:1",        # 等待1秒
            "/NP",         # 不显示进度百分比
            "/NFL",        # 不显示文件列表
            "/NDL"         # 不显示目录列表
        ]

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            shell=True,
            encoding="gbk",
            errors="ignore"
        )

        """
        robocopy 返回码规则：
        0: 没有复制任何文件
        1: 复制成功
        2~7: 一般也算成功（有额外文件、一些差异等）
        >=8: 失败
        """
        if result.returncode < 8:
            return True, result.stdout.strip() or "robocopy 执行成功"
        else:
            err_text = result.stderr.strip() or result.stdout.strip() or f"robocopy 返回码: {result.returncode}"
            return False, err_text

    def copy_items(self):
        input_folder = self.input_edit.text().strip()
        output_folder = self.output_edit.text().strip()
        keywords_text = self.keyword_text.toPlainText().strip()

        if not input_folder:
            QMessageBox.warning(self, "提示", "请选择输入文件夹")
            return
        if not output_folder:
            QMessageBox.warning(self, "提示", "请选择输出文件夹")
            return
        if not os.path.isdir(input_folder):
            QMessageBox.warning(self, "提示", "输入文件夹不存在")
            return
        if not os.path.isdir(output_folder):
            QMessageBox.warning(self, "提示", "输出文件夹不存在")
            return
        if not keywords_text:
            QMessageBox.warning(self, "提示", "请输入关键词列表")
            return

        keywords = [line.strip() for line in keywords_text.splitlines() if line.strip()]

        try:
            items = os.listdir(input_folder)
        except Exception as e:
            QMessageBox.critical(self, "错误", f"读取输入目录失败：\n{e}")
            return

        copied_items = []
        skipped_items = []
        failed_items = []

        for item_name in items:
            src_path = os.path.join(input_folder, item_name)

            if not self.name_matches(item_name, keywords):
                skipped_items.append(f"[未命中关键词] {item_name}")
                continue

            dst_path = os.path.join(output_folder, item_name)

            try:
                if os.path.isfile(src_path):
                    self.copy_file(src_path, dst_path)
                    copied_items.append(f"[文件] {item_name}")

                elif os.path.isdir(src_path):
                    success, msg = self.copy_folder_with_robocopy(src_path, dst_path)
                    if success:
                        copied_items.append(f"[文件夹] {item_name}")
                    else:
                        failed_items.append(f"[复制失败][文件夹] {item_name} -> {msg}")

                else:
                    skipped_items.append(f"[跳过未知类型] {item_name}")

            except Exception as e:
                failed_items.append(f"[复制失败] {item_name} -> {e}")

        result_lines = []
        result_lines.append(f"输入目录：{input_folder}")
        result_lines.append(f"输出目录：{output_folder}")
        result_lines.append(f"关键词：{keywords}")
        result_lines.append(f"第一层项目总数：{len(items)}")
        result_lines.append(f"成功复制：{len(copied_items)}")
        result_lines.append("")

        if copied_items:
            result_lines.append("复制成功：")
            result_lines.extend(copied_items)
            result_lines.append("")

        if skipped_items:
            result_lines.append("跳过项目：")
            result_lines.extend(skipped_items)
            result_lines.append("")

        if failed_items:
            result_lines.append("失败项目：")
            result_lines.extend(failed_items)

        self.result_text.setPlainText("\n".join(result_lines))
        QMessageBox.information(self, "完成", f"操作完成，成功复制 {len(copied_items)} 个项目")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = FileCopyTool()
    window.show()
    sys.exit(app.exec_())