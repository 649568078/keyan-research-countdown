"""Public-URL PHP evidence check. Ordinary GET requests only; no path guessing."""
from __future__ import annotations

import argparse
import csv
import html
import ipaddress
import json
import re
import socket
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit

import requests
import urllib3

BASE = Path(__file__).resolve().parent
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
COLS = ['序号', '原始地址', '规范地址', '域名或IP', '结论', '证据', '访问结果', 'HTTP状态', '最终地址', '网页标题', 'Server', 'X-Powered-By', 'Cookie名称', '其他技术线索', '外站PHP链接', '解析IP', 'TLS说明', '错误', '检查时间']


def public_ips(host: str) -> list[str]:
    try:
        ips = [str(ipaddress.ip_address(host))]
    except ValueError:
        ips = sorted({x[4][0] for x in socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)})
    if not ips or any(not ipaddress.ip_address(ip).is_global for ip in ips):
        raise ValueError('非公网地址或域名解析包含非公网IP：' + ', '.join(ips))
    return ips


def prepare(path: Path):
    targets, excluded, duplicates, notes = [], [], [], []
    seen = set()
    for number, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
        raw = line.strip()
        if not raw:
            continue
        if not re.match(r'^(?:https?://|[a-zA-Z0-9][a-zA-Z0-9.-]*\.[a-zA-Z0-9])', raw):
            excluded.append({'行号': number, '原始内容': raw, '原因': '备注或非网站条目'})
            continue
        value = raw if '://' in raw else 'http://' + raw
        reason = []
        if '://' not in raw:
            reason.append('无协议地址暂按HTTP访问，失败时尝试HTTPS')
        # Two malformed addresses in the supplied table; preserve the source in the audit log.
        if value == 'https://sso.imicams.ac.cn/:8999':
            value = 'https://sso.imicams.ac.cn:8999/'
            reason.append('将原表/:8999按端口:8999修正，需人工核对')
        if value == 'http://search.imicams.ac.cn/http://metalib.imicams.ac.cn/':
            value = 'http://metalib.imicams.ac.cn/'
            reason.append('拆出原表拼接错误中的metalib地址')
        try:
            p = urlsplit(value)
            host = p.hostname
            if not host or p.username or p.password:
                raise ValueError('无效主机或含认证信息')
            port = p.port
            try:
                literal = ipaddress.ip_address(host)
            except ValueError:
                literal = None
            if literal and not literal.is_global:
                excluded.append({'行号': number, '原始内容': raw, '原因': '内网或其他非公网IP'})
                continue
            authority = host.lower() + (f':{port}' if port and (p.scheme, port) not in [('http', 80), ('https', 443)] else '')
            url = urlunsplit((p.scheme.lower(), authority, p.path or '/', p.query, ''))
            if p.fragment:
                reason.append('移除不发送到服务器的前端路由fragment')
            if reason:
                notes.append({'行号': number, '原始地址': raw, '规范地址': url, '说明': '；'.join(reason)})
            if url in seen:
                duplicates.append({'行号': number, '原始地址': raw, '规范地址': url})
                continue
            seen.add(url)
            targets.append({'序号': len(targets) + 1, '原始地址': raw, '规范地址': url, '域名或IP': host})
        except ValueError as exc:
            excluded.append({'行号': number, '原始内容': raw, '原因': str(exc)})
    return targets, excluded, duplicates, notes


