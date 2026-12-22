import os, sys, time, re, sqlite3, zipfile, shutil, ctypes, json, threading
from ctypes.wintypes import POINT
from pathlib import Path
from datetime import date
import uiautomation as a
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

ROOT = Path(sys.executable if getattr(sys,'frozen',False) else __file__).resolve().parent
DATA = ROOT/'已下载'
DOWNLOADS = Path.home()/'Downloads'
SITE = '国家科技管理信息系统公共服务平台'
NOTICE = '我已认真阅读并知悉指南相关管理要求，不转载发布指南文件'
stop = threading.Event()
a.SetGlobalSearchTimeout(2)

def wait(fn, seconds=10):
    until=time.monotonic()+seconds
    while True:
        result=fn()
        if result: return result
        if time.monotonic()>until: raise TimeoutError('页面或下载未就绪，请检查 Chrome 当前页')
        time.sleep(.18)

def window():
    return a.WindowControl(searchDepth=1,ClassName='Chrome_WidgetWin_1',RegexName='.*'+SITE+'.*')

def document(w, detail=False):
    d=w.DocumentControl(Name=SITE)
    url=d.GetValuePattern().Value
    prefix='https://service1.most.gov.cn/gkgs_web/#/guideDetails' if detail else 'https://service2.most.gov.cn/sbzn_d/'
    if not detail and url.startswith('https://service1.most.gov.cn/gkgs_web/#/guideDetails'):
        raise RuntimeError('Chrome 正停在详情页，请切回申报指南列表后再试')
    if not url.startswith(prefix): raise RuntimeError('请在 Chrome 当前标签打开已登录的申报指南列表')
    if detail: return d
    frame=d.DocumentControl(Name=SITE)
    if not frame.GetValuePattern().Value.startswith('https://service1.most.gov.cn/gkgs_web/'):
        raise RuntimeError('请检查指南列表是否已登录')
    return frame

def click(w,c):
    if ctypes.windll.user32.IsIconic(w.NativeWindowHandle):
        ctypes.windll.user32.ShowWindow(w.NativeWindowHandle,4)
        time.sleep(.6)
    if not w.DocumentControl(Name=SITE).BoundingRectangle.contains(c.BoundingRectangle.xcenter(),c.BoundingRectangle.ycenter()):
        c.GetPattern(a.PatternId.ScrollItemPattern).ScrollIntoView()
    time.sleep(.15)
    r=c.BoundingRectangle
    x,y=r.xcenter(),r.ycenter()
    if not w.DocumentControl(Name=SITE).BoundingRectangle.contains(x,y):
        raise RuntimeError('请将 Chrome 窗口还原或最大化')
    h=w.NativeWindowHandle
    p=POINT(x,y)
    u=ctypes.windll.user32
    u.ScreenToClient(h,ctypes.byref(p))
    for msg in (512,513,514):
        u.PostMessageW(h,msg,int(msg==513),p.x+(p.y<<16))

def close_detail(w,title):
    for i in range(5):
        try:return close_once(w,title)
        except Exception:
            if i==4:raise
            time.sleep(.45)

def close_once(w,title):
    d=document(w,True)
    verified_lines(d,title)
    tab=next(v for v,n in a.WalkControl(w) if v.ControlTypeName=='TabItemControl' and v.GetSelectionItemPattern().IsSelected)
    tab.ButtonControl(Name='关闭').GetInvokePattern().Invoke()
    time.sleep(.4)

def database():
    db=sqlite3.connect(ROOT/'记录.sqlite',timeout=15)
    db.execute("""CREATE TABLE IF NOT EXISTS guides(
        title TEXT, published TEXT, folder TEXT UNIQUE, files INTEGER, saved TEXT,
        error TEXT, PRIMARY KEY(title,published))""")
    return db

def make_pdf(lines,out):
    if 'Song' not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont('Song',str(Path(os.environ['WINDIR'])/'Fonts/simsun.ttc')))
    pdf=Canvas(str(out),pagesize=(595,842))
    pdf.setTitle(lines[0])
    def header():
        pdf.setFillColorRGB(.09,.31,.48)
        pdf.setFont('Song',10)
        pdf.drawString(46,803,SITE+'   /   申报指南')
        pdf.drawRightString(549,803,str(pdf.getPageNumber()))
        pdf.line(46,794,549,794)
        return 762
    y=header()
    for i,s in enumerate(lines):
        size=16 if i==0 else 11
        pdf.setFillColorRGB(.08,.14,.22)
        line=''
        for ch in s+'\n':
            if ch=='\n' or pdfmetrics.stringWidth(line+ch,'Song',size)>500:
                if y<48:
                    pdf.showPage()
                    y=header()
                    pdf.setFillColorRGB(.08,.14,.22)
                pdf.setFont('Song',size)
                pdf.drawString(46,y,line)
                y-=size+7
                line=''
            if ch!='\n':line+=ch
        y-=5
    pdf.save()

