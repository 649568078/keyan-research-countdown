import sys
import re
from typing import List, Dict, Set

import pandas as pd
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QFileDialog,
    QMessageBox,
    QLineEdit,
    QTextEdit,
    QCheckBox,
    QListWidget,
    QListWidgetItem,
    QAbstractItemView,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QGroupBox,
    QSplitter,
    QComboBox,
    QFormLayout,
)


class StatsConfig:
    def __init__(self):
        self.unit_col = "单位"
        self.category_col = "资助类别"
        self.name_col = "申请人姓名"
        self.units: List[str] = []
        self.main_categories: List[str] = []
        self.output_columns: List[str] = []
        self.count_only_categories: Set[str] = set()
        self.other_column_name = "其他项目"
        self.total_column_name = "项目总数"
        self.total_row_name = "总计"
        self.include_total_row = True
        self.show_names_for_zero = False
        self.trim_whitespace = True
        self.other_by_unmatched = True


class ExcelStatsApp(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Excel 项目统计工具（通用版）")
        self.resize(1400, 900)

        self.input_file = ""
        self.df = pd.DataFrame()
        self.result_df = pd.DataFrame()
        self.config = StatsConfig()

        self._build_ui()

    # =========================
    # UI
    # =========================
    def _build_ui(self):
        root = QVBoxLayout(self)

        # 文件区
        file_box = QGroupBox("1）文件")
        file_layout = QHBoxLayout()
        self.input_path_edit = QLineEdit()
        self.input_path_edit.setPlaceholderText("请选择输入 Excel 文件")
        btn_browse = QPushButton("选择 Excel")
        btn_browse.clicked.connect(self.choose_input_file)

        self.output_path_edit = QLineEdit()
        self.output_path_edit.setPlaceholderText("请选择输出 Excel 文件路径")
        btn_save_as = QPushButton("输出另存为")
        btn_save_as.clicked.connect(self.choose_output_file)

        file_layout.addWidget(QLabel("输入文件："))
        file_layout.addWidget(self.input_path_edit, 2)
        file_layout.addWidget(btn_browse)
        file_layout.addSpacing(16)
        file_layout.addWidget(QLabel("输出文件："))
        file_layout.addWidget(self.output_path_edit, 2)
        file_layout.addWidget(btn_save_as)
        file_box.setLayout(file_layout)
        root.addWidget(file_box)

        splitter = QSplitter(Qt.Horizontal)
        root.addWidget(splitter, 1)

        # 左侧配置区
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        splitter.addWidget(left_panel)

        # 字段配置
        field_box = QGroupBox("2）字段映射")
        field_form = QFormLayout()
        self.unit_col_edit = QLineEdit("单位")
        self.category_col_edit = QLineEdit("资助类别")
        self.name_col_edit = QLineEdit("申请人姓名")
        field_form.addRow("单位列：", self.unit_col_edit)
        field_form.addRow("类别列：", self.category_col_edit)
        field_form.addRow("姓名列：", self.name_col_edit)
        field_box.setLayout(field_form)
        left_layout.addWidget(field_box)

        # 高级配置
        option_box = QGroupBox("3）统计规则")
        option_form = QFormLayout()
        self.total_col_edit = QLineEdit("项目总数")
        self.other_col_edit = QLineEdit("其他项目")
        self.total_row_edit = QLineEdit("总计")
        self.include_total_row_check = QCheckBox()
        self.include_total_row_check.setChecked(True)
        self.trim_check = QCheckBox()
        self.trim_check.setChecked(True)
        self.other_unmatched_check = QCheckBox()
        self.other_unmatched_check.setChecked(True)

        option_form.addRow("总数列名：", self.total_col_edit)
        option_form.addRow("其他列名：", self.other_col_edit)
        option_form.addRow("汇总行名称：", self.total_row_edit)
        option_form.addRow("添加汇总行：", self.include_total_row_check)
        option_form.addRow("清理首尾空格：", self.trim_check)
        option_form.addRow("未匹配类别计入其他：", self.other_unmatched_check)
        option_box.setLayout(option_form)
        left_layout.addWidget(option_box)

        # 单位/类别配置
        list_box = QGroupBox("4）单位与类别配置")
        list_layout = QVBoxLayout()

        self.units_edit = QTextEdit()
        self.units_edit.setPlaceholderText("每行一个单位，例如：\n中国医学科学院\n协和医院\n阜外医院")

        self.categories_edit = QTextEdit()
        self.categories_edit.setPlaceholderText("每行一个主要类别，例如：\n青年科学基金项目（A类）\n重点项目\n面上项目")

        self.count_only_edit = QTextEdit()
        self.count_only_edit.setPlaceholderText("只显示数量、不显示姓名的类别，每行一个")

        btn_load_unique = QPushButton("从当前Excel自动读取唯一单位/类别")
        btn_load_unique.clicked.connect(self.load_unique_values)

        list_layout.addWidget(QLabel("单位列表："))
        list_layout.addWidget(self.units_edit)
        list_layout.addWidget(QLabel("主要类别列表："))
        list_layout.addWidget(self.categories_edit)
        list_layout.addWidget(QLabel("只显示数量的类别："))
        list_layout.addWidget(self.count_only_edit)
        list_layout.addWidget(btn_load_unique)
        list_box.setLayout(list_layout)
        left_layout.addWidget(list_box, 1)

        # 模板按钮
        btn_row = QHBoxLayout()
        btn_fill_demo = QPushButton("加载示例配置")
        btn_fill_demo.clicked.connect(self.load_demo_config)
        btn_run = QPushButton("生成统计结果")
        btn_run.clicked.connect(self.run_stats)
        btn_export_preview = QPushButton("导出预览为Excel")
        btn_export_preview.clicked.connect(self.export_result)
        btn_row.addWidget(btn_fill_demo)
        btn_row.addWidget(btn_run)
        btn_row.addWidget(btn_export_preview)
        left_layout.addLayout(btn_row)

        # 右侧预览区
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        splitter.addWidget(right_panel)

        preview_box = QGroupBox("5）结果预览")
        preview_layout = QVBoxLayout()
        self.preview_table = QTableWidget()
        self.preview_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.preview_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.preview_table.horizontalHeader().setStretchLastSection(True)
        preview_layout.addWidget(self.preview_table)
        preview_box.setLayout(preview_layout)
        right_layout.addWidget(preview_box, 1)

        log_box = QGroupBox("日志")
        log_layout = QVBoxLayout()
        self.log_edit = QTextEdit()
        self.log_edit.setReadOnly(True)
        log_layout.addWidget(self.log_edit)
        log_box.setLayout(log_layout)
        right_layout.addWidget(log_box)

        splitter.setSizes([550, 850])

    # =========================
    # 日志
    # =========================
    def log(self, message: str):
        self.log_edit.append(message)

    # =========================
    # 文件操作
    # =========================
    def choose_input_file(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择输入 Excel",
            "",
            "Excel Files (*.xlsx *.xls)"
        )
        if not file_path:
            return

        self.input_file = file_path
        self.input_path_edit.setText(file_path)
        if not self.output_path_edit.text().strip():
            self.output_path_edit.setText(self._default_output_path(file_path))

        self.load_excel(file_path)

    def choose_output_file(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "选择输出 Excel 文件",
            self.output_path_edit.text().strip() or "统计结果.xlsx",
            "Excel Files (*.xlsx)"
        )
        if file_path:
            if not file_path.lower().endswith(".xlsx"):
                file_path += ".xlsx"
            self.output_path_edit.setText(file_path)

    def _default_output_path(self, input_path: str) -> str:
        if input_path.lower().endswith(".xlsx"):
            return input_path[:-5] + "_统计结果.xlsx"
        if input_path.lower().endswith(".xls"):
            return input_path[:-4] + "_统计结果.xlsx"
        return input_path + "_统计结果.xlsx"

    def load_excel(self, file_path: str):
        try:
            self.df = pd.read_excel(file_path)
            self.log(f"已读取 Excel：{file_path}")
            self.log(f"数据行数：{len(self.df)}，列：{list(self.df.columns)}")
        except Exception as e:
            QMessageBox.critical(self, "读取失败", f"无法读取 Excel：\n{e}")
            self.log(f"读取失败：{e}")

    # =========================
    # 配置处理
    # =========================
    def get_lines(self, text_edit: QTextEdit) -> List[str]:
        return [line.strip() for line in text_edit.toPlainText().splitlines() if line.strip()]

    def read_config_from_ui(self) -> StatsConfig:
        cfg = StatsConfig()
        cfg.unit_col = self.unit_col_edit.text().strip()
        cfg.category_col = self.category_col_edit.text().strip()
        cfg.name_col = self.name_col_edit.text().strip()

        cfg.units = self.get_lines(self.units_edit)
        cfg.main_categories = self.get_lines(self.categories_edit)
        cfg.count_only_categories = set(self.get_lines(self.count_only_edit))

        cfg.total_column_name = self.total_col_edit.text().strip() or "项目总数"
        cfg.other_column_name = self.other_col_edit.text().strip() or "其他项目"
        cfg.total_row_name = self.total_row_edit.text().strip() or "总计"
        cfg.include_total_row = self.include_total_row_check.isChecked()
        cfg.trim_whitespace = self.trim_check.isChecked()
        cfg.other_by_unmatched = self.other_unmatched_check.isChecked()

        cfg.output_columns = [cfg.total_column_name] + cfg.main_categories + [cfg.other_column_name]
        return cfg

    def validate_config(self, cfg: StatsConfig):
        if self.df.empty:
            raise ValueError("请先加载 Excel 文件。")

        required_cols = [cfg.unit_col, cfg.category_col, cfg.name_col]
        missing_cols = [c for c in required_cols if c not in self.df.columns]
        if missing_cols:
            raise ValueError(f"Excel 中缺少列：{missing_cols}")

        if not cfg.units:
            raise ValueError("请至少填写一个单位。")

        if not cfg.main_categories:
            raise ValueError("请至少填写一个主要类别。")

        duplicates = [x for x in cfg.main_categories if cfg.main_categories.count(x) > 1]
        if duplicates:
            raise ValueError(f"主要类别存在重复：{sorted(set(duplicates))}")

    def load_unique_values(self):
        if self.df.empty:
            QMessageBox.warning(self, "提示", "请先加载 Excel 文件。")
            return

        unit_col = self.unit_col_edit.text().strip()
        category_col = self.category_col_edit.text().strip()

        if unit_col not in self.df.columns or category_col not in self.df.columns:
            QMessageBox.warning(self, "提示", "请先确认“单位列”和“类别列”的列名正确。")
            return

        units = (
            self.df[unit_col]
            .fillna("")
            .astype(str)
            .str.strip()
        )
        categories = (
            self.df[category_col]
            .fillna("")
            .astype(str)
            .str.strip()
        )

        units = [x for x in units.drop_duplicates().tolist() if x]
        categories = [x for x in categories.drop_duplicates().tolist() if x]

        self.units_edit.setPlainText("\n".join(units))
        self.categories_edit.setPlainText("\n".join(categories))
        self.log("已自动加载唯一单位和类别。")

    def load_demo_config(self):
        self.unit_col_edit.setText("单位")
        self.category_col_edit.setText("资助类别")
        self.name_col_edit.setText("申请人姓名")
        self.total_col_edit.setText("项目总数")
        self.other_col_edit.setText("其他项目")
        self.total_row_edit.setText("总计")

        self.units_edit.setPlainText(
            "\n".join([
                "中国医学科学院", "协和医院", "阜外医院", "肿瘤医院", "整形医院", "基础所", "微循环所", "药物所", "药生所", "药植所",
                "信息所", "动研所", "病原所", "血研所", "放射所", "医工所", "皮研所", "输血所", "生物所", "系统院",
                "护理学院", "群公学院", "生策学院", "马院 人文学院", "健研院", "脑所", "泰心医院"
            ])
        )

        self.categories_edit.setPlainText(
            "\n".join([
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
            ])
        )

        self.count_only_edit.setPlainText(
            "\n".join([
                "青年科学基金项目（C类）",
                "面上项目",
                "其他项目"
            ])
        )

        self.log("已加载示例配置。")

    # =========================
    # 核心统计逻辑
    # =========================
    @staticmethod
    def extract_count(value) -> int:
        if pd.isna(value):
            return 0
        s = str(value).strip()
        if not s:
            return 0
        match = re.match(r"^(\d+)", s)
        if match:
            return int(match.group(1))
        return 0

    def format_with_names(self, sub_df: pd.DataFrame, cfg: StatsConfig, show_names: bool = True) -> str:
        count = len(sub_df)
        if count == 0:
            return "0"

        if not show_names:
            return str(count)

        names_series = sub_df[cfg.name_col].replace("", pd.NA).dropna()
        names = names_series.tolist()

        if not names:
            return str(count)

        name_count = {}
        ordered_names = []
        for name in names:
            if name not in name_count:
                ordered_names.append(name)
                name_count[name] = 1
            else:
                name_count[name] += 1

        display_names = []
        for name in ordered_names:
            times = name_count[name]
            if times > 1:
                display_names.append(f"{name}*{times}")
            else:
                display_names.append(name)

        return f"{count}（{'、'.join(display_names)}）"

    def build_result(self, source_df: pd.DataFrame, cfg: StatsConfig) -> pd.DataFrame:
        df = source_df.copy()

        for col in [cfg.unit_col, cfg.category_col, cfg.name_col]:
            df[col] = df[col].fillna("").astype(str)
            if cfg.trim_whitespace:
                df[col] = df[col].str.strip()

        result_rows: List[Dict] = []

        for unit in cfg.units:
            unit_df = df[df[cfg.unit_col] == unit].copy()
            row_data: Dict = {cfg.unit_col: unit}
            row_data[cfg.total_column_name] = len(unit_df)

            used_index = set()
            for category in cfg.main_categories:
                cat_df = unit_df[unit_df[cfg.category_col] == category].copy()
                used_index.update(cat_df.index.tolist())
                show_names = category not in cfg.count_only_categories
                row_data[category] = self.format_with_names(cat_df, cfg, show_names=show_names)

            if cfg.other_by_unmatched:
                other_df = unit_df.loc[~unit_df.index.isin(used_index)].copy()
                other_show_names = cfg.other_column_name not in cfg.count_only_categories
                row_data[cfg.other_column_name] = self.format_with_names(other_df, cfg, show_names=other_show_names)
            else:
                row_data[cfg.other_column_name] = "0"

            result_rows.append(row_data)

        result_df = pd.DataFrame(result_rows)
        ordered_cols = [cfg.unit_col] + cfg.output_columns

        for col in ordered_cols:
            if col not in result_df.columns:
                result_df[col] = "0"

        result_df = result_df[ordered_cols]

        if cfg.include_total_row:
            total_row = {cfg.unit_col: cfg.total_row_name}
            for col in cfg.output_columns:
                total_row[col] = result_df[col].apply(self.extract_count).sum()
            result_df = pd.concat([pd.DataFrame([total_row]), result_df], ignore_index=True)

        return result_df

    # =========================
    # 执行与导出
    # =========================
    def run_stats(self):
        try:
            self.config = self.read_config_from_ui()
            self.validate_config(self.config)
            self.result_df = self.build_result(self.df, self.config)
            self.show_result_in_table(self.result_df)
            self.log("统计完成，结果已生成到预览区。")
            QMessageBox.information(self, "完成", "统计完成，结果已生成。")
        except Exception as e:
            self.log(f"统计失败：{e}")
            QMessageBox.critical(self, "错误", str(e))

    def export_result(self):
        try:
            if self.result_df.empty:
                self.run_stats()
                if self.result_df.empty:
                    return

            output_file = self.output_path_edit.text().strip()
            if not output_file:
                QMessageBox.warning(self, "提示", "请先设置输出文件路径。")
                return

            self.result_df.to_excel(output_file, index=False)
            self.log(f"结果已导出：{output_file}")
            QMessageBox.information(self, "导出成功", f"结果已保存到：\n{output_file}")
        except Exception as e:
            self.log(f"导出失败：{e}")
            QMessageBox.critical(self, "导出失败", str(e))

    def show_result_in_table(self, df: pd.DataFrame):
        self.preview_table.clear()
        self.preview_table.setRowCount(len(df))
        self.preview_table.setColumnCount(len(df.columns))
        self.preview_table.setHorizontalHeaderLabels([str(c) for c in df.columns])

        for r in range(len(df)):
            for c, col in enumerate(df.columns):
                value = df.iloc[r, c]
                item = QTableWidgetItem("" if pd.isna(value) else str(value))
                if r == 0 and str(df.iloc[r, 0]) == self.config.total_row_name:
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)
                self.preview_table.setItem(r, c, item)

        self.preview_table.resizeColumnsToContents()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ExcelStatsApp()
    window.show()
    sys.exit(app.exec_())