def inspect(target: dict, timeout: float) -> dict:
    row = {key: '' for key in COLS}
    row.update(target)
    row['检查时间'] = datetime.now().astimezone().isoformat(timespec='seconds')
    strong, weak, other, errors, hops = [], [], [], [], []
    session = requests.Session()
    session.trust_env = False  # Do not send this inventory through environment proxies.
    session.headers['User-Agent'] = 'WebsiteInventory-PHPCheck/1.0 (ordinary public page GET)'
    url = target['规范地址']
    p = urlsplit(url)
    candidates = [url]
    if p.scheme == 'http' and p.port is None:
        candidates.append(urlunsplit(('https', p.netloc, p.path, p.query, '')))
    ips_seen, cookie_names, servers, powered = set(), set(), set(), set()
    tls_notes = []
    if re.search(r'\.php(?:/|$)', p.path, re.I):
        weak.append('原始URL含.php（仅为地址线索）')
    response_seen = False
    try:
        for candidate in candidates:
            current = candidate
            visited = set()
            try:
                for _ in range(6):
                    parts = urlsplit(current)
                    if parts.scheme not in ('http', 'https') or not parts.hostname or parts.username or parts.password:
                        raise ValueError('拒绝非HTTP(S)或含认证信息的跳转')
                    if current in visited:
                        raise ValueError('重定向循环')
                    visited.add(current)
                    ips_seen.update(public_ips(parts.hostname))
                    try:
                        r = session.get(current, timeout=(timeout, timeout), allow_redirects=False, stream=True)
                    except requests.exceptions.SSLError:
                        tls_notes.append(parts.netloc + '：证书校验失败，关闭校验后只读重试')
                        r = session.get(current, timeout=(timeout, timeout), allow_redirects=False, stream=True, verify=False)
                    with r:
                        response_seen = True
                        row['HTTP状态'] = r.status_code
                        row['最终地址'] = current
                        row['访问结果'] = '可访问' if 200 <= r.status_code < 300 else 'HTTP响应（非成功）'
                        server = r.headers.get('Server', '')
                        power = r.headers.get('X-Powered-By', '')
                        if server:
                            servers.add(server)
                        if power:
                            powered.add(power)
                        cookies = r.headers.get('Set-Cookie', '')
                        names = re.findall(r'(?:^|,\s*)([\w.-]+)=', cookies)
                        names += list(r.cookies.keys())
                        cookie_names.update(names)
                        if re.search(r'\bPHP(?:/|\b)', power, re.I):
                            strong.append(f'{current} 响应头 X-Powered-By: {power}')
                        if re.search(r'\bPHP/', server, re.I):
                            strong.append(f'{current} 响应头 Server: {server}')
                        if any(name.upper() == 'PHPSESSID' for name in names):
                            strong.append(f'{current} 设置PHPSESSID Cookie')
                        if any(name.upper() == 'JSESSIONID' for name in names):
                            other.append('JSESSIONID（Java线索）')
                        if 'asp.net' in power.lower() or any(name.lower().startswith('asp.net') for name in names):
                            other.append('ASP.NET线索')
                        hops.append({'url': current, 'status': r.status_code, 'server': server, 'powered_by': power, 'cookie_names': sorted(set(names))})
                        if r.status_code in (301, 302, 303, 307, 308) and r.headers.get('Location'):
                            current = urljoin(current, r.headers['Location'])
                            continue
                        body = bytearray()
                        started = time.monotonic()
                        for chunk in r.iter_content(32768):
                            body.extend(chunk)
                            if len(body) >= 1024 * 1024 or time.monotonic() - started > timeout * 2:
                                break
                        encoding = r.encoding if r.encoding and r.encoding.lower() != 'iso-8859-1' else 'utf-8'
                        content = bytes(body).decode(encoding, errors='replace')
                        title = re.search(r'<title[^>]*>(.*?)</title>', content, re.I | re.S)
                        if title:
                            row['网页标题'] = re.sub(r'\s+', ' ', html.unescape(title[1])).strip()[:200]
                        links = re.findall(r'''(?:href|action|src)\s*=\s*["']([^"']+\.php(?:[/?#][^"']*)?)["']''', content, re.I)
                        external = []
                        for link in sorted(set(links)):
                            absolute = urljoin(current, html.unescape(link))
                            same = urlsplit(absolute).hostname == parts.hostname
                            if same:
                                if len(weak) < 10:
                                    weak.append('本站.php链接：' + absolute[:350])
                            elif len(external) < 8:
                                external.append(absolute[:350])
                        row['外站PHP链接'] = '；'.join(external)
                        if re.search(r'(?:Fatal error|Parse error|Warning):.{0,500}?\.php\b', content, re.I | re.S):
                            strong.append(f'{current} 页面含PHP错误信息（需人工复核）')
                        if re.search(r'\.php(?:/|$)', urlsplit(current).path, re.I):
                            weak.append('最终响应URL含.php')
                        if re.search(r'\.jsp(?:/|$)', urlsplit(current).path, re.I):
                            other.append('.jsp地址（Java线索）')
                        if re.search(r'\.aspx?(?:/|$)', urlsplit(current).path, re.I):
                            other.append('.asp/.aspx地址（ASP系列线索）')
                        break
                else:
                    raise ValueError('重定向超过6跳')
                break
            except Exception as exc:
                errors.append(f'{current} => {type(exc).__name__}: {exc}')
        row['结论'] = 'PHP强线索' if strong else 'PHP疑似线索' if weak else '未发现PHP线索' if response_seen and 200 <= int(row['HTTP状态']) < 300 else '无法判断'
        if not response_seen:
            row['访问结果'] = '无法访问或解析'
        elif errors:
            row['访问结果'] += '；部分请求失败，见错误'
        row['证据'] = '；'.join(dict.fromkeys(strong + weak))
        row['其他技术线索'] = '；'.join(dict.fromkeys(other))
        row['解析IP'] = ', '.join(sorted(ips_seen))
        row['Cookie名称'] = ', '.join(sorted(cookie_names))
        row['Server'] = '；'.join(sorted(servers))
        row['X-Powered-By'] = '；'.join(sorted(powered))
        row['TLS说明'] = '；'.join(dict.fromkeys(tls_notes))
        row['错误'] = '；'.join(errors)
        row['_hops'] = hops
        return row
    finally:
        session.close()


