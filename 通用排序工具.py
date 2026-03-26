import sys
import os
import json
import traceback
from typing import Dict, List, Tuple, Any

import pandas as pd
from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QLineEdit, QPushButton, QFileDialog,
    QVBoxLayout, QHBoxLayout, QMessageBox, QScrollArea, QGroupBox,
    QTextEdit, QCheckBox, QComboBox
)
from PyQt5.QtCore import Qt


CONFIG_FILE = "excel_sorter_config.json"


class SortRuleWidget(QGroupBox):
    def __init__(self, index: int, parent_window: "ExcelSorterApp", parent=None):
        super().__init__(parent)
        self.index = index
        self.parent_window = parent_window
        self.init_ui()

    def init_ui(self):
        self.setTitle(f"排序条件 #{self.index + 1}")
        layout = QVBoxLayout()

        # 第1行：列名 + 启用 + 上下移动
        row1 = QHBoxLayout()

        row1.addWidget(QLabel("列名:"))
        self.col_edit = QLineEdit()
        self.col_edit.setPlaceholderText("例如：单位名称")
        row1.addWidget(self.col_edit)

        self.enable_checkbox = QCheckBox("启用")
        self.enable_checkbox.setChecked(True)
        row1.addWidget(self.enable_checkbox)

        self.up_btn = QPushButton("上移")
        self.up_btn.clicked.connect(self.move_up)
        row1.addWidget(self.up_btn)

        self.down_btn = QPushButton("下移")
        self.down_btn.clicked.connect(self.move_down)
        row1.addWidget(self.down_btn)

        layout.addLayout(row1)

        # 第2行：无顺序文本时的排序方式 + 是否按数字排序
        row2 = QHBoxLayout()

        row2.addWidget(QLabel("无排序顺序文本时排序方式:"))
        self.sort_mode_combo = QComboBox()
        self.sort_mode_combo.addItems(["正序", "倒序"])
        row2.addWidget(self.sort_mode_combo)

        self.numeric_checkbox = QCheckBox("按数字排序")
        row2.addWidget(self.numeric_checkbox)

        row2.addStretch()
        layout.addLayout(row2)

        # 第3行：顺序分隔符
        row3 = QHBoxLayout()
        row3.addWidget(QLabel("排序顺序分隔符:"))
        self.sep_edit = QLineEdit()
        self.sep_edit.setText(",")
        self.sep_edit.setFixedWidth(100)
        row3.addWidget(self.sep_edit)
        row3.addStretch()
        layout.addLayout(row3)

        # 第4行：排序顺序文本
        layout.addWidget(QLabel("排序顺序文本（可空）:"))
        self.order_text = QTextEdit()
        self.order_text.setPlaceholderText(
            "例如：\n"
            "协和医院,阜外医院,肿瘤医院,整形医院,基础所"
        )
        self.order_text.setFixedHeight(100)
        layout.addWidget(self.order_text)

        # 第5行：映射表
        layout.addWidget(QLabel("映射表（key=value，每行一个，可空）:"))
        self.map_text = QTextEdit()
        self.map_text.setPlaceholderText(
            "例如：\n"
            "协和=协和医院\n"
            "北京协和医院=协和医院\n"
            "阜外=阜外医院"
        )
        self.map_text.setFixedHeight(120)
        layout.addWidget(self.map_text)

        # 第6行：限制勾选
        map_option_row = QHBoxLayout()
        self.mapping_must_in_order_checkbox = QCheckBox("限制映射结果必须出现在排序顺序文本中")
        self.mapping_must_in_order_checkbox.setChecked(True)
        map_option_row.addWidget(self.mapping_must_in_order_checkbox)

        self.replace_mapped_value_checkbox = QCheckBox("命中映射后，导出时将原值替换为映射结果")
        self.replace_mapped_value_checkbox.setChecked(True)
        map_option_row.addWidget(self.replace_mapped_value_checkbox)

        map_option_row.addStretch()
        layout.addLayout(map_option_row)

        self.setLayout(layout)

    def move_up(self):
        self.parent_window.move_rule_up(self)

    def move_down(self):
        self.parent_window.move_rule_down(self)

    def parse_map_text(self) -> Dict[str, str]:
        text = self.map_text.toPlainText().strip()
        result = {}
        if not text:
            return result

        for line_no, line in enumerate(text.splitlines(), start=1):
            line = line.strip()
            if not line:
                continue
            if "=" not in line:
                raise ValueError(
                    f"排序条件 #{self.index + 1} 的映射表第 {line_no} 行格式错误，应为 key=value"
                )
            key, value = line.split("=", 1)
            result[key.strip()] = value.strip()
        return result

    def parse_order_text(self) -> List[str]:
        text = self.order_text.toPlainText().strip()
        sep = self.sep_edit.text().strip()

        if not text:
            return []

        if not sep:
            sep = ","

        return [x.strip() for x in text.split(sep) if x.strip()]

    def validate_mapping_against_order(self, mapping: Dict[str, str], order: List[str]):
        """
        勾选“限制映射结果必须出现在排序顺序文本中”时：
        映射表中每个 key=value 的 value 必须出现在排序顺序文本中。
        """
        if not self.mapping_must_in_order_checkbox.isChecked():
            return

        if not mapping:
            return

        if not order:
            raise ValueError(
                f"排序条件 #{self.index + 1} 已勾选“限制映射结果必须出现在排序顺序文本中”，"
                f"但“排序顺序文本”为空，无法校验映射表。"
            )

        invalid_items = []
        for k, v in mapping.items():
            if v not in order:
                invalid_items.append(f"{k}={v}")

        if invalid_items:
            raise ValueError(
                f"排序条件 #{self.index + 1} 的映射表中，以下映射结果未出现在“排序顺序文本”中：\n"
                + "\n".join(invalid_items)
            )


    def get_validated_mapping_and_order(self) -> Tuple[Dict[str, str], List[str]]:
        mapping = self.parse_map_text()
        order = self.parse_order_text()
        self.validate_mapping_against_order(mapping, order)
        return mapping, order

    def get_rule_config(self) -> Dict[str, Any]:
        mapping, order = self.get_validated_mapping_and_order()
        return {
            "enabled": self.enable_checkbox.isChecked(),
            "column": self.col_edit.text().strip(),
            "sort_mode": self.sort_mode_combo.currentText(),
            "numeric_sort": self.numeric_checkbox.isChecked(),
            "mapping": mapping,
            "order_text_raw": self.order_text.toPlainText(),
            "order_separator": self.sep_edit.text(),
            "mapping_must_in_order": self.mapping_must_in_order_checkbox.isChecked(),
            "replace_mapped_value": self.replace_mapped_value_checkbox.isChecked(),
        }
    
    def get_rule_runtime(self) -> Dict[str, Any]:
        mapping, order = self.get_validated_mapping_and_order()
        return {
            "enabled": self.enable_checkbox.isChecked(),
            "column": self.col_edit.text().strip(),
            "sort_mode": self.sort_mode_combo.currentText(),
            "numeric_sort": self.numeric_checkbox.isChecked(),
            "mapping": mapping,
            "order": order,
            "order_text_raw": self.order_text.toPlainText(),
            "mapping_must_in_order": self.mapping_must_in_order_checkbox.isChecked(),
            "replace_mapped_value": self.replace_mapped_value_checkbox.isChecked(),
        }

    def load_rule_config(self, config: Dict[str, Any]):
        self.enable_checkbox.setChecked(config.get("enabled", True))
        self.col_edit.setText(config.get("column", ""))

        sort_mode = config.get("sort_mode", "正序")
        idx = self.sort_mode_combo.findText(sort_mode)
        if idx >= 0:
            self.sort_mode_combo.setCurrentIndex(idx)

        self.numeric_checkbox.setChecked(config.get("numeric_sort", False))
        self.sep_edit.setText(config.get("order_separator", ","))
        self.order_text.setPlainText(config.get("order_text_raw", ""))

        mapping = config.get("mapping", {})
        map_lines = [f"{k}={v}" for k, v in mapping.items()]
        self.map_text.setPlainText("\n".join(map_lines))

        self.mapping_must_in_order_checkbox.setChecked(
            config.get("mapping_must_in_order", True)
        )
        self.replace_mapped_value_checkbox.setChecked(
            config.get("replace_mapped_value", True)
        )

    def refresh_title(self):
        self.setTitle(f"排序条件 #{self.index + 1}")


