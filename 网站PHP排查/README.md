# 网站PHP排查

本文件夹独立保存用户提供的地址、检查程序和实际结果。仅发送普通GET请求，检查指定入口及其重定向，不登录、不猜测PHP文件、不扫描端口。

运行环境：Python 3.10+。

```powershell
python -m pip install -r requirements.txt
python check_php.py
```

也可双击`运行检查.cmd`。离线验证识别逻辑：`python -m unittest discover -s . -p test_check_php.py -v`（6项检查，不访问网站）。

参数示例：`python check_php.py --workers 8 --timeout 7`。仅整理清单：`python check_php.py --prepare-only`。

根据已保存的检查记录重新导出文件（不重新访问网站）：`python check_php.py --rebuild-report`。

输出位于`结果`目录，重新运行会覆盖同名结果：

- `网站PHP排查结果.xlsx`：Excel汇总，含PHP线索、全部结果、剔除条目、重复地址、规范化记录；安装openpyxl时生成。
- `结果浏览.html`：直接用浏览器打开，可搜索筛选。
- `结果汇总.md`：实际计数、PHP线索及判断限制。
- `全部检查结果.csv`、`PHP线索清单.csv`：UTF-8 BOM，便于Excel打开。
- `详细结果.json`：响应链、技术证据和错误记录；不存Cookie值。
- `检查进度.jsonl`：每完成一个入口即写入，便于中断后核查。
- 其他CSV：原始清单整理与剔除记录。

同主机不同路径、端口分别检查；URL fragment不会发送到服务器，整理时去除。内网和其他非公网字面IP从清单剔除；域名在请求及每次重定向前检查DNS，解析含非公网IP时跳过。DNS解析失败保留为无法判断，方便后续复查。两个原表畸形地址有明确修正记录，需核对原台账。

PHP强线索包括响应头PHP标识、PHPSESSID Cookie或PHP报错，均可能被隐藏或伪装；`.php`路径/链接仅为疑似线索。没有PHP线索不能证明没有PHP。HTTP错误响应、登录页和网关拦截页不代表业务后端。HTTPS证书校验失败时会关闭校验重试，并明确记录。默认HTTP入口连接失败时额外尝试同主机默认HTTPS入口，非标准端口不切换协议。

外站PHP链接不算本站PHP证据。在本次检查中，官网链接的`http://opac.imicams.ac.cn:8090/opac/search.php`另做了一次补充检查，原始证据和结果在`结果/补充检查`，不计入原表入口数量。微博分享及其他机构链接没有额外访问。

CSV是纯文本；对于第三方页面标题等内容，建议优先查看HTML或XLSX，XLSX已将公式样式文本强制保存为字符串。