def write_csv(path, rows, columns=None):
    columns = columns or (list(rows[0]) if rows else ['说明'])
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


def reports(output, rows, excluded, duplicates, notes):
    rows.sort(key=lambda x: x['序号'])
    write_csv(output / '全部检查结果.csv', rows, COLS)
    hits = [r for r in rows if r['结论'] in ('PHP强线索', 'PHP疑似线索')]
    write_csv(output / 'PHP线索清单.csv', hits, COLS)
    write_csv(output / '剔除条目.csv', excluded)
    write_csv(output / '重复地址.csv', duplicates)
    write_csv(output / '地址规范化记录.csv', notes)
    (output / '详细结果.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
    counts = Counter(r['结论'] for r in rows)
    supplemental_file = output / '补充检查' / '详细结果.json'
    supplemental = json.loads(supplemental_file.read_text(encoding='utf-8')) if supplemental_file.exists() else []
    summary = [f'# 网站PHP排查结果', '', f'生成时间：{datetime.now().astimezone().isoformat(timespec="seconds")}', '',
               f'按入口URL去重后检查 {len(rows)} 个地址，涉及 {len({r["域名或IP"] for r in rows})} 个主机。',
               f'剔除内网/非公网IP条目 {sum("非公网IP" in x["原因"] for x in excluded)} 条；备注/无效条目 {sum("非公网IP" not in x["原因"] for x in excluded)} 条；去除重复地址 {len(duplicates)} 条。', '',
               *[f'- {key}：{counts[key]}' for key in ['PHP强线索', 'PHP疑似线索', '未发现PHP线索', '无法判断']], '',
               '## PHP线索', '', '| 地址 | 结论 | 证据 | 访问结果 |', '| --- | --- | --- | --- |']
    for row in hits:
        summary.append('| ' + ' | '.join(str(row[k]).replace('|', '\\|').replace('\n', ' ') for k in ['规范地址', '结论', '证据', '访问结果']) + ' |')
    if supplemental:
        summary += ['', '## 显式链接补充检查（不计入原表166入口统计）', '',
                    '官网首页发现OPAC的PHP页面链接；原表已列出OPAC主机，按首页提供的完整链接补充访问，未猜测端口或路径。', '']
        for row in supplemental:
            summary.append(f'- {row["规范地址"]}：{row["结论"]}；{row["访问结果"]}。仅有.php路径线索，未确认实际运行PHP。')
    summary += ['', '## 判断口径与限制', '',
                '- 强线索：响应头明确披露PHP、PHPSESSID Cookie或PHP错误信息；这些可被伪装，不能等同于服务器端代码审计。',
                '- 疑似线索：输入/响应URL或本站网页链接含.php；外站链接单列，不计为本站PHP线索。',
                '- 未发现PHP线索不代表没有PHP；静态页面、反向代理、前后端分离及登录限制均可能隐藏后端技术。',
                '- HTTP 4xx/5xx、验证码和拦截页只代表当前响应；无法访问、解析失败、证书问题均不视为非PHP。',
                '- 仅访问提供的URL及其重定向；HTTP默认端口失败时尝试HTTPS。不猜测目录、不扫描端口、不登录、不发送表单。',
                '- 每次跳转均检查DNS结果，非公网IP不访问；DNS解析与连接间仍可能发生变化，本程序面向受信任清单。',
                '- 默认校验证书，失败后关闭校验重试并单独记录；此时页面身份未经证书确认。',
                '- 每页最多读取约1MiB。Cookie仅保存名称，不保存值。原表中的畸形地址修正见地址规范化记录。',
                '- 结果按URL计数，同一主机的不同端口和路径分别保留；公网地址不等于该入口当前对外开放。', '']
    (output / '结果汇总.md').write_text('\n'.join(summary), encoding='utf-8')
    visible = ['规范地址', '结论', '证据', '访问结果', 'HTTP状态', '网页标题', '其他技术线索', '外站PHP链接', '错误']
    table = '<table><thead><tr>' + ''.join('<th>' + k + '</th>' for k in visible) + '</tr></thead><tbody>'
    for row in sorted(rows, key=lambda r: (0 if r in hits else 1, r['序号'])):
        table += '<tr>' + ''.join('<td>' + html.escape(str(row[k])) + '</td>' for k in visible) + '</tr>'
    table += '</tbody></table>'
    (output / '结果浏览.html').write_text('<!doctype html><meta charset="utf-8"><title>网站PHP排查</title><style>body{font:14px system-ui;margin:24px}table{border-collapse:collapse;width:100%}td,th{border:1px solid #ddd;padding:8px;text-align:left;overflow-wrap:anywhere;min-width:90px}th{background:#edf3ff;position:sticky;top:0}tr:hover{background:#f7f9fc}input{padding:10px;width:380px}</style><h1>网站PHP排查</h1><p>' + html.escape('；'.join(f'{k} {v}' for k, v in counts.items())) + '</p><p>强线索仍需复核；未发现线索不等于没有PHP。详细口径见结果汇总.md。</p><input placeholder="输入域名、PHP、错误等关键词筛选" oninput="for(const r of document.querySelectorAll(\'tbody tr\'))r.hidden=!r.textContent.toLowerCase().includes(this.value.toLowerCase())">' + table, encoding='utf-8')
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        wb = Workbook()
        wb.remove(wb.active)
        sheets = [('PHP线索', hits, COLS), ('全部结果', rows, COLS), ('剔除条目', excluded, None), ('重复地址', duplicates, None), ('规范化记录', notes, None)]
        if supplemental:
            sheets.append(('补充检查_不计原表', supplemental, COLS))
        for name, data, cols in sheets:
            ws = wb.create_sheet(name)
            cols = cols or (list(data[0]) if data else ['说明'])
            ws.append(cols)
            for record in data:
                ws.append([record.get(k, '') for k in cols])
            ws.freeze_panes = 'A2'
            ws.auto_filter.ref = ws.dimensions
            for cell in ws[1]:
                cell.font = Font(bold=True)
                cell.fill = PatternFill('solid', fgColor='DAE8FC')
            for column in ws.columns:
                ws.column_dimensions[column[0].column_letter].width = min(65, max(14, max(len(str(c.value or '')) for c in column) + 2))
                for cell in column[1:]:
                    cell.alignment = Alignment(vertical='top', wrap_text=True)
                    # Remote text must never become an Excel formula.
                    if cell.data_type == 'f':
                        cell.data_type = 's'
        wb.save(output / '网站PHP排查结果.xlsx')
    except ImportError:
        pass
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=BASE / '原始地址.txt')
    parser.add_argument('--output', type=Path, default=BASE / '结果')
    parser.add_argument('--workers', type=int, default=8)
    parser.add_argument('--timeout', type=float, default=7)
    parser.add_argument('--prepare-only', action='store_true')
    parser.add_argument('--rebuild-report', action='store_true', help='Regenerate reports from saved progress without network requests')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    targets, excluded, duplicates, notes = prepare(args.input)
    write_csv(args.output / '待检查公网地址.csv', targets)
    write_csv(args.output / '剔除条目.csv', excluded)
    write_csv(args.output / '重复地址.csv', duplicates)
    write_csv(args.output / '地址规范化记录.csv', notes)
    print(f'targets={len(targets)} excluded={len(excluded)} duplicates={len(duplicates)}', flush=True)
    if args.prepare_only:
        return
    if args.rebuild_report:
        rows = [json.loads(line) for line in (args.output / '检查进度.jsonl').read_text(encoding='utf-8').splitlines() if line.strip()]
        if {r['规范地址'] for r in rows} != {r['规范地址'] for r in targets} or len(rows) != len(targets):
            raise ValueError('保存的进度与当前输入不一致，不能生成完整报告')
        print(json.dumps(reports(args.output, rows, excluded, duplicates, notes), ensure_ascii=False))
        return
    rows = []
    with (args.output / '检查进度.jsonl').open('w', encoding='utf-8') as log:
        with ThreadPoolExecutor(max_workers=max(1, min(16, args.workers))) as pool:
            jobs = {pool.submit(inspect, target, args.timeout): target for target in targets}
            for job in as_completed(jobs):
                row = job.result()
                rows.append(row)
                log.write(json.dumps(row, ensure_ascii=False) + '\n')
                log.flush()
                print(f'[{len(rows)}/{len(targets)}] {row["规范地址"]} {row["结论"]} {row["HTTP状态"]}', flush=True)
    counts = reports(args.output, rows, excluded, duplicates, notes)
    print(json.dumps(counts, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