def verified_lines(d,title):
    lines=[c.Name.strip() for c,n in a.WalkControl(d) if c.ControlTypeName=='TextControl' and c.Name.strip()]
    return join_heading(lines,title)

def join_heading(lines,title):
    # 只核对发布时间之前的标题，避免正文或附件中的同名文字被当成标题。
    pub=next((i for i,line in enumerate(lines) if line.startswith('发布时间')),None)
    if pub is None:raise RuntimeError('详情页未显示发布时间，请等待加载完成')
    start=max((i+1 for i in range(pub) if lines[i]=='[打印]'),default=None)
    def compact(value):
        return re.sub(r'\s+','',value)
    if start is None:
        start=pub
        while start>0 and len(compact(''.join(lines[start:pub])))<len(compact(title)):
            start-=1
    if compact(''.join(lines[start:pub]))!=compact(title):
        raise RuntimeError('当前详情页标题与所选指南不一致，已停止操作')
    return [title]+lines[pub:]

def detail_info(d,title):
    lines=verified_lines(d,title)
    if '下载全部' not in lines:raise RuntimeError('页面未显示下载全部按钮')
    end=lines.index('下载全部')
    files=[lines[i-1] for i in range(end+1,len(lines)) if lines[i]=='查看']
    if not files or not any('发布时间' in s for s in lines[:6]):raise RuntimeError('详情内容或附件列表不完整')
    return lines[:end]+[f'{i}. {s}' for i,s in enumerate(files,1)],files

def validate(path,files):
    with zipfile.ZipFile(path) as z:
        names=[i.filename for i in z.infolist() if not i.is_dir() and i.file_size]
        if len(names)!=len(files) or z.testzip():raise ValueError(f'ZIP 校验失败，网页 {len(files)} 件，包内 {len(names)} 件')

def archive(db,title,day,lines,files,z):
    validate(z,files)
    folder=str(date.today())+re.sub(r'[<>:"/\\|?*]','_',title).rstrip('. ')
    if db.execute('SELECT 1 FROM guides WHERE folder=? AND (title!=? OR published!=?)',(folder,title,day)).fetchone():
        folder+='（'+day+'）'
    dest=DATA/folder
    dest.mkdir(parents=True,exist_ok=True)
    pdf=dest/(SITE+'.pdf')
    tmp=pdf.with_suffix('.part')
    make_pdf(lines,tmp)
    tmp.replace(pdf)
    target=dest/('['+folder[10:]+']全部附件.zip')
    tmp=target.with_suffix('.part')
    shutil.copyfile(z,tmp)
    validate(tmp,files)
    tmp.replace(target)
    db.execute("INSERT OR REPLACE INTO guides VALUES (?,?,?,?,datetime('now','localtime'),NULL)",(title,day,folder,len(files)))
    db.commit()
    return len(files)


def page(w):
    f=document(w)
    rows=[]
    for c,n in a.WalkControl(f):
        if c.ControlTypeName=='DataItemControl':
            if 'tablename' in c.ClassName:title=c.Name
            if re.fullmatch(r'\d{4}-\d\d-\d\d',c.Name):rows.append((title,c.Name))
        if c.ControlTypeName=='TextControl':
            m=re.fullmatch(r'(\d+) / (\d+)页',c.Name)
            if m and rows:return int(m[1]),int(m[2]),rows
    raise RuntimeError('未识别指南表格，请检查登录状态')

