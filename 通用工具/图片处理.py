from pathlib import Path
import cv2
import numpy as np

def make_clear_black_white(input_path: str, output_path: str):
    # 读取图片
    img = cv2.imread(input_path)
    if img is None:
        raise FileNotFoundError(f"无法读取图片: {input_path}")

    # 1. 转灰度
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # 2. 去噪
    gray = cv2.medianBlur(gray, 3)

    # 3. 对比度增强（让字更明显）
    clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)

    # 4. 自适应阈值（二值化，适合拍照文档）
    bw = cv2.adaptiveThreshold(
        enhanced,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,   # 邻域大小，必须是奇数
        10    # 常数，越小字越容易保留，越大背景越白
    )

    # 5. 可选：再轻微去噪，减少小黑点
    kernel = np.ones((1, 1), np.uint8)
    bw = cv2.morphologyEx(bw, cv2.MORPH_OPEN, kernel)

    # 保存结果
    ok = cv2.imwrite(output_path, bw)
    if not ok:
        raise IOError(f"保存失败: {output_path}")


def batch_process(input_dir: str, output_dir: str):
    """
    批量处理文件夹中的图片。
    """
    input_dir = Path(input_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    exts = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

    for file in input_dir.iterdir():
        if file.suffix.lower() in exts:
            out_file = output_dir / f"{file.stem}_bw{file.suffix}"
            make_clear_black_white(str(file), str(out_file))
            print(f"已处理: {file.name} -> {out_file.name}")


if __name__ == "__main__":
    # # 单张处理示例
    # make_document_black_white(
    #     input_path="input.jpg",
    #     output_path="output_bw.jpg",
    # )

    # 批量处理示例
    batch_process("input_images", "output_images")