class ExcelSorterApp(QWidget):
    def __init__(self):
        super().__init__()
        self.rule_widgets: List[SortRuleWidget] = []
        self.init_ui()
        self.auto_load_config()

    def init_ui(self):
        self.setWindowTitle("Excel 通用排序工具")
        self.resize(1020, 900)

        main_layout = QVBoxLayout()

        # Excel路径
        file_layout = QHBoxLayout()
        file_layout.addWidget(QLabel("Excel 路径:"))
        self.file_edit = QLineEdit()
        self.file_edit.setPlaceholderText("请选择 Excel 文件")
        file_layout.addWidget(self.file_edit)

        self.browse_btn = QPushButton("浏览")
        self.browse_btn.clicked.connect(self.browse_file)
        file_layout.addWidget(self.browse_btn)
        main_layout.addLayout(file_layout)

        # 工作表名
        sheet_layout = QHBoxLayout()
        sheet_layout.addWidget(QLabel("工作表名:"))
        self.sheet_edit = QLineEdit()
        self.sheet_edit.setPlaceholderText("例如：表2")
        sheet_layout.addWidget(self.sheet_edit)

        self.load_cols_btn = QPushButton("读取列名")
        self.load_cols_btn.clicked.connect(self.load_columns_preview)
        sheet_layout.addWidget(self.load_cols_btn)
        main_layout.addLayout(sheet_layout)

        # 列名预览
        col_preview_layout = QHBoxLayout()
        col_preview_layout.addWidget(QLabel("列名预览:"))
        self.columns_preview = QLineEdit()
        self.columns_preview.setReadOnly(True)
        col_preview_layout.addWidget(self.columns_preview)
        main_layout.addLayout(col_preview_layout)

        # 输出文件
        output_layout = QHBoxLayout()
        output_layout.addWidget(QLabel("输出文件名:"))
        self.output_edit = QLineEdit()
        self.output_edit.setText("sorted.xlsx")
        output_layout.addWidget(self.output_edit)
        main_layout.addLayout(output_layout)

        # 配置按钮
        config_layout = QHBoxLayout()
        self.save_config_btn = QPushButton("保存配置")
        self.save_config_btn.clicked.connect(self.save_config)
        config_layout.addWidget(self.save_config_btn)

        self.load_config_btn = QPushButton("加载配置")
        self.load_config_btn.clicked.connect(self.load_config_from_file)
        config_layout.addWidget(self.load_config_btn)

        config_layout.addStretch()
        main_layout.addLayout(config_layout)

        # 规则操作按钮
        rule_btn_layout = QHBoxLayout()
        self.add_rule_btn = QPushButton("新增排序条件")
        self.add_rule_btn.clicked.connect(self.add_rule)
        rule_btn_layout.addWidget(self.add_rule_btn)

        self.remove_rule_btn = QPushButton("删除最后一个条件")
        self.remove_rule_btn.clicked.connect(self.remove_rule)
        rule_btn_layout.addWidget(self.remove_rule_btn)

        rule_btn_layout.addStretch()
        main_layout.addLayout(rule_btn_layout)

        # 滚动区
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)

        self.rule_container = QWidget()
        self.rule_layout = QVBoxLayout()
        self.rule_layout.setAlignment(Qt.AlignTop)
        self.rule_container.setLayout(self.rule_layout)

        self.scroll_area.setWidget(self.rule_container)
        main_layout.addWidget(self.scroll_area)

        # 执行按钮
        action_layout = QHBoxLayout()
        self.run_btn = QPushButton("开始排序并导出")
        self.run_btn.clicked.connect(self.run_sort)
        action_layout.addStretch()
        action_layout.addWidget(self.run_btn)
        main_layout.addLayout(action_layout)

        self.setLayout(main_layout)

    def browse_file(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "请选择 Excel 文件",
            "",
            "Excel Files (*.xlsx *.xls)"
        )
        if file_path:
            self.file_edit.setText(file_path)

    def load_columns_preview(self):
        file_path = self.file_edit.text().strip()
        sheet_name = self.sheet_edit.text().strip()

        if not file_path:
            QMessageBox.warning(self, "提示", "请先选择 Excel 文件。")
            return
        if not os.path.exists(file_path):
            QMessageBox.warning(self, "提示", "Excel 文件不存在。")
            return
        if not sheet_name:
            QMessageBox.warning(self, "提示", "请填写工作表名。")
            return

        try:
            df = pd.read_excel(file_path, sheet_name=sheet_name, nrows=5)
            self.columns_preview.setText(" | ".join(df.columns.astype(str).tolist()))
        except Exception as e:
            QMessageBox.critical(self, "读取失败", f"读取列名失败：\n{e}")

    def add_rule(self, config: Dict[str, Any] = None):
        idx = len(self.rule_widgets)
        rule_widget = SortRuleWidget(idx, self)
        if config:
            rule_widget.load_rule_config(config)
        self.rule_widgets.append(rule_widget)
        self.rule_layout.addWidget(rule_widget)
        self.refresh_rule_titles()

    def remove_rule(self):
        if not self.rule_widgets:
            return
        widget = self.rule_widgets.pop()
        self.rule_layout.removeWidget(widget)
        widget.deleteLater()
        self.refresh_rule_titles()

    def clear_rules(self):
        while self.rule_widgets:
            widget = self.rule_widgets.pop()
            self.rule_layout.removeWidget(widget)
            widget.deleteLater()

    def move_rule_up(self, widget: SortRuleWidget):
        idx = self.rule_widgets.index(widget)
        if idx <= 0:
            return
        self.rule_widgets[idx], self.rule_widgets[idx - 1] = self.rule_widgets[idx - 1], self.rule_widgets[idx]
        self.rebuild_rule_layout()
        self.refresh_rule_titles()

    def move_rule_down(self, widget: SortRuleWidget):
        idx = self.rule_widgets.index(widget)
        if idx >= len(self.rule_widgets) - 1:
            return
        self.rule_widgets[idx], self.rule_widgets[idx + 1] = self.rule_widgets[idx + 1], self.rule_widgets[idx]
        self.rebuild_rule_layout()
        self.refresh_rule_titles()

    def rebuild_rule_layout(self):
        while self.rule_layout.count():
            item = self.rule_layout.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)

        for widget in self.rule_widgets:
            self.rule_layout.addWidget(widget)

    def refresh_rule_titles(self):
        for i, widget in enumerate(self.rule_widgets):
            widget.index = i
            widget.refresh_title()

    def build_sort_key(self, df: pd.DataFrame, rule: Dict[str, Any], idx: int):
        col = rule["column"]
        if col not in df.columns:
            raise ValueError(f"未找到列：{col}")

        original_series = df[col]
        mapping: Dict[str, str] = rule["mapping"]
        order: List[str] = rule["order"]
        order_text_raw: str = rule.get("order_text_raw", "")
        numeric_sort: bool = rule.get("numeric_sort", False)
        sort_mode = rule.get("sort_mode", "正序")
        ascending = True if sort_mode == "正序" else False

        debug_info = {
            "column": col,
            "order_text_raw": order_text_raw,
            "order_hits": [],
            "mapping_all_keys": list(mapping.keys()) if mapping else [],
            "mapping_hits": [],
            "order_list": order,
            "column_values": [],
        }

        mapped = original_series

        # 有映射或自定义顺序时，统一先按字符串处理
        if mapping or order:
            raw_series = original_series.astype(str).str.strip()

            if mapping:
                mapped = raw_series.map(mapping).fillna(raw_series)

                # 记录哪些映射实际命中
                present_values = set(raw_series.dropna().astype(str))
                mapping_hits = []
                for k, v in mapping.items():
                    if k in present_values:
                        mapping_hits.append(f"{k} -> {v}")
                debug_info["mapping_hits"] = mapping_hits
            else:
                mapped = raw_series

            # 记录这一列最终参与排序的实际值（映射后）
            debug_info["column_values"] = sorted(set(mapped.dropna().astype(str)))

            # 有自定义顺序文本：
            # 命中的按 order_text_raw 顺序排
            # 未命中的再按正序/倒序排
            if order:
                present_mapped = set(mapped.dropna().astype(str))
                order_hits = [x for x in order if x in present_mapped]
                debug_info["order_hits"] = order_hits

                rank_map = {v: i for i, v in enumerate(order)}

                # 第一层：是否命中 order_text_raw
                group_col = f"__sort_group_{idx}"
                df[group_col] = mapped.map(lambda x: 0 if x in rank_map else 1)

                # 第二层：命中的按自定义顺序
                hit_rank_col = f"__sort_hit_rank_{idx}"
                df[hit_rank_col] = mapped.map(rank_map).fillna(len(order)).astype(int)

                # 第三层：未命中的按正序/倒序排
                # 如果勾了按数字排序，就按数字；否则按文本
                fallback_col = f"__sort_fallback_{idx}"
                if numeric_sort:
                    df[fallback_col] = pd.to_numeric(mapped, errors="coerce")
                else:
                    df[fallback_col] = mapped.astype(str)

                # 返回多个排序列：
                # 先按 group_col（命中在前）
                # 再按 hit_rank_col（命中组内部顺序）
                # 最后按 fallback_col（未命中组内部按正序/倒序）
                return [group_col, hit_rank_col, fallback_col], [True, True, ascending], debug_info

            # 无自定义顺序文本：映射后按数字或文本排
            if numeric_sort:
                num_col = f"__sort_num_{idx}"
                df[num_col] = pd.to_numeric(mapped, errors="coerce")
                return [num_col], [ascending], debug_info

            text_col = f"__sort_text_{idx}"
            df[text_col] = mapped.astype(str)
            return [text_col], [ascending], debug_info

        # 没有映射，也没有自定义顺序
        debug_info["column_values"] = sorted(set(original_series.dropna().astype(str)))

        if numeric_sort:
            num_col = f"__sort_num_{idx}"
            df[num_col] = pd.to_numeric(original_series, errors="coerce")
            return [num_col], [ascending], debug_info

        value_col = f"__sort_value_{idx}"
        df[value_col] = original_series
        return [value_col], [ascending], debug_info

    def collect_config(self) -> Dict[str, Any]:
        return {
            "file_path": self.file_edit.text().strip(),
            "sheet_name": self.sheet_edit.text().strip(),
            "output_file": self.output_edit.text().strip(),
            "rules": [widget.get_rule_config() for widget in self.rule_widgets]
        }

    def apply_config(self, config: Dict[str, Any]):
        self.file_edit.setText(config.get("file_path", ""))
        self.sheet_edit.setText(config.get("sheet_name", ""))
        self.output_edit.setText(config.get("output_file", "sorted.xlsx"))

        self.clear_rules()
        rules = config.get("rules", [])
        if rules:
            for rule_cfg in rules:
                self.add_rule(rule_cfg)
        else:
            self.add_rule()

    def save_config(self):
        try:
            config = self.collect_config()
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
            QMessageBox.information(self, "成功", f"配置已保存到：\n{os.path.abspath(CONFIG_FILE)}")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"保存配置失败：\n{e}")

    def load_config_from_file(self):
        try:
            file_path, _ = QFileDialog.getOpenFileName(
                self,
                "加载配置",
                "",
                "JSON Files (*.json)"
            )
            if not file_path:
                return

            with open(file_path, "r", encoding="utf-8") as f:
                config = json.load(f)

            self.apply_config(config)
            QMessageBox.information(self, "成功", f"配置已加载：\n{file_path}")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"加载配置失败：\n{e}")

    def auto_load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    config = json.load(f)
                self.apply_config(config)
                return
            except Exception:
                pass

        self.add_rule()
        self.fill_demo_data()

    def fill_demo_data(self):
        self.sheet_edit.setText("Sheet1")
        self.output_edit.setText("sorted.xlsx")

        if not self.rule_widgets:
            return

        demo_rule = {
            "enabled": True,
            "column": "单位名称",
            "sort_mode": "正序",
            "numeric_sort": False,
            "mapping": {
                # 协和医院
                "协和": "协和医院",
                "北京协和医院": "协和医院",
                "中国医学科学院北京协和医院": "协和医院",

                # 阜外医院
                "阜外": "阜外医院",
                "中国医学科学院阜外医院": "阜外医院",

                # 肿瘤医院
                "肿瘤": "肿瘤医院",
                "中国医学科学院肿瘤医院": "肿瘤医院",

                # 整形医院
                "整形": "整形医院",
                "中国医学科学院整形外科医院": "整形医院",

                # 基础所
                "基础": "基础所",
                "中国医学科学院基础医学研究所": "基础所",

                # 药物所
                "药物": "药物所",
                "中国医学科学院药物研究所": "药物所",

                # 药生所
                "药生": "药生所",
                "中国医学科学院医药生物技术研究所": "药生所",

                # 药植所
                "药植": "药植所",
                "药植所云南分所": "药植所",
                "中国医学科学院药用植物研究所": "药植所",

                # 信息所
                "信息": "信息所",
                "中国医学科学院医学信息研究所": "信息所",

                # 动研所
                "动研": "动研所",
                "中国医学科学院医学实验动物研究所": "动研所",

                # 微循环所

                # 病原所
                "病原": "病原所",
                "中国医学科学院病原生物学研究所":"病原所",

                # 血研所
                "血研": "血研所",
                "血液病医院": "血研所",
                "中国医学科学院血液病医院": "血研所",
                "中国医学科学院血液学研究所": "血研所",
                "中国医学科学院血液病医院(中国医学科学院血液学研究所)": "血研所",

                # 放射所
                "放射": "放射所",
                "中国医学科学院放射医学研究所": "放射所",

                # 医工所
                "医工": "医工所",
                "中国医学科学院生物医学工程研究所": "医工所",

                # 皮研所
                "皮研": "皮研所",
                "皮肤病医院": "皮研所",
                "中国医学科学院皮肤病医院": "皮研所",
                "中国医学科学院皮肤病研究所": "皮研所",
                "中国医学科学院皮肤病医院（中国医学科学院皮肤病研究所）": "皮研所",

                # 输血所
                "输血": "输血所",
                "中国医学科学院输血研究所": "输血所",

                # 生物所
                "生物": "生物所",
                "中国医学科学院医学生物学研究所":"生物所",

                # 系统院
                "系统": "系统院",
                "系统所":"系统院",
                "苏州系统医学研究所": "系统院",

                # 护理学院

                # 群公学院

                # 生策学院
                "生策": "生策学院",

                # 马院 人文学院
                "马院人文学院": "马院 人文学院",

                # 健研院
                "天津医学健康研究院": "健研院",

                # 脑所
                "脑院": "脑所",
                "脑和类脑研究院": "脑所",
                "北京脑科学与类脑研究所": "脑所",
                },
            "order_separator": ",",
            "order_text_raw": (
                "协和医院,阜外医院,肿瘤医院,整形医院,基础所,药物所,药生所,药植所,"
                "信息所,动研所,微循环所,病原所,血研所,放射所,医工所,皮研所,输血所,"
                "生物所,系统院,护理学院,群公学院,生策学院,马院 人文学院,健研院,脑所"
            )
        }

        self.rule_widgets[0].load_rule_config(demo_rule)

    def print_debug_info(self, debug_infos: List[Dict[str, Any]], output_path: str):
        print("=" * 60)
        print("排序完成")
        print(f"导出文件: {output_path}")
        print("=" * 60)

        for i, info in enumerate(debug_infos, start=1):
            print(f"\n排序条件 #{i} - 列名: {info['column']}")

            column_values = info.get("column_values", [])
            order_list = info.get("order_list", [])
            order_hits = info.get("order_hits", [])
            mapping_hits = info.get("mapping_hits", [])

            # if column_values:
            #     print("该列实际值:")
            #     print(" , ".join(column_values))
            # else:
            #     print("该列实际值: 无")

            if info["order_text_raw"].strip():
                if order_hits:
                    print("已经出现的排序顺序文本:", " , ".join(order_hits))
                else:
                    print("已经出现的排序顺序文本: 无")

                missed_order = [x for x in order_list if x not in order_hits]
                if missed_order:
                    print("排序顺序文本 未命中:", " , ".join(missed_order))
                else:
                    print("排序顺序文本 未命中: 无")

                out_of_scope_values = [x for x in column_values if x not in order_list]
                if out_of_scope_values:
                    print("列中存在但未包含在 排序顺序文本 中:", " , ".join(out_of_scope_values))
                else:
                    print("列中存在但未包含在 排序顺序文本 中: 无")

            if mapping_hits:
                print("映射已命中:")
                for item in mapping_hits:
                    print(f"  {item}")
            else:
                print("映射已命中: 无")

    def run_sort(self):
        try:
            file_path = self.file_edit.text().strip()
            sheet_name = self.sheet_edit.text().strip()
            output_file = self.output_edit.text().strip()

            if not file_path:
                QMessageBox.warning(self, "提示", "请选择 Excel 文件。")
                return
            if not os.path.exists(file_path):
                QMessageBox.warning(self, "提示", "Excel 文件不存在。")
                return
            if not sheet_name:
                QMessageBox.warning(self, "提示", "请输入工作表名。")
                return
            if not output_file:
                QMessageBox.warning(self, "提示", "请输入输出文件名。")
                return

            df = pd.read_excel(file_path, sheet_name=sheet_name)

            rules = []
            for widget in self.rule_widgets:
                cfg = widget.get_rule_runtime()
                if cfg["enabled"] and cfg["column"]:
                    rules.append(cfg)

            if not rules:
                QMessageBox.warning(self, "提示", "请至少配置一个启用的排序条件。")
                return

            # 先检查列是否存在
            missing_cols = []
            for i, rule in enumerate(rules, start=1):
                if rule["column"] not in df.columns:
                    missing_cols.append(f"排序条件 #{i}: {rule['column']}")

            if missing_cols:
                QMessageBox.critical(
                    self,
                    "列不存在",
                    "以下排序列在当前工作表中未找到：\n\n" + "\n".join(missing_cols)
                )
                return

            sort_cols = []
            ascending_list = []
            temp_cols = []
            debug_infos = []

            for i, rule in enumerate(rules):
                rule_sort_cols, rule_ascending_list, debug_info = self.build_sort_key(df, rule, i)
                sort_cols.extend(rule_sort_cols)
                ascending_list.extend(rule_ascending_list)
                temp_cols.extend(rule_sort_cols)
                debug_infos.append(debug_info)

            # 真正导出前再替换
            self.apply_mapping_replacement(df, rules)

            df_sorted = (
                df.sort_values(by=sort_cols, ascending=ascending_list, kind="mergesort")
                .drop(columns=[c for c in temp_cols if c in df.columns])
                .reset_index(drop=True)
            )

            output_path = os.path.join(os.path.dirname(file_path), output_file)
            df_sorted.to_excel(output_path, index=False)

            # 自动保存配置
            try:
                with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                    json.dump(self.collect_config(), f, ensure_ascii=False, indent=2)
            except Exception:
                pass

            # 控制台打印命中信息
            self.print_debug_info(debug_infos, output_path)

            QMessageBox.information(self, "完成", f"排序完成，已导出：\n{output_path}")

        except Exception as e:
            detail = traceback.format_exc()
            QMessageBox.critical(self, "错误", f"处理失败：\n{e}\n\n详细信息：\n{detail}")

    def apply_mapping_replacement(self, df: pd.DataFrame, rules: List[Dict[str, Any]]):
        """
        对勾选了“命中映射后，导出时将原值替换为映射结果”的规则，
        在排序前直接把原列数据替换成映射后的标准值。
        """
        for rule in rules:
            col = rule["column"]
            mapping = rule.get("mapping", {})
            replace_mapped_value = rule.get("replace_mapped_value", False)

            if not replace_mapped_value:
                continue
            if not mapping:
                continue
            if col not in df.columns:
                continue

            raw_series = df[col].astype(str).str.strip()
            mapped_series = raw_series.map(mapping).fillna(raw_series)

            # 尽量保留空值
            null_mask = df[col].isna()
            df[col] = mapped_series
            df.loc[null_mask, col] = pd.NA

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = ExcelSorterApp()
    win.show()
    sys.exit(app.exec_())