def download(w,title,day,db):
    f=document(w)
    cell=f.Control(Name=title,ControlType=a.ControlType.DataItemControl)
    click(w,cell.GroupControl(ClassName='link'))
    def opened():
        try:return document(w,True)
        except (LookupError,RuntimeError):return None
    time.sleep(.6)
    d=wait(opened)
    d.TextControl(Name='下载全部').Refind(maxSearchSeconds=15)
    time.sleep(.35)
    lines,files=detail_info(d,title)
    before={p:p.stat().st_mtime_ns for p in DOWNLOADS.glob('*全部附件*.zip')}
    if stop.is_set():raise InterruptedError()
    click(w,d.TextControl(Name='下载全部'))
    box=d.CheckBoxControl(Name=NOTICE)
    if box.Exists(2):
        for attempt in range(6):
            time.sleep(.7)
            box=d.CheckBoxControl(Name=NOTICE)
            if box.GetTogglePattern().ToggleState:break
            box.GetTogglePattern().Toggle()
        else:raise RuntimeError('未能确认下载提示')
        if stop.is_set():raise InterruptedError()
        click(w,d.TextControl(Name='确认'))
    def normalize(name):return re.sub(r'\s|_br_','',name,flags=re.I)
    def fresh():
        for z in DOWNLOADS.glob('*全部附件*.zip'):
            if normalize(z.name).startswith(normalize('['+re.sub(r'[<>:"/\\|?*]', '_',title)+']')) and before.get(z)!=z.stat().st_mtime_ns and zipfile.is_zipfile(z):return z
    z=wait(fresh,75)
    count=archive(db,title,day,lines,files,z)
    close_detail(w,title)
    return count

def complete(folder):
    if not folder:return False
    path=DATA/folder
    pdf=path/(SITE+'.pdf')
    return pdf.is_file() and pdf.stat().st_size>0 and any(z.stat().st_size for z in path.glob('*.zip'))

def turn(w,index):
    document(w).ButtonControl(Name='首页' if index==1 else '下一页').GetInvokePattern().Invoke()
    time.sleep(.65)
    def ready():
        result=page(w)
        if result[0]==index:return result
    return wait(ready)

def scan(log=print,fetch=False,selected=None):
    db=database()
    w=window()
    f=document(w)
    if f.EditControl().GetValuePattern().Value.strip():
        raise RuntimeError('请清空指南名称搜索框，避免漏查')
    f.ButtonControl(RegexName='.*查询').GetInvokePattern().Invoke()
    time.sleep(1)
    current,total,rows=page(w)
    if current!=1:current,total,rows=turn(w,1)
    db.execute("CREATE TABLE IF NOT EXISTS listing(title TEXT,published TEXT,position INTEGER,PRIMARY KEY(title,published))")
    pages=[]
    pending=set()
    for i in range(1,total+1):
        if stop.is_set():return
        if i>1:current,total,rows=turn(w,i)
        pages.append(rows)
        for title,day in rows:
            inserted=db.execute('INSERT OR IGNORE INTO guides(title,published) VALUES(?,?)',(title,day))
            if inserted.rowcount and '申报指南' in title:log('发现新指南 '+title)
            folder=db.execute('SELECT folder FROM guides WHERE title=? AND published=?',(title,day)).fetchone()[0]
            if '申报指南' not in title or (selected is not None and (title,day) not in selected):continue
            if not complete(folder):
                pending.add((title,day))
                db.execute('UPDATE guides SET saved=NULL WHERE title=? AND published=?',(title,day))
        db.commit()
        log(f'核对第 {i}/{total} 页，待下载 {len(pending)} 条')
    db.execute("DELETE FROM listing")
    db.executemany("INSERT OR REPLACE INTO listing VALUES(?,?,?)",[(t,d,i) for i,(t,d) in enumerate(row for group in pages for row in group)])
    db.commit()
    if total>1:turn(w,1)
    if not fetch or not pending:
        log(f'检查完成，待下载 {len(pending)} 条')
        db.close()
        return 0
    added=0
    for i,rows in enumerate(pages,1):
        if stop.is_set() or not pending:break
        current,_,actual=page(w) if i==1 else turn(w,i)
        if current!=i or actual!=rows:raise RuntimeError('列表已变化，请重新检查')
        for title,day in rows:
            if stop.is_set():return
            if (title,day) not in pending:continue
            log('下载 '+title)
            try:
                count=download(w,title,day,db)
            except InterruptedError:
                close_detail(w,title)
                return
            except Exception as e:
                db.execute('UPDATE guides SET error=? WHERE title=? AND published=? AND saved IS NULL',(str(e),title,day))
                db.commit()
                log('未完成 '+title)
                try:
                    document(w,True)
                    close_detail(w,title)
                    document(w)
                except Exception:raise e
                log('失败 '+str(e))
                continue
            added+=1
            pending.remove((title,day))
            log(f'已保存，附件 {count} 件')
    if current!=1:turn(w,1)
    db.close()
    log(f'本次保存 {added} 条，未完成 {len(pending)} 条')
    return